# Designing Subgraphs with Explicit Port Contracts

A large dataflow program is typically divided into multiple parts: reading and normalizing data, business validation, enrichment, computation, persistence, or event emission. Connecting every operator directly into a single flat graph leaks internal structure to callers; a small change in one branch can force updates across many other parts.

A **subgraph** encapsulates a group of operators into a bounded unit. Callers interact with the subgraph through **input ports** and **output ports**. A subgraph can be replaced or reused as long as its ports and contracts remain compatible.

This lesson belongs to the **Program Design** chapter of the **DATAFLOW_PROGRAMMING** module. It covers defining subgraph boundaries, designing typed ports, specifying schemas/versions, cardinality, time/order/delivery semantics, error handling, backpressure, ownership, and lifecycle. We also cover contract verification when composing graphs, boundary adapters, versioning, and a Java 17 example packaging order validation into a subgraph with explicit input/output contracts.

## 1. Subgraphs as Structural Units of Dataflow Programs

A graph represents processing nodes and data-transfer edges. A subgraph is a connected portion or a deliberately chosen group of nodes providing a specific capability.

Example order processing flow:

~~~mermaid
flowchart LR
    S["Order source"] --> V["Validate"]
    V --> N["Normalize"]
    N --> P["Enrich product"]
    P --> R["Risk check"]
    R --> A["Aggregate result"]
    A --> O["Output"]
~~~

The Validate, Normalize, Enrich, and Risk nodes can be packaged into one subgraph:

~~~mermaid
flowchart LR
    I["Input port: Order"] --> SG["Order validation and enrichment"]
    SG --> O["Output port: ValidatedOrder"]
    SG --> E["Error port: RejectedOrder"]
~~~

The caller only needs to know:
- What kind of data the subgraph accepts.
- What kinds of outputs the subgraph can emit.
- How many outputs may be emitted per input.
- Which timestamp, key, and ordering semantics the outputs carry.
- Whether errors are emitted through a port or fail the task.
- How the subgraph handles demand/backpressure and cancellation.

The caller does not need to know how many operators the subgraph uses or how many workers it runs on. That is an important encapsulation boundary.

### 1.1. A Subgraph Is Not Just a Named Group of Nodes

A group of nodes only truly becomes a composable component when it has:
- Stable input/output ports.
- Data contracts for each port.
- Ownership and lifecycle rules.
- Error and cancellation semantics.
- Validated configuration.
- Observability and identity.
- Compatibility rules for changes.

If you merely name a piece of a graph while callers still depend on internal nodes, you have not created a sustainable abstraction.

## 2. Choosing Subgraph Boundaries

Boundaries should reflect a meaningful responsibility in the system, such as:
- Validating and normalizing events.
- Enriching data from a reference stream.
- Computing aggregates by key/window.
- Classifying and routing messages.
- Executing a workflow step.
- Encapsulating an adapter to an external system.

Too small a subgraph fragments the graph into tiny components with hard-to-manage contracts. Too large a subgraph makes independent reuse, testing, and modification difficult.

### 2.1. Signs to Extract a Subgraph

Consider extracting when:
- A group of operators has a clear business purpose.
- The same logic is used across multiple graphs.
- A group of operators has its own state or lifecycle.
- A group can be scaled or deployed independently.
- Callers only need a few stable inputs/outputs.
- Errors or retry policies need isolation.
- The group can be tested as a unit.

### 2.2. Signs Not to Extract Yet

Do not extract yet if:
- The group performs a single trivial transformation with no reuse value.
- The boundary adds unnecessary serialization/network hops.
- The contract would have to expose too many internal details.
- Both sides tightly share the same state and ownership cannot be cleanly separated.
- The component only adds a wrapper layer without benefit.

A logical boundary does not have to be a process boundary. A subgraph can be inlined within the same runtime, run as a task group, or be deployed as a separate service. Choose the deployment topology after defining semantics and operational requirements.

## 3. Input Ports and Output Ports

Each port is an interface point between the subgraph and the outer graph.

An input port describes:
- Name and identifier.
- Data type or schema.
- Cardinality: one or multiple input streams.
- Required/optional.
- Key and partitioning.
- Timestamp/time domain.
- Delivery and ordering.
- Demand/backpressure.
- Validation and error behavior.

An output port describes:
- Emitted data type/schema.
- Cardinality and fan-out.
- Whether it emits zero, one, or many outputs per input.
- Ordering and timestamp propagation.
- Delivery guarantee.
- Error channel or terminal failure.
- Completion and cancellation semantics.

~~~mermaid
flowchart TB
    subgraph G["Caller graph"]
      U["Upstream operator"]
      D["Downstream operator"]
    end
    subgraph SG["Subgraph: OrderRisk"]
      IP(("orders: InputPort")) --> V["Validate"]
      V --> R["Risk score"]
      R --> OP(("approved: OutputPort"))
      V --> EP(("rejected: ErrorPort"))
    end
    U --> IP
    OP --> D
~~~

Port names should reflect the data's role, such as `orders`, `referenceData`, `approvedOrders`, `rejectedOrders`. Names like `input1` or `output2` are suitable only for internal graph builders or generated code.

## 4. Port Data Contracts

Ports must describe data clearly enough so callers and subgraphs interpret it identically.

A contract may include:

| Property | Question to Answer |
| --- | --- |
| Type/schema | What fields and types does the record have? |
| Required fields | Which fields are mandatory, which are nullable? |
| Schema version | How are adding/removing/changing fields managed? |
| Key | By which field is the record identified or partitioned? |
| Timestamp | Is the timestamp event time or processing time? |
| Units | What unit do numeric values use? |
| Encoding | Is data passed as objects, bytes, or schema-encoded? |
| Null semantics | Do null, missing, and default differ? |
| Validation | Are invalid records rejected, quarantined, or fatal? |

Beyond schema, port metadata also needs to clarify two structural concepts: `required` indicates whether the port must be wired when building the graph or may be left unconnected; `cardinality` indicates how many records/streams are accepted or emitted under the contract. A required-to-connect output port can still emit zero records in a single run if its cardinality allows.

For example, `Order` has `orderId`, `customerId`, `amountMinor`, `currency`, and `eventTime`. The contract must specify that `amountMinor` is in the smallest currency unit (e.g., cents), not an arbitrary decimal amount. Otherwise, two graphs might both accept a `long` type yet interpret it differently.

### 4.1. Distinguishing Missing, Null, and Default

These three states can carry different meanings:
- Field does not appear in the schema/message.
- Field is present with a null value.
- Field is populated with a default.

When schema versions change, specify how older consumers handle new fields. Do not automatically treat missing as null or 0 if doing so alters business meaning.

### 4.2. Schema Evolution

Common compatibility rules:
- Adding an optional field with a default: usually backward compatible if older readers ignore unknown fields.
- Adding a required field: usually breaking if older producers do not provide it.
- Removing a field used by consumers: breaking.
- Changing types: safe only when a compatible conversion rule exists.
- Changing units or meaning without changing type: semantically breaking even if the technical schema is unchanged.

Schema registries or contract tests can verify structure, but they do not automatically catch every change in business meaning.

## 5. Cardinality and Fan-In/Fan-Out

Ports must specify the quantitative relationship between inputs and outputs.

An operator may produce:
- 1 input → 0..1 output: filter.
- 1 input → 1 output: map.
- 1 input → 0..N outputs: flatMap/split.
- N inputs → 1 output: join/aggregate.
- N inputs → N outputs: routing or multiplexing.

| Cardinality | Example | What to Clarify |
| --- | --- | --- |
| One-to-one | Normalize record | Are identity/keys preserved? |
| One-to-zero-or-one | Filter | What condition drops a record? |
| One-to-many | Expand order into order lines | Is there a fan-out limit? |
| Many-to-one | Aggregate | Window/key and completion semantics |
| Many-to-many | Join two streams | Join key, time bounds, state retention |

If a subgraph has unbounded fan-out, a slow downstream can cause uncontrolled buffer growth. Contracts need limits on output count, batch size, or quota-exceeded policies.

## 6. Time, Ordering, and Partition Contracts

Two graphs can exchange the same schema and still be incompatible if they interpret timestamps or ordering differently.

### 6.1. Time Domain

Ports need to specify whether timestamps are:
- **Event time:** when the event occurred in the business domain.
- **Processing time:** when the runtime processes the record.
- **Ingestion time:** when the source received the data.

If an input port receives event time, the subgraph must not silently replace it with processing time. Outputs should specify whether timestamps are preserved, transformed, aggregated, or newly created.

For windowed subgraphs, the contract may require:
- Watermark inputs.
- Allowed lateness.
- Late event policy.
- Window alignment.
- Timer semantics.
- Finalization behavior.

### 6.2. Ordering

Specify the scope at which ordering is guaranteed:
- No ordering guarantee.
- FIFO within an input partition.
- Per-key ordering.
- Global ordering.
- Ordering by sequence/version.

Global ordering is typically expensive and limits parallelism. If the business only needs per-key ordering, declare the key explicitly so the runtime can partition independently.

### 6.3. Partitioning and Key Affinity

A stateful subgraph may require all records with the same key to reach the same state owner. Ports need to declare partition keys and affinity requirements. If upstream partitions by `customerId` while the subgraph holds state by `accountId`, an explicit repartition or mapping is required.

Never assume partitioning is preserved across arbitrary transformations. An operation that changes the key can break locality and require a network shuffle.

## 7. Delivery, Retry, and Error Contracts

Input/output ports must state delivery semantics clearly:
- At-most-once.
- At-least-once.
- Exactly-once within a transaction/checkpoint scope.
- Best-effort if data loss is acceptable.

If an input is at-least-once while the subgraph performs non-idempotent state mutations, duplicates can corrupt results. Contracts must require stable event IDs, sequences, or deduplication behavior.

### 7.1. Error Ports and Terminal Failures

Distinguish two kinds of errors:

- **Data error:** a single record is invalid, but the graph can keep running. Can be emitted to a `rejected`/`deadLetter` port.
- **Execution error:** an operator, resource, or dependency fails such that the subgraph cannot continue. May fail the task/subgraph and require retry/recovery.

Do not route every exception to an error port and continue unconditionally. System failures such as an unavailable state store or corrupted checkpoint may require stopping the task to preserve correctness.

An error port should have a schema containing:
- Original record or reference to the record.
- Error code/category.
- Diagnostic message.
- Operator/stage where the error occurred.
- Attempt count and timestamp.
- Correlation/event ID.

Avoid placing secrets or sensitive payloads into error messages/logs.

### 7.2. Retry Ownership

Contracts must identify who retries:
- Source connector retries reading.
- Operator retries a specific operation.
- Runtime retries the task/subgraph from a checkpoint.
- Caller retries the whole subgraph.

Uncoordinated retries across multiple layers can multiply attempt counts exponentially. Designate one primary retry owner, bound attempts/deadlines, and propagate cancellation when retries are no longer needed.

## 8. Backpressure and Flow-Control Contracts

A subgraph must specify how it reacts when downstream slows down or upstream emits too fast.

Options include:
- Propagating demand/backpressure upstream.
- Using bounded buffers.
- Pausing/resuming the source.
- Throttling by quota.
- Rejecting or dropping according to published policy.
- Spilling to disk if a durability and cleanup contract exists.

~~~mermaid
flowchart LR
    U["Upstream"] -->|Demand/data| I["Input port"]
    I --> P["Subgraph operators"]
    P --> O["Output port"]
    O --> D["Downstream"]
    D -. "Reduced demand" .-> O
    O -. "Backpressure" .-> P
    P -. "Pause/throttle" .-> I
~~~

Contracts should state:
- Buffer capacity in records/bytes.
- Behavior when buffers are full.
- Timeouts and cancellation.
- Whether data can be dropped.
- Whether sources can be paused.
- Whether fairness is guaranteed across multiple input ports.

A subgraph must not advertise backpressure support if it actually dumps all inputs into an unbounded queue.

## 9. Lifecycle and Resource Ownership

When a graph is built, started, stopped, or restored, caller and subgraph must agree on who owns which resources.

Typical lifecycle:
1. **Build:** validate ports, schemas, and configuration.
2. **Prepare:** initialize connections, state handles, and operators.
3. **Start:** begin accepting demand and processing.
4. **Run:** process records/batches.
5. **Checkpoint:** snapshot state and progress.
6. **Stop:** stop accepting input, drain or cancel in-flight work.
7. **Close:** release resources.

Specify:
- Who creates and closes connections.
- Whether the subgraph can run multiple instances in parallel.
- Whether state is shared or per-instance.
- Whether restarts preserve stable operator IDs.
- Whether cancellation propagates to sources and child operators.
- How long graceful shutdown waits to drain.
- Which resources are injected by the caller and which are created by the subgraph.

If both the caller and the subgraph close a shared connection, other components can fail. Ownership must be singular or use clear reference counting/managed lifecycles.

## 10. Configuration and Dependency Injection

Configuration is part of the contract. Do not let callers access internal operator fields directly.

Examples of public configuration:
- `maxInFlight`.
- `bufferCapacity`.
- `validationMode`.
- `allowedLateness`.
- `retryPolicy`.
- `parallelism`.
- `outputMode`.

Each field needs:
- Type and default.
- Valid value domain.
- Whether it is changeable at runtime or build-time only.
- Whether it affects semantics or only performance.
- Versioning scheme.

Dependencies such as database clients, schema registries, clocks, or metrics registries should be injected via a factory/context. This makes testing with fake dependencies easier and prevents subgraphs from creating hard-to-manage global connections.

## 11. Composing Subgraphs and Verifying Contracts

The graph builder should validate compatibility before execution.

~~~mermaid
flowchart TD
    A["Caller output port"] --> B{"Type/schema compatible?"}
    B -->|No| X["Build error or explicit adapter"]
    B -->|Yes| C{"Time/key/order compatible?"}
    C -->|No| Y["Require transform/repartition"]
    C -->|Yes| D{"Delivery/backpressure compatible?"}
    D -->|No| Z["Require adapter/policy"]
    D -->|Yes| E["Connect ports"]
~~~

Basic checks:
1. Data types and schemas are compatible.
2. Required fields are provided.
3. Units, null semantics, and versions are compatible.
4. Cardinality matches downstream expectations.
5. Timestamps/time domains are not lost.
6. Partition keys and ordering meet requirements.
7. Delivery guarantees are no weaker than what consumers require.
8. Backpressure and buffer limits are compatible.
9. Error ports are connected or have handling policies.
10. Lifecycle and resource ownership do not conflict.

Build-time validation surfaces configuration errors before a job runs, rather than failing only when the first record arrives.

## 12. Adapters at Boundaries

If two ports are not directly compatible, use an explicit adapter rather than silently casting or dropping metadata.

Examples:
- Schema adapter: rename fields, add defaults, checked casts.
- Time adapter: convert timezones or attach timestamps from a defined source.
- Key adapter: change partition keys and perform repartitioning.
- Delivery adapter: add inbox/dedup or transactional sink.
- Rate adapter: buffer/throttle to match demand.
- Error adapter: convert exceptions/data errors into schema-compliant error records.

Adapters have their own costs and semantics. Represent them in the graph plan so latency, bytes, retries, and state are observable. Do not hide a network shuffle or large durable queue inside a small unmonitored adapter.

## 13. Subgraph Composition and Reuse

A subgraph can be used in several ways:
- Inlined inside a caller graph.
- Instantiated multiple times with different configurations.
- Used as a template/factory.
- Deployed as a remote stage if a process boundary is needed.
- Nested inside another subgraph.

To reuse safely:
- Keep port names and semantics stable.
- Do not let outputs depend on undeclared internal ordering.
- Do not share mutable state across instances unless allowed by the contract.
- Keep state/operator identifiers stable across restores.
- Allow different configs without unexpected schema changes.
- Separate public interfaces from internal node IDs.

Composition does not mean every subgraph should run remotely. If a subgraph is a cheap group of operators exchanging millions of records, inlining is often more efficient. Remote deployment suits cases needing isolation, independent scaling, release decoupling, or resource boundaries.

## 14. Subgraph Versioning and Compatibility

A subgraph has at least two kinds of versions:
- **Contract version:** schemas and semantics of input/output ports.
- **Implementation version:** internal code/operator graph.

Implementation can change without changing the contract as long as observable behavior remains compatible. Conversely, changing currency units or ordering guarantees is a contract change even if code/API signatures stay the same.

### 14.1. Compatible Changes

Typically compatible if:
- Adding an optional output that older callers ignore.
- Adding an optional input with a default.
- Optimizing the internal graph while preserving outputs and error semantics.
- Swapping physical operators while maintaining ordering/delivery contracts.

### 14.2. Breaking Changes

Likely breaking if:
- Changing types or units.
- Deleting/renaming required fields.
- Changing event time to processing time.
- Weakening ordering guarantees.
- Changing one-to-one to one-to-many when callers do not handle multiplicity.
- Turning errors into silent drops.
- Replacing at-least-once with at-most-once.
- Changing partition keys or state identity such that restores break.

Use expand-migrate-contract:
1. Expand schema so old and new readers can both read it.
2. Deploy consumers supporting the new schema.
3. Switch producers.
4. Monitor and migrate state.
5. After the compatibility period, drop old fields in the next contract version.

## 15. Observing and Testing Subgraphs

Each instance should have identifiers to trace data across boundaries:
- `subgraphId`.
- `instanceId`.
- `contractVersion`.
- `graphVersion`.
- `inputPort`/`outputPort`.
- `operatorId`.
- `partitionKey` or partition ID.
- `eventId`/correlation ID.

Useful metrics:
- Records/bytes entering and leaving each port.
- Input/output rates.
- Buffer occupancy.
- Backpressure duration.
- Queue wait and processing latency.
- Rejected/error records.
- Retry and duplicate counts.
- Checkpoint/restore duration.
- Active instances and resource usage.

### 15.1. Contract Tests

Test each subgraph independently:
- Valid inputs produce expected outputs.
- Missing/null fields and old schema versions.
- Zero/one/many cardinality.
- Ordering and timestamp propagation.
- Late events and watermark behavior.
- Backpressure when downstream slows down.
- Cancellation and graceful shutdown.
- Retries after transient failures.
- State restore after checkpoints.
- Error ports and terminal failures.
- Multiple concurrent instances do not unintentionally share state.

In addition to unit tests, run integration tests wiring subgraphs with real sources/sinks or adapters. A contract might pass in a fake runtime yet fail when actual connectors do not support expected demand, ordering, or transactions.

## 16. Java 17: Order Processing Subgraph with Typed Ports

The example below illustrates a subgraph with:
- An input port receiving `Order`.
- An output port emitting `ValidatedOrder`.
- An error port emitting `RejectedOrder`.
- Contracts declaring schema versions, cardinality, and delivery semantics.
- A factory creating the subgraph from injected dependencies.

The example uses interfaces to illustrate boundaries. A real runtime graph builder connects ports to operator implementations and checks contracts before starting.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public final class OrderValidationSubgraph {
    public record Order(
        String eventId,
        String orderId,
        String customerId,
        long amountMinor,
        String currency,
        Instant eventTime
    ) {}

    public record ValidatedOrder(
        String eventId,
        String orderId,
        String customerId,
        long amountMinor,
        String currency,
        Instant eventTime,
        int schemaVersion
    ) {}

    public record RejectedOrder(
        String eventId,
        String orderId,
        String errorCode,
        String reason,
        Instant rejectedAt
    ) {}

    public enum Delivery {
        AT_MOST_ONCE,
        AT_LEAST_ONCE,
        EXACTLY_ONCE_WITHIN_CHECKPOINT
    }

    public enum Cardinality {
        ZERO_OR_ONE,
        ONE,
        ZERO_OR_MANY,
        ONE_OR_MANY
    }

    public record PortContract<T>(
        String name,
        Class<T> type,
        int schemaVersion,
        boolean required,
        Cardinality cardinality,
        Delivery delivery
    ) {
        public PortContract {
            Objects.requireNonNull(name);
            Objects.requireNonNull(type);
            Objects.requireNonNull(cardinality);
            Objects.requireNonNull(delivery);

            if (name.isBlank() || schemaVersion < 1) {
                throw new IllegalArgumentException("Invalid port contract");
            }
        }
    }

    public record InputPort<T>(PortContract<T> contract) {}
    public record OutputPort<T>(PortContract<T> contract) {}

    public record Ports(
        InputPort<Order> orders,
        OutputPort<ValidatedOrder> validated,
        OutputPort<RejectedOrder> rejected
    ) {}

    public record Config(
        long maximumAmountMinor,
        boolean rejectUnknownCurrency
    ) {
        public Config {
            if (maximumAmountMinor < 0) {
                throw new IllegalArgumentException(
                    "maximumAmountMinor must be non-negative"
                );
            }
        }
    }

    public interface CurrencyPolicy {
        boolean isSupported(String currency);
    }

    public interface Sink<T> {
        void emit(T value) throws Exception;
    }

    public interface ErrorSink<T> {
        void emit(T error) throws Exception;
    }

    public interface Subgraph {
        Ports ports();

        void onOrder(
            Order order,
            Sink<ValidatedOrder> validated,
            ErrorSink<RejectedOrder> rejected
        ) throws Exception;
    }

    public static Subgraph create(
            Config config,
            CurrencyPolicy currencyPolicy,
            Clock clock) {
        Objects.requireNonNull(config);
        Objects.requireNonNull(currencyPolicy);
        Objects.requireNonNull(clock);

        Ports ports = new Ports(
            new InputPort<>(new PortContract<>(
                "orders",
                Order.class,
                1,
                true,
                Cardinality.ONE_OR_MANY,
                Delivery.AT_LEAST_ONCE
            )),
            new OutputPort<>(new PortContract<>(
                "validated",
                ValidatedOrder.class,
                1,
                true,
                Cardinality.ZERO_OR_ONE,
                Delivery.AT_LEAST_ONCE
            )),
            new OutputPort<>(new PortContract<>(
                "rejected",
                RejectedOrder.class,
                1,
                true,
                Cardinality.ZERO_OR_ONE,
                Delivery.AT_LEAST_ONCE
            ))
        );

        return new Subgraph() {
            @Override
            public Ports ports() {
                return ports;
            }

            @Override
            public void onOrder(
                    Order order,
                    Sink<ValidatedOrder> validated,
                    ErrorSink<RejectedOrder> rejected) throws Exception {
                Objects.requireNonNull(order);

                String error = validate(order, config, currencyPolicy);
                if (error != null) {
                    rejected.emit(new RejectedOrder(
                        order.eventId(),
                        order.orderId(),
                        "ORDER_REJECTED",
                        error,
                        clock.instant()
                    ));
                    return;
                }

                validated.emit(new ValidatedOrder(
                    order.eventId(),
                    order.orderId(),
                    order.customerId(),
                    order.amountMinor(),
                    order.currency(),
                    order.eventTime(),
                    1
                ));
            }
        };
    }

    private static String validate(
            Order order,
            Config config,
            CurrencyPolicy currencyPolicy) {
        if (order.eventId() == null || order.eventId().isBlank()) {
            return "eventId is required and must remain stable across retries";
        }
        if (order.orderId() == null || order.orderId().isBlank()) {
            return "orderId is required";
        }
        if (order.customerId() == null || order.customerId().isBlank()) {
            return "customerId is required";
        }
        if (order.amountMinor() <= 0
                || order.amountMinor() > config.maximumAmountMinor()) {
            return "amountMinor is outside the accepted range";
        }
        if (order.currency() == null || order.currency().isBlank()) {
            return "currency is required";
        }
        if (config.rejectUnknownCurrency()
                && !currencyPolicy.isSupported(order.currency())) {
            return "currency is not supported";
        }
        if (order.eventTime() == null) {
            return "eventTime is required";
        }
        return null;
    }

    public static void main(String[] args) throws Exception {
        Config config = new Config(5_000_000, true);
        CurrencyPolicy currencyPolicy =
            currency -> List.of("USD", "EUR", "VND").contains(currency);

        Subgraph subgraph = create(
            config, currencyPolicy, Clock.systemUTC()
        );

        Order order = new Order(
            "event-42",
            "order-42",
            "customer-7",
            250_000,
            "VND",
            Instant.parse("2026-12-06T03:00:00Z")
        );

        subgraph.onOrder(
            order,
            value -> System.out.println("validated=" + value),
            error -> System.out.println("rejected=" + error)
        );
    }
}
~~~

### 16.1. Reading the Contract in the Example

`orders` receives one or more `Order` records and declares at-least-once delivery. `eventId` is preserved across retries/redeliveries and forwarded to both outputs so downstream can deduplicate by logical event.

Both `validated` and `rejected` are zero-or-one outputs per input: a valid order produces one validated record; an invalid order produces one rejected record. In this design, a single input never emits to both outputs simultaneously.

In `PortContract`, `required=true` means the graph builder must connect the port when constructing the graph; it does not mean every invocation must receive or emit a record. `ONE_OR_MANY` on the input describes that the stream can carry multiple orders over a run's lifetime, whereas `ZERO_OR_ONE` on each output describes how many records processing a single order can emit.

`schemaVersion=1` indicates the port's contract version. Implementations can change internal validation logic as long as the semantics of this version hold. If `amountMinor` changes units or `eventTime` changes time domain, a new contract version or explicit adapter/migration is required.

### 16.2. Production Additions Needed

- `Clock` is injected for deterministic testing and to separate event time from rejection processing time.
- Exactly-once delivery requires real state/checkpoint or sink protocols; the enum only describes the contract and does not provide the guarantee by itself.
- Port contracts also need key, partitioning, ordering, backpressure, and error metadata.
- Synchronous `onOrder` only illustrates the API; actual runtimes can use Publisher/Subscriber or async channels.
- Validation errors are emitted to the error port; infrastructure failures must propagate as task failures.
- The runtime graph builder needs to verify schema compatibility and wire ports before starting.

## 17. Pre-Release Subgraph Design Checklist

Before publishing a subgraph for other graphs to use, answer:

1. What responsibility does the subgraph handle and where are its boundaries?
2. Do input/output port names reflect the roles of the data?
3. Are schemas, required fields, nulls, units, and versions explicit?
4. What are the cardinality and maximum fan-out?
5. Which key, partitioning, timestamp, and ordering guarantees are preserved?
6. Who owns delivery semantics and retries?
7. Which port carries data errors; what do execution errors do?
8. Are buffers bounded and how does backpressure behave?
9. Who owns connections, state, timers, and resources?
10. How are start/stop/checkpoint/restore coordinated?
11. Can callers swap implementations without knowing internal node IDs?
12. Are contract tests and explain/metrics in place?

If a question cannot be answered, document the unspecified part of the contract before allowing any graph to depend on it.

## 18. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Exposing internal node IDs as API | Callers depend on implementation structure | Expose only stable ports |
| Ports declaring only Java types | Unknown units, time, ordering, and delivery | Add data/runtime contracts |
| Failing to declare cardinality | Downstream does not know it may receive zero/many outputs | Document output count/fan-out |
| Sharing mutable state across instances | Races and data leakage | Clear ownership and state scopes |
| Swallowing all exceptions as error records | Infrastructure failures are masked | Distinguish data errors from execution errors |
| Unbounded retries at multiple layers | Retry amplification | Designate retry owner and deadline |
| Unbounded buffers | Uncontrolled memory growth | Bounded buffers and backpressure |
| Silently replacing event time with processing time | Broken windows and lateness | Declare time domains explicitly |
| Changing types while keeping contract version | Consumers misread data | Version schemas/semantics |
| Deploying every component as a remote subgraph | Extra serialization and network cost | Choose inline vs. remote by isolation/scale needs |
| Caller closes resource that subgraph also closes | Lifecycle errors | Define singular ownership |
| Unit testing only internal operators | Port wiring can still violate contracts | Contract and integration tests |

## 19. Self-Practice Exercises

**Exercise 1 — Choosing Boundaries.**

A graph has parse, validate, enrich customer, compute risk, and database write steps. Which group should be packaged as a subgraph? State the input/output contracts.

*Hint:* You can package validate + enrich + risk as `CustomerRiskAssessment`, accepting `Order` and emitting `ApprovedOrder` or `RejectedOrder`. Clearly document reference data dependencies and error policies.

**Exercise 2 — Cardinality.**

An input order is expanded into multiple order lines. What cardinality should the output port declare?

*Hint:* Zero-or-many or one-or-many depending on whether empty orders are valid.

**Exercise 3 — Required Fields.**

A subgraph only returns `customerId` and `riskLevel`, but it needs `eventTime` to assign windows. Can `eventTime` be omitted from the input contract?

*Hint:* No. Fields needed for internal semantics must still be in the input contract, even if they do not appear in the output.

**Exercise 4 — Delivery Mismatch.**

An input port is at-least-once, but the downstream sink only accepts non-idempotent additive updates. What is the risk and what adapter can solve it?

*Hint:* Duplicate deliveries can add twice; add stable event IDs/inbox deduplication or switch the sink to sequence-based upserts.

**Exercise 5 — Backpressure.**

A subgraph receives two input streams, one ten times faster than the other. What should the contract specify?

*Hint:* Per-port buffer quotas, fairness, pause/throttle behavior, join retention, and behavior when buffers fill.

**Exercise 6 — Schema Evolution.**

Caller v1 does not know about a new `riskReason` field. When is adding this field compatible?

*Hint:* If it is optional, has a default/readers ignore unknown fields, and old semantics remain unchanged. If it is required or alters meaning, a new version/migration is needed.

**Exercise 7 — Lifecycle.**

The caller injects a shared database client into two subgraph instances. Who is allowed to close the client?

*Hint:* The caller/container owns the shared client; the subgraphs only use it. If a subgraph creates its own private client, it is responsible for closing it.

**Exercise 8 — Inline vs. Remote.**

A subgraph consists of three lightweight map steps exchanging millions of records per second. Should it be deployed as a separate service?

*Hint:* Usually inline is much more efficient because remote boundaries add serialization, network, and operational costs; separate only when isolation or independent scaling/release is required.

## Conclusion

Subgraphs are the unit of encapsulation for a portion of a dataflow graph so that it can be composed, tested, replaced, and reused. Their boundaries are defined by input/output ports along with contracts covering schemas, required fields, cardinality, keys, time, ordering, delivery, errors, backpressure, and lifecycle.

Specifying only a data type on a port is not enough. Callers and subgraphs must also agree on how timestamps, ordering, retries, ownership, and resources are interpreted. Graph builders should verify compatibility before starting; explicit adapters must be placed whenever schemas, keys, time, or delivery semantics need translation. When contracts are stable and implementations are properly encapsulated, subgraph internals can evolve without forcing callers to know the internal operator structure.
