# Reusing Transformations Without Hiding Dependencies

In a dataflow program, the same transformation is often needed across multiple pipelines: normalizing identifiers, validating data, applying pricing rules, enriching events, or converting schemas. Reuse reduces code duplication and keeps behavior consistent. However, a transformation is only easy to reuse and test when readers can see which data, configuration, services, and state it requires.

A function that appears to accept only a single record yet reads global configuration, fetches system time, calls a service locator, or accesses a mutable singleton has dependencies absent from its signature. Hidden dependencies make outcomes unpredictable, force unit tests to stand up heavy environments, and obscure the dataflow graph.

The design principle of this lesson is: **reuse transformation definitions, declare dependencies where the graph is constructed, and make state/side-effect boundaries explicit**. Pure processing should accept explicit inputs and config; external services should be injected via interfaces; stateful operators need clear lifecycles and ownership scopes.

This lesson belongs to the **Program Design** chapter of the **DATAFLOW_PROGRAMMING** module, focusing on designing pipelines, composing flows, and expressing dependencies in graphs that are readable, testable, and operable.

## 1. Reusing Transformations in Dataflow

A transformation takes data from one or more inputs, applies rules, and emits outputs. Example:

```mermaid
flowchart LR
    A["Raw event"] --> N["Normalize"]
    N --> V["Validate"]
    V --> E["Enrich"]
    E --> P["Project output"]
```

A group of transformations can be used across multiple graphs:

- The order pipeline runs normalize and validate before writing to a database;
- The analytics pipeline runs normalize and project before computing aggregates;
- A sync pipeline applies the same normalization rules when forwarding data to another system.

Proper reuse keeps business rules consistent across pipelines. Still, three concepts must be distinguished:

| Concept | Meaning | Example |
| --- | --- | --- |
| Transformation definition | Logic definition and input/output contract | Function normalizing `customerId` |
| Operator instance | One deployment of a transformation in a graph/runtime | Normalize task running on partition 3 |
| Operator state | Mutable data retained across events | Counters, window buffers, dedup sets |

You can share definitions or factories to create multiple operator instances. Never share the same mutable instance across multiple workers by default.

### Reusing Code Does Not Mean Reusing State

A pure function can be called anywhere because it holds no state and identical inputs yield identical outputs. A stateful operator can reuse its algorithm, but needs separate state instances per key group, partition, or task according to runtime semantics.

For instance, logic summing per customer can be defined once. Each task owns the sum state for the customers assigned to it. If all tasks write into a single global map, isolation and recoverability break.

## 2. What Are the Dependencies of a Transformation?

A transformation may need several kinds of inputs beyond the primary record:

| Dependency Type | Example | How to Make Explicit |
| --- | --- | --- |
| Input contract | Event schema, key, timestamp | Data types, schemas, and validation |
| Configuration | Currency, thresholds, rule versions | Immutable config objects |
| Reference data | Product catalog, exchange rates | Input stream/table or provider interface |
| External service | Customer API, fraud service | Injected interfaces |
| Execution context | Executors, schedulers, tracing | Explicit parameters or declared dependencies |
| Time/randomness | Clocks, random generators | Inject `Clock`/`Random` when control is needed |
| Stateful data | Windows, dedup sets, aggregates | Explicit state descriptors and lifecycles |
| Side-effect destinations | Databases, message brokers, files | Dedicated sinks/ports |

Not every dependency needs to be passed on every event. Configuration and services are typically supplied when building the graph or instantiating the operator. What matters is that dependencies appear in the operator creation contract and can be swapped in tests.

### Checklist Question

When reading a transformation's signature, ask:

1. What data determines the output?
2. What configuration alters the result?
3. Does it access external services, clocks, randomness, or the environment?
4. Does it hold mutable state? Who owns and recovers that state?
5. Does it write data or emit messages?
6. Where are dependencies created and what are their lifecycles?

If you cannot answer from the API or graph definition, dependencies are likely hidden.

## 3. Pure Functions as Great Units of Reuse

A pure transformation depends only on its inputs and explicit parameters; it modifies no external state and causes no observable side effects.

It can be expressed as:

\[
f : (Input, Config) \rightarrow Output
\]

Given the same input and config, the function yields the same output. Example:

```java
record RawCustomer(String id, String name) {}
record Customer(String id, String normalizedName) {}

final class CustomerTransforms {
    static Customer normalize(RawCustomer raw) {
        String id = raw.id().trim().toUpperCase(java.util.Locale.ROOT);
        String name = raw.name().trim().replaceAll("\\s+", " ");
        return new Customer(id, name);
    }
}
```

`normalize` reads no environment variables, makes no network calls, and does not mutate the raw record. It can be called from multiple graphs, tested with concrete inputs/outputs, and executed in parallel as long as inputs are not mutated elsewhere.

### Referential Transparency

A pure expression can be replaced by its value without altering observable behavior. For example, if `normalize(raw)` always yields the same output, runtimes or tests can precompute or reuse results under identical conditions.

This supports:

- Unit tests without mocking services;
- Understandable composition;
- Safer parallel execution;
- Deterministic replays;
- Caching/memoization when keys and configs are fully accounted for.

### Watch Out for Mutable Inputs

A function that does not write to object fields can still be impure if it returns mutable references or callers mutate objects afterward. Use immutable records/value objects or copy data at boundaries when needed to protect contracts.

The Java snippets in the following sections illustrate individual techniques; place them in appropriate classes/compilation units and provide referenced types. Section 18 provides a complete single-file Java 17 example.

## 4. Composition: Combining Small Transformations into a Pipeline

Instead of one big function doing everything, split into steps with one clear responsibility each. In Java, you can use `Function`, `UnaryOperator`, and `Predicate`:

```java
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.function.UnaryOperator;

record OrderInput(String id, String customerId, long amountCents) {}
record Order(String id, String customerId, long amountCents) {}

UnaryOperator<String> trim = String::trim;
UnaryOperator<String> uppercase =
    value -> value.toUpperCase(java.util.Locale.ROOT);

Function<OrderInput, Order> normalize = input -> new Order(
    trim.andThen(uppercase).apply(input.id()),
    trim.andThen(uppercase).apply(input.customerId()),
    input.amountCents()
);

Predicate<Order> valid = order ->
    !order.id().isBlank()
    && !order.customerId().isBlank()
    && order.amountCents() >= 0;
```

The example uppercasing `customerId` is valid only if the identifier contract is case-insensitive. If IDs are case-sensitive, preserve casing and normalize according to the source data contract.

Small functions can be composed via `compose` or `andThen`:

- `f.andThen(g)` runs `f` first, then `g`;
- `f.compose(g)` runs `g` first, then `f`.

Variable names and input/output types clarify order. Never compose incompatible steps via raw casts or generic objects.

### Composition Must Preserve Business Order

Normalizing before validating can behave differently from validating before normalizing. For instance, a whitespace-only string becomes empty after trimming. Validating before trimming could let invalid records slip through.

```mermaid
flowchart LR
    I["Raw input"] --> N["Normalize"]
    N --> V["Validate"]
    V --> T["Transform"]
    T --> O["Output"]
```

Order is part of semantics, so name and test it as a complete pipeline.

## 5. Explicit and Immutable Configuration

If the same transformation runs in multiple graphs with different thresholds, pass config explicitly rather than reading environment variables on each event:

```java
import java.math.BigDecimal;
import java.util.Objects;

record PricingConfig(
    BigDecimal discountRate,
    long minimumAmountCents,
    String currency
) {
    PricingConfig {
        Objects.requireNonNull(discountRate);
        Objects.requireNonNull(currency);
        if (discountRate.signum() < 0
                || discountRate.compareTo(BigDecimal.ONE) > 0) {
            throw new IllegalArgumentException("discountRate must be in [0, 1]");
        }
        if (minimumAmountCents < 0) {
            throw new IllegalArgumentException("minimumAmountCents must be >= 0");
        }
    }
}
```

Transformations receive config explicitly:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.function.Function;

record PricedOrder(String orderId, long amountCents, String currency) {}

static Function<Order, PricedOrder> pricing(PricingConfig config) {
    return order -> {
        if (order.amountCents() < config.minimumAmountCents()) {
            throw new IllegalArgumentException("amount below configured minimum");
        }
        BigDecimal amount = BigDecimal.valueOf(order.amountCents());
        long discounted = amount
            .multiply(BigDecimal.ONE.subtract(config.discountRate()))
            .setScale(0, RoundingMode.HALF_UP)
            .longValueExact();
        return new PricedOrder(order.id(), discounted, config.currency());
    };
}
```

Immutable configs give each graph a stable rule set. If config must change while a job runs, use a synchronized versioned config/update mechanism; never mutate fields arbitrarily while workers are processing.

### Config Version Is Part of Lineage

When outputs depend on discount rates or rule sets, logs/metrics should identify the config version. When replaying historical data, decide whether to use the original config version or the new version per business rules. Never assume replays should always use current config.

## 6. Inject Services Instead of Hiding Calls Inside Functions

A transformation may need to look up a customer or product. Instead of calling a static client inside a lambda, declare an interface:

```java
import java.util.concurrent.CompletionStage;

record CustomerProfile(String customerId, String tier) {}
record EnrichedOrder(
    String id, String customerId, long amountCents, String tier
) {}

interface CustomerDirectory {
    CompletionStage<CustomerProfile> findById(String customerId);
}
```

Operators receive dependencies via constructors:

```java
import java.util.Objects;
import java.util.concurrent.CompletionStage;

final class CustomerEnricher {
    private final CustomerDirectory directory;

    CustomerEnricher(CustomerDirectory directory) {
        this.directory = Objects.requireNonNull(directory);
    }

    CompletionStage<EnrichedOrder> enrich(Order order) {
        return directory.findById(order.customerId())
            .thenApply(profile -> new EnrichedOrder(
                order.id(),
                order.customerId(),
                order.amountCents(),
                profile.tier()
            ));
    }
}
```

At graph construction, dependencies are wired explicitly:

```java
CustomerDirectory productionDirectory = createCustomerDirectory(clientConfig);
CustomerEnricher enricher = new CustomerEnricher(productionDirectory);
```

In tests, a fake directory returning fixed profiles can be injected. The transformation runs the exact same logic without opening networks or standing up databases.

### Dependency Injection Is Not Service Locator

Dependency injection passes dependencies into operators via constructors/factories/parameters. Service locator lets operators look up dependencies from a global registry at runtime.

The crucial difference is that constructor signatures reveal what the operator needs. When dependencies hide inside a locator, the graph builder cannot easily inspect or substitute them.

## 7. Avoiding Forms of Hidden Dependencies

The following patterns make transformation behavior unpredictable:

| Hidden Pattern | Problem | Alternative |
| --- | --- | --- |
| Static mutable config | Tests and graphs interfere with each other | Immutable config passed at graph creation |
| Singleton service lookup | Dependencies absent from API | Constructor injection via interfaces |
| Reading environment in map | Outputs depend on process environment | Read env at composition root, parse into config |
| Calling system clock directly | Replays and tests hard to reproduce | Inject `Clock` or pass event time |
| Global randomness | Same input is no longer deterministic | Inject `RandomGenerator`/explicit seed |
| `ThreadLocal` context | Context depends on thread scheduling | Pass metadata/context explicitly |
| Closure capturing mutable variables | Behavior shifts after graph creation | Capture immutable snapshots or parameters |
| Calling DB inside normalize | Pure step coupled to I/O | Extract enrich operator and declare service |

### Hidden Dependency Example

```java
// Avoid: config and service are invisible from the signature.
static final CustomerClient CLIENT = GlobalServices.customerClient();

static EnrichedOrder transform(Order order) {
    BigDecimal rate = new BigDecimal(System.getenv("DISCOUNT_RATE"));
    CustomerProfile profile = CLIENT.find(order.customerId());
    return applyRules(order, profile, rate);
}
```

Written this way, tests must swap global services/environment variables or run inside specially configured processes. Replaying the same event in another environment can produce different results.

Move config reading and client instantiation to the composition root; operators take config/services via constructors. Pure logic like `applyRules` can take order, profile, and rate directly.

## 8. Closures and Lambdas: Controlled Capturing

Lambdas are handy for small transformations. However, lambdas can capture variables from enclosing scopes, so distinguish immutable captures from mutable captures.

Capturing an immutable value:

```java
PricingConfig config = loadAndValidateConfig();
Function<Order, PricedOrder> transform = pricing(config);
```

Here `config` is an immutable snapshot fixed when the graph is built.

Capturing a mutable reference:

```java
AtomicReference<PricingConfig> currentConfig = new AtomicReference<>(initialConfig);

Function<Order, PricedOrder> transform =
    order -> priceUsing(order, currentConfig.get());
```

Here transform behavior changes depending on when an event runs. That can be a valid requirement for dynamic configuration, though updates need versioning, consistency policies, and observability. Otherwise two workers processing the same event may use different configs.

### When to Prefer Classes Over Lambdas

Use lambdas when logic is short, has no complex lifecycle, and dependencies are clear from the enclosing scope. Use classes/factories when you need:

- Multiple dependencies;
- Configuration validation;
- Open/close lifecycles;
- State or resources requiring cleanup;
- Metrics, tracing, or retry policies;
- Named APIs for readable graphs.

Operator names like `NormalizeCustomer` or `EnrichOrder` make logs and execution plans far clearer than anonymous lambdas.

## 9. Reusing Definitions While Instantiating with Proper Lifecycles

A transformation factory can share operator creation logic:

```java
interface OperatorFactory<I, O> {
    java.util.function.Function<I, O> create(OperatorConfig config);
}
```

The runtime can call the factory once per task/subtask to create isolated instances. For stateful operators, the factory should initialize state attached to that task's state backend/context.

```mermaid
flowchart TD
    F["Reusable operator factory"] --> A["Create task instance A"]
    F --> B["Create task instance B"]
    A --> SA[("State A")]
    B --> SB[("State B")]
```

Do not share mutable maps/counters across instances unless the design explicitly defines concurrency, consistency, recovery, and ownership for that state.

### Stateless vs. Stateful Reuse

| Type | What Can Be Shared? | What Must Be Preserved? |
| --- | --- | --- |
| Pure stateless function | Function/definition | Inputs not mutated; dependencies/configs immutable |
| Configured stateless operator | Definition or factory; instances depending on thread-safety | Config snapshots and dependency lifecycles |
| Stateful keyed operator | Logic/factory | State isolated by key-group/task and checkpointed |
| External resource operator | Factory/definition | Instances manage clients/resources per lifecycle and connection limits |
| Sink | Sink contract/factory | Transactions, idempotency, and output ownership |

If a stateless object wraps a thread-safe HTTP client, sharing the client by design can be fine. If it holds a non-thread-safe mutable buffer, allocate per-instance or synchronize intentionally. Base decisions on dependency contracts, not class names.

## 10. Stateful Transformations: Reuse Logic, Isolate State

A stateful transformation retains information across multiple events, such as:

- Total revenue per customer;
- Failed login counts over a time window;
- Set of processed event IDs;
- Window buffers for joining two streams;
- Workflow state.

State is an important dependency and must have clear ownership, keys, lifecycles, and checkpoint/restore semantics.

### Separating Update Rules from State Storage

Update rules can be expressed as a pure function:

\[
update : (State, Event, Config) \rightarrow (NewState, Outputs)
\]

The runtime supplies current state and persists new state. This separation lets you reuse the algorithm without forcing multiple tasks to share one mutable map:

```java
record AccountState(long balanceCents, long version) {}
record BalanceEvent(String accountId, long deltaCents) {}
record StateUpdate(AccountState state, boolean accepted) {}

final class BalanceRules {
    static StateUpdate apply(
        AccountState current,
        BalanceEvent event
    ) {
        long nextBalance = Math.addExact(
            current.balanceCents(), event.deltaCents()
        );
        if (nextBalance < 0) {
            return new StateUpdate(current, false);
        }
        return new StateUpdate(
            new AccountState(nextBalance, current.version() + 1),
            true
        );
    }
}
```

This example describes update logic only. The runtime must still guarantee per-key state reads/writes and concurrency semantics; incrementing versions needs overflow policies and an authoritative version source in real systems.

Under concurrent processing, reading state, applying rules, and writing new state must be atomic per key or protected by runtime concurrency mechanisms. Merely extracting update logic into a pure function does not automatically make state backend updates atomic.

### Never Use Static Maps as Keyed State

A static map can outlive tasks, does not checkpoint automatically, and can be mutated concurrently by multiple threads. When workers restart or rescale, state fails to follow key groups cleanly.

Use the runtime's state API or a state store with defined transactions/ownership. Update logic can be shared; state storage and instances must follow task lifecycles.

### Stateful Operators Need Lifecycle Contracts

A stateful operator should clarify:

- State keys and partitioning keys;
- How state is initialized;
- How updates and duplicate events are handled;
- Snapshot/restore;
- TTL and cleanup;
- How schema evolution is handled;
- Behavior when the state backend fails;
- Rescaling and ownership-transfer rules.

If these are hidden in singletons or static fields, graph builders and runtimes struggle to guarantee accurate recovery.

## 11. Side Effects Must Be Explicit at Boundaries

Pure transformations can be re-invoked without external changes. Writing databases, sending messages, calling payment APIs, or sending emails are side effects; represent them as separate operators/ports in the graph.

```mermaid
flowchart LR
    I["Input"] --> T["Pure transformations"]
    T --> V["Validated command"]
    V --> S["Explicit sink / side effect"]
    S --> O["Acknowledgement or result"]
```

If a function named `normalizeOrder` silently calls a database, graph readers cannot tell that the node needs network access, timeouts, retries, or transactions. Separating `enrichOrder` or `writeOrder` makes dependencies and failure policies visible.

### Side Effects Do Not Belong in Pure Maps

A map operator can be retried by the runtime or replayed after a checkpoint. If a map both computes outputs and sends emails, event replays can send emails twice. Separating computation from side effects lets idempotency, transactions, or outboxes sit at the proper boundary.

### Writing Outputs by Contract

Sinks should publish:

- Destination and access permissions;
- Append, upsert, or delete semantics;
- Idempotency keys or transaction IDs;
- Retryable/permanent error classifications;
- Timeouts/deadlines;
- Commit/ACK behavior;
- DLQ or reconciliation policies.

Avoid vague generic interfaces that hide where a sink writes or what semantics it provides.

### Outboxes When Coordinating Databases and Message Brokers

If a transaction must update a database and emit a message, a transactional outbox writes the business change and an outbox row in one database transaction. A separate publisher reads the outbox and emits messages with idempotency keys. While this does not turn two systems into one atomic transaction, it guarantees the intent to publish is never lost once the database commits.

## 12. Wiring the Graph at the Composition Root

The composition root is where the application configures itself, creates clients, reads configs, and wires operators into a graph. It is the ideal place for dependencies to appear centrally.

```mermaid
flowchart TD
    C["Composition root"] --> CFG["Validated immutable config"]
    C --> DEP["Explicit service adapters"]
    C --> F["Operator factories"]
    CFG --> G["Dataflow graph"]
    DEP --> G
    F --> G
    G --> R["Runtime execution"]
```

Example:

```java
PricingConfig pricingConfig = loadPricingConfig(environment);
CustomerDirectory customerDirectory = createCustomerDirectory(clientSettings);
OrderPipelineFactory factory =
    new OrderPipelineFactory(pricingConfig, customerDirectory);

DataflowGraph graph = new DataflowGraph();
graph.source(orderSource)
    .map("normalize-order", OrderTransforms::normalize)
    .map("validate-and-price", factory::price)
    .mapAsync("enrich-customer", factory::enrich)
    .sink("orders-output", orderSink);
```

This is pseudocode illustrating graph assembly; exact builder APIs vary by framework. The key point is that configs and adapters are created in one place and passed to factories/operators. Transformations never pull dependencies from the environment when events arrive.

### Graph Metadata Should Expose Dependencies

Each node can declare:

| Metadata | Purpose |
| --- | --- |
| Stable operator name/ID | Logs, metrics, checkpoint mapping, and lineage |
| Input/output schemas | Compatibility checks across edges |
| Config version | Tracks which rules produced outputs |
| Required services | Reveals external dependencies and permissions |
| State descriptor | Keys, state schema, TTL, and checkpoints |
| Side-effect contract | Sink/destination, transactions, and idempotency |
| Execution policy | Executor, concurrency, timeouts, and retries |
| Error policy | Reject, retry, DLQ, or fail task |

Node names should never be anonymous lambda names. Stable names let operators compare execution plans and metrics across deployments.

## 13. Reusing Subgraphs and Sharing Computed Streams

A sub-pipeline can be packaged as a graph fragment/factory:

```text
RawOrder
  -> Normalize
  -> Validate
  -> Price
  -> PricedOrder
```

The sales graph and analytics graph can reuse this fragment with the same config version. Each graph still instantiates its own operators and dependencies under its own lifecycle.

### Shared Subgraphs Differ from Copying Code

There are two forms of reuse:

1. **Reuse definition:** the same transformation/factory is wired into multiple graphs; each graph gets its own node instances.
2. **Share computed stream:** one upstream node actually emits a stream consumed by multiple downstream consumers.

These two have different semantics. Sharing a computed stream can save CPU, but requires defining buffering, fan-out, backpressure, retention, and slow-consumer behavior.

### Fan-Out Does Not Automatically Mean Compute-Once

```mermaid
flowchart TD
    S["Source"] --> N["Normalize once in shared node"]
    N --> A["Analytics branch"]
    N --> B["Operational branch"]
```

The graph above shows one upstream node with two downstream edges. The runtime may buffer, multicast, or materialize in its own way. Another graph with two copies of the normalize node may compute twice. Never assume an optimizer shares computation unless the framework explicitly guarantees it.

When sharing a stream, answer:

- Which consumer may apply backpressure upstream?
- Does one slow consumer stall all consumers?
- Does each branch have its own buffer?
- If one branch fails, does the other keep running?
- Is durable materialization needed for independent replays?
- Are ordering and delivery semantics preserved for each branch?

### Never Share Mutable Operator Instances Just to Save Objects

If an operator is stateful or non-thread-safe, sharing an instance across graphs/tasks causes race conditions and mixes state. Reusing factories is far safer than sharing live objects.

## 14. Data Contexts Must Be Explicit and Typed

A transformation sometimes needs the event alongside metadata such as event time, tenant, trace ID, or schema version. Pass them in a typed context record:

```java
import java.time.Instant;

record EventContext(
    String tenantId,
    Instant eventTime,
    String traceId,
    int schemaVersion
) {}

record ContextualEvent<T>(EventContext context, T value) {}
```

Data context is part of the input contract. It differs from dependencies like HTTP clients or database connections. Never stuff services, configs, clocks, and arbitrary objects into a generic `Map<String, Object>` and call it a context.

### Separating Three Groups

- **Event data:** business values being processed and replayable;
- **Event metadata:** key, event time, tenant, trace, schema version;
- **Execution dependencies:** clients, executors, state backends, metrics registries.

Event data/metadata typically travel with records or envelopes. Execution dependencies are typically injected into operators when the graph is created.

### Avoiding Bloated Contexts

If every function takes a huge context, dependencies stay hidden because you cannot tell which fields a function actually uses. Create small, purpose-built types, such as `PricingContext` holding only pricing config/version, and `EnrichmentContext` holding only the customer lookup contract.

## 15. Asynchronous Execution While Keeping Executors and Dependencies Visible

Async transformations can return `CompletionStage<O>` or `Publisher<O>` instead of immediate outputs. Even so, executors, schedulers, concurrency limits, and external services remain dependencies.

Example using `CompletableFuture`:

```java
CompletionStage<EnrichedOrder> enrich(
    Order order,
    CustomerDirectory directory,
    Executor executor
) {
    return directory.findById(order.customerId())
        .thenApplyAsync(
            profile -> toEnrichedOrder(order, profile),
            executor
        );
}
```

The executor is passed explicitly. Omitting the executor parameter and using default overloads can run continuations on the common `ForkJoinPool` or whichever thread completed the prior stage, making concurrency and resource usage hard to observe.

### Never Create a New Executor per Event

Executors typically live at application/operator scope. Creating a thread pool per event exhausts threads and makes shutdown hard to control. Inject managed executors, cap threads/queues, and close them with the application lifecycle.

### CompletableFuture Does Not Provide Backpressure Automatically

A pipeline can spawn millions of futures if upstream emits faster than downstream completes. Bound in-flight requests using semaphores/bulkheads or switch to Reactive Streams with managed demand/backpressure.

In Reactive Streams, `subscribe`/`request`/`cancel` are part of the contract. Operators may still need to bound prefetch, buffers, and concurrency. Never wrap an unbounded source in an unbounded list of futures.

### Timeouts and Retries Are Also Dependencies/Policies

Timeouts, retry counts, backoff, schedulers, and idempotency policies must be declared. Do not bury hidden retries inside individual transformations if the graph needs to observe or coordinate retries at task level.

## 16. Transformation Contracts Must State Semantics Explicitly

A transformation reused across graphs needs a stable contract. Java input/output types alone are not enough:

| Property | What to Define |
| --- | --- |
| Input schema | Required fields, nullability, format, schema version |
| Output schema | Added/removed fields, compatibility, and nullability |
| Determinism | Do identical inputs/configs produce identical outputs? |
| Ordering | Does it depend on event order or upstream ordering? |
| Thread safety | Can it be invoked concurrently on the same instance? |
| Mutation | Does it mutate input or output objects? |
| State | Is it stateful, who owns it, and what are checkpoint semantics? |
| Side effects | Does it call services/write outputs? Is it idempotent? |
| Error behavior | Reject, retryable failure, or task failure? |
| Configuration | Which config fields, defaults, and versions affect results? |

Contracts tell graph builders which nodes can connect, which rewrites optimizers may perform, and which guarantees runtimes must uphold.

### Never Encode All Outcomes as Null

If a record is invalid, a reference is missing, or a dependency is temporarily unavailable, do not return `null` for all three cases. Use typed results so callers can distinguish:

```java
sealed interface TransformResult<T>
    permits Success, Rejected, Retryable {
}

record Success<T>(T value) implements TransformResult<T> {}
record Rejected<T>(String code, String reason)
    implements TransformResult<T> {}
record Retryable<T>(String code, String reason)
    implements TransformResult<T> {}
```

This is an illustrative result model. Real applications can use sealed hierarchies, framework error channels, or equivalent types. Unexpected programming bugs should still surface to supervision policies rather than turning into anonymous rejected records.

## 17. Versioning Transformations and Configuration

When a transformation is reused across multiple graphs, logic changes can affect data and state produced by earlier versions.

Manage:

- Transformation name and version;
- Input/output schema versions;
- Config version;
- Reference data version if lookups affect outputs;
- State schema version;
- Error policies and side-effect contracts;
- Effective dates if business rules take effect at specific times.

For example, pricing v2 changes rounding rules. Replaying old events under v2 can yield different prices than v1. Decide whether replays use original logic or new logic and store enough metadata to explain results.

### Compatible Changes

| Change | Impacts to Verify |
| --- | --- |
| Adding optional output field | Do old consumers safely ignore new fields? |
| Renaming/removing fields | Consumers, schema registries, and state migrations |
| Changing normalization | Join keys, dedup keys, and partition mappings |
| Changing default config | Replays and results across different graphs |
| Changing service contract | Timeouts, retries, auth, and error mappings |
| Changing state layout | Checkpoint restores, rescaling, and migrations |

Never update a shared transformation and assume every graph can upgrade simultaneously. Use explicit versions or controlled rollouts when consumers move at different paces.

## 18. Complete Java 17 Example: Order Pipeline with Explicit Dependencies

The example below combines pure transformations with an asynchronous customer lookup dependency. Config and executor are passed when constructing the pipeline; the service is declared via an interface.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Locale;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;

public class ReusableOrderPipeline {
    record RawOrder(
        String id,
        String customerId,
        long amountCents
    ) {}

    record Order(
        String id,
        String customerId,
        long amountCents
    ) {}

    record PricedOrder(
        String id,
        String customerId,
        long amountCents,
        String currency
    ) {}

    record CustomerProfile(String customerId, String tier) {}

    record EnrichedOrder(
        String id,
        String customerId,
        long amountCents,
        String currency,
        String customerTier
    ) {}

    record PricingConfig(
        BigDecimal discountRate,
        long minimumAmountCents,
        String currency
    ) {
        PricingConfig {
            Objects.requireNonNull(discountRate);
            Objects.requireNonNull(currency);
            if (discountRate.signum() < 0
                    || discountRate.compareTo(BigDecimal.ONE) > 0) {
                throw new IllegalArgumentException(
                    "discountRate must be between 0 and 1"
                );
            }
            if (minimumAmountCents < 0 || currency.isBlank()) {
                throw new IllegalArgumentException("invalid pricing config");
            }
        }
    }

    interface CustomerDirectory {
        CompletionStage<CustomerProfile> findById(String customerId);
    }

    static final class OrderTransforms {
        static Order normalize(RawOrder raw) {
            Objects.requireNonNull(raw);
            String id = Objects.requireNonNull(raw.id()).trim();
            String customerId = Objects.requireNonNull(raw.customerId())
                .trim().toUpperCase(Locale.ROOT);
            return new Order(id, customerId, raw.amountCents());
        }

        static void validate(Order order, PricingConfig config) {
            if (order.id().isBlank() || order.customerId().isBlank()) {
                throw new IllegalArgumentException("missing order identity");
            }
            if (order.amountCents() < config.minimumAmountCents()) {
                throw new IllegalArgumentException("amount below minimum");
            }
        }

        static PricedOrder price(Order order, PricingConfig config) {
            BigDecimal amount = BigDecimal.valueOf(order.amountCents());
            long discounted = amount
                .multiply(BigDecimal.ONE.subtract(config.discountRate()))
                .setScale(0, RoundingMode.HALF_UP)
                .longValueExact();
            return new PricedOrder(
                order.id(),
                order.customerId(),
                discounted,
                config.currency()
            );
        }
    }

    static final class Pipeline {
        private final PricingConfig config;
        private final CustomerDirectory directory;
        private final Executor cpuExecutor;

        Pipeline(
            PricingConfig config,
            CustomerDirectory directory,
            Executor cpuExecutor
        ) {
            this.config = Objects.requireNonNull(config);
            this.directory = Objects.requireNonNull(directory);
            this.cpuExecutor = Objects.requireNonNull(cpuExecutor);
        }

        CompletionStage<EnrichedOrder> process(RawOrder raw) {
            CompletableFuture<PricedOrder> prepared =
                CompletableFuture.supplyAsync(() -> {
                    Order order = OrderTransforms.normalize(raw);
                    OrderTransforms.validate(order, config);
                    return OrderTransforms.price(order, config);
                }, cpuExecutor);

            return prepared.thenCompose(priced ->
                directory.findById(priced.customerId())
                    .thenApplyAsync(profile -> new EnrichedOrder(
                        priced.id(),
                        priced.customerId(),
                        priced.amountCents(),
                        priced.currency(),
                        profile.tier()
                    ), cpuExecutor)
            );
        }
    }

    static Pipeline create(
        PricingConfig config,
        CustomerDirectory directory,
        Executor cpuExecutor
    ) {
        return new Pipeline(config, directory, cpuExecutor);
    }
}
```

Key observations:

- `OrderTransforms` receives only data and config; it accesses no networks or global state.
- Uppercasing `customerId` assumes case-insensitive IDs; for case-sensitive IDs, omit uppercasing and apply the domain's equality rules.
- `CustomerDirectory` makes the external lookup explicit and returns a `CompletionStage`.
- `Pipeline` receives config, service, and executor via constructor.
- `create` is a factory callable when assembling the graph; runtimes can instantiate pipelines per task lifecycle.
- `thenCompose` chains the asynchronous stage without nesting `CompletionStage`s.
- The executor is specified explicitly for CPU steps; the directory adapter manages I/O execution per its contract.

In production, add timeouts, retry budgets, concurrency limits, tracing, and error mappings per contract. If the pipeline runs across multiple tasks, confirm whether the directory adapter is thread-safe and enforces appropriate connection limits.

### Using Fake Dependencies for Testing

```java
PricingConfig config = new PricingConfig(
    new BigDecimal("0.10"),
    100L,
    "VND"
);

CustomerDirectory fakeDirectory = customerId ->
    CompletableFuture.completedFuture(
        new CustomerProfile(customerId, "GOLD")
    );

Executor directExecutor = Runnable::run;
Pipeline pipeline = Pipeline.create(config, fakeDirectory, directExecutor);

EnrichedOrder result = pipeline.process(
    new RawOrder(" O-1 ", " c-7 ", 1000L)
).toCompletableFuture().join();

// result.customerId() == "C-7"
// result.amountCents() == 900
// result.customerTier() == "GOLD"
```

This test snippet uses a fake dependency and direct executor for deterministic outcomes. Real tests should also cover invalid inputs, lookup failures, timeouts, and cancellation.

## 19. Testing Transformations and Graph Composition

A sound testing strategy progresses from small functions to the complete graph:

| Test Type | Scope | Examples |
| --- | --- | --- |
| Pure function unit tests | Input/config/output | Normalize, validate, price |
| Boundary tests | Null, empty, overflow, malformed inputs | Blank ID, negative amount |
| Dependency contract tests | Adapter/service behavior | Timeouts, not found, rate limits |
| Operator lifecycle tests | Open/process/snapshot/restore/close | Accurate state restoration |
| Graph integration tests | Wiring and edge semantics | Normalize before validate; branch outputs |
| Concurrency tests | Thread safety and state ownership | Multiple tasks processing concurrently |
| Replay tests | Determinism/idempotency | Same event replayed |
| Compatibility tests | Schema/config/state versions | Restoring old checkpoints |

### Testing Composition

Do not test functions only in isolation. A common bug is having each transformation work individually while wiring them in the wrong order. Examples:

- Trimming after validation instead of before validation;
- Enriching before filtering, calling services for events that get dropped;
- Writing sinks before checking business rules;
- Using different config versions across two branches of the same graph.

Graph tests should verify node ordering, dependency invocation counts, and final outcomes.

### Property-Based Tests

For normalization, you can verify idempotence:

\[
normalize(normalize(x)) = normalize(x)
\]

For pure transformations, identical inputs/configs must yield equal outputs. For partitioners, identical keys and partition counts must always map to the same partition within a version contract. Property tests uncover edge cases missed by fixed examples.

### Testing for Hidden Dependencies

One way to verify design cleanliness is instantiating operators in tests without global services or environment setup. If an operator cannot be created without booting the whole application, dependencies are likely hidden. Fakes let you test behavior without calling external systems.

## 20. Observability and Lineage for Reused Transformations

When a transformation is used across multiple graphs, metrics must identify which instance runs with which config and dependencies.

Record:

- Stable operator name/ID and graph/job ID;
- Transformation version and config version;
- Input/output schema versions;
- Input/output record counts;
- Processing latency and failure counts;
- External dependency latencies, timeouts, and retries;
- State sizes and checkpoint/restore durations if stateful;
- Queue occupancy, in-flight counts, and backpressure;
- Trace/correlation IDs across graph branches.

Never log secrets, tokens, or raw sensitive payloads just to prove dependency wiring. Logging service names, config versions, and correlation metadata suffices for most diagnostics.

### One Definition Can Emit Metrics for Multiple Instances

For example, `NormalizeOrder` used in both graph A and graph B. Dashboards should distinguish:

```text
transformation=NormalizeOrder
version=2
graph=orders-realtime
operator_instance=normalize-3

transformation=NormalizeOrder
version=2
graph=orders-analytics
operator_instance=normalize-1
```

That shows how the same definition behaves differently under different workloads or configs across graphs.

## 21. Common Design Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Reading global config inside transformations | Tests/replays depend on environment | Inject immutable configs |
| Calling service locator from lambdas | Hidden dependencies | Constructor/factory injection |
| Capturing mutable config in closures | Same event gives different results over time | Snapshot configs/versions or dynamic update protocols |
| Sharing stateful instances across workers | Race conditions and mixed state | Factories create instances per task/key ownership |
| Using static maps as keyed state | Fails to checkpoint/rescale accurately | Use state backends/runtime state APIs |
| Putting side effects inside pure maps | Replays repeat side effects | Isolate sinks/ports with idempotency/transactions |
| Using `Map<String,Object>` contexts | Unclear dependencies and types | Small, typed context records |
| Relying on default common pool unintentionally | Hard to control concurrency and latency | Inject executors/schedulers |
| Creating thread pools per event | Thread/resource exhaustion | Manage executors by application/operator lifecycle |
| Spawning unbounded futures | Growing queues and memory | Bounded concurrency or Reactive Streams backpressure |
| Testing only individual transformations | Misses composition ordering bugs | Graph integration tests |
| Changing logic without versioning | Replays and state migrations hard to explain | Version transformations/configs/schemas |
| Using anonymous lambdas for critical nodes | Logs/metrics hard to trace | Assign stable operator names and metadata |

## 22. Self-Check Exercises

**Question 1.** A normalize function calls a static `CustomerClient` to fetch customer names. Which dependency is hidden, and how should it be redesigned?

*Answer:* `CustomerClient` is an external dependency. Extract the lookup into an interface injected into an enrich operator; keep normalize as a pure transformation.

**Question 2.** Two graphs share the same pricing logic with different discount rates. Do we need to copy code?

*Answer:* No. Reuse the same transformation definition/factory with two immutable config instances and record the config version.

**Question 3.** Should 8 workers share a single stateful operator instance to save objects?

*Answer:* Not by default. Each task/partition needs isolated state ownership and lifecycles; sharing mutable instances causes races and corrupts checkpoints.

**Question 4.** Why shouldn't side effects like sending emails live inside a map that the runtime can replay?

*Answer:* Maps can rerun after failures/checkpoint recovery. Side effects may execute multiple times; they belong at sink boundaries with idempotency/outboxes/transactions.

**Question 5.** A lambda captures an `AtomicReference` config that updates dynamically. What must be defined?

*Answer:* Update visibility, versioning, effective timing, and consistency across workers. When deterministic outputs are required, capture immutable config snapshots.

**Question 6.** A `CompletableFuture` pipeline creates too many pending requests. Why is injecting an executor insufficient?

*Answer:* Executors manage threads, not demand or in-flight work limits. Bounded concurrency, queue limits, semaphores, or Reactive Streams backpressure are needed.

## Key Takeaways

**Reuse logic while keeping dependencies visible.** Pure transformations should accept explicit inputs and config; services are injected via interfaces; stateful operators have isolated ownership/lifecycles/checkpoints; side effects live at sink boundaries. Factories instantiate operators within appropriate scopes, while composition roots connect configs, services, and graphs.

Never let global mutable state, service locators, environment lookups, or closure captures alter behavior outside contracts. Name and version transformations, document input/output/error/state semantics, bound concurrency, and test both individual nodes and full graphs. A well-reused transformation lets readers immediately see what it needs, what it does, how it reruns, and who owns its state and side effects.
