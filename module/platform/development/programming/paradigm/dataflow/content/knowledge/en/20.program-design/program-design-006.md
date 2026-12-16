# Placing Side Effects at Controllable Boundaries

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish pure transformations from side effects in a dataflow graph.
- Apply the functional core, imperative shell pattern to separate business logic from I/O.
- Identify appropriate placements for sources, sinks, database writes, API calls, and event publications.
- Design effect boundaries with explicit inputs/outputs, timeouts, retries, and error semantics.
- Explain why retries can execute code multiple times and how idempotency prevents duplicate writes.
- Distinguish at-most-once, at-least-once, and exactly-once observable effects.
- Coordinate database transactions, transactional outboxes, and idempotent consumers.
- Handle ordering, concurrency, cancellation, and compensation in multi-effect workflows.
- Test pure transformations and effect adapters using appropriate strategies.
- Implement a Java 17 pipeline with CompletableFuture, keeping effects at boundary nodes.

In **Dataflow Programming**, a node receives data, performs work, and emits results to the next node. Some nodes only transform data in memory; others read databases, call HTTP APIs, write files, send emails, or publish events. Operations that interact with external state or environments are called **side effects**.

If side effects are scattered across many transformations, the graph becomes hard to understand and recover. A retry might send an email twice; a recomputation triggered by the runtime might charge money again; a unit test might accidentally call a real service. Placing side effects at explicit boundaries lets most of the graph be computed, tested, and rerun safely.

The core design principle is: keep data processing and business decisions as pure as possible; place I/O and external state mutations at sources/sinks or effect nodes with explicit contracts. This separation does not eliminate failures, but tells the system precisely where timeouts, retries, idempotency, transactions, observability, and recovery belong.

## 1. Pure Transformations and Side Effects

### 1.1. Pure Functions

A pure function has two properties:

- Given the same inputs and logic version, it always produces the same output.
- It does not modify external state and creates no observable effects beyond its return value.

Example:

```java
static long calculateSubtotal(long unitPrice, int quantity) {
    return Math.multiplyExact(unitPrice, quantity);
}
```

This function computes solely from its two inputs. It does not read a clock, access a database, write business logs, or mutate global variables. It can be called repeatedly with the same inputs without causing additional external effects.

Operations such as parsing, validating, normalizing, mapping, filtering, calculating taxes from provided data, classifying, or constructing commands can usually be designed as pure transformations.

### 1.2. Side Effects

An operation is a side effect when it interacts with external state or the environment, such as:

- Reading/writing a database or file.
- Sending an HTTP request or calling an external service.
- Publishing a message, event, or notification.
- Sending an email/SMS.
- Charging funds, creating a payment authorization, or making a reservation.
- Reading a clock, random source, environment variable, or global state.
- Updating a shared cache or shared mutable state.

Not all side effects are writes. An HTTP GET still depends on external service state and can fail, time out, or return different values on subsequent calls. Therefore, external reads should also reside at controllable boundaries.

### 1.3. Why Mixing Side Effects into Transformations Causes Trouble

Consider a function that computes price, writes to a database, and sends an email:

```java
OrderResult processOrder(Order order) {
    long total = calculateTotal(order);
    database.save(order.id(), total);
    email.send(order.customerEmail(), "Order accepted");
    return new OrderResult(order.id(), total);
}
```

If the caller retries after the function throws an exception when the database write succeeded but the email failed, the rerun may overwrite data or send a duplicate email. Nor does the caller know which parts already finished.

Separating the logic:

1. Pure transformations compute results and decide which effects are needed.
2. Effect boundaries execute database writes, payments, or publications.
3. Effect results return to the graph as structured success or error data.

Then retry policies can attach specifically to each effect instead of rerunning a mixed function with unclear partial state.

## 2. Functional Core, Imperative Shell

**Functional core, imperative shell** is a way of structuring a program in which:

- The functional core holds pure business logic: validation, calculation, decisions, and command creation.
- The imperative shell holds I/O: reading sources, calling APIs, writing databases, publishing events, and orchestrating retries.

```mermaid
flowchart LR
    IN["Source / input adapter"] --> CORE["Pure transformations"]
    CORE --> DECIDE["Pure decision"]
    DECIDE --> EFFECT["Effect boundary"]
    EFFECT --> RESULT["Effect result"]
    RESULT --> CORE2["Pure result mapping"]
    CORE2 --> OUT["Sink / output adapter"]
```

The core takes explicit data and returns explicit data. The shell turns that data into operations against the environment, then feeds the outcomes back into the graph.

### 2.1. The Core Does Not Fetch Its Own Dependencies

A pricing function should receive the tax rate as an input:

```java
static long calculateTax(long taxableAmount, int taxBasisPoints) {
    return Math.multiplyExact(taxableAmount, taxBasisPoints) / 10_000;
}
```

The function does not call a configuration service to look up the tax rate. An adapter reads the config and supplies the tax rate to the core. Thus, identical inputs produce identical outputs, and tests need no access to real environments.

### 2.2. Shell Orchestrates, Core Decides

The shell can:

- Read an order from the source.
- Read the customer profile from a repository.
- Invoke the core to check conditions and compute results.
- Call the payment gateway only when the core returns a command requesting it.
- Write results or outbox events.

The shell handles I/O ordering and failure handling. The core handles business rules. Never let the core open connections, retry HTTP calls, or send notifications directly.

### 2.3. Not Everything Needs to Be a Pure Function

Applications still need side effects to interact with the outside world. The goal is to make effects visible, with explicit inputs/outputs, owners, and clear semantics. A source connector or sink adapter is a natural boundary; hiding side effects inside an operator named `map` or `transform` makes behavior unpredictable.

## 3. Placing Effect Boundaries in a Dataflow Graph

A graph typically has four kinds of boundaries:

1. **Input boundary:** receives data from a message broker, file, database, HTTP, or device.
2. **Enrichment boundary:** reads external data such as customer profiles, exchange rates, or policies.
3. **Command/effect boundary:** writes to databases, triggers payments, sends messages, or mutates state.
4. **Output boundary:** writes sinks, publishes events, exports files, or returns responses.

```mermaid
flowchart TD
    SRC["Input boundary: consume order"] --> PARSE["Parse / validate"]
    PARSE --> ENRICH["Read boundary: load customer"]
    ENRICH --> RULES["Pure business rules"]
    RULES --> CMD["Create payment command"]
    CMD --> PAY["Effect boundary: authorize payment"]
    PAY --> MAP["Purely map payment result"]
    MAP --> OUTBOX["Effect boundary: persist result + event"]
    OUTBOX --> PUB["Publish committed event"]
```

### 3.1. Input Boundary

Source adapters handle:

- Connecting and authenticating with the source.
- Deserializing payloads.
- Attaching source metadata such as offset, partition, event ID, or timestamp.
- Applying backpressure/flow control according to source capabilities.
- Defining ACK/commit policies.

Past this boundary, the graph should work on explicitly typed events rather than broker/client specifics.

### 3.2. Read/Enrichment Boundary

Reading external data should appear as an explicit node. For instance, `LoadCustomerProfile` takes a customer ID and returns a profile or a structured error.

Separating it helps you:

- Set timeouts and concurrency limits for the service.
- Cache by key/version when appropriate.
- Distinguish not-found errors from connectivity failures.
- Monitor latency and error rates per dependency.
- Mock the adapter in tests.

Do not silently call external services inside a computation function invoked repeatedly or running on uncontrolled threads.

### 3.3. Command/Effect Boundary

The core can emit immutable commands:

```java
record AuthorizePayment(
    String idempotencyKey,
    String orderId,
    long amountCents
) {}
```

A command describes intent. The adapter takes the command and executes the payment. Thus, decision logic can be tested independently of the payment provider, while the effect boundary applies idempotency, timeouts, retries, and auditing.

### 3.4. Output Boundary

Sink adapters write results, publish events, or create files. They must define:

- When an output is considered committed?
- Can retries create duplicates?
- Can multiple records be written atomically?
- Is per-key or global ordering required?
- When may the source offset be ACKed after sink commit?

Do not treat the return of a `send` or `save` call as proof that output is durable. Follow the storage and client contracts.

## 4. Designing Effects as Contracted Nodes

A well-designed effect node has explicit inputs, outputs, errors, and semantics.

### 4.1. Explicit Inputs and Outputs

Instead of an operator reading global variables, declare needed data in its inputs:

```text
Input:
  orderId
  customerId
  amount
  requestId

Output:
  authorizationId
  approved
  providerReference
  completedAt
```

Do not let outputs depend on hidden thread state or singletons.

### 4.2. Dedicated Error Channels

Do not convert all errors into default values. `CustomerNotFound`, `PaymentDeclined`, `Timeout`, and `DatabaseUnavailable` carry different semantics.

An effect boundary can return:

- `Success(value)`: the operation completed.
- `RetryableFailure(error, retryAfter)`: can be retried per policy.
- `PermanentFailure(error)`: should not be automatically retried.
- `UnknownOutcome(error, idempotencyKey)`: unknown whether the operation occurred in the external system.

Unknown outcome is vital for payments or write APIs: a timeout does not prove the request was never executed.

### 4.3. Timeouts and Concurrency Limits

Each boundary needs bounds on time and concurrency:

- Timeouts prevent one request from holding a worker indefinitely.
- Bulkheads isolate slow services from starving other graph branches.
- Rate limits protect external service quotas.
- Bounded queues prevent unbounded backlog growth.
- Circuit breakers can temporarily pause calls to failing dependencies to avoid retry storms.

These mechanisms must be designed together with backpressure. Spawning more futures or unbounded threads does not make an external service faster.

## 5. Retries, Duplicates, and Idempotency

In distributed systems, timeouts or dropped connections can happen after a server executes a request but before the client receives the response. The client does not know for sure whether the effect happened.

### 5.1. Retries Can Run Code Multiple Times

Example:

1. Client sends a command to charge 500,000 VND.
2. Payment provider receives and executes the charge.
3. The response is lost on the network.
4. Client times out and resends the request.

If the provider treats the second request as a new command, the customer gets charged twice.

### 5.2. Idempotent Operations

An idempotent operation can be applied multiple times while yielding the same final observable state as applying it once.

For example, setting order status to `PAID` with the same version can be idempotent if guarded by version. An `increment balance by 100` command is not idempotent if sent repeatedly.

### 5.3. Idempotency Keys

Attach a unique key to a business intent:

```text
idempotencyKey = "payment:order-482:attempt-group-1"
```

All retries of the same intent reuse the same key. The provider or adapter stores the outcome by key and returns the recorded result instead of performing the effect again.

A good idempotency key should be:

- Stable across retries.
- Distinct across different business intents.
- Retained long enough to cover the retry/replay horizon.
- Bound to a payload or request hash to detect reusing the same key for two different requests.
- Safe under concurrent requests arriving almost simultaneously with the same key.

Never generate a new UUID for each retry; otherwise every retry becomes a brand-new operation.

### 5.4. Consumer-Side Idempotency

A consumer receiving events can store processed event IDs alongside state changes in a single transaction. When an event is redelivered, the consumer sees the ID already exists and skips the duplicate effect.

This is the inbox/deduplication pattern. It is especially useful when brokers provide at-least-once delivery.

## 6. Delivery Semantics and the Limits of Exactly-Once

| Semantics | Guarantee | Implication |
| --- | --- | --- |
| At-most-once | At most one attempt/delivery per contract | Data loss possible if failure happens before processing |
| At-least-once | Retried/redelivered until confirmed per policy | Duplicates possible |
| Exactly-once observable effect | External state/output equivalent to executing once | Requires transactions, idempotency, or coordination protocols |

Exactly-once is typically an end-to-end property from source through state to sink, not a magic flag that turns every external API into exactly-once.

A stream processor can guarantee its internal state recovers accurately from checkpoints while still creating duplicates at external APIs if sinks lack transactions or idempotency.

### 6.1. Source Acknowledgements

If the source commits offsets before the sink commits, a failure between the two can lose output: the source will not replay the record while the sink has not saved the result.

If the sink commits first and the source has not yet committed offsets, a failure can cause redelivery and duplicate sink writes.

To achieve an exactly-once observable outcome, you need transaction coordination or idempotent sinks/consumers so both sides recover consistently.

### 6.2. Do Not Retry Permanent Failures

Errors like invalid schemas, locked accounts, or declined payments must not be blindly retried. Retries suit transient errors only and must have bounds, backoff, jitter, deadlines, and stopping conditions.

## 7. Transactional Outbox for Databases and Events

A common scenario is updating a database and publishing an event:

1. Write `order status = PAID`.
2. Publish `OrderPaid` event to a broker.

If the database commits but publishing fails, the database and event stream diverge. If publishing happens first and the database rolls back, consumers receive events for changes that never persisted.

### 7.1. Outbox Pattern

Within a single database transaction:

- Update the business row.
- Insert the event into an outbox table.
- Commit both together.

A separate publisher reads the outbox and sends events to the broker. Once published, it marks or checkpoints progress to continue.

```mermaid
flowchart TD
    CMD["Business command"] --> TX["Database transaction"]
    TX --> ROW["Update business row"]
    TX --> OB["Insert outbox event"]
    ROW --> COMMIT["Commit transaction"]
    OB --> COMMIT
    COMMIT --> PUB["Outbox publisher"]
    PUB --> BROKER["Message broker"]
    BROKER --> CONSUMER["Idempotent consumer"]
```

The outbox ensures business changes and event intent are persisted atomically in the database. The publisher may still send duplicate events if it crashes after publishing but before marking sent; consumers should still deduplicate by event ID.

### 7.2. Inbox Pattern

Consumers can maintain an inbox table:

- Receive an event with an event ID.
- Within a transaction, check whether the ID has been processed.
- If not, apply the business update and store the ID.
- Commit both the state update and the inbox marker.

If the event is redelivered, the inbox marker prevents duplicate effects. This creates an explicit idempotency boundary on the consumer side.

### 7.3. When Are Sagas/Compensation Needed?

If a workflow spans multiple systems that cannot join a single distributed transaction, use a saga:

- Each step commits its own effect.
- Workflow state is persisted.
- If a later step fails, run defined compensating actions for earlier steps when business rules permit.

Compensation is not a clean physical rollback. For instance, issuing a refund is a new transaction offsetting a charge; it does not erase the charge history. You must model intermediate states and failures when compensation itself fails.

## 8. Ordering and Concurrency Across Effects

Dataflows often process many records concurrently. When effects modify the same entity or call quota-limited services, define ordering and concurrency.

### 8.1. Per-Key Ordering

If commands for the same order/account must stay ordered, partition by key and process sequentially within each partition. For example, `CreateOrder`, `AuthorizePayment`, and `MarkPaid` must not run out of order for the same order.

You do not need to serialize all keys. Independent orders can run concurrently for higher throughput.

### 8.2. Optimistic Concurrency

An update can check an expected version:

```sql
UPDATE orders
SET status = 'PAID', version = version + 1
WHERE order_id = :orderId
  AND version = :expectedVersion;
```

If 0 rows are updated, state has changed or the version no longer matches. The workflow must reload and decide next steps rather than overwriting silently.

### 8.3. Races Between Retries

Two workers might retry the same command concurrently. Checking the idempotency key solely on the client is not enough; the effect adapter or target system must enforce atomic deduplication. Use unique constraints, compare-and-set, transactions, or provider idempotency contracts.

### 8.4. Bounding Concurrency

An effect node calling an external service needs a concurrency limit and bounded queue. If incoming requests exceed processing speed, backpressure must propagate upstream or the system must apply explicit reject/defer policies. Unbounded queues simply convert overload into memory exhaustion and high latency.

## 9. Cancellation and Timeouts Do Not Undo Effects

Cancelling a future or workflow does not mean a request already sent to an external system is cancelled.

For instance, a client sends a payment request, then times out and cancels the future. The provider may have already processed the charge. The outcome is unknown until queried by idempotency key or reconciled.

Effect boundaries must:

- Distinguish cancellation before sending a request from cancellation after sending.
- Retain idempotency keys to query/retry the same operation.
- Use shared deadlines so new effects are not started after the workflow expires.
- Never assume interrupting a thread rolls back a database or HTTP request.
- Have reconciliation for effects with unknown outcomes.

For compensable operations, the workflow records state and issues explicit compensation commands instead of treating cancellation as a rollback.

## 10. Java 17: CompletableFuture with Explicit Effect Boundaries

The following example simulates an order pipeline:

1. Load order through a repository adapter.
2. Validate using a pure function.
3. Call a payment gateway with an idempotency key.
4. Transform the payment result into an order result using a pure function.
5. Append an event via an outbox adapter.

```java
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class EffectBoundaryDemo {
    record OrderRequest(String requestId, String orderId) {}
    record Order(String id, long amountCents) {}
    record PaymentResult(String paymentId, boolean approved) {}
    record OrderResult(String orderId, String status, String paymentId) {}

    interface OrderRepository {
        Order load(String orderId);
    }

    interface PaymentGateway {
        PaymentResult authorize(String idempotencyKey, long amountCents);
    }

    interface Outbox {
        void append(String eventId, OrderResult result);
    }

    // Pure transformation: no I/O and no mutation of external state.
    static Order validate(OrderRequest request, Order order) {
        if (order == null || !order.id().equals(request.orderId())) {
            throw new IllegalArgumentException("Order not found");
        }
        if (order.amountCents() <= 0) {
            throw new IllegalArgumentException("Order amount must be positive");
        }
        return order;
    }

    // Pure transformation of an effect result.
    static OrderResult toResult(Order order, PaymentResult payment) {
        String status = payment.approved() ? "PAYMENT_AUTHORIZED" : "PAYMENT_DECLINED";
        return new OrderResult(order.id(), status, payment.paymentId());
    }

    static CompletableFuture<Void> process(
        OrderRequest request,
        OrderRepository repository,
        PaymentGateway payment,
        Outbox outbox,
        ExecutorService ioExecutor
    ) {
        return CompletableFuture
            // Read boundary: repository I/O is explicit.
            .supplyAsync(() -> repository.load(request.orderId()), ioExecutor)
            // Pure core: validation has no external effect.
            .thenApply(order -> validate(request, order))
            // Command boundary: payment is an external effect.
            .thenCompose(order ->
                CompletableFuture
                    .supplyAsync(
                        () -> payment.authorize(request.requestId(), order.amountCents()),
                        ioExecutor
                    )
                    // Pure mapping after the effect result arrives.
                    .thenApply(result -> toResult(order, result))
            )
            // Output boundary: persist an event intent through the outbox.
            .thenAcceptAsync(
                result -> outbox.append(request.requestId(), result),
                ioExecutor
            );
    }

    public static void main(String[] args) {
        ExecutorService ioExecutor = Executors.newFixedThreadPool(4);
        try {
            Map<String, Order> orders = Map.of(
                "order-482", new Order("order-482", 125_000)
            );
            Map<String, PaymentResult> paymentResults = new ConcurrentHashMap<>();
            Map<String, OrderResult> outboxEvents = new ConcurrentHashMap<>();

            OrderRepository repository = orders::get;

            // The adapter simulates provider-side idempotency by request key.
            PaymentGateway payment = (key, amount) ->
                paymentResults.computeIfAbsent(
                    key,
                    ignored -> new PaymentResult("pay-" + key, true)
                );

            // putIfAbsent simulates deduplication by event ID.
            Outbox outbox = (eventId, result) ->
                outboxEvents.putIfAbsent(eventId, result);

            OrderRequest request = new OrderRequest("request-482", "order-482");
            process(request, repository, payment, outbox, ioExecutor).join();

            System.out.println("Payment calls stored = " + paymentResults.size());
            System.out.println("Outbox events stored = " + outboxEvents.size());
            System.out.println("Result = " + outboxEvents.get("request-482"));
        } finally {
            ioExecutor.shutdown();
        }
    }
}
```

Run with JDK 17 or higher:

```bash
javac EffectBoundaryDemo.java
java EffectBoundaryDemo
```

Expected output showing one payment result and one outbox event:

```text
Payment calls stored = 1
Outbox events stored = 1
Result = OrderResult[orderId=order-482, status=PAYMENT_AUTHORIZED, paymentId=pay-request-482]
```

In this example:

- Repository read, payment authorization, and outbox append are separate effect boundaries.
- `validate` and `toResult` are pure transformations.
- The payment adapter uses request ID as the idempotency key.
- The outbox adapter uses event ID to avoid duplicate inserts in the simulation.
- The executor is injected externally, giving callers control over execution resources.

**Limitations:** the maps only simulate idempotency inside one JVM. Production requires durable key/result storage, unique constraints or transactions, key expiration handling, and payload mismatch checks. Outbox events must be written in the same transaction as business state. If the payment provider already charged while the outbox write fails, retries must reuse the same idempotency key and have outcome query/reconciliation mechanisms.

## 11. Testing When Side Effects Are Isolated

Separating core and shell makes testing far more deterministic.

### 11.1. Unit Testing Pure Transformations

Verify:

- Identical inputs yield identical outputs.
- Boundary values, overflow, and invalid inputs.
- Business decision branches.
- No dependency on clocks, networks, or databases.

Pure functions rarely need mocks. Tests run fast and reliably.

### 11.2. Contract Tests for Adapters

Verify adapters obey their contracts:

- Idempotency keys are forwarded properly.
- Timeouts and errors map to the right classes.
- Retries do not create new operations.
- Payloads/schemas serialize properly.
- Transactions commit/roll back properly.
- Duplicate events are deduplicated.

### 11.3. Integration Tests

Test against test databases/brokers or staging environments to verify:

- Business rows and outbox rows commit atomically.
- Publisher restarts do not lose events.
- Consumers reprocess events without duplicating state.
- Source offsets commit only per sink semantics.
- Connection failures and timeouts produce recoverable outcomes.

### 11.4. Failure Injection

Deliberately inject faults at:

1. Before sending a request.
2. After sending a request but before receiving a response.
3. After payment success but before writing the outbox.
4. After outbox commit but before publisher ACK.
5. After consumer updates state but before broker ACK.

Check final outcomes, observed effect counts, and reconciliation capability. This catches duplicate/lost effect bugs that unit tests on pure functions cannot detect.

## 12. Observing Effect Boundaries in Production

Each boundary should emit its own telemetry:

| Metric | Meaning |
| --- | --- |
| `effect_requests_total` | Number of effect requests started |
| `effect_success_total` | Number of effects completed successfully |
| `effect_failures_total` | Number of failed effects by category |
| `effect_timeout_total` | Timeout count |
| `effect_retry_total` | Retry count |
| `effect_duration_seconds` | Latency of the effect |
| `effect_inflight` | Number of currently running effects |
| `effect_queue_depth` | Number of queued commands |
| `idempotency_replays_total` | Number of times cached results were returned by idempotency key |
| `unknown_outcome_total` | Number of operations with undetermined outcomes |
| `outbox_pending` | Number of events awaiting publication |
| `outbox_oldest_age_seconds` | Age of oldest unpublished event |
| `consumer_duplicates_total` | Number of duplicate events deduplicated |

Do not put high-cardinality order IDs, customer IDs, request IDs, or idempotency keys into metric labels. Use controlled traces/logs to correlate source events, commands, and effect results.

### 12.1. Tracing Across Effect Boundaries

A useful trace shows:

```text
consume order event
  -> load order
  -> validate order
  -> authorize payment
  -> map payment result
  -> append outbox event
  -> publish outbox event
  -> consume event
```

Each effect span should record operation name, dependency, duration, outcome class, retry count, and correlation ID. Never log card details, tokens, secrets, or sensitive personal data.

## 13. Side Effect Boundary Design Process

1. **List side effects:** databases, brokers, files, HTTP, clocks, randoms, and shared mutable state.
2. **Draw the graph:** mark sources, reads/enrichments, pure transforms, commands/effects, and sinks.
3. **Extract the core:** turn validation, calculations, and decisions into pure functions taking explicit inputs.
4. **Define command/result types:** model effect intents and outcomes with immutable data.
5. **Define error semantics:** distinguish permanent, retryable, and unknown outcomes.
6. **Set timeouts/deadlines:** prevent holding workers indefinitely and avoid starting effects past deadlines.
7. **Set concurrency/backpressure:** bounded queues, rate limits, bulkheads, and circuit breakers where appropriate.
8. **Design idempotency:** stable keys, atomic deduplication, and suitable retention.
9. **Choose transaction protocols:** database transactions, outbox/inbox, idempotent sinks, or sagas.
10. **Define ordering:** per-key serialization or concurrent execution.
11. **Design cancellation/reconciliation:** handle operations already sent whose outcome callers do not know.
12. **Test failures:** inject faults at every boundary and verify no lost or duplicated effects violate contracts.
13. **Measure production:** latency, retries, unknown outcomes, outbox backlogs, and duplicate rates.

## 14. Common Design Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Sending emails inside map/transform | Runtime retries send duplicate emails | Isolate notification effects at sinks/boundaries |
| Calling APIs inside business calculation functions | Unit tests depend on networks, retries hard to control | Inject dedicated ports/adapters |
| Generating a new idempotency key per retry | Every attempt becomes a new operation | Tie keys to business intent |
| Retrying every exception | Repeats permanent failures or triggers retry storms | Classify errors, use backoff, jitter, and bounds |
| Assuming timeouts mean the request never ran | Duplicate charges/writes | Handle unknown outcomes via idempotency/querying |
| Committing source offsets before sink commits | Potential output loss | Coordinate offset and sink commits |
| Writing DB and publishing to broker separately | DB and events can diverge | Transactional outbox |
| Consumer ACKs before state commit | Effect lost on crash | Commit state and inbox marker atomically before ACK |
| Using unbounded queues for effects | Memory growth and unbounded latency | Bounded queues and backpressure |
| Cancelling a future and assuming effect rolled back | External operation may still finish | Query/reconcile or compensate |
| Serializing the entire graph | Low throughput | Partition ordering by key when business rules allow |
| Logging payloads/secrets at boundaries | Data and secret leaks | Metadata logging and controlled correlation IDs |

## 15. Practice Exercises

### Exercise 1: Identifying Side Effects

Classify each operation:

1. Calculate subtotal from unit price and quantity.
2. Read tax rate from configuration service.
3. Normalize an address string from input.
4. Write order to database.
5. Construct `AuthorizePayment` command.
6. Send request to payment provider.
7. Publish `OrderPaid` event.

### Exercise 2: Functional Core

A function checks inventory, calculates discounts, and calls an email service.

1. Which parts should become pure functions?
2. Which parts belong at effect boundaries?
3. Propose inputs/outputs for the core.

### Exercise 3: Timeouts and Retries

A payment request times out after the provider received it but before the client got a response.

1. Why can we not conclude the payment failed?
2. Which idempotency key must the retry use?
3. If the provider does not support idempotency, what process is needed to determine the outcome?

### Exercise 4: Transactional Outbox

An application updates an order in the database and then publishes an event to a broker.

1. State the failure window of doing these two operations separately.
2. Atomicity between which data items does the outbox solve?
3. Why do consumers still need deduplication?

### Exercise 5: Ordering and Parallelism

Two commands updating the same account must stay ordered; commands for different accounts are independent.

1. Which partition key should be chosen?
2. Is it necessary to serialize the entire graph?
3. What happens if two workers concurrently process the same account due to inconsistent mapping?

### Exercise 6: Cancellation

The caller cancels a CompletableFuture after an HTTP request has already been sent.

1. Does cancellation guarantee the server stops the operation?
2. What metadata must be retained to query/reconcile?
3. When should compensation be used?

### Exercise 7: Test Design

A workflow has steps: load order, authorize payment, write outbox, and publish event.

1. Which tests need only pure functions?
2. Which contract tests are needed for the payment adapter?
3. Name two critical fault injection points.

### Reference Answers

- **Exercise 1:** (1) Pure transformation; (2) Read effect; (3) Pure if based solely on input; (4) Write effect; (5) Pure command construction; (6) External effect; (7) External publication effect.
- **Exercise 2:** Inventory validation based on an input snapshot, discount calculation, and decision logic can be pure core. Reading inventory and sending emails are effects. The core takes the order, inventory snapshot, and customer policy, returning a decision/command with reasons.
- **Exercise 3:** The request may have executed even though the response was lost. Reuse the same business-intent idempotency key across all retries. If the provider lacks idempotency, query by provider reference/business key, reconcile against statements, or build an adapter with unique operation records and manual handling for unknown outcomes.
- **Exercise 4:** DB commits while publish fails, or publish succeeds while DB rolls back. The outbox writes the business row and event intent in one transaction. The publisher can redeliver after a crash, so consumers still must deduplicate event IDs.
- **Exercise 5:** Partition by `accountId` and process sequentially within partitions. Different keys do not need serialization. Inconsistent mapping can cause two workers to race on the same account's state, causing overwrites or ordering violations.
- **Exercise 6:** Client-side cancellation does not prove the server halted the operation. Retain request/idempotency keys, correlation IDs, and provider references to query. Compensation applies when the effect occurred and business logic defines an offsetting action.
- **Exercise 7:** Pure unit tests for validation/decisions/result mapping. Contract tests verifying idempotency keys, timeout/error mapping, and payloads. Fault injection after provider success before outbox commit, and after broker publish before publisher ACK are two critical points.

## Summary

Placing side effects at controllable boundaries enables dataflow graphs to be computed, tested, and retried with clear semantics. Pure transformations should take explicit inputs and return outputs only; sources, repositories, APIs, payments, database writes, and publishers are isolated into effect nodes with timeouts, concurrency limits, and error contracts. Because retries can execute code multiple times, write effects require idempotency keys, deduplication, or transactions. Outbox/inbox resolves the failure window between databases and brokers; sagas/compensation handle workflows spanning systems without shared transactions. Ordering should be scoped by key when possible, cancellation must not be treated as rollback, and production must monitor retries, unknown outcomes, effect latencies, and backlogs. When core and shell are clearly separated, business logic stays easy to verify while external interactions can be operated and recovered under control.
