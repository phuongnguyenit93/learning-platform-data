# Routing by Key, Data Type, or Business Condition

In **dynamic dataflow**, the same pipeline can direct different records to different processing branches. Routing decisions can be based on **key**, **data type**, or **business conditions** evaluated per record.

For example, an order event stream might route payment events to a payment handler, shipping events to a shipping handler, and high-risk transactions to a manual review branch. The router reads event metadata or payload, determines the proper destination, and forwards the data to the corresponding branch.

This lesson belongs to the **Dynamic Dataflow** chapter of the `DATAFLOW_PROGRAMMING` module. We explore how to design routers in a dataflow graph, distinguish single-branch selection from multi-branch emission, route by key to preserve locality, and handle ordering, load, backpressure, failures, and rules changing over time.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why a dataflow needs dynamic routing and identify what information determines the processing target.
2. Design routing by key, event type, and business conditions.
3. Distinguish **exclusive routing** (selecting one branch), **filtering** (keeping/dropping records), **fan-out** (sending to multiple branches), and runtime topology changes.
4. Evaluate the impact of partition keys on locality, per-key ordering, skew, and scalability.
5. Write a router in Java 17 and combine it with asynchronous processing in Reactor.
6. Design policies for unmatched records, handler failures, retries, rule configuration, and duplicate data.
7. Test routing to prove every record reaches the right branch without being dropped or unintentionally duplicated.

## 2. Dynamic Routing in a Dataflow Graph

### 2.1. A router receives a record and selects a target

A router typically performs three steps:

1. Read a record or event.
2. Evaluate its key, type, metadata, or business condition.
3. Emit the record to the corresponding output channel/branch.

~~~mermaid
flowchart LR
    S["Source: Event stream"] --> R["Router"]
    R -->|"Payment"| P["Payment handler"]
    R -->|"Shipping"| H["Shipping handler"]
    R -->|"Support"| C["Support handler"]
    R -->|"No match / invalid"| D["Reject or DLQ"]
~~~

This is a branch-selecting transformation. The input remains an event, while **the downstream target depends on the event's value**.

| Event | Inspected information | Selected branch |
| --- | --- | --- |
| `PaymentRequested` | `type = PAYMENT` | Payment handler |
| `ShipmentCreated` | `type = SHIPPING` | Shipping handler |
| `CustomerQuestion` | `type = SUPPORT` | Support handler |
| Event missing type | Target cannot be determined | Reject/DLQ |

A router can sit between two parts of a pipeline. Subsequent handlers continue transforming data with their own logic; the router does not necessarily perform the final business logic.

### 2.2. Dynamic routing does not mean the topology is always changing

Distinguish two concepts:

- **Dynamic routing:** the processing graph already has registered branches or targets; the router selects a branch per record as data passes through.
- **Dynamic topology/reconfiguration:** the runtime creates, removes, or rewires operators/channels while the system is running.

Most event-routing problems only need dynamic routing. For instance, a router selects one of four configured queues; it does not need to create a new queue for every event.

Changing topology is a larger problem: the runtime must manage operator lifecycles, state, checkpoints, connections, resources, and in-flight data handoffs during reconfiguration. Not every conditional step in a pipeline should be called dynamic topology.

### 2.3. Selecting one branch or sending to multiple branches?

| Routing type | Rule | Number of branches receiving a record |
| --- | --- | ---: |
| **Exclusive routing** | Selects exactly one target by rule | 1 |
| **Conditional drop/filter** | Unmatched records are dropped or sent to a discard branch | 0 or 1 |
| **Fan-out/broadcast** | Sends to all selected targets | 1 or many |
| **Rule-based multicast** | Sends to every matching rule | 0, 1, or many |

For example, a payment event might go to only one of `AUTO_APPROVE` or `MANUAL_REVIEW`. Yet that same event might also need to go to an audit stream. In that case, the system performs intentional fan-out: one copy to the business handler, one copy to audit.

Explicitly document whether the router applies **first-match**, **all-matching-rules**, or **broadcast**. Otherwise, two overlapping rules could cause an event to be processed twice unintentionally.

## 3. Key-Based Routing

### 3.1. Using a key to route related data to the same partition

A key typically represents the entity the pipeline must process together, such as:

- `accountId` for account events.
- `orderId` for order lifecycle events.
- `customerId` for customer interaction history.
- `deviceId` for sensor data from one device.

A router or partitioner maps a key to a partition:

\[
partition = h(key) \bmod N
\]

Where \(h\) is a hash function and \(N\) is the number of partitions. All events with the same key are typically routed to the same partition within a stable partitioning configuration.

~~~mermaid
flowchart LR
    S["Event stream"] --> K["Extract key"]
    K --> H["Hash / partitioner"]
    H --> P0["Partition 0"]
    H --> P1["Partition 1"]
    H --> P2["Partition 2"]
~~~

The goal is **data locality**: related events are processed in the same place, reducing state exchange across workers and supporting per-key state updates.

### 3.2. Example: partitioning by accountId

| Event | `accountId` | Assumed partition |
| --- | --- | --- |
| E-01 | ACC-10 | P1 |
| E-02 | ACC-20 | P0 |
| E-03 | ACC-10 | P1 |
| E-04 | ACC-30 | P2 |
| E-05 | ACC-20 | P0 |

Events for `ACC-10` route to `P1`; `ACC-20` to `P0`. If the handler updates account balance state, routing the same key to the same partition reduces the risk of multiple workers concurrently modifying one state key.

**Limitation:** sharing a partition does not by itself guarantee all side effects are exactly-once. Message ordering, retry mechanisms, checkpoints, transactions, and sinks must still be considered. Moreover, the same key may execute sequentially within a partition while different keys still run concurrently.

### 3.3. Hash partitioning and changing partition counts

With `hash(key) % N`, changing `N` remaps many keys to new partitions. If local state resides on old partitions, the runtime needs an appropriate rescale/migration mechanism.

Systems needing smoother redistribution can use consistent hashing, virtual nodes, or broker/runtime-managed partition assignment strategies. Each approach has trade-offs; no single hash formula fits every workload.

Simple Java partitioner example:

~~~java
static int partitionFor(String key, int partitionCount) {
    if (key == null || partitionCount <= 0) {
        throw new IllegalArgumentException("Invalid key or partition count");
    }
    return Math.floorMod(key.hashCode(), partitionCount);
}
~~~

This illustrates uniform hash modulo distribution in a fixed configuration. Changing `partitionCount` shifts the mapping significantly; if state must survive rescaling, a migration or compatible partitioning strategy is required.

### 3.4. Hot keys and skewed load

If one key receives the majority of events, its partition can become a bottleneck while other partitions sit idle.

| Key | Event share | Potential consequence |
| --- | ---: | --- |
| DEVICE-A | 70% | One hot partition |
| DEVICE-B | 10% | Low load |
| DEVICE-C | 10% | Low load |
| DEVICE-D | 10% | Low load |

Mitigations include:

- Choosing a finer-grained partition key if business state/ordering allows.
- Splitting a hot key into sub-shards and aggregating afterward.
- Processing locally in batches to reduce overhead.
- Applying load limits or quotas per hot key.
- Monitoring throughput, queue depth, and latency per partition.

Do not add random salt to a key if the algorithm requires all events for an entity in one place. That spreads load yet breaks locality and per-key ordering, requiring a subsequent state-merge step.

## 4. Type-Based Routing

### 4.1. Using event type to select a handler

When a stream carries multiple record types, a router can dispatch on a `type` field or the runtime data type:

~~~mermaid
flowchart TD
    S["Event"] --> R{"Event type?"}
    R -->|"PAYMENT"| P["Payment handler"]
    R -->|"SHIPMENT"| H["Shipping handler"]
    R -->|"SUPPORT"| C["Support handler"]
    R -->|"OTHER"| D["Unsupported event"]
~~~

For example, an application has types:

- `PaymentRequested`
- `ShipmentCreated`
- `CustomerMessage`

Each type carries distinct fields and processing rules. Handlers should receive their specific type to limit casting and avoid reading wrong fields.

### 4.2. Using discriminated unions or tagged events

In Java 17, event types can be modeled using sealed interfaces and records:

~~~java
public class DomainEvents {
    public sealed interface DomainEvent
        permits PaymentRequested, ShipmentCreated, CustomerMessage {
        String eventId();
    }

    public record PaymentRequested(
        String eventId,
        String accountId,
        long amount
    ) implements DomainEvent {}

    public record ShipmentCreated(
        String eventId,
        String orderId,
        String destination
    ) implements DomainEvent {}

    public record CustomerMessage(
        String eventId,
        String customerId,
        String message
    ) implements DomainEvent {}

    public static String routeName(DomainEvent event) {
        if (event instanceof PaymentRequested) {
            return "PAYMENT";
        }
        if (event instanceof ShipmentCreated) {
            return "SHIPPING";
        }
        if (event instanceof CustomerMessage) {
            return "SUPPORT";
        }
        throw new IllegalArgumentException("Unsupported event type");
    }
}
~~~

The `routeName` method at the bottom illustrates dispatch using basic `instanceof` pattern matching. Java 17 supports sealed types and this pattern-matching form; full pattern-matching `switch` is a later Java feature and should not be used in Java 17 without preview flags.

### 4.3. Type routing and schema evolution

In distributed systems, events may come from multiple producer versions. A router must handle:

- Events whose type is not yet supported by the consumer.
- Newly added or renamed fields.
- Older event versions needing transformation before dispatch.
- Payloads missing required fields or failing to parse.

Maintain explicit schemas/versions, an `UNKNOWN` or DLQ branch, and compatibility policies. Never treat an unrecognized type as a valid event for a default business handler if doing so risks wrong business outcomes.

## 5. Business-Condition Routing

### 5.1. Conditions can combine multiple attributes

A business router can evaluate multiple attributes simultaneously:

- Transaction amount.
- Country/region.
- Account status.
- Customer tier.
- Risk score.
- Time, limits, or policy version.

Example for a payment event:

~~~mermaid
flowchart TD
    E["Payment event"] --> V{"Payload valid?"}
    V -->|"No"| X["Reject / DLQ"]
    V -->|"Yes"| F{"Fraud risk high?"}
    F -->|"Yes"| M["Manual review"]
    F -->|"No"| A{"Amount above limit?"}
    A -->|"Yes"| M
    A -->|"No"| P["Automatic processing"]
~~~

The diagram enforces a priority order: invalid payloads are rejected first; if valid, fraud risk is checked; finally, amount limits are evaluated. Changing rule order can send an event to a different branch.

### 5.2. Priority rules and overlapping conditions

Suppose two rules both match:

- `amount >= 1000` → `MANUAL_REVIEW`
- `region = RESTRICTED` → `COMPLIANCE_REVIEW`

If an event has both a high amount and a restricted region, the router must define whether to:

1. Pick the highest-priority rule?
2. Send to both branches?
3. Route to a combined review branch?
4. Raise a conflict if two rules are mutually exclusive?

A rule table should specify priority, condition, target, version, and multi-match behavior. If using first-match, sort rules by priority and test overlapping cases.

| Priority | Condition | Target |
| ---: | --- | --- |
| 1 | Invalid payload | `REJECTED` |
| 2 | High risk | `MANUAL_REVIEW` |
| 3 | Restricted region | `COMPLIANCE_REVIEW` |
| 4 | Otherwise | `AUTO_PROCESS` |

### 5.3. Rules changing over time

If business policies update while a stream is running, the same event may route differently across two executions. This matters especially during incident replays or audits.

Common management practices:

- Attach `ruleVersion` or `policyVersion` to routing decisions.
- Persist the rule version alongside the event/decision record.
- Use immutable configuration per batch or epoch.
- Specify explicitly whether replay uses current rules or rules active when the event originated.
- Test and roll out versioned rules with rollback capability.

Do not let workers read continuously mutating configuration without version coordination; the same event could hit different branches simply because workers picked up rule updates at different times.

## 6. Java 17: Routing by Key, Type, and Condition

The following example builds a router for order events. Each event routes to exactly one target by priority order: validation, risk review, event type, and finally fallback.

~~~java
import java.util.List;
import java.util.Map;
import java.util.function.Consumer;

public class DynamicRouter {
    enum EventType {
        PAYMENT, SHIPPING, SUPPORT, UNKNOWN
    }

    enum Route {
        REJECTED, MANUAL_REVIEW, PAYMENT, SHIPPING, SUPPORT, DEFAULT
    }

    record Event(
        String eventId,
        String tenantId,
        String aggregateKey,
        EventType type,
        long amount,
        boolean highRisk
    ) {}

    static Route chooseRoute(Event event) {
        if (event == null) {
            throw new IllegalArgumentException("Event is required");
        }
        if (event.eventId() == null || event.type() == null || event.amount() < 0) {
            return Route.REJECTED;
        }
        if (event.highRisk() || event.amount() >= 100_000) {
            return Route.MANUAL_REVIEW;
        }

        return switch (event.type()) {
            case PAYMENT -> Route.PAYMENT;
            case SHIPPING -> Route.SHIPPING;
            case SUPPORT -> Route.SUPPORT;
            case UNKNOWN -> Route.DEFAULT;
        };
    }

    static void dispatch(
            Event event,
            Map<Route, Consumer<Event>> handlers) {
        Route route = chooseRoute(event);
        Consumer<Event> handler = handlers.get(route);

        if (handler == null) {
            throw new IllegalStateException("No handler for " + route);
        }
        handler.accept(event);
    }

    public static void main(String[] args) {
        Map<Route, Consumer<Event>> handlers = Map.of(
            Route.REJECTED, e -> System.out.println("Reject: " + e.eventId()),
            Route.MANUAL_REVIEW, e -> System.out.println("Review: " + e.eventId()),
            Route.PAYMENT, e -> System.out.println("Payment: " + e.eventId()),
            Route.SHIPPING, e -> System.out.println("Shipping: " + e.eventId()),
            Route.SUPPORT, e -> System.out.println("Support: " + e.eventId()),
            Route.DEFAULT, e -> System.out.println("Default: " + e.eventId())
        );

        List<Event> events = List.of(
            new Event("E-01", "T-1", "ACC-1", EventType.PAYMENT, 500, false),
            new Event("E-02", "T-1", "ACC-2", EventType.PAYMENT, 150_000, false),
            new Event("E-03", "T-2", "ORD-9", EventType.SHIPPING, 0, false),
            new Event("E-04", "T-2", "CUS-5", EventType.SUPPORT, 0, false)
        );

        events.forEach(event -> dispatch(event, handlers));
    }
}
~~~

Routing output:

~~~text
Payment: E-01
Review: E-02
Shipping: E-03
Support: E-04
~~~

### 6.1. Reading the example with dataflow semantics

- `chooseRoute` is the routing decision function; condition order determines priority.
- `dispatch` forwards the event to the matching handler.
- `handlers` maps routes to registered consumers.
- The `partitionFor` function in section 3 illustrates key-based routing; that is a separate partitioning decision that may run before or after business classification depending on architecture.

This example runs synchronously on the thread calling `forEach`. It does not model brokers, partitions, retries, durable state, or backpressure. In real systems, handlers can be asynchronous tasks, publishers, or dedicated queues.

## 7. Asynchronous Routing with Reactor

When each branch returns an asynchronous result, the router can choose a publisher/handler per event. The following example uses Project Reactor; `Flux` and `Mono` require the Reactor dependency, not Java SE.

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public class DynamicRoutingExample {
    enum EventType { PAYMENT, SHIPPING, SUPPORT }

    record Event(String id, EventType type) {}
    record Receipt(String eventId, String status) {}

    static Mono<Receipt> processPayment(Event event) {
        return Mono.just(new Receipt(event.id(), "PAYMENT_DONE"));
    }

    static Mono<Receipt> processShipping(Event event) {
        return Mono.just(new Receipt(event.id(), "SHIPPING_DONE"));
    }

    static Mono<Receipt> processSupport(Event event) {
        return Mono.just(new Receipt(event.id(), "SUPPORT_ACCEPTED"));
    }

    static Mono<Receipt> route(Event event) {
        return switch (event.type()) {
            case PAYMENT -> processPayment(event);
            case SHIPPING -> processShipping(event);
            case SUPPORT -> processSupport(event);
        };
    }

    public static void main(String[] args) {
        Flux<Event> source = Flux.just(
            new Event("E-1", EventType.PAYMENT),
            new Event("E-2", EventType.SHIPPING),
            new Event("E-3", EventType.SUPPORT)
        );

        Flux<Receipt> results = source.flatMap(DynamicRoutingExample::route);
        results.subscribe(System.out::println);
    }
}
~~~

Here `flatMap` flattens the inner publisher returned by `route(event)` into the result stream. Multiple branches can execute concurrently; results may emit in completion order rather than input order.

If output emission order must match source order, consider `concatMap` (sequential processing) or `flatMapSequential` (subscribes to inner publishers concurrently while emitting results in source order), depending on requirements and library semantics. These choices affect throughput and memory.

### 7.1. Concurrency limits and per-branch errors

`flatMap` provides overloads to limit concurrency and prefetch. In high-load systems, avoid issuing too many concurrent requests to a downstream service.

Additionally, an error in one inner publisher fails the whole result stream by default. To isolate errors per event, handle errors inside each inner publisher and convert them to error `Receipt` values or side outputs. Explicitly decide which errors are retried, which go to a DLQ, and which halt the pipeline.

## 8. Routing, Ordering, and Keyed State

### 8.1. Global order vs. per-key order

Key-based routing typically aims to keep events for the same entity on the same partition. This supports per-key ordering if the broker/runtime guarantees ordering within a partition and producers send accordingly.

It **does not automatically establish global ordering** across all keys. Events for `ACC-1` and `ACC-2` can run in parallel; events for the same key can also reorder if the application dispatches multiple async requests without preserving order.

### 8.2. Stateful processing

If a handler maintains state by `accountId`, the router must deliver all events for that account to the owner of that state key. When rescaling or changing partition count, the runtime must migrate state or access an appropriate state store.

Principles:

- Define clearly which business identifier serves as the key.
- Enforce consistent key canonicalization (e.g., casing, whitespace).
- Use a stable partitioner across producers and consumers.
- Define a policy when the key is missing or malformed.
- Avoid using sensitive data directly as partition names or log labels unless necessary.

### 8.3. Partition changes and migration

When the number of workers or partitions changes, the same key may be reassigned to a new worker. If state lives only in the old worker's RAM, new events may arrive where required state is missing.

One of these mechanisms is required:

- A shared or key-addressable state store.
- Checkpoint and restore on rescale.
- Controlled handoff to transfer state.
- Draining old partitions before rerouting.
- Versioning/epochs to separate pre- and post-reconfiguration data.

## 9. Backpressure and Skewed Load Across Branches

### 9.1. A slow branch can accumulate backlog

Downstream of a router, branches can process at different speeds:

~~~mermaid
flowchart LR
    S["Source"] --> R["Router"]
    R -->|"fast"| F["Fast handler"]
    R -->|"slow"| L["Slow handler"]
    R -->|"medium"| M["Medium handler"]
~~~

If the `slow` branch receives data faster than it can process, its queue grows continuously. Depending on the architecture, backpressure may:

- Propagate upstream to the router/source, slowing the entire pipeline.
- Throttle only the slow branch and buffer data.
- Offload data to durable storage.
- Reject or drop data under an approved policy.

No option is free. If a branch must never lose data, dropping is wrong; limit concurrency, scale the handler, or use durable buffering.

### 9.2. Fan-out increases cost

If one event goes to multiple branches, the system must decide:

- Does each branch receive an independent copy?
- If one branch fails, do other branches continue?
- Must all branches complete before acknowledging the event?
- Does retrying one branch replay already-succeeded branches?
- Is a correlation ID needed to aggregate results?

When branches have distinct side effects, enforce idempotency keyed by `(eventId, destination)` or an equivalent business key to avoid repeating actions on retry.

## 10. Handling Unmatched Records and Routing Errors

A production router must define behavior for every case:

| Case | Suggested policy |
| --- | --- |
| Missing key | Reject or route to data-validation branch |
| Unsupported event type | Unknown route/DLQ, record schema version |
| No rule matches | Default route or reject per business rules |
| Multiple rules match | Prioritized first-match or intentional fan-out |
| Handler does not exist | Fail fast at startup or route to configuration error |
| Handler timeout | Bounded retry, fallback, or DLQ |
| Duplicate payload | Deduplicate/idempotency by event ID and target |
| Invalid rule config | Reject rollout, keep active version |

In particular, **a default route must not silently process arbitrary unknown data** if the default handler has business side effects. Distinguish `UNKNOWN`, `REJECTED`, and `DEFAULT_BUSINESS_ROUTE`.

## 11. Testing and Observing Routers

### 11.1. Decision-table testing

A strong test suite covers both normal paths and condition boundaries:

| Input | Condition | Expected route |
| --- | --- | --- |
| Payment, amount 500, low risk | Below threshold | `PAYMENT` |
| Payment, amount equals threshold | Hits manual review boundary | `MANUAL_REVIEW` |
| Shipping, amount 0 | Shipping type | `SHIPPING` |
| Payment, high risk | Risk rule takes precedence | `MANUAL_REVIEW` |
| Event missing ID | Invalid | `REJECTED` |
| Unsupported type | No handler | `UNKNOWN`/`DEFAULT` |
| Two rules match | Priority rule determines | Highest-priority route |

Test **boundary values** (`<`, `<=`, `>`, `>=`), empty keys, null types, unknown tenants, and changing rule configs. If the router uses first-match, tests must prove rule order is actually enforced.

### 11.2. Metrics to monitor

- Events received and events routed per branch.
- Events unmatched by rules, rejected, or sent to DLQ.
- Queue depth, throughput, and latency per branch/partition.
- Error, retry, timeout, and duplicate rates.
- Hot keys or skewed partitions.
- Currently active routing rule version.

Avoid using individual `eventId`, `accountId`, or `customerId` values as high-cardinality metric labels. Put detailed IDs in controlled logs/traces; metrics should use bounded labels such as route, event type, result, and partition.

## 12. Practice Exercise

A pipeline receives these events:

| Event ID | Type | Account | Amount | Risk |
| --- | --- | --- | ---: | --- |
| E-01 | PAYMENT | A-10 | 500 | LOW |
| E-02 | PAYMENT | A-20 | 150000 | LOW |
| E-03 | SHIPPING | A-10 | 0 | LOW |
| E-04 | PAYMENT | A-30 | 300 | HIGH |
| E-05 | UNKNOWN | A-40 | 100 | LOW |

Policy:

1. Event missing ID or negative amount → `REJECTED`.
2. `HIGH` risk or amount `>= 100000` → `MANUAL_REVIEW`.
3. Type `PAYMENT` → `PAYMENT`.
4. Type `SHIPPING` → `SHIPPING`.
5. All other types → `UNKNOWN`.

Tasks:

1. Determine the route for each event and explain the priority order.
2. Draw the router graph with `REJECTED`, `MANUAL_REVIEW`, `PAYMENT`, `SHIPPING`, and `UNKNOWN` branches.
3. If partitioned by `accountId`, which events go to the same partition logically by key?
4. If the `PAYMENT` handler is slower than other branches, name three queue/backpressure mitigations.
5. If E-01 is delivered twice, how do you prevent duplicate payment side effects?
6. If a new rule lowers the manual review threshold from 100000 to 50000, what information must be stored so replay reproduces the original decision?
7. Suppose an event matches both a risk rule and a restricted-region rule. Would you pick first-match or fan-out? State the consequences.

### Reference Hints

- E-01 → `PAYMENT`.
- E-02 → `MANUAL_REVIEW` because amount meets threshold.
- E-03 → `SHIPPING`.
- E-04 → `MANUAL_REVIEW` because risk is `HIGH`.
- E-05 → `UNKNOWN`.
- With account partitioning, E-01 and E-03 share key `A-10`; the remaining events have distinct keys. Actual physical partition depends on the partitioner and partition count.
- You can cap concurrency/prefetch, scale workers, or use durable buffering; the choice depends on zero-loss and latency requirements.
- Use event ID and idempotency keys at the sink; if multi-branch, key scope may include destination.
- Attach `ruleVersion`/`policyVersion` to the decision or event to replay under the historical policy.
- First-match picks one branch by priority; fan-out sends to multiple branches and requires independent error, retry, and deduplication handling.

## 13. Takeaways

- **Dynamic routing** selects a target based on each record's data; it does not necessarily alter runtime topology.
- **Key-based routing** directs related data to the same partition to support locality and keyed state, while requiring attention to hot keys, rescaling, and ordering.
- **Type-based routing** uses event type/schema to select handlers; handle unknown types and version compatibility carefully.
- **Business-rule routing** needs clear priority order, multi-match policies, and explicit rule versioning.
- **Exclusive routing** picks one branch; **fan-out** sends to multiple branches and increases coordination, retry, and idempotency requirements.
- Backpressure, queues, handler failures, DLQs, duplicates, and skewed load must all be designed alongside the router.
- To make replay reproduce historical decisions, persist keys, metadata, and the applied rule version.

When designing a router, specify **which inputs drive routing, how many targets a record may reach, which rules take priority, and what happens when no route matches**. Those decisions define dynamic flow semantics and keep the pipeline consistent as load or policies change.
