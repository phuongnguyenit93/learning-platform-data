# Translating Requirements into Sources, Transformations, and Outputs

## Lesson Objectives

In **Dataflow Programming**, program design starts from the flow of data and the transformations that must be performed on that flow. A business requirement is typically expressed in terms such as "receive orders," "validate," "enrich customer information," "calculate revenue," and "save results." The design task is to translate these concepts into a graph with sources, operators, edges, and sinks that have clear contracts.

A good graph specifies:

- Where the data starts and who is responsible for emitting it.
- What kind of data each operator receives, what rules it applies, and what data it produces.
- Which branches run independently and which branches need to be joined or aggregated.
- Where the results are written, when processing is considered complete, and how errors are handled.
- Constraints on time, ordering, state, recoverability, and resources.

After this lesson, learners will be able to:

- Break down a business requirement into inputs, transformations, and outputs.
- Write acceptance criteria and data contracts before choosing a framework.
- Define sources, schemas, event identity, keys, and time semantics.
- Translate business rules into operators with clear responsibilities.
- Design linear graphs, branching graphs, fan-in, and stateful processing.
- Choose appropriate sinks, delivery semantics, idempotency, and ACK points.
- Estimate throughput, latency, state, and backpressure from requirements.
- Implement an asynchronous pipeline using Java 17 CompletableFuture.
- Test the graph using examples, invariants, failure cases, and end-to-end criteria.

## 1. Starting from Business Requirements

Do not start with the question "Should we use Kafka, CompletableFuture, or Reactive Streams?". First, determine what the system needs to do and what results prove that it works correctly.

Example requirement:

> When a new order arrives, the system validates the data, enriches it with the customer tier, persists the normalized order, and updates the daily total revenue per customer. Invalid orders must be retained for investigation; the same event must not be counted toward revenue twice.

This requirement can be broken down into:

| Part | Question to Answer |
|---|---|
| Trigger | What causes the pipeline to start processing? |
| Source | Where do events come from? Can they be replayed? |
| Validation | What conditions make an order valid? |
| Transformation | What information is normalized and added? |
| Enrichment | What reference data needs to be read? |
| Aggregation | By which key and time is revenue grouped? |
| Output | Where must the results be written? |
| Failure | Are failed records retried, rejected, or sent to a DLQ? |
| Completion | When is the source ACKed? |
| Correctness | How do we avoid losing or double-counting events? |

### Writing Verifiable Acceptance Criteria

Translate the requirement into observable conditions:

1. Only an event that has an event ID, order ID, customer ID, amount, currency, and event time is considered.
2. Amount must be positive; currency must belong to the supported set.
3. The customer must exist at enrichment time, or the record must be held in a pending state according to business policy.
4. Valid orders are persisted as normalized orders.
5. Revenue is added to the corresponding customer and business date group.
6. Resending the same event ID does not increase revenue a second time.
7. Invalid records are written to a durable error area with the reason and source position.
8. The source is ACKed only after the required outputs have committed or been durably handed off according to the contract.

Acceptance criteria help determine which nodes and edges the graph needs. If you cannot write test conditions yet, the requirement is still ambiguous.

### Distinguishing Functional and Non-Functional Requirements

| Category | Example | Impact on the Graph |
|---|---|---|
| Functional | Validate order, enrich customer, calculate revenue | Determines operators and data flows |
| Throughput | 20,000 events/second | Determines partitions, parallelism, and capacity |
| Latency | p95 under 500 ms | Constrains queues, enrichment, and sinks |
| Ordering | Preserve order per customer | Determines partition keys and concurrency |
| Reliability | Do not lose received events | Determines checkpoints, ACKs, and durable handoffs |
| Consistency | Do not double-count revenue | Determines event identity, idempotency, and transactions |
| Retention | Replayable for 7 days | Determines source log and retention duration |
| Security | Do not log sensitive payment data | Determines field masking and access permissions |

## 2. Defining Sources and Input Data Contracts

A **Source** is the point where data enters the graph. A source can be a message broker, a file, a database change stream, an HTTP endpoint, a device, or an in-memory collection.

For each source, describe:

- The data owner and connection method.
- Schema, version, and compatibility rules.
- Event ID or deduplication key.
- Partition key and guaranteed ordering.
- Timestamp and timezone.
- Delivery semantics: at-most-once, at-least-once, or another mechanism.
- Retention, replay, and read position (offset/sequence).
- Emission rate, burst behavior, and behavior when the consumer is slow.

### Input Schema Example

~~~json
{
  "eventId": "evt-9001",
  "orderId": "ord-410",
  "customerId": "cus-22",
  "amountCents": 125000,
  "currency": "VND",
  "businessDate": "2026-12-06",
  "eventTime": "2026-12-06T09:15:30Z",
  "schemaVersion": 2
}
~~~

Fields serve different roles:

| Field | Role in the Graph |
|---|---|
| eventId | Identifies a single event emission; used for deduplication/idempotency |
| orderId | Business key of the order |
| customerId | Join key and aggregate key |
| amountCents | Monetary value in the smallest currency unit, avoiding floating-point inaccuracies |
| currency | Validates currency unit and conversion rules |
| businessDate | Business date determined according to the timezone contract |
| eventTime | Time when the event occurred |
| schemaVersion | Selects decoder and migration rules |

Do not use a timestamp as an event ID if multiple events can occur at the same time. Do not use a floating-point amount for money if the contract requires exact calculation down to the smallest currency unit.

### Event Time and Business Time

Event time describes when the event occurred. Business date is the date used to group reports according to business rules. These two values can differ when the system handles multiple timezones, orders are backdated, or the daily cutoff rule does not align with UTC.

Decide on:

- Does the source timestamp have an explicit offset/timezone?
- Is the business date computed at the source or by a dedicated operator?
- Are late-arriving events assigned to the old date or the arrival date?
- When the timezone/business calendar changes, do historical results need to be recalculated?

Do not infer the business date from the worker's clock if the requirement needs the date based on the transaction time.

### Source Contract and Delivery Semantics

At-least-once delivery can redeliver events after a timeout, crash, or restart. Therefore, downstream needs a stable event ID and an idempotent sink if the same event must not be applied multiple times.

At-most-once delivery can drop events if a process crashes after reading but before finishing processing. Exactly-once effect requires coordinating source offsets, state, and sink commits; simply naming a pipeline "exactly once" does not create that guarantee.

## 3. Defining Outputs and Output Contracts

Outputs do not have to be a single sink. One graph can produce multiple data products for different consumers.

For the order requirement, there may be:

| Output | Content | Consumer |
|---|---|---|
| Normalized orders | Validated and enriched orders | Order service/reporting |
| Daily sales aggregate | Total amount and order count per customer/day | Dashboard/finance |
| Dead-letter records | Unprocessable events and error metadata | Operations/data quality |
| Processing metrics | Throughput, latency, retry, and failure counts | Monitoring |

Each output needs its own contract:

- Schema and version.
- Key or partitioning.
- Ordering and uniqueness.
- Update semantics: append, upsert, retract, or snapshot.
- Retention and access permissions.
- Commit and ACK conditions.
- How duplicates, late updates, and schema evolution are handled.

### Difference Between Append and Upsert

Append creates an additional record for each output event. Upsert updates the current value by key. If an aggregate emits a new total after each event, the sink usually needs to upsert by a key such as customer + businessDate; if the sink adds each delta, the event ID must be deduplicated.

Example:

~~~text
Upsert snapshot:
  key = (customerId, businessDate)
  value = {orderCount: 12, revenueCents: 850000}

Append delta:
  key = eventId
  value = {customerId, businessDate, deltaCents: 125000}
~~~

The two models have different semantics. Do not send new total snapshots into a sink that accumulates values as deltas, because that will double-count the total.

### Defining the Completion Point

If a pipeline has two required outputs, such as normalized order and daily aggregate, you must decide when the source is ACKed:

- After both outputs commit.
- After writing a durable transaction/outbox and letting downstream workers handle the rest.
- After writing an intermediate durable event that the output branches consume independently.

If one branch succeeds and the other fails, a retry may rerun the branch that already succeeded. The sink needs idempotency or transactions to handle this case.

## 4. Translating Requirements into Transformations

A transformation is an operator that receives input and produces new output. Each operator should have one primary responsibility, a name reflecting the business rule, and a clear input/output contract.

For the order example:

| Operator | Input | Rule | Output |
|---|---|---|---|
| Decode | Raw bytes | Parse by schema version | OrderEvent |
| Validate | OrderEvent | Check ID, amount, currency | ValidatedOrder or validation error |
| Normalize | ValidatedOrder | Normalize currency/date/fields | NormalizedOrder |
| Enrich | NormalizedOrder | Look up customer profile | EnrichedOrder |
| Branch | EnrichedOrder | Distribute to consumers | Two data branches |
| Persist | EnrichedOrder | Upsert order by order ID | Commit result |
| Key by | EnrichedOrder | Select customer ID | Keyed record |
| Window/Aggregate | Keyed record | Group by business date, compute count/sum | DailySales |
| Publish | DailySales | Upsert snapshot or append delta | Output record |

### Map, Filter, FlatMap, and Aggregate

- **Map:** transforms one record into one record, such as normalizing a name or changing structure.
- **Filter:** keeps or drops a record based on a predicate, such as accepting only orders with a positive amount.
- **FlatMap:** one record can produce 0, 1, or many records, such as splitting line items inside an order.
- **KeyBy/Partition:** routes records by key so stateful operators process within the right scope.
- **Join/Enrich:** combines a record with reference data or another stream.
- **Window:** defines groups of records by count or time.
- **Aggregate:** updates aggregated state such as count, sum, or average.
- **Sink:** writes results according to the output contract.

Do not merge all rules into one large function. Small operators make independent testing, error observability, and graph changes easier. However, consecutive pure operators can undergo runtime fusion while preserving semantics.

### Validation and Business Rejection

Validation should distinguish between:

- Syntax/serialization errors: unable to read the record.
- Schema errors: missing fields or wrong types.
- Business errors: invalid amount or unsupported currency.
- Reference errors: customer does not exist yet.
- Dependency errors: customer service temporarily unresponsive.

Not every case goes to the same branch. Permanent payload errors can go to a DLQ; dependency timeouts need bounded retries; a non-existent customer may be rejected or held pending enrichment depending on the contract.

## 5. Drawing the Transformation Graph

Once sources, operators, and outputs are identified, connect them into a graph. The graph should show both the success flow and error flows.

~~~mermaid
flowchart TD
    S["Order event source"] --> D["Decode"]
    D --> V["Validate"]
    V --> N["Normalize"]
    N --> E["Enrich customer"]
    E --> B{"Branch"}
    B --> P["Persist normalized order"]
    B --> K["Key by customer"]
    K --> W["Window by business date"]
    W --> A["Aggregate count and revenue"]
    A --> O["Publish daily sales"]
    D -.-> DLQ["Decode / validation DLQ"]
    V -.-> DLQ
    E -.-> R["Retry policy"]
    R -.-> E
~~~

### Reading the Graph from Left to Right

1. The source emits raw order events.
2. Decode converts bytes into a schema-typed object.
3. Validate filters out records that fail the contract.
4. Normalize creates a uniform representation.
5. Enrich adds customer tier or attributes.
6. Branch sends the same valid data to the order persistence branch and the aggregate branch.
7. KeyBy routes the same customer to the same logical state partition.
8. Window/Aggregate updates results by business date.
9. The sink publishes daily sales according to the output contract.

This graph has two output branches. The aggregate branch is stateful; the persist branch can be stateless if the sink supports upsert. Both need event identity for safe retries.

### Fan-out and Fan-in

**Fan-out** occurs when one node sends data to multiple branches. You need to determine:

- Are all branches required to succeed together?
- Which branches are allowed to process independently?
- If one branch is slow, does backpressure affect the other branches?
- Is a durable buffer needed between the branch and the sink?

**Fan-in** combines multiple inputs, such as joining orders with customers or merging results from multiple partitions. You need to define the join key, wait timeout, duplicate semantics, and how to handle missing data on one side.

### Separating Error Branches

Do not let an error in a single record lose all input context. The error path should preserve the event ID, source position, schema version, stage, and error classification. Do not log sensitive payloads if unnecessary.

## 6. Designing Data Edges (Edge Contracts)

Nodes describe computations; edges describe how data moves between computations. Edges are also part of program design.

| Edge Property | Design Question |
|---|---|
| Type/schema | Which type/version does the producer emit? What does the consumer accept? |
| Capacity | What is the maximum buffer in records/bytes? |
| Backpressure | If the consumer is slow, how does the producer slow down? |
| Ordering | Global FIFO, per-partition, or unguaranteed? |
| Partition | Which key determines where processing occurs? |
| Delivery | Can duplicates or redeliveries happen? |
| Time | Which timestamp accompanies the record? |
| Cancellation | How does cancelling a downstream branch affect upstream? |
| Error | Are errors propagated across the edge or routed to a side output? |

### Schema Contract Between Two Nodes

A producer must not emit fields that the consumer interprets with different semantics. For example, `amountCents` must always be an integer in cents; if a producer version switches to decimal currency, an explicit schema version and migration are required.

### Capacity and Backpressure

An unbounded edge can accumulate data indefinitely when the producer is faster than the consumer. Choose bounded queues by both record count and bytes if payload sizes vary.

When a queue is full, the policy can pause the source, reduce demand, spill durably, or reject according to the contract. Do not silently drop critical business records.

### Ordering by Key

If revenue is updated per customer, parallel processing can still preserve order within each customer by partitioning by `customerId` and processing sequentially within each partition. Global ordering is not necessary if the contract only requires per-key ordering.

## 7. Choosing Where to Place State and Time

Not all operators are stateless. Aggregations, deduplication, joins, and windows typically hold state.

### State Ownership

State needs a clear key and a clear owner:

~~~text
state key = (customerId, businessDate)
state value = {orderCount, revenueCents, processedEventIds}
~~~

When an event arrives, the runtime routes it to the corresponding state partition. State must be checkpointed or durably persisted if recovery after a crash is required.

### Window Semantics

For daily sales, a window can be a business date. You must specify:

- Whether the window aligns to UTC or a business timezone.
- Whether late-arriving events update old dates.
- When a result is considered final.
- Whether the sink receives new snapshots or deltas.
- How long state is retained before cleanup.

Do not assume the time a worker receives an event is the order's business time.

### Join/Enrichment State

If customer profiles live in a database or another stream, enrichment must specify:

- Lookup by `customerId` or versioned join.
- Whether a cache has a TTL.
- If a customer does not exist, whether to reject, retry, or wait.
- If a customer changes after an order is enriched, whether historical orders are updated.

This decision affects whether you store a snapshot of customer data in the order or store only `customerId` and join at read time.

## 8. Designing Errors, Retries, and Recoverability

Each operator should declare possible errors and how they are handled:

| Stage | Example Error | Handling |
|---|---|---|
| Decode | Corrupted payload | DLQ or reject |
| Validate | Negative amount | Permanent business rejection |
| Normalize | Unsupported currency | Reject or DLQ per contract |
| Enrich | Customer service timeout | Retry with backoff/jitter and deadline |
| Persist | Connection reset | Retry idempotent upsert |
| Aggregate | State backend failure | Retry/restart from checkpoint |
| Publish | Sink unavailable | Bounded retry queue and backpressure |

### ACK and Commit Boundary

Source offsets should only be committed after the pipeline reaches the completion condition. If the graph has multiple sinks, determine:

- Must all sinks succeed before ACK?
- Is there a durable outbox between the source and the branches?
- Can state and source offsets be committed in the same transaction?
- If one branch succeeds and another fails, is replay safe?

### Idempotency

Use `eventId` as an idempotency key at the sink or store a processed marker together with the state update. If a retry occurs after a timeout, the sink must recognize that the event already committed and not apply the side effect again.

### Dead-Letter Path

A DLQ needs to keep the payload or an immutable reference, event ID, source position, stage, error class, attempt count, and failure timestamp. Redrive must preserve the original business identity, have rate limits, and be monitored separately.

## 9. Choosing an Execution Model for the Graph

Graph requirements guide the choice of runtime model:

| Model | Suitable When | Points to Watch |
|---|---|---|
| Synchronous/iterator | Small batches, simple pipelines | Threads are held during I/O |
| CompletableFuture | Several async tasks, needing compose/fan-out/fan-in | Must manage executors, timeouts, and exceptions |
| Reactive Streams | Continuous streams, demand/backpressure is a contract | Need to understand subscription, request, and cancellation |
| Actor/message passing | State owned per actor/key, communication via messages | Mailboxes, ordering, and supervision |
| Distributed dataflow engine | Large data, partitions, checkpoints, and scale-out | Shuffle, state backends, deployment, and operations |

Do not choose a framework just because it supports many operators. Choose based on throughput, latency, state, ordering, failure model, and operational capability.

### CompletableFuture and Asynchronous Graphs

CompletableFuture is well-suited for expressing:

- Dependency chains via `thenApply`/`thenCompose`.
- Two independent branches via `thenCombine` or `allOf`.
- Error transformation via `exceptionally`/`handle`/`whenComplete`.
- Running tasks on appropriate executors via `Async` variants.

CompletableFuture does not inherently provide backpressure for an unbounded stream. If a source can emit continuously, bounded admission, semaphores, bounded queues, or Reactive Streams are required.

### Reactive Streams

Reactive Streams models a publisher/subscriber relationship with demand. The subscriber requests a number of elements via `request(n)`; the publisher must not emit beyond the received demand. This builds backpressure into the contract between nodes.

When designing, determine:

- Who owns the subscription and cancellation?
- How is demand propagated across operators?
- Are internal buffers bounded?
- Does a single subscriber failure cancel the whole graph or only one branch?
- Does fan-out split demand or give each branch its own queue?

## 10. Java 17: Expressing the Order Pipeline with CompletableFuture

The following example demonstrates a `validate → enrich` chain, followed by fan-out to two sinks: persisting the normalized order and updating daily sales. The interfaces represent the contracts of source dependencies and sinks; implementations connecting to databases or message brokers are outside the example.

~~~java
import java.time.LocalDate;
import java.util.Optional;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;

record OrderEvent(
    String eventId,
    String orderId,
    String customerId,
    long amountCents,
    String currency,
    LocalDate businessDate
) {}

record ValidatedOrder(
    String eventId,
    String orderId,
    String customerId,
    long amountCents,
    LocalDate businessDate
) {}

record Customer(String id, String tier) {}

record EnrichedOrder(
    String eventId,
    String orderId,
    String customerId,
    String customerTier,
    long amountCents,
    LocalDate businessDate
) {}

interface CustomerRepository {
    CompletionStage<Optional<Customer>> findById(String customerId);
}

interface OrderSink {
    CompletionStage<Void> upsert(EnrichedOrder order);
}

interface DailySalesSink {
    // eventId must be used to deduplicate applications.
    CompletionStage<Void> add(
        String customerId,
        LocalDate businessDate,
        long amountCents,
        String eventId
    );
}

public class OrderDataflow {
    static ValidatedOrder validate(OrderEvent event) {
        if (event == null
                || event.eventId() == null
                || event.orderId() == null
                || event.customerId() == null
                || event.businessDate() == null) {
            throw new IllegalArgumentException("Missing required order field");
        }
        if (event.amountCents() <= 0) {
            throw new IllegalArgumentException("amountCents must be positive");
        }
        if (!"VND".equals(event.currency())) {
            throw new IllegalArgumentException("Unsupported currency");
        }

        return new ValidatedOrder(
            event.eventId(),
            event.orderId(),
            event.customerId(),
            event.amountCents(),
            event.businessDate()
        );
    }

    static CompletionStage<String> process(
            OrderEvent event,
            CustomerRepository customers,
            OrderSink orders,
            DailySalesSink dailySales,
            Executor ioExecutor) {

        CompletionStage<EnrichedOrder> enriched =
            CompletableFuture.completedFuture(event)
                .thenApply(OrderDataflow::validate)
                .thenComposeAsync(validated ->
                    customers.findById(validated.customerId())
                        .thenApply(found -> found.orElseThrow(
                            () -> new IllegalArgumentException(
                                "Customer not found: " + validated.customerId()
                            )
                        ))
                        .thenApply(customer -> new EnrichedOrder(
                            validated.eventId(),
                            validated.orderId(),
                            validated.customerId(),
                            customer.tier(),
                            validated.amountCents(),
                            validated.businessDate()
                        )),
                    ioExecutor
                );

        CompletionStage<Void> persistOrder =
            enriched.thenComposeAsync(orders::upsert, ioExecutor);

        CompletionStage<Void> updateDailySales =
            enriched.thenComposeAsync(order ->
                dailySales.add(
                    order.customerId(),
                    order.businessDate(),
                    order.amountCents(),
                    order.eventId()
                ),
                ioExecutor
            );

        return persistOrder.thenCombine(
            updateDailySales,
            (ignoredOrder, ignoredSales) -> event.eventId()
        );
    }
}
~~~

### Reading the Execution Flow

1. The event is validated by a pure function; validation errors fail the `CompletionStage`.
2. Customer lookup is asynchronous I/O; `thenCompose` chains a stage returning another `CompletionStage`.
3. Once enrichment completes, the two sink branches are launched independently.
4. `thenCombine` produces a completed result after both branches succeed.
5. The caller only ACKs the source after the final `CompletionStage` completes successfully and the output contract has been satisfied.

### Production Requirements to Add

- `OrderSink.upsert` must be idempotent by order ID/event ID.
- `DailySalesSink.add` must deduplicate by event ID, or use a transaction/outbox to avoid double-counting.
- If one sink succeeds and the other fails, retries must be safe for the branch that already succeeded.
- Deadlines, timeouts, retry classifiers, and bounded concurrency are needed for customer lookups.
- The executor must be lifecycle-managed; do not create a new thread pool per event.
- Do not block the event loop with `get()` or `join()` on the asynchronous processing path.
- Validation errors and customer-not-found must be classified according to the business contract, not automatically retried like network errors.

This example uses `CompletableFuture` to illustrate dependency graphs and fan-out/fan-in. It is not yet a complete stream runtime and does not inherently provide backpressure, durable checkpoints, or distributed transactions.

## 11. Testing the Graph from the Contract

Each acceptance criterion should have at least one test. Both individual operators and the entire graph should be tested.

### Unit Tests for Transformations

- Decode handles schema versions properly and rejects malformed payloads.
- Validate checks amount, currency, and required fields.
- Normalize preserves exact monetary values and business dates.
- Enrichment maps customer tiers accurately.
- Aggregate updates count/sum by the right key and date.

### Integration Tests for Sources and Sinks

- Source redelivery of the same event ID does not cause duplicate sink entries.
- Sink timeout after commit does not produce a second side effect.
- Old schema versions are handled according to the compatibility policy.
- Source ACK occurs only after durable output or DLQ handoff.
- Failure in one sink branch does not lose the output of the branch that succeeded.

### End-to-End Scenarios

| Scenario | Expected Outcome |
|---|---|
| Valid order | Persisted and aggregated exactly once |
| Negative order amount | Rejected/DLQ per contract, not added to revenue |
| Customer service timeout | Bounded retry; no early ACK |
| Non-existent customer | Handled per business policy |
| Redelivered event | No duplicate order or revenue |
| One sink fails after the other commits | Safe retry, no double-counting |
| Late-arriving event | Updates business date per late-data policy |
| Source restart | Resumes from consistent checkpoint/offset |
| Queue full | Backpressure or pause source, no lost records |

### Invariants

- Every valid event has a stable business identity.
- Invalid records must not enter valid aggregates.
- Total revenue equals the sum of amounts of committed orders for the same key/date.
- An event ID contributes only once according to the contract.
- No ACK before a durable outcome exists.
- State and source position recover consistently after a restart.
- Output branches adhere to declared schemas and update semantics.

## 12. Estimating Capacity and Bottlenecks

Graph design requires accounting for both input rates and the capacity of each operator.

Example:

~~~text
Source:          10,000 events/s
Validation:      30,000 events/s
Customer lookup:  4,000 events/s
Order sink:      12,000 events/s
Sales sink:      15,000 events/s
~~~

Customer lookup is the slowest stage. Without concurrency limits and bounded buffering, the queue before enrichment will grow continuously.

### Little's Law

In a stable system:

\[
L = \lambda W
\]

Where:

- L is the average number of items in the system.
- λ is the average throughput (items/second).
- W is the average time an item spends in the system.

If the pipeline receives 4,000 events/second and average processing time is 0.25 seconds, the average number of events being processed or waiting is about 1,000. This is an estimate for sizing concurrency/buffers, not a hard queue limit to configure blindly.

### Backpressure and Bounded Capacity

Set limits for:

- Pending events per stage.
- Concurrent enrichment requests.
- In-flight batches and total bytes.
- Retry queues and DLQ handoff buffers.
- State size per key/window.

When downstream is slow, the source needs to slow down or pause. Do not use unbounded queues to hide downstream capacity being lower than input rate.

### Separating Resources by Workload Type

CPU-bound transformations and I/O-bound enrichments have different characteristics. Separate executors or separate concurrency limits can be used so waiting on I/O does not exhaust CPU workers. However, too many pools cause context switching, hard observability, and difficult shutdowns; start with the minimum number of pools corresponding to genuinely different resource types.

## 13. Graph Observability and Operations

Name stages using business terminology so operators understand the flow:

~~~text
orders.decode
orders.validate
orders.normalize
orders.enrich_customer
orders.persist
sales.aggregate_daily
sales.publish
orders.dead_letter
~~~

Core metrics:

| Metric | Purpose |
|---|---|
| source_records_total | Number of records received from source |
| stage_input_total / stage_output_total | Count records entering/leaving each stage |
| stage_duration_seconds | Measure latency per operator |
| edge_queue_depth | Detect backlogs |
| in_flight_records | Number of records currently being processed |
| retry_attempts_total | Track retries |
| dlq_records_total | Track failed records |
| sink_commit_total | Number of output commits |
| duplicate_events_total | Detect deduplication |
| checkpoint_duration_seconds | Track state recovery |

Traces should carry the event ID or correlation ID across stages. Do not put customer IDs or sensitive payloads into high-cardinality metric labels.

### Data Lineage

For each output, it should be possible to trace:

- Source topic/file/table and source position.
- Schema version.
- Operators/versions that processed it.
- Transformation/configuration version.
- Output key and commit reference.

Lineage helps explain why a result was produced and supports replay/rebuilds when business rules change.

## 14. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Starting from a framework instead of requirements | Graph has many nodes but fails business needs | Write acceptance criteria first |
| Source lacks event identity | Cannot deduplicate reliably | Define a stable event ID |
| Unversioned schemas | Incompatible producer/consumer changes | Data contracts and schema evolution |
| Mixing validation with I/O | Difficult to classify errors and test | Separate pure transformations from effects |
| One operator doing too much | Hard to observe, retry, and change | Split responsibilities across operators |
| Failing to define output semantics | Snapshots interpreted as deltas or vice versa | Append/upsert/retract contracts |
| ACKing before sink commit | Potential event loss | ACK after durable outcome |
| Multiple branches without idempotency | Retries cause duplicate side effects | Event ID, transaction, or outbox |
| Unbounded queues | Growing memory and prolonged latency | Bounded buffers and backpressure |
| Failing to define time/key | Aggregates grouped or dated incorrectly | Explicit key/time contracts |
| No error path | Failed records are lost or block the pipeline | Retry, reject, and DLQ policies |
| Not measuring stages | Hard to locate bottlenecks | Metrics, tracing, and queue depth |

## 15. Practice Exercises

### Exercise 1 — Breaking Requirements into a Graph

Requirement: receive device telemetry, filter out invalid samples, convert temperature units, enrich with device location, compute 5-minute average temperatures, and alert when exceeding a threshold. List the source, schema fields, operators, state, outputs, and error paths.

### Exercise 2 — Writing a Source Contract

Design a schema for an order event containing event ID, entity key, amount, currency, event time, and schema version. Specify delivery semantics, partition key, retention, and replay policy.

### Exercise 3 — Designing Fan-out

After enrichment, an event needs to write to an order database, update a sales aggregate, and send a notification. Which branches must succeed before ACK? Design idempotency for each sink and explain what happens when notifications are retried.

### Exercise 4 — Fan-in and Enrichment

An order needs to combine a customer profile and an exchange rate. Both lookups can run in parallel. Draw the fan-out/fan-in graph and specify a shared deadline, missing-side errors, and reference data versioning.

### Exercise 5 — Backpressure

The source emits 8,000 events/second; enrichment processes 3,000 events/second. Calculate the backlog growth per second if unbounded. Propose queue capacity, concurrency limit, and source pause behavior.

### Exercise 6 — Output Semantics

Daily aggregates can be written as append deltas or upsert snapshots. Write the key/value for both approaches and describe how to avoid double-counting when the same event is retried.

### Exercise 7 — CompletableFuture

Extend the Java example to add an exchange rate lookup running in parallel with the customer lookup, then combine them into `EnrichedOrder`. Describe how to handle one lookup timing out and the overall deadline expiring.

### Exercise 8 — End-to-End Correctness

Design a test for the case where the order sink commits successfully but the daily sales sink times out. After a restart, how do you ensure the order is not duplicated and revenue is not double-counted?

### Pre-Implementation Checklist for Dataflow Programs

- Are business requirements and acceptance criteria verifiable?
- Are source, schema, event ID, key, timestamp, and delivery semantics clear?
- Does each transformation have an input/output contract and single responsibility?
- Does the graph show success paths, error paths, fan-out, and fan-in?
- Does each output have a key, schema, append/upsert/retract semantics, and retention?
- Are state ownership, windows, timezones, and late-data policies clear?
- Do edges have capacity, ordering, partitioning, and backpressure policies?
- Are retry, DLQ, idempotency, checkpoint, and ACK boundaries agreed upon?
- Have throughput, latency, concurrency, and buffers been estimated?
- Do metrics, tracing, lineage, and end-to-end tests cover the acceptance criteria?

Dataflow design is the process of turning requirements into an executable data contract: defining sources and identity, describing each transformation, connecting operators into a graph, and defining outputs and completion conditions. When keys, time, ordering, state, errors, and backpressure are decided alongside the graph, the program both meets business needs and provides a solid foundation for implementation, testing, and stable operations.
