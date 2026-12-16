# Building Incremental Aggregates Updated as Data Changes

## 1. Project Goal

In this project, you build a dataflow pipeline that receives order changes and updates a customer revenue summary table. Each change updates only the necessary delta. The pipeline does not rescan the entire order history on every event.

For example, customer A currently has two orders worth 100,000 and 50,000 smallest currency units. The current total is 150,000. When the first order is updated to 120,000, the pipeline only adds 20,000 to the aggregate. When that order is cancelled, the pipeline subtracts 120,000 and decrements the active order count by one.

This is a hands-on exercise in **incremental computation**: maintaining a materialized view from incoming changes by updating state via deltas. The project brings together topics from the DATAFLOW_PROGRAMMING module: dependency graphs, stateful operators, async processing with CompletableFuture, scheduling, backpressure, correctness under duplicates/out-of-order arrivals, and recovery testing.

After completing it, you can:

- Design a dataflow graph from source events to a materialized view.
- Define update event contracts and per-entity versioning.
- Compute deltas from old state to new state.
- Maintain customer aggregates without scanning all orders.
- Ignore duplicate and stale events, and detect conflicting payloads with the same version.
- Handle amount updates, customer reassignment, cancellations, and order reactivations.
- Maintain consistency when multiple events run asynchronously.
- Bound queued tasks and handle executor rejections.
- Verify incremental results against a reference implementation that recomputes from scratch.

## 2. Problem and Business Contract

A sales system receives order change snapshots from multiple producers. Each snapshot describes the latest complete state of an order at a given version.

The pipeline must maintain a per-customer materialized view with two fields:

- Total value of active orders.
- Number of active orders.

To avoid currency rounding errors, amounts are represented as integers in the smallest currency unit. In this example, one amount unit corresponds to one smallest unit of the same currency. Never use floating-point arithmetic for monetary calculations.

### 2.1. Event Contract

An event has the structure:

| Field | Type | Meaning |
|---|---|---|
| orderId | String | Stable identifier of the order |
| version | long | Monotonically increasing version per order |
| customerId | String | Customer owning the order in this snapshot |
| status | ACTIVE / CANCELLED | Current order status |
| amountMinorUnits | long | Current value in minor currency units |

Rules:

1. Every event is a **full snapshot**, not a delta.
2. Versions for the same order increase monotonically.
3. ACTIVE requires a non-negative amount.
4. CANCELLED uses amount 0; the order's contribution is 0.
5. Customer ID is always provided, including on cancelled snapshots.
6. An event with a version smaller than the stored version is stale and ignored.
7. An event with the same version and identical payload is a duplicate.
8. An event with the same version yet a different payload is a conflict and must be routed to the error path.
9. Version gaps may occur because every event is a full snapshot. If a source emits deltas, gaps must be handled via buffering/replay and versions must never be skipped.

The full-snapshot contract is crucial. If version 8 arrives before version 7, version 8 already contains the complete latest state so version 7 can be ignored. With events carrying only changes such as "add 500", skipping version 7 would corrupt the total.

### 2.2. Aggregation Rules

For customer c:

\[
Total(c) = \sum_{\text{order belongs to c and is ACTIVE}} amount(order)
\]

\[
Count(c) = \#\{\text{order belongs to c and is ACTIVE}\}
\]

Invariants to preserve:

- Total is non-negative.
- Count is non-negative.
- CANCELLED orders contribute to neither Total nor Count.
- Each order contributes only once according to its latest snapshot version.
- If an order moves from customer A to B, A has the old contribution subtracted and B has the new contribution added.

## 3. Scope and Deliverables

You will build an in-memory version running on Java 17, then describe how to turn it into a distributed pipeline.

### Deliverables

| Deliverable | Contents |
|---|---|
| Event model | Immutable OrderSnapshot and validation |
| Incremental operator | Stores latest order state and updates customer aggregates by delta |
| Materialized view | API to read current aggregate per customer |
| Async adapter | Submits events via CompletableFuture and a bounded executor |
| Correctness tests | Create, update, move, cancel, duplicate, stale, conflict, and overflow |
| Differential test | Compares incremental results against reference recomputation |
| Failure notes | Explains replay, executor rejection, and atomic commits |
| Performance report | Compares delta update cost against full recomputation |

### Suggested Project Layout

~~~text
incremental-order-aggregate/
  src/
    main/
      java/
        example/dataflow/
          OrderSnapshot.java
          CustomerAggregate.java
          IncrementalOrderAggregator.java
          OrderStatus.java
    test/
      java/
        example/dataflow/
          IncrementalOrderAggregatorTransitionTest.java
          IncrementalOrderAggregatorDifferentialTest.java
  pom.xml
  README.md
~~~

You can use Gradle instead of Maven if your existing project standardizes on Gradle. The sample code in this lesson uses Java 17 and JUnit Jupiter.

## 4. Dataflow Graph Design

Logical graph of the project:

~~~mermaid
flowchart LR
    S["Order change source"] --> V["Validate snapshot"]
    V --> K["Key by orderId"]
    K --> G["Version gate + latest order state"]
    G --> D["Derive contribution delta"]
    D --> C["Key by customerId"]
    C --> A["Incremental customer aggregate"]
    A --> M["Materialized view sink"]
    G -. "duplicate / stale / conflict" .-> E["Audit or error stream"]
~~~

### Stage Responsibilities

| Stage | Responsibility | State |
|---|---|---|
| Source | Reads order snapshots from log/broker/file | Source offset or cursor |
| Validate | Checks fields, version, amount, and status | Stateless |
| Version gate | Compares against stored snapshot of the order | Latest snapshot by orderId |
| Delta derivation | Computes old and new contributions | Uses version gate state |
| Aggregate | Sums deltas by customerId | Total and count per customer |
| Materialized view | Stores results for queries | Aggregate record per customer |
| Error/audit | Logs stale, duplicate, conflict, and invalid events | Retention per policy |

The version gate must key by orderId because versions of an order must be compared against each other. Aggregation must key by customerId because different orders update the same customer total. In a distributed pipeline, these are two distinct key spaces; the delta stage must emit contribution changes to an aggregate operator repartitioned by customerId.

### 4.1. Delta of an Order

Define contribution:

\[
Contribution(order) =
\begin{cases}
(customerId, amount, 1) & \text{if ACTIVE}\\
\varnothing & \text{if CANCELLED}
\end{cases}
\]

Given old snapshot O and new snapshot N:

\[
\Delta = -Contribution(O) + Contribution(N)
\]

Cases:

| Change | Delta |
|---|---|
| Create ACTIVE order | Add amount and 1 to customer |
| Increase amount, same customer | Add difference, count unchanged |
| Decrease amount, same customer | Subtract difference, count unchanged |
| Reassign customer A to B | Subtract old contribution from A, add new contribution to B |
| ACTIVE to CANCELLED | Subtract old amount and decrement count on old customer |
| CANCELLED to ACTIVE | Add new amount and increment count on new customer |
| Duplicate/stale | Emit no delta |

Example of an order moving from A, 10,000 to B, 12,000:

~~~text
customer A: amountDelta = -10.000, countDelta = -1
customer B: amountDelta = +12.000, countDelta = +1
~~~

If same customer A and amount increases from 10,000 to 12,000:

~~~text
customer A: amountDelta = +2.000, countDelta = 0
~~~

This is the core benefit of incremental computation: update only the affected portion rather than scanning every order to recompute.

## 5. Environment Setup

Requirements:

- JDK 17.
- Maven 3.8+ or equivalent Gradle.
- JUnit Jupiter 5 for unit tests.
- An IDE or editor with Java support.

With Maven, you can use the following minimal configuration:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>example</groupId>
    <artifactId>incremental-order-aggregate</artifactId>
    <version>1.0-SNAPSHOT</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Save this as pom.xml in the project root directory, then run:

~~~bash
mvn test
~~~

No database or message broker is required for the initial in-memory part. When integrating into an existing system, keep dependency versions aligned with repository policy.

## 6. Step 1 — Create Immutable Event Models

Create the status enum:

~~~java
package example.dataflow;

public enum OrderStatus {
    ACTIVE,
    CANCELLED
}
~~~

Create the snapshot record:

~~~java
package example.dataflow;

import java.util.Objects;

public record OrderSnapshot(
        String orderId,
        long version,
        String customerId,
        OrderStatus status,
        long amountMinorUnits) {

    public OrderSnapshot {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(customerId, "customerId");
        Objects.requireNonNull(status, "status");

        if (orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is blank");
        }
        if (customerId.isBlank()) {
            throw new IllegalArgumentException("customerId is blank");
        }
        if (version <= 0) {
            throw new IllegalArgumentException("version must be positive");
        }
        if (amountMinorUnits < 0) {
            throw new IllegalArgumentException("amount must not be negative");
        }
        if (status == OrderStatus.CANCELLED && amountMinorUnits != 0) {
            throw new IllegalArgumentException(
                "cancelled snapshot must have zero amount"
            );
        }
    }
}
~~~

An immutable record gives value-based equality across fields. This equality is used to distinguish exact duplicates from same-version conflicts with different payloads.

Create the aggregate value:

~~~java
package example.dataflow;

public record CustomerAggregate(
        long totalAmountMinorUnits,
        long activeOrderCount) {

    public CustomerAggregate {
        if (totalAmountMinorUnits < 0 || activeOrderCount < 0) {
            throw new IllegalArgumentException("aggregate cannot be negative");
        }
    }

    public static CustomerAggregate empty() {
        return new CustomerAggregate(0, 0);
    }
}
~~~

## 7. Step 2 — Implement the Incremental Operator

The operator maintains two maps:

- latestByOrder: latest snapshot for each order, including CANCELLED snapshots to preserve version/tombstones.
- totalsByCustomer: current materialized aggregate per customer.

On each apply, the operator creates candidates for at most two affected customers, subtracts the old contribution and adds the new contribution, then commits the changes under the same synchronized boundary. If computation fails, published state is never left half-updated. This small candidate map keeps update cost from copying the entire customer map.

~~~java
package example.dataflow;

import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public final class IncrementalOrderAggregator {
    public enum ApplyResult {
        APPLIED,
        DUPLICATE,
        STALE
    }

    private final Map<String, OrderSnapshot> latestByOrder =
        new HashMap<>();
    private final Map<String, CustomerAggregate> totalsByCustomer =
        new HashMap<>();

    public synchronized ApplyResult apply(OrderSnapshot incoming) {
        Objects.requireNonNull(incoming, "incoming");

        OrderSnapshot previous = latestByOrder.get(incoming.orderId());
        if (previous != null) {
            if (incoming.version() < previous.version()) {
                return ApplyResult.STALE;
            }
            if (incoming.version() == previous.version()) {
                if (incoming.equals(previous)) {
                    return ApplyResult.DUPLICATE;
                }
                throw new IllegalStateException(
                    "Conflicting payload for order version "
                        + incoming.orderId() + ":" + incoming.version()
                );
            }
        }

        // Hold candidates only for affected customers (at most two keys).
        Map<String, CustomerAggregate> candidate =
            new HashMap<>(2);

        if (previous != null && previous.status() == OrderStatus.ACTIVE) {
            adjust(
                candidate,
                totalsByCustomer,
                previous.customerId(),
                -previous.amountMinorUnits(),
                -1
            );
        }

        if (incoming.status() == OrderStatus.ACTIVE) {
            adjust(
                candidate,
                totalsByCustomer,
                incoming.customerId(),
                incoming.amountMinorUnits(),
                1
            );
        }

        // Commit inside the same critical section; all readers are also synchronized.
        latestByOrder.put(incoming.orderId(), incoming);
        for (Map.Entry<String, CustomerAggregate> entry : candidate.entrySet()) {
            CustomerAggregate next = entry.getValue();
            if (next.activeOrderCount() == 0) {
                totalsByCustomer.remove(entry.getKey());
            } else {
                totalsByCustomer.put(entry.getKey(), next);
            }
        }
        return ApplyResult.APPLIED;
    }

    private static void adjust(
            Map<String, CustomerAggregate> candidate,
            Map<String, CustomerAggregate> currentTotals,
            String customerId,
            long amountDelta,
            long countDelta) {

        CustomerAggregate current = candidate.containsKey(customerId)
            ? candidate.get(customerId)
            : currentTotals.getOrDefault(
                customerId,
                CustomerAggregate.empty()
            );

        long nextAmount = Math.addExact(
            current.totalAmountMinorUnits(),
            amountDelta
        );
        long nextCount = Math.addExact(
            current.activeOrderCount(),
            countDelta
        );

        if (nextAmount < 0 || nextCount < 0) {
            throw new IllegalStateException(
                "Contribution would make aggregate negative"
            );
        }
        if (nextCount == 0 && nextAmount != 0) {
            throw new IllegalStateException(
                "Zero active orders must have zero total"
            );
        }

        candidate.put(
            customerId,
            new CustomerAggregate(nextAmount, nextCount)
        );
    }

    public synchronized CustomerAggregate totalForCustomer(String customerId) {
        Objects.requireNonNull(customerId, "customerId");
        return totalsByCustomer.getOrDefault(
            customerId,
            CustomerAggregate.empty()
        );
    }

    public synchronized Map<String, CustomerAggregate> snapshot() {
        return Map.copyOf(totalsByCustomer);
    }

    public synchronized Optional<OrderSnapshot> latestForOrder(String orderId) {
        return Optional.ofNullable(latestByOrder.get(orderId));
    }

    public CompletableFuture<ApplyResult> submit(
            OrderSnapshot event,
            Executor executor) {
        Objects.requireNonNull(event, "event");
        Objects.requireNonNull(executor, "executor");
        return CompletableFuture.supplyAsync(() -> apply(event), executor);
    }
}
~~~

### Why Does the Operator Use a Candidate Map?

Suppose customer A has a total near the long limit. An update causes addition to overflow. If the code had already mutated the public map before detecting the error, the aggregate would be left in a partially updated state. The candidate map holds only the old and new customers; all arithmetic is checked before committing. Thus updates still take O(1) average cost independent of order/customer counts, recalculating at most two aggregate keys.

### Why Keep CANCELLED Snapshots?

A CANCELLED snapshot acts as a tombstone holding the latest version. If deleted immediately, a replayed older ACTIVE event could be treated as a new order and resurrect the cancelled order. Production systems may compact tombstones, yet retention must be at least as long as the replay/recovery horizon and coordinated with source offsets/checkpoints.

## 8. Step 3 — Verify with Sample Data

Use an event stream in the following order:

| # | Order | Version | Customer | Status | Amount |
|---:|---|---:|---|---|---:|
| 1 | o-1 | 1 | A | ACTIVE | 10.000 |
| 2 | o-2 | 1 | A | ACTIVE | 5.000 |
| 3 | o-1 | 2 | A | ACTIVE | 12.000 |
| 4 | o-2 | 2 | B | ACTIVE | 5.000 |
| 5 | o-1 | 3 | A | CANCELLED | 0 |
| 6 | o-3 | 1 | A | ACTIVE | 7.000 |
| 7 | o-1 | 2 | A | ACTIVE | 12.000 |
| 8 | o-3 | 1 | A | ACTIVE | 7.000 |

Step-by-step results:

| After event | Aggregate A | Aggregate B | Event result |
|---:|---:|---:|---|
| 1 | 10.000 / 1 | 0 / 0 | APPLIED |
| 2 | 15.000 / 2 | 0 / 0 | APPLIED |
| 3 | 17.000 / 2 | 0 / 0 | APPLIED |
| 4 | 12.000 / 1 | 5.000 / 1 | APPLIED |
| 5 | 0 / 0 | 5.000 / 1 | APPLIED |
| 6 | 7.000 / 1 | 5.000 / 1 | APPLIED |
| 7 | 7.000 / 1 | 5.000 / 1 | STALE |
| 8 | 7.000 / 1 | 5.000 / 1 | DUPLICATE |

In the table, aggregates are shown as total / active order count. Event 7 is an older version of o-1; event 8 repeats the exact received snapshot. Neither emits a delta.

### Delta at the Customer Transfer Step

Event 4 moves o-2 from A to B:

~~~text
A: -5.000 amount, -1 order
B: +5.000 amount, +1 order
~~~

### Delta at the Order Cancellation Step

Event 5 cancels o-1:

~~~text
A: -12.000 amount, -1 order
~~~

No contribution is emitted for the CANCELLED snapshot.

## 9. Step 4 — Test Business Transitions

Create tests for these cases:

1. Create an ACTIVE order.
2. Update amount while keeping customer.
3. Decrease amount.
4. Transfer order to another customer.
5. Cancel order.
6. Reactivate order with a new version.
7. Receive an identical event again.
8. Receive an old version after a newer version.
9. Receive the same version with a different payload.
10. Negative amount, version 0, blank ID, or CANCELLED with non-zero amount.
11. Addition overflow.
12. Failed update must not corrupt prior aggregates.

### JUnit Transition Test Example

~~~java
package example.dataflow;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class IncrementalOrderAggregatorTransitionTest {
    @Test
    void updatesAmountAndMovesCustomer() {
        IncrementalOrderAggregator aggregator =
            new IncrementalOrderAggregator();

        assertEquals(
            IncrementalOrderAggregator.ApplyResult.APPLIED,
            aggregator.apply(new OrderSnapshot(
                "o-1", 1, "A", OrderStatus.ACTIVE, 10_000
            ))
        );
        aggregator.apply(new OrderSnapshot(
            "o-1", 2, "A", OrderStatus.ACTIVE, 12_000
        ));

        assertEquals(
            new CustomerAggregate(12_000, 1),
            aggregator.totalForCustomer("A")
        );

        aggregator.apply(new OrderSnapshot(
            "o-1", 3, "B", OrderStatus.ACTIVE, 12_000
        ));

        assertEquals(
            CustomerAggregate.empty(),
            aggregator.totalForCustomer("A")
        );
        assertEquals(
            new CustomerAggregate(12_000, 1),
            aggregator.totalForCustomer("B")
        );
    }

    @Test
    void cancellationLeavesVersionTombstone() {
        IncrementalOrderAggregator aggregator =
            new IncrementalOrderAggregator();

        aggregator.apply(new OrderSnapshot(
            "o-2", 1, "A", OrderStatus.ACTIVE, 8_000
        ));
        aggregator.apply(new OrderSnapshot(
            "o-2", 2, "A", OrderStatus.CANCELLED, 0
        ));

        assertEquals(
            CustomerAggregate.empty(),
            aggregator.totalForCustomer("A")
        );
        assertEquals(
            IncrementalOrderAggregator.ApplyResult.STALE,
            aggregator.apply(new OrderSnapshot(
                "o-2", 1, "A", OrderStatus.ACTIVE, 8_000
            ))
        );
    }

    @Test
    void reactivatingCancelledOrderAddsNewContribution() {
        IncrementalOrderAggregator aggregator =
            new IncrementalOrderAggregator();
        aggregator.apply(new OrderSnapshot(
            "o-reactivate", 1, "A", OrderStatus.ACTIVE, 6_000
        ));
        aggregator.apply(new OrderSnapshot(
            "o-reactivate", 2, "A", OrderStatus.CANCELLED, 0
        ));
        aggregator.apply(new OrderSnapshot(
            "o-reactivate", 3, "B", OrderStatus.ACTIVE, 9_000
        ));

        assertEquals(
            CustomerAggregate.empty(),
            aggregator.totalForCustomer("A")
        );
        assertEquals(
            new CustomerAggregate(9_000, 1),
            aggregator.totalForCustomer("B")
        );
    }

    @Test
    void duplicateAndStaleEventsDoNotChangeAggregate() {
        IncrementalOrderAggregator aggregator =
            new IncrementalOrderAggregator();
        OrderSnapshot v2 = new OrderSnapshot(
            "o-3", 2, "A", OrderStatus.ACTIVE, 9_000
        );

        aggregator.apply(v2);
        assertEquals(
            IncrementalOrderAggregator.ApplyResult.DUPLICATE,
            aggregator.apply(v2)
        );
        assertEquals(
            IncrementalOrderAggregator.ApplyResult.STALE,
            aggregator.apply(new OrderSnapshot(
                "o-3", 1, "A", OrderStatus.ACTIVE, 7_000
            ))
        );
        assertEquals(
            new CustomerAggregate(9_000, 1),
            aggregator.totalForCustomer("A")
        );
    }

    @Test
    void sameVersionWithDifferentPayloadIsConflict() {
        IncrementalOrderAggregator aggregator =
            new IncrementalOrderAggregator();
        aggregator.apply(new OrderSnapshot(
            "o-4", 1, "A", OrderStatus.ACTIVE, 4_000
        ));

        assertThrows(IllegalStateException.class, () ->
            aggregator.apply(new OrderSnapshot(
                "o-4", 1, "A", OrderStatus.ACTIVE, 5_000
            ))
        );
        assertEquals(
            new CustomerAggregate(4_000, 1),
            aggregator.totalForCustomer("A")
        );
    }

    @Test
    void overflowDoesNotPartiallyCommit() {
        IncrementalOrderAggregator aggregator =
            new IncrementalOrderAggregator();
        aggregator.apply(new OrderSnapshot(
            "o-5", 1, "A", OrderStatus.ACTIVE, Long.MAX_VALUE
        ));

        assertThrows(ArithmeticException.class, () ->
            aggregator.apply(new OrderSnapshot(
                "o-6", 1, "A", OrderStatus.ACTIVE, 1
            ))
        );

        assertEquals(
            new CustomerAggregate(Long.MAX_VALUE, 1),
            aggregator.totalForCustomer("A")
        );
        assertEquals(
            java.util.Optional.empty(),
            aggregator.latestForOrder("o-6")
        );
    }

    @Test
    void invalidSnapshotIsRejectedBeforeItCanChangeState() {
        IncrementalOrderAggregator aggregator =
            new IncrementalOrderAggregator();
        aggregator.apply(new OrderSnapshot(
            "valid", 1, "A", OrderStatus.ACTIVE, 500
        ));

        assertThrows(IllegalArgumentException.class, () ->
            new OrderSnapshot(
                "invalid", 0, "A", OrderStatus.ACTIVE, 100
            )
        );
        assertEquals(
            new CustomerAggregate(500, 1),
            aggregator.totalForCustomer("A")
        );
    }
}
~~~

## 10. Step 5 — Differential Testing with Reference Recomputation

Unit testing individual transitions is not enough to catch bugs from interactions across many orders. Build a simple reference model:

1. Store the latest snapshot by orderId.
2. After each event, update the reference if the version is newer.
3. Scan all ACTIVE snapshots to recompute totals per customer.
4. Compare the reference against the incremental aggregate after every event.

The reference is slower yet straightforward; it serves as an independent oracle to verify the incremental implementation.

~~~java
package example.dataflow;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import org.junit.jupiter.api.Test;

class IncrementalOrderAggregatorDifferentialTest {
    @Test
    void incrementalStateMatchesFullRecomputation() {
        Random random = new Random(42);
        List<OrderSnapshot> events = new ArrayList<>();

        for (int order = 0; order < 20; order++) {
            for (int version = 1; version <= 8; version++) {
                boolean cancelled = random.nextInt(5) == 0;
                long amount = cancelled ? 0 : random.nextInt(1_000_000);
                String customer = "customer-" + random.nextInt(5);
                events.add(new OrderSnapshot(
                    "order-" + order,
                    version,
                    customer,
                    cancelled ? OrderStatus.CANCELLED : OrderStatus.ACTIVE,
                    amount
                ));
            }
        }
        Collections.shuffle(events, random);

        IncrementalOrderAggregator incremental =
            new IncrementalOrderAggregator();
        Map<String, OrderSnapshot> referenceLatest = new HashMap<>();

        for (OrderSnapshot event : events) {
            OrderSnapshot previous = referenceLatest.get(event.orderId());
            if (previous == null || event.version() > previous.version()) {
                referenceLatest.put(event.orderId(), event);
            }

            Map<String, CustomerAggregate> expected =
                recompute(referenceLatest);
            incremental.apply(event);

            assertEquals(expected, incremental.snapshot());
        }
    }

    private static Map<String, CustomerAggregate> recompute(
            Map<String, OrderSnapshot> latest) {
        Map<String, CustomerAggregate> result = new HashMap<>();

        for (OrderSnapshot order : latest.values()) {
            if (order.status() != OrderStatus.ACTIVE) {
                continue;
            }

            CustomerAggregate current = result.getOrDefault(
                order.customerId(),
                CustomerAggregate.empty()
            );
            result.put(
                order.customerId(),
                new CustomerAggregate(
                    Math.addExact(
                        current.totalAmountMinorUnits(),
                        order.amountMinorUnits()
                    ),
                    Math.addExact(current.activeOrderCount(), 1)
                )
            );
        }
        return Map.copyOf(result);
    }
}
~~~

The test generates 160 snapshots across 20 orders, shuffles arrival order, and compares aggregates after every event. Because each event is a full snapshot with increasing per-order versions, the implementation can safely ignore older versions arriving later.

## 11. Step 6 — Adding Asynchrony and Bounding Backlogs

Events can be submitted via CompletableFuture:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
    4,
    4,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(256),
    new ThreadPoolExecutor.AbortPolicy()
);

try {
    CompletableFuture<IncrementalOrderAggregator.ApplyResult> future =
        aggregator.submit(event, executor);
    future.thenAccept(result -> recordApplyResult(result));
} catch (RejectedExecutionException rejected) {
    // Pause the source or let the broker redeliver per delivery contract.
    recordAdmissionRejected(event.orderId());
}
~~~

This is an application integration snippet; aggregator/event variables and the recordApplyResult/recordAdmissionRejected callbacks are provided by the application. It assumes events are already validated and the source can pause or retry when the executor rejects. Never catch rejections and drop records. In the application lifecycle, shut down the executor when the pipeline stops and await worker completion within a deadline.

### Why Use a Bounded Executor?

An executor with an unbounded queue can accept millions of waiting futures, retaining payloads and growing memory. A bounded queue caps accepted tasks. When the queue is full:

- Pause the source or reduce demand if the connector supports it.
- If the source is a durable broker, do not ACK messages before processing succeeds.
- Retry admission with backoff and a cap.
- Track rejection counts and queue age.

### Completion Order Differs from Arrival Order

CompletableFutures may complete out of source order. The version gate protects against newer snapshot versions finishing before older ones. This works only because events are full snapshots.

If events are deltas, such as "add 500", version 12 cannot supersede version 11. In that case you must:

- Partition by orderId to preserve order.
- Or buffer events by version and apply only the next sequential version.
- Or replay gaps from a durable source before committing.

### Do Not Use Global Synchronization as the Final Scale Architecture

The in-memory example uses synchronized to demonstrate an easily verifiable critical section. It serializes all orders and suits only demos or light loads. When scaling:

1. Partition the version gate by orderId.
2. Emit deltas to the aggregate stage.
3. Partition aggregates by customerId.
4. Use a transactional outbox or transaction to commit order state and associated deltas.
5. Aggregate consumers deduplicate deltas by operation identity.

When an order transfers customers, the negative and positive deltas must be emitted as one atomic operation or backed by a recovery protocol so the materialized view is never left inconsistent.

## 12. Step 7 — Persisting the Materialized View to a Durable Sink

The in-memory version holds state only inside the process. For production, choose a persistence contract:

### Option A: Transactional State + View

Within a single database transaction:

1. Check the current version of the order.
2. Compute the delta.
3. Update the latest order snapshot.
4. Update the customer aggregate.
5. Commit everything together.

This is straightforward when state and materialized view reside in the same transactional database.

### Option B: Transactional Outbox

If the version gate and aggregate reside in separate services/stages:

- Save the latest order snapshot and outbox deltas in the same transaction.
- A publisher sends outbox messages to the broker.
- The aggregate consumer processes idempotently by operation identity.
- Mark the outbox entry published after broker confirmation.
- The consumer commits the aggregate and processed marker in one transaction.

### Idempotency Key for Deltas

A delta can use an identity composed of:

~~~text
orderId + version + customerId + contributionSide
~~~

For customer transfer updates, contributionSide distinguishes the negative delta from the positive delta. Alternatively, use a unique operationId and store processed status for both contributions in a single transaction.

The outbox guarantees both deltas are persisted in the same producer transaction, yet if the publisher sends them as two separate messages, consumers can still observe an intermediate state. If the materialized view must expose both changes atomically, send one message containing the list of deltas for the operation and apply them in one transaction, or buffer by operationId until both sides arrive and commit together. If eventual consistency is acceptable, document the window during which the view may temporarily skew.

### Delivery Semantics

At-least-once delivery can replay deltas. The aggregate sink must deduplicate or use transactions so the same delta is never applied twice. Checking order version at the first stage alone is insufficient if the broker can redeliver deltas after the first stage has committed.

## 13. Step 8 — Testing Failure and Recovery

Create scenarios:

| Failure point | What to verify |
|---|---|
| Event arrives twice | Aggregate changes only once |
| Old version arrives after new version | Stale is ignored |
| Same version with different payload | Conflict is detected |
| Executor queue full | Source pauses/retries; no events lost |
| Process stops before commit | Events are replayed |
| Process stops after commit, before ACK | Replay causes no duplicate effect |
| Order changes customer | Neither contribution is missed or duplicated |
| Cancelled order followed by replayed old event | Tombstone prevents order resurrection |
| Amount exceeds long limit | Update fails atomically |
| Checkpoint restore | Latest order state and aggregates match |

### Recovery Invariant

After restart, aggregates must equal reference recomputation over committed latest order snapshots. Source positions and state snapshots must be consistent. If using an outbox, all unpublished deltas must remain in the outbox; all deltas committed at the aggregate sink must have processed markers.

## 14. Step 9 — Measuring Performance

Compare two approaches:

**Reference recomputation**

- After every event, scan all current orders.
- Cost grows with order count.
- Easy to understand and serves as a correctness oracle.

**Incremental update**

- Look up one previous order.
- Compute old/new contributions.
- Update at most two customer aggregates.
- Update cost is independent of total order count, depending instead on state lookup and contention.

### Expected Complexity

Assuming O(1) average HashMap lookup/update:

| Approach | Cost per event | Cost for N events |
|---|---|---|
| Full recompute | O(number of orders) | Approaches O(N²) as order count grows with events |
| Incremental update | O(1) average | O(N) average |

This analyzes in-memory hash state; serialization, partitioning, database I/O, contention, and checkpointing can dominate in production.

### Benchmark Workload

Generate datasets with:

- 10k, 100k, and 1 million orders.
- 100, 1,000, and 10,000 customers.
- Uniform key distribution and hot-key skew.
- Varying ratios of create/update/cancel/move.
- Fixed rates of duplicate and stale events.

Measure:

- Events/second.
- p50/p95/p99 apply latency.
- CPU and allocation rate.
- Heap/state bytes.
- Queue depth and executor rejections.
- Checkpoint/restore duration if applicable.

Compare performance only after differential tests pass.

## 15. Metrics and Operations

Minimum metrics:

| Metric | Purpose |
|---|---|
| order_events_received_total | Input volume |
| order_events_applied_total | Newly applied snapshots |
| order_events_duplicate_total | Dropped duplicates |
| order_events_stale_total | Ignored old versions |
| order_events_conflict_total | Same version with differing payload |
| aggregate_updates_total | Materialized view mutations |
| aggregate_apply_duration | Update latency |
| order_state_count | Retained order snapshots |
| customer_aggregate_count | Number of customer aggregates |
| executor_queue_depth | Pending backlog |
| executor_rejected_total | Rejected admissions |
| outbox_pending_count | Deltas awaiting publish |
| sink_dedup_hit_total | Replayed deltas caught by dedup |

Never use orderId/customerId as high-cardinality metric labels. Use IDs in controlled logs or traces to investigate specific events.

### Suggested Alerts

- Executor queue rising continuously or rejections above threshold.
- Conflict events appear.
- Sudden spike in stale rate.
- Outbox pending age exceeds SLA.
- Aggregate apply latency increases.
- Unexpected state size growth.
- Differential audit sample detects divergence between aggregates and reference.

## 16. Acceptance Criteria

The project meets requirements when:

- [ ] Event contract and full-snapshot semantics are clearly documented.
- [ ] Creating an ACTIVE order increments total and count accurately.
- [ ] Updating amount modifies only the delta.
- [ ] Transferring customer subtracts from old customer and adds to new customer.
- [ ] Cancelling subtracts contribution and preserves version tombstone.
- [ ] Reactivating with a new version works properly.
- [ ] Duplicates do not alter aggregates.
- [ ] Stale events do not overwrite newer snapshots.
- [ ] Same-version conflicting payloads are detected.
- [ ] Invalid events leave state untouched.
- [ ] Overflow never partially commits.
- [ ] Differential test matches reference after every event.
- [ ] Async executor has a bounded queue and rejections are handled.
- [ ] Recovery design neither drops nor double-applies deltas.
- [ ] Benchmarks show incremental cost does not grow with total order count.
- [ ] Metrics suffice to monitor input, state, backlog, and sink.

## 17. Advanced Extensions

After completing the baseline, pick one or more directions:

1. **Reactive Streams:** replace async submit with Publisher/Subscriber and propagate demand from the aggregate sink to the source.
2. **Partitioned state:** shard order state by orderId and customer aggregates by customerId.
3. **Windowed aggregate:** maintain revenue per customer and event-time day; handle late events and corrections.
4. **Temporal correction:** accept reference data updates and emit compensating deltas for affected orders.
5. **Durable state:** persist latest snapshots, aggregates, and checkpoints in a database/state backend.
6. **Outbox:** emit both contribution deltas of a customer move transactionally.
7. **Reconciliation:** run periodic batch recomputation against the materialized view; fix discrepancies only through an audited repair workflow.
8. **Multi-currency:** include currency in the aggregate key or convert using a pinned exchange-rate version.

## 18. Self-Assessment Questions

1. Why must events be full snapshots if late-arriving older versions are to be ignored?
2. When amount changes without changing customer, does the delta count change?
3. When an order moves customers, why must two contribution deltas be emitted?
4. Why retain tombstones for cancelled orders?
5. Why must same-version differing payloads be treated as a conflict?
6. Why does a synchronized in-memory implementation not automatically become a distributed exactly-once pipeline?
7. If the executor rejects a task, what must the source do to avoid losing the event?
8. Why is reference recomputation useful despite being slow?
9. How do you ensure the outbox and aggregate sink do not apply a delta twice?
10. When using event-time daily aggregates, how do watermarks and late-data corrections affect state?

## 19. Summary

This project built a materialized view from order change snapshots using incremental computation. A version gate protects state against duplicates and stale events; a delta operator adjusts only the affected order's contribution; an aggregate operator maintains per-customer totals and counts. Differential testing uses full recomputation as a reference oracle to prove incremental results remain accurate.

The in-memory version illustrates semantics and atomic updates within a single process. In distributed deployments, partition by the appropriate keys, persist durable state, bound backlogs, handle replays, and commit related deltas via transactions or an outbox. Together, these conditions keep aggregated views continuously updated while remaining verifiable, recoverable, and operable long-term.
