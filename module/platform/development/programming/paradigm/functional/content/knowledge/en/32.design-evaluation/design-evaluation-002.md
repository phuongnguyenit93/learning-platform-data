# Drawing Transformation Flows with State and Side-Effect Boundaries

A business diagram often looks deceptively simple:

```text
Read order → Calculate total → Save order → Send notification
```

Yet every arrow can hide critical questions: **who owns the data at each step; can data change mid-calculation; where do database, clock, or cache reads occur; where is state mutated; what happens if saving succeeds but sending the notification fails?** These issues are hard to spot if a diagram only lists function names.

In functional programming, we want to make the **value transformation flow** explicit: from stable inputs through pure functions to output values; while **isolating side effects** to places allowed to interact with the outside world. Diagramming is a design-evaluation tool: it exposes hidden dependencies, aliasing, transactions, callback execution timing, and failure cases.

This lesson belongs to the **Design Evaluation** chapter of the **FUNCTIONAL_PROGRAMMING** module. Learners apply thinking around **pure functions, immutable data, higher-order functions, composition, recursion, lazy evaluation, Functor/Monad**, and trade-offs in Java software. You do not need a specialized FP framework: the goal is to **see and explain deliberate state boundaries**, even in object-oriented systems.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Draw a **value flow** from data sources to final results without confusing it with call order.
2. Mark points of **state reads**, **state writes**, **I/O**, **pure processing**, and **data-ownership boundaries**.
3. Determine whether a transformation is truly pure or only looks pure because effects hide inside getters or callbacks.
4. Identify risks of passing **mutable beans, ORM entities, `Date`, mutable `List`s, or SDK clients** across layers.
5. Design a boundary creating **immutable snapshots/value objects** before entering the domain core.
6. Illustrate the distinct roles of **port**, **adapter**, **functional core**, and **imperative shell**.
7. Distinguish pipeline descriptions from callback execution timing in **Stream / lazy evaluation**.
8. Draw interaction order with **sequence diagrams** to expose transactions, errors, retries, and optimistic locking.
9. Separate **pure decisions** from **effect commands** and represent success/failure branches.
10. Evaluate concurrency, idempotency, event ordering, and resource lifecycles through diagrams.
11. Link each arrow to a **test contract** and observable evidence.
12. Compare two design alternatives on correctness, testability, coupling, latency, and allocation cost.

## 2. Why Draw Diagrams Before Refactoring?

A Java snippet might look like this:

```java
orders.stream()
    .map(order -> order.getLines())
    .flatMap(List::stream)
    .mapToLong(line -> line.getPriceCents())
    .sum();
```

Reading the source, one easily imagines three data transformations. Yet if `order` is an ORM entity, `getLines()` may trigger lazy loading; if `getPriceCents()` is an SDK getter backed by a cache, it may fetch dynamic prices or update state. The pipeline is then no longer a pure computation on immutable inputs.

Diagrams help because they force you to answer:

- **Is the input a value or a reference to a live object?**
- **Who has permission to mutate the object?**
- **Is an arrow a computation or an I/O call?**
- **When do reads and writes happen?**
- **Where is cross-field consistency guaranteed?**
- **What errors can occur and who handles them?**
- **Is the result still right if re-run, reordered, or run in parallel?**

If these cannot be answered, the diagram is merely decorative, **not design-evaluation evidence**.

## 3. Proposed Notation: V, P, R, W, B, and C

To avoid everyone using different colors or symbols, this lesson uses color-independent **letter tags**:

| Tag | Meaning | Example |
| --- | --- | --- |
| `V` (*Value*) | Contractually stable value | `OrderSnapshot`, `Money`, `SearchCriteria` |
| `P` (*Pure*) | Transformation reading no hidden state, no observable side effects | `calculateTotal(snapshot)` |
| `R` (*Read*) | Reads environment or mutable state | `repository.load`, `Instant.now` |
| `W` (*Write*) | Writes or emits external effects | `save`, `sendEmail`, `logger.info` |
| `B` (*Boundary*) | Ownership transfer or effect-layer boundary | `Entity → OrderSnapshot` |
| `C` (*Control*) | Orchestration decision, error branch, retry, cancellation | `if version conflict` |

This is a **lesson convention**, not a UML standard or a Java type system feature.

```mermaid
flowchart LR
  A["[R] Repository.load"] --> B["[B] Snapshot mapper"]
  B --> C["[V] OrderSnapshot"]
  C --> D["[P] calculateTotal"]
  D --> E["[V] Decision"]
  E --> F["[W] saveIfVersionMatches"]
  F --> G{"[C] Success?"}
  G -->|Yes| H["[W] publish/audit"]
  G -->|No| I["[C] Conflict handling"]
```

Note: a mapper reading a mutable bean **is not automatically pure** just because its output is a `record`. The `B` tag highlights the boundary; locks or transactions may be required there to build a consistent snapshot.

## 4. Three Complementary Diagram Types

No single diagram answers every question.

| Diagram | Answers best | Incomplete on its own |
| --- | --- | --- |
| **Data-flow diagram** | Which values flow through which transformations? | Execution timing and failures |
| **Sequence diagram** | Who calls whom, when, and in what order? | Data immutability structure |
| **State/transition diagram** | Which conditions move state from A to B? | Who holds connections or builds DTOs |
| **Ownership map** | Who owns objects, who mutates them, who holds aliases? | Retry policies and timing |
| **Effect inventory** (table) | Specific side effects, failure causes, owners | Structural layer relationships |

A good evaluation usually includes **at least one data-flow diagram and one contract table**, adding sequence/state diagrams where transactions or asynchrony occur.

## 5. Distinguish Data Flow from Control Flow

These two statements differ:

1. “The `OrderSnapshot` value is passed into `calculate`.”
2. “The `calculate` method executes immediately when creating a Stream pipeline.”

The first describes **data relationships**. The second describes **execution timing** and can be false when callbacks are deferred.

```java
java.util.stream.Stream<Integer> pipeline =
    java.util.stream.IntStream.range(0, 100)
        .boxed()
        .map(n -> n * 2);

// No terminal operation yet: map callback has not processed elements.
long count = pipeline.count();
```

A Stream may optimize `count` on a sized source without running intermediate callbacks. If the `map` callback has side effects, inferring call counts from a data-flow diagram will be wrong.

Therefore, next to each pipeline, note the execution **trigger**:

```text
[Data-flow] source --map--> filter --sorted--> result
[Trigger]   terminal operation: toList()
[Effects]   callbacks must be stateless/non-interfering
[Timing]    intermediate steps are lazy; sorted has internal state
```

## 6. Start from Events and Observable Outcomes

Suppose our feature is **finalizing an order total**:

- Load the current order.
- Sum line items in cents.
- Save the total if the order version still matches.
- Create an audit record if the write succeeds.
- Return the outcome to the caller.

A flow listing only action names:

```text
load → calculate → save → audit
```

is not enough. Identify the **observable outcomes/effects**:

| Outcome / effect | Observer | What state matters? |
| --- | --- | --- |
| Total calculated | Caller or domain service | Prices and quantities at snapshot |
| Total persisted | Repository/DB | ID and version must match |
| Audit record | Operations system | Was it recorded only when committed? |
| Not-found error | API caller | Distinguish absence from infrastructure failure |
| Version conflict | API caller | Is retry allowed? |
| Timeout or cancellation | Caller and infrastructure | Might the write have succeeded even if response was lost? |

This prevents “happy-path-only” diagrams that fail to explain how data can become corrupted despite accurate math.

## 7. Initial Sketch: Effects Hidden in the Core

A common implementation:

```java
long recalculate(OrderEntity order) {
    long total = order.getLines().stream()
        .mapToLong(line ->
            line.getPriceCents() * line.getQuantity()
        )
        .sum();

    auditService.record(order.getId(), total);
    order.setTotalCents(total);
    return total;
}
```

This is **illustrative** code; `OrderEntity` and `auditService` are not Java SE types.

Concerns:

1. `getLines` may lazy-load from the database.
2. `line.getPriceCents` may read mutable state.
3. `long` multiplication and summation do not check for overflow.
4. `auditService.record` performs I/O / side effects.
5. `setTotalCents` mutates a managed entity, potentially triggering dirty checking.
6. Audit may be written **before** the save transaction succeeds.
7. Transactions, versions, and consistency boundaries **do not appear in the signature**.

### Diagram Before Refactoring

```mermaid
flowchart TD
  A["[R] ORM Entity (mutable)"] --> B["Getter: getLines"]
  B --> C["Stream.mapToLong"]
  C --> D["[?] Getters for price, quantity"]
  D --> E["[P?] sum"]
  E --> F["[W] auditService.record"]
  F --> G["[W] entity.setTotal"]
  G --> H["Result"]
  B -.-> I["[R] Lazy SQL?"]
  D -.-> J["[R/W] Cache or state?"]
  G -.-> K["[W] When does flush happen?"]
```

The `[?]` mark and dashed arrows indicate **unverified behavior**, not an assertion that every ORM getter issues SQL. A good design-evaluation diagram **marks uncertainty instead of fabricating guarantees**.

## 8. Build a “Hidden Behavior” Table Before Redrawing

| Expression | Actual inputs | Reads hidden state? | External writes? | Needs verification |
| --- | --- | --- | --- | --- |
| `order.getLines()` | Entity + persistence context | Possibly | May alter ORM cache state | Fetch strategy, transaction |
| `line.getPriceCents()` | Mutable bean | Possibly | Depends on implementation | Can price change between getters? |
| `n * quantity` | Two integers | No | No | Overflow and units |
| `sum()` | Input stream | No if callback is pure | None outside accumulator | Overflow, consistent input |
| `audit.record` | ID, total | Possibly | Yes | Retry, idempotency, transaction |
| `order.setTotal` | Managed entity | Reads/writes entity state | Yes | Dirty checking, version, flush |
| `return total` | `long` value | No | No | Does it reflect committed data? |

This table is the **effect inventory**. After inspecting the real contracts of the repository/ORM/SDK, replace “Possibly” with “Yes/No” along with evidence. If unknown, keep it marked **unverified**; never assume it is pure.

## 9. First Boundary: From Entity/DTO to Snapshot

To make calculations depend solely on inputs, convert mutable data into values:

```java
record LineValue(long unitPriceCents, int quantity) {
    LineValue {
        if (unitPriceCents < 0 || quantity < 0) {
            throw new IllegalArgumentException("Invalid line");
        }
    }
}

record OrderSnapshot(
        String id,
        long version,
        java.util.List<LineValue> lines) {
    OrderSnapshot {
        if (id == null || id.isBlank() || version < 0) {
            throw new IllegalArgumentException("Invalid order");
        }
        lines = java.util.List.copyOf(lines);
    }
}
```

`LineValue` holds immutable primitives. `OrderSnapshot.lines` is an unmodifiable snapshot `List`; because its elements are primitive-only records, **the value graph of this example is immutable by domain contract**.

### Boundary Diagram

```mermaid
flowchart LR
  A["ORM entity / mutable SDK bean"] -->|"[R] read data under consistency condition"| B["[B] Mapper"]
  B -->|"copy + validate"| C["[V] OrderSnapshot"]
  C -->|"values only"| D["[P] calculate"]
  D --> E["[V] Decision"]
```

**Do not misinfer:** an immutable `record` does not prove **the snapshot was captured consistently**. If another thread updates price and quantity between reads, the snapshot may hold a field combination that never existed at the same instant.

When sources are concurrent/mutable, boundary `B` must have **transactions/isolation**, **locks honored by both readers and writers**, versioned reads, or an appropriate snapshot API.

## 10. Ownership Map and Aliasing

A flawed architecture can pass **the same mutable reference** across layers:

```text
Repository.entity ──────────────> Service ──────────> HTTP response
        │                             │                     │
        └── still ORM-managed         └── edits price?      └── lazy serialize?
```

The service layer might mutate the entity, the response serializer might trigger lazy getters, and the ORM might flush state changes. This view differs from value-based data flow: the arrows represent **shared aliases**, not copies.

Consider annotating each edge:

| Edge label | Interpretation | Risk |
| --- | --- | --- |
| `ref/mutable` | Shares mutable reference | Other callers mutate, races, aliasing |
| `copy/value` | Converted to owned value | Copy and validation cost |
| `view/read-only` | Read-only through one API | May still share mutable backing storage |
| `id/version` | Passes only ID and version | Must reload when needed |
| `command` | Value describing work to do | Effect not yet executed |

For example, `Collections.unmodifiableList(original)` is a **view unmodifiable through that reference**, while `original` can still be mutated elsewhere. `List.copyOf(original)` snapshots the list structure by contract; however, if elements are mutable JavaBeans, it does not create deep immutability.

### When Is Copying Appropriate?

Copying at ownership boundaries is usually most valuable; you do not necessarily copy on every pure `map`. When processing large data, snapshot **only the fields actually needed**, rather than deep-copying an entire ORM graph.

## 11. Second Boundary: Decision Value vs. Effect Command

A pure core can return a **decision**:

```java
record TotalDecision(
        String orderId,
        long expectedVersion,
        long totalCents) {}
```

It does not need to call the repository directly inside the calculation function:

```java
static TotalDecision decideTotal(OrderSnapshot order) {
    long sum = 0L;

    for (LineValue line : order.lines()) {
        long amount = Math.multiplyExact(
            line.unitPriceCents(),
            (long) line.quantity()
        );
        sum = Math.addExact(sum, amount);
    }

    return new TotalDecision(
        order.id(),
        order.version(),
        sum
    );
}
```

`decideTotal`:

- Accepts only an immutable `OrderSnapshot`.
- Computes using `Math.multiplyExact`/`Math.addExact` to detect `long` overflow.
- Does not read DB, clock, dynamic config, or global variables.
- Writes nothing to external systems.
- Returns a value carrying **ID, expected version, and total**.

The calculation still has an arithmetic validity domain; an overflow exception is an error branch to design at the boundary. If errors must be returned as values, you can use `Result/Either` or a `sealed interface` with `Success/Failure` branches.

### Diagram

```text
[V] OrderSnapshot --[P] decideTotal--> [V] TotalDecision
                                           |
                                           v
                                [W] saveIfVersionMatches
                                           |
                                           v
                                  [C] success/conflict
```

An immutable `TotalDecision` is easy to test, retry, or log as **data describing intent**. It does not guarantee the command will execute exactly once.

## 12. Third Boundary: Writes Must Have an Atomic Contract

Suppose two requests concurrently read version 7:

```text
T1: load version 7 → decide total 1000
T2: load version 7 → decide total 1200
T2: save condition version 7 → success, new version 8
T1: save condition version 7 → conflict
```

A port method can express the desired contract:

```java
interface OrderPort {
    java.util.Optional<OrderSnapshot> load(String id);

    boolean saveTotalIfVersionMatches(
        String id,
        long expectedVersion,
        long totalCents
    );
}
```

However, **declaring an interface does not create atomicity**. The adapter must enforce the version condition via a transaction or **atomic compare-and-set operation at the data store**. Checking the version in Java and then issuing an unconditional `save` in two steps is a race condition.

### What Must Be Annotated on the Diagram?

- `[W] Atomic conditional update` — if the adapter truly guarantees it.
- `[C] 0 rows updated → conflict` — if the DB API relies on affected row counts.
- `[C] transient failure` — timeout, connection error, deadlock.
- `[C] unknown outcome` — the server may have committed before the response was lost.

Do not assume a version conflict is an infrastructure error that can simply be retried immediately. Retries typically require **loading a fresh snapshot and recomputing the decision**; network failures with unknown outcomes require dedicated idempotency or state-query policies.

## 13. Audit Boundary: Before or After Commit?

If audit is recorded **before** saving succeeds, you may log a change **that never happened**. If audit is recorded **after** DB commit, you face the case where DB succeeds while audit fails.

```mermaid
sequenceDiagram
  participant A as Application
  participant D as Database
  participant U as Audit sink
  A->>D: saveIfVersionMatches
  alt Commit succeeds
    D-->>A: success
    A->>U: recordDecision
    alt Audit succeeds
      U-->>A: recorded
    else Audit fails
      U--xA: failure
      Note over A,D: DB committed; no automatic remote rollback
    end
  else Conflict
    D-->>A: conflict
    Note over A,U: Do not emit audit success
  end
```

The sequence diagram clarifies something simple flowcharts often hide: **order of effects and consistency gaps**.

If audit must be recorded **atomically with the DB change**, you can use a **transactional outbox**: persist the event/outbox record within the same transaction; a separate dispatcher sends it externally with contracted idempotency/deduplication. The diagram must clearly specify what is **atomic in the DB** vs. what is **at-least-once delivery** or another guarantee.

## 14. Time and Randomness Boundaries

Two common hidden dependencies:

```java
static boolean expired(java.time.Instant deadline) {
    return java.time.Instant.now().isAfter(deadline);
}

static String createCode() {
    return "CODE-" + java.util.concurrent.ThreadLocalRandom
        .current()
        .nextInt(1000, 10_000);
}
```

Given the same arguments, outputs can vary as time passes or the PRNG advances. Redraw the diagram:

```mermaid
flowchart LR
  A["[R] Clock.instant()"] --> B["[V] now"]
  C["[V] deadline"] --> D["[P] expired(deadline, now)"]
  B --> D
  E["[R] Random source"] --> F["[V] random value"]
  F --> G["[P] formatCode(value)"]
```

`expired(deadline, now)` is pure over two `Instant`s; `formatCode(value)` is pure over a valid integer range. Reading the clock and randomness sit outside the calculation boundary.

**Injecting `Clock` or `Random` does not make the read itself a pure function.** It only makes the capability explicit and replaceable in tests. To make the core pure in values, pass the generated `Instant` or random value as input.

## 15. Data-Read Boundary: “Read-Only” Still Has Effects

A database read still depends on external state:

```java
static long currentPrice(String productId) {
    return repository.loadPrice(productId);
}
```

`repository` in this example is an illustrative dependency, not a declared Java variable here.

If the DB updates the price, the same `productId` can yield two different values. Therefore:

- **No writes** ≠ **pure**.
- **No setters** ≠ **pure**.
- **Has a return value** ≠ **pure**.
- **Getter method reference** ≠ **pure**.

When diagramming, label DB/SDK/ORM sources with `[R]`. Once a stable snapshot is created, label values with `[V]` and value-pure operations with `[P]`.

### Latest Data Source Does Not Mean Consistent Snapshot

If the system must verify inventory at write time, a snapshot taken earlier **may already be stale**. The calculation boundary helps reasoning, yet the write layer must still check dynamic conditions (version, stock, balance) inside a transaction or proper concurrency protocol.

## 16. Error Boundary: Absence Differs from Failure

Repository input paths can produce distinct outcomes:

| Situation | Appropriate model | Role in diagram |
| --- | --- | --- |
| Order found | `OrderSnapshot` | Enters core |
| Not found | `Optional.empty` or NotFound | Separate branch |
| Data violates invariants | Validation error | Does not enter core |
| Network/DB failure | Exception / failure Result | Retry/fail per policy |
| Overflow in core | Domain arithmetic error | Do not attempt save |
| Version conflict | Typed Conflict | Reload/re-decide if allowed |
| Unknown commit outcome | Unknown outcome | Avoid un-idempotent retry |
| Cancellation/interruption | Cancel or propagate signal | Do not swallow interrupt flag |

Do not collapse every repository failure into `Optional.empty()`, because doing so **makes timeouts and not-found indistinguishable**.

```mermaid
flowchart TD
  A["[R] load"] --> B{"[C] Read result"}
  B -->|Found| C["[V] Snapshot"]
  B -->|NotFound| D["Return not-found"]
  B -->|Infrastructure failure| E["Report error / retry policy"]
  C --> F["[P] decide"]
  F --> G{"[C] Valid?"}
  G -->|No| H["Domain failure"]
  G -->|Yes| I["[W] Save with expected version"]
  I --> J{"[C] Outcome"}
  J -->|Success| K["Committed"]
  J -->|Conflict| L["Reload or return conflict"]
  J -->|Unknown| M["Reconcile / idempotency"]
```

This shows how **`Result`/`Either`/`Optional`** help model data branches; however, the container itself does not make internal I/O operations pure.

## 17. Callbacks and Streams: Composition Does Not Imply Effect-Free

`Predicate`, `Function`, `Consumer`, or `Comparator` are merely functional interfaces. Callbacks inside them can still hit the network or mutate external variables:

```java
java.util.concurrent.atomic.AtomicInteger calls =
    new java.util.concurrent.atomic.AtomicInteger();

long count = java.util.stream.IntStream.range(0, 100)
    .map(n -> {
        calls.incrementAndGet();
        return n * 2;
    })
    .count();
```

On some sized pipelines, `count` can be computed without executing `map` on every element. Thus `calls` is **not a guaranteed execution count**.

Diagrams should separate:

```text
[Definition]  build Stream with map/filter
[Execution]   terminal: count / toList / findFirst
[Callback]    pure values only or has side effects?
[Resource]    does source need closing?
[Order]       encounter order, short-circuit, parallel?
```

With `Optional.map`, the mapper runs immediately when `Optional` is present; with `Stream.map`, the callback is typically lazy until a terminal operation. **You cannot infer the same evaluation timing from the name `map`.**

If auditing is mandatory, place it in the shell under its own contract; do not hide it inside `peek`/`map`/`filter` and rely on callback invocation counts.

## 18. Parallel Processing Boundaries

A sequential design can accidentally rely on order and mutation:

```java
java.util.List<Integer> shared = new java.util.ArrayList<>();

// Unsafe when adding .parallel():
// IntStream.range(0, 10_000).parallel()
//     .forEach(shared::add);
```

A shared `ArrayList` is not protected when multiple threads call `add` concurrently. Switching to `AtomicInteger` makes incrementing a counter thread-safe, yet the callback remains **impure**.

When diagramming parallel flows:

- Specify the **ownership scope of each worker/partition**.
- Distinguish **local accumulators** from **shared mutable state**.
- Document **associativity** and identity requirements for reductions/collectors.
- State **encounter order** requirements or accept unordered results.
- Identify which side effects may execute multiple times or be cancelled.
- Mark the **join/merge** point and verify result equivalence per contract.

```mermaid
flowchart TD
  A["[V] N stable elements"] --> B["Split into partitions"]
  B --> C["[P] Worker A: local fold"]
  B --> D["[P] Worker B: local fold"]
  C --> E["[P] combine associatively"]
  D --> E
  E --> F["[V] Result"]
```

This diagram is valid only when the combine operation satisfies the necessary properties; for example, subtraction is not associative, and `double` addition is not bitwise associative due to rounding. Thus, **pure callbacks alone are not enough** to claim every parallel reduction is equivalent.

## 19. Async Boundaries: Registration Differs from Execution

A `CompletableFuture` pipeline can trick readers into assuming all steps run sequentially on the same thread:

```java
java.util.concurrent.CompletableFuture<String> result =
    java.util.concurrent.CompletableFuture
        .completedFuture("A")
        .thenApply(String::toLowerCase)
        .thenApply(String::trim);
```

In this example, callbacks transform `String` values. But if replaced with notification-sending callbacks, you must determine **which thread runs the callback, completion timing, exception handling, and cancellation**.

### Sequence Diagram for Async Tasks

```mermaid
sequenceDiagram
  participant API as API Handler
  participant FUT as CompletableFuture
  participant WRK as Worker/Executor
  participant EXT as External API
  API->>FUT: Register transformation
  Note over API,FUT: Registering a callback does not mean it has executed
  FUT->>WRK: Schedule/run when prerequisite ready
  WRK->>EXT: [W] send / [R] fetch
  alt External API success
    EXT-->>WRK: Response
    WRK-->>FUT: Complete with value
  else Exception
    EXT--xWRK: Error
    WRK-->>FUT: Complete exceptionally
  end
  FUT-->>API: Observe result/exception
```

This is a conceptual diagram and **does not assert** that `thenApply` always runs on a separate executor: `thenApply` can execute on the completing thread or the calling thread depending on state; `thenApplyAsync` has its own scheduling rules and may take an executor.

### Additional Observability Checks

When reviewing an async flow, verify:

- Is cancellation supported, and how does cancellation propagate to I/O?
- Can callbacks finish after the original request has ended?
- Are timeouts, retries, or backpressure configured?
- Can mutable state be read concurrently with another worker?
- How is a failure represented after a side effect has already occurred?
- Does data captured in lambdas retain an entire request/session longer than necessary?

A pure function inside a future is easy to test in isolation; **a future chain with I/O remains an effectful program**.

## 20. Stream Source and Resource Boundaries

A `Stream` can be backed by an immutable collection or by a file/cursor. These two cases have **different resource ownership**:

```java
long countInMemory = java.util.List.of("A", "B")
    .stream()
    .filter(s -> !s.isBlank())
    .count();
```

versus:

```java
static long countFromFile(java.nio.file.Path path)
        throws java.io.IOException {
    try (var lines = java.nio.file.Files.lines(path)) {
        return lines.filter(s -> !s.isBlank()).count();
    }
}
```

The second pipeline can fail while reading the file and must **close the underlying Stream**. If calling `Files.lines` inside `flatMap`, you must clarify the lifecycle and ensure external resources are always closed, even on exception or cancellation.

### Ownership Diagram

```text
[B] FileReader/Repository adapter
  ├── [R] open resource
  ├── [R] iterate chunks
  ├── [P] transform each value once snapshotted
  └── [W] close resource in try-with-resources
          |
          v
       [V] Result
```

`close` is still a resource-management effect, even if it makes no “business change”. Never pass a live resource/cursor into a pure core value object and assume it can be reused repeatedly.

## 21. Finite State Flows: From Draft to Committed

Besides data flow, use a **state diagram** when business states govern which operations are allowed next.

```mermaid
stateDiagram-v2
  [*] --> Loaded
  Loaded --> Decided: Pure calculation
  Decided --> Committed: Versioned write success
  Decided --> Conflict: Version mismatch
  Decided --> Failed: Validation or infrastructure failure
  Conflict --> Loaded: Reload if policy allows
  Committed --> AuditPending: Audit not yet delivered
  AuditPending --> Audited: Audit confirmed
  AuditPending --> AuditPending: Retry with deduplication
  Audited --> [*]
  Failed --> [*]
```

**Note:** this diagram illustrates orchestration states, not a mandatory FSM for every order. `AuditPending` must be an actually observable state if the design requires tracking audit/outbox delivery; merely drawing it without persisting/orchestrating it **does not make it a system guarantee**.

### The “Unknown Commit Outcome” Branch

If the connection drops right after sending a write command, the caller may not know whether the DB committed. Model an explicit **unknown outcome/reconciliation** state; do not mark it “Failed” and blindly retry non-idempotent commands.

### State Diagrams and Side Effects

A single arrow “Decided → Committed” may require:

- An atomic version condition.
- A transaction or API with appropriate write semantics.
- A deduplication mechanism on retries.
- An event/outbox if reliable notification is required.
- Returning verified state rather than guessing from responses.

It is not a pure function call, even though the input command is an immutable record.

## 22. Two-Phase Flow: Producing a Decision vs. Executing It

A useful pattern is:

1. **Decide:** data → decision.
2. **Execute:** decision → effect / persisted state.

```text
[V] OrderSnapshot
    |
    v
[P] decideTotal(snapshot)
    |
    v
[V] TotalDecision(orderId, expectedVersion, total)
    |
    v
[W] port.saveIfVersionMatches(...)
    |
    +--> [C] success
    +--> [C] version conflict
    +--> [C] infrastructure error / unknown outcome
```

### Evaluable Benefits

- **Testing:** `decideTotal` needs no DB or mocking.
- **Transparency:** the value representing write intent is data that can be logged/inspected per policy.
- **Composition:** multiple pure functions can transform snapshots before constructing a command.
- **Modifiability:** business rules can change without touching I/O adapters as long as the command contract stays stable.

### Limits That Must Not Be Hidden

- Snapshots can become stale.
- Commands may be executed more than once on retry.
- Failures can occur between DB write and audit.
- I/O still needs transactions, idempotency, cancellation, and authorization.
- Immutable values **do not automatically lock resources or make writes atomic**.

Diagrams should show **failure branches alongside success branches**; otherwise they easily create an illusion of safety.

## 23. Java 17+ Program: Implementing the Diagram

The program `FlowBoundaryDemo.java` below has three clear parts:

- Model and `decideTotal`: transforms **values only**.
- `OrderPort`/`AuditPort`: **effectful contracts**.
- `process`: **imperative shell** orchestrating load, decide, conditional save, and audit.

To run standalone, the adapters use in-memory data. **They do not simulate full DB transactions.** In a real application, conditional writes must be implemented via atomic storage operations.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Optional;

public class FlowBoundaryDemo {

    record OrderLine(long unitPriceCents, int quantity) {
        OrderLine {
            if (unitPriceCents < 0 || quantity < 0) {
                throw new IllegalArgumentException("Invalid line");
            }
        }
    }

    record OrderSnapshot(
            String id,
            long version,
            List<OrderLine> lines) {

        OrderSnapshot {
            if (id == null || id.isBlank() || version < 0) {
                throw new IllegalArgumentException("Invalid order");
            }
            lines = List.copyOf(
                Objects.requireNonNull(lines, "lines")
            );
        }
    }

    record TotalDecision(
            String orderId,
            long expectedVersion,
            long totalCents) {}

    // [P] Pure core: does not read DB, clock, or globals.
    static TotalDecision decideTotal(OrderSnapshot order) {
        Objects.requireNonNull(order, "order");
        long total = 0L;

        for (OrderLine line : order.lines()) {
            long lineTotal = Math.multiplyExact(
                line.unitPriceCents(),
                (long) line.quantity()
            );
            total = Math.addExact(total, lineTotal);
        }

        return new TotalDecision(
            order.id(),
            order.version(),
            total
        );
    }

    // [R/W] Port: may access external state/infrastructure.
    interface OrderPort {
        Optional<OrderSnapshot> load(String id);

        boolean saveIfVersionMatches(
            String id,
            long expectedVersion,
            long totalCents
        );
    }

    // [W] Port: audit executed at boundary.
    interface AuditPort {
        void record(TotalDecision decision);
    }

    // Value describing orchestration outcome.
    sealed interface Outcome {
        record Committed(TotalDecision decision)
            implements Outcome {}

        record NotFound(String id)
            implements Outcome {}

        record Conflict(String id, long expectedVersion)
            implements Outcome {}
    }

    // [C/R/W] Shell: impure, orchestrates effects.
    static Outcome process(
            String id,
            OrderPort orders,
            AuditPort audit) {

        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(orders, "orders");
        Objects.requireNonNull(audit, "audit");

        Optional<OrderSnapshot> loaded = orders.load(id);

        if (loaded.isEmpty()) {
            return new Outcome.NotFound(id);
        }

        TotalDecision decision = decideTotal(loaded.get());

        boolean saved = orders.saveIfVersionMatches(
            decision.orderId(),
            decision.expectedVersion(),
            decision.totalCents()
        );

        if (!saved) {
            return new Outcome.Conflict(
                id,
                decision.expectedVersion()
            );
        }

        // Warning: audit here is NOT atomic with save.
        audit.record(decision);

        return new Outcome.Committed(decision);
    }

    static final class InMemoryOrderPort implements OrderPort {
        private OrderSnapshot current;
        private long savedTotal;

        InMemoryOrderPort(OrderSnapshot initial) {
            current = Objects.requireNonNull(initial);
        }

        @Override
        public synchronized Optional<OrderSnapshot> load(String id) {
            return current.id().equals(id)
                ? Optional.of(current)
                : Optional.empty();
        }

        @Override
        public synchronized boolean saveIfVersionMatches(
                String id,
                long expectedVersion,
                long totalCents) {

            if (!current.id().equals(id)
                    || current.version() != expectedVersion) {
                return false;
            }

            savedTotal = totalCents;

            current = new OrderSnapshot(
                id,
                Math.addExact(current.version(), 1L),
                current.lines()
            );

            return true;
        }

        synchronized long savedTotal() {
            return savedTotal;
        }
    }

    static final class InMemoryAudit implements AuditPort {
        private final List<TotalDecision> events =
            new ArrayList<>();

        @Override
        public void record(TotalDecision decision) {
            events.add(decision);
        }

        List<TotalDecision> events() {
            return List.copyOf(events);
        }
    }

    public static void main(String[] args) {
        OrderSnapshot initial = new OrderSnapshot(
            "O-1",
            7L,
            List.of(
                new OrderLine(15_000L, 2),
                new OrderLine(10_000L, 1)
            )
        );

        InMemoryOrderPort orders =
            new InMemoryOrderPort(initial);
        InMemoryAudit audit = new InMemoryAudit();

        Outcome outcome = process("O-1", orders, audit);

        System.out.println(
            outcome instanceof Outcome.Committed
        );                                  // true
        System.out.println(orders.savedTotal()); // 40000
        System.out.println(audit.events().size()); // 1

        // Simulate stale writer still holding expectedVersion = 7.
        boolean staleWrite = orders.saveIfVersionMatches(
            "O-1", 7L, 123L
        );

        System.out.println(staleWrite);    // false
    }
}
```

### Analyzing Program Tags

| Component | Tag | Why? |
| --- | --- | --- |
| `OrderLine`, `OrderSnapshot` | V | Records holding primitives and copied List of immutable records |
| `TotalDecision` | V | Data describing write intent, does not execute command itself |
| `decideTotal` | P | Computes solely from snapshot; sum variable is local |
| `OrderPort.load` | R | Reads mutable external state |
| `OrderPort.saveIfVersionMatches` | W | Conditional write based on version |
| `AuditPort.record` | W | Emits side effect |
| `process` | C/R/W | Orchestrates flow, performs I/O via ports |
| `Outcome` | V | Describes committed/not-found/conflict outcome |

`InMemoryOrderPort` uses `synchronized` to protect calls within the **simulated instance**; it provides neither durability, distributed transactions, nor DB idempotency. `InMemoryAudit` is used sequentially in the demo and is not a thread-safe sink.

### Intentional Effect Gap in the Demo

If `audit.record` throws an exception **after** `saveIfVersionMatches` succeeds, the total has already been updated and the version incremented, yet `process` fails to return `Outcome.Committed`. Callers may mistakenly conclude the entire use case failed.

In systems requiring guaranteed auditing, replace this design with an **appropriate protocol**, such as an outbox stored in the same transaction or a monitored reconciliation process. Being able to pinpoint that gap from the diagram is the **learning goal** of this lesson.

## 24. Sequence Diagram Matching the Program

```mermaid
sequenceDiagram
  participant U as Caller
  participant S as process (shell)
  participant P as OrderPort
  participant C as decideTotal (pure)
  participant A as AuditPort
  U->>S: process(orderId)
  S->>P: load(orderId)
  alt Not found
    P-->>S: Optional.empty
    S-->>U: Outcome.NotFound
  else Found
    P-->>S: OrderSnapshot
    S->>C: decideTotal(snapshot)
    C-->>S: TotalDecision
    S->>P: saveIfVersionMatches(id, version, total)
    alt Version conflict
      P-->>S: false
      S-->>U: Outcome.Conflict
    else Save success
      P-->>S: true
      S->>A: record(decision)
      A-->>S: recorded
      S-->>U: Outcome.Committed
    end
  end
```

This diagram covers execution paths **without exceptions from audit or ports**. Exception and unknown-outcome branches must be added when building a production contract. Never draw a `Committed` arrow from shell to caller claiming atomic transaction/audit if the code is not actually designed that way.

### Benefits of Code–Diagram Cross-Checking

Each arrow can identify:

- The method executed and its contract.
- Payload crossing the boundary.
- Corresponding side effects.
- Error/cancellation handling.
- Corresponding verification tests.

If a diagram depicts a step missing from the code, or the code contains side effects absent from the diagram, the evaluation is **incomplete**.

## 25. Pure Tests and Effect-Boundary Tests Must Stay Separate

In the program above, there are two levels:

**Level P — Computation tests:** `decideTotal` must return the same value for the same `OrderSnapshot`, not mutate inputs, and detect overflow per contract.

**Level R/W — Orchestration tests:** does `process` invoke ports in the right order, skip audit on not-found/conflict, report I/O errors properly, and how does it behave if audit fails after commit?

### JUnit 5: Testing the Pure Core

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class FlowBoundaryDemoTest {
    @Test
    void sameSnapshotProducesSameDecision() {
        var order = new FlowBoundaryDemo.OrderSnapshot(
            "O-1",
            7L,
            List.of(
                new FlowBoundaryDemo.OrderLine(150L, 2),
                new FlowBoundaryDemo.OrderLine(200L, 1)
            )
        );

        var before = List.copyOf(order.lines());

        var first = FlowBoundaryDemo.decideTotal(order);
        var again = FlowBoundaryDemo.decideTotal(order);

        assertEquals(first, again);
        assertEquals(500L, first.totalCents());
        assertEquals(before, order.lines());
    }

    @Test
    void rejectsArithmeticOverflow() {
        var order = new FlowBoundaryDemo.OrderSnapshot(
            "O-2",
            0L,
            List.of(
                new FlowBoundaryDemo.OrderLine(
                    Long.MAX_VALUE, 2
                )
            )
        );

        assertThrows(
            ArithmeticException.class,
            () -> FlowBoundaryDemo.decideTotal(order)
        );
    }
}
```

JUnit 5 is an external dependency outside Java SE. Nested records/methods in the example are package-private; tests should reside in the same package or adjust API/visibility per project conventions.

### Testing That Conflict Emits No Audit

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class FlowBoundaryShellTest {
    @Test
    void conflictDoesNotWriteSuccessAudit() {
        FlowBoundaryDemo.OrderPort fake =
            new FlowBoundaryDemo.OrderPort() {
                @Override
                public Optional<FlowBoundaryDemo.OrderSnapshot>
                        load(String id) {
                    return Optional.of(
                        new FlowBoundaryDemo.OrderSnapshot(
                            id, 3L,
                            List.of(new FlowBoundaryDemo.OrderLine(
                                100L, 1
                            ))
                        )
                    );
                }

                @Override
                public boolean saveIfVersionMatches(
                        String id, long expected, long total) {
                    return false;
                }
            };

        var audit = new FlowBoundaryDemo.InMemoryAudit();

        var outcome = FlowBoundaryDemo.process(
            "O-1", fake, audit
        );

        assertTrue(
            outcome instanceof FlowBoundaryDemo.Outcome.Conflict
        );
        assertTrue(audit.events().isEmpty());
    }
}
```

### Testing the Post-Commit Audit Gap

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class FlowBoundaryAuditFailureTest {
    @Test
    void auditFailureDoesNotUndoEarlierSave() {
        var initial = new FlowBoundaryDemo.OrderSnapshot(
            "O-1", 0L,
            List.of(new FlowBoundaryDemo.OrderLine(
                200L, 2
            ))
        );

        var port = new FlowBoundaryDemo.InMemoryOrderPort(
            initial
        );

        FlowBoundaryDemo.AuditPort brokenAudit = decision -> {
            throw new IllegalStateException("Audit sink is down");
        };

        assertThrows(
            IllegalStateException.class,
            () -> FlowBoundaryDemo.process(
                "O-1", port, brokenAudit
            )
        );

        // Write effect already happened before audit exception.
        assertEquals(400L, port.savedTotal());
    }
}
```

The final test does not “fix” the architecture; it provides **evidence that the current boundary is non-atomic**. Use it to motivate discussions about outboxes, transactions, or audit-pending states.

## 26. Evaluating Concurrent State Flows

An immutable snapshot can be built **inconsistently** if the source is modified mid-read. For instance, thread A updates price then quantity, while thread B interleaves reads to build `OrderSnapshot`.

```text
Thread A: price <- 1000
Thread B: read price = 1000
Thread B: read quantity = 3   (old or new value)
Thread A: quantity <- 4
```

The result can be a record that is **immutable yet fails to reflect an atomic state** of the source.

### What the Diagram Must Show

- **Source:** can there be multiple writers?
- **Read boundary:** transaction isolation, shared lock, or snapshot API?
- **Validation:** which data version is validated?
- **Write boundary:** where does atomic CAS/version check occur?
- **Failure branch:** how are version mismatches handled?

```mermaid
flowchart LR
  A["[R] Live mutable state"] --> B["[B] Consistent read"]
  B --> C["[V] Snapshot + Version"]
  C --> D["[P] Decision"]
  D --> E["[W] Atomic versioned write"]
  E --> F{"[C] Check"}
  F -->|Matched| G["Committed"]
  F -->|Mismatch| H["Conflict / reload"]
```

A lock placed solely inside the mapper **is insufficient** if SDK/DB writers do not use the same lock. Examine where data is owned and enforce consistency at the true ownership level.

## 27. Testing Flows Against Algebraic Laws

When the pure core uses `map`, `flatMap`, or `reduce`, do not only test single input–output pairs. Test the corresponding **composition laws**.

### `map` Laws

For a valid functor and appropriate pure functions:

\[
map(id,fa)\equiv fa
\]

\[
map(g,map(f,fa))\equiv map(g\circ f,fa).
\]

With Java `List`, you can collect two independent Streams into Lists and compare with `equals`.

### Reduction Laws

For a Semigroup's `combine` operation:

\[
combine(combine(a,b),c)=combine(a,combine(b,c)).
\]

For a Monoid, a two-sided identity element `e` is also required.

This is a critical design condition for split/merge flows in `reduce` or `Collector`. Subtraction is not associative; `double` addition has rounding error and is not strictly associative.

### `flatMap` Laws

With `Optional` and valid pure Optional-returning functions, you can test left identity, right identity, and associativity of bind. Note `Optional.map` has special `null` handling, so the condition that mappers never return null must be specified when testing corresponding composition laws.

**Connection to diagrams:** algebraic laws show whether you can **regroup or fuse** `P` steps while preserving meaning. Laws do not allow arbitrarily reordering effectful `R`/`W` steps.

## 28. Tracing Impure Flows with an “Effect Trace”

One way to read a diagram is to write down the trace of interactions:

```text
load(orderId)               [R]
mapper(entity -> snapshot)   [B; may need R/consistency]
calculate(snapshot)          [P]
saveIfVersion(...)           [W]
audit(decision)              [W]
```

Suppose you move `audit` before `save`. The computed numeric value might stay the same, yet **the effect trace has changed** and audit could record false events. The purity of `calculate` does not prove two traces are equivalent.

### Before-and-After Trace Comparison

| Criterion | Before | After |
| --- | --- | --- |
| ORM/SDK reads | Could hide inside mapper/getters | Placed at adapter |
| Money calculation | Mixed with entity and audit | `decideTotal(snapshot)` |
| Save total | Could use setter with unclear flush | Version-conditional write port |
| Audit | Might run before DB write | Explicitly after save / outbox policy |
| Overflow errors | Silent overflow or wrong sum | `Math.*Exact` reports error |
| Business testing | Needs ORM/DB or heavy mocks | Construct `OrderSnapshot` directly |
| Consistency testing | Unclear who owns consistency | Concentrated at adapter/transaction |

“After” does not necessarily have fewer steps. It is better **when boundaries and failure modes become explicit and verifiable**, not merely because it introduces more classes.

## 29. Security Boundaries and Sensitive Data

Effect diagrams should note **the category of data crossing edges**, without exposing actual secrets.

For example:

```text
[External API] --raw customer PII--> [Adapter]
[Adapter] --validated minimal value--> [Pure core]
[Pure core] --decision without secrets--> [Persistence command]
[Shell] --audit with redacted fields--> [Audit sink]
```

Design guidelines:

- Do not pass tokens/sessions/SDK clients into `OrderSnapshot` just to “pass the whole context”.
- Avoid logging full objects containing PII.
- Validate external inputs before passing them into pure calculations.
- Authorization to perform write commands must be checked at a layer with full user/request context.
- An immutable snapshot does not mean data **is cleared for disclosure**.
- Caching snapshots still requires TTLs, invalidation, and proper access control.

Purity boundaries are **computation boundaries**, not substitutes for **trust, authorization, and security boundaries**.

## 30. Boundary Costs: Do Not Optimize Blindly

Moving data from mutable beans into snapshots can increase allocation, especially on large datasets:

| Option | Benefit | Cost / risk |
| --- | --- | --- |
| Pass entity directly to core | Minimal initial conversion | Lazy I/O, aliasing, coupling |
| Copy entire graph | Clear state isolation | High RAM copy cost, N+1 queries, cyclic graphs |
| Snapshot only needed fields | Reduces coupling and excess data | Requires mapper and validation |
| Process in chunks at boundary | Bounds peak memory | Needs resource/orchestration management |
| Immutable persistent structures | Structural sharing | Dependencies and overhead |
| Push query/filter/sort to DB | Leverages indexes and pagination | DB semantics must match business rules |

Evaluate by:

- **Correctness:** is data consistent and versioned writes atomic?
- **Complexity:** does extra abstraction actually reduce hidden state?
- **Testability:** can the pure core be tested without I/O?
- **Latency:** does it introduce extra queries or network round-trips?
- **Throughput and allocation:** are large copies or collectors retaining too many objects?
- **Operations:** do audit/retry failures have clear recovery paths?

Do not try to force an entire system into a `P → P → P` diagram when it actually reads and writes state. Honesty about effects is a design virtue.

## 31. Using Diagrams in Design Reviews

A productive review can follow this sequence:

1. **Walk through a concrete business flow** with specific inputs and outputs.
2. **Draw the current data flow**, without hiding I/O calls.
3. **Label every node V/P/R/W/B/C**.
4. **Record state sources:** DB, cache, clock, SDK, globals, session.
5. **Map ownership/aliasing** of beans, collections, and resources.
6. **Pick suspicious spots** and inspect getter/callback source (do not guess).
7. **Draw a sequence diagram** for transactions, audit, retries, and async steps.
8. **Add failure branches:** not-found, invalid, conflict, timeout, unknown.
9. **Propose new boundaries** and specify adapter responsibilities.
10. **Tie each assumption to a test or infrastructure guarantee**.
11. **Compare trade-offs** in performance, maintainability, and consistency.
12. **List unverified items** and assign owners to verify them.

A diagram is **a model**. Keep it updated when implementations or external contracts change; never treat a pretty drawing as proof that the implementation is always right.

## 32. Boundary Verification Checklist

### Input Data Side

- [ ] Identified whether source is a value, mutable bean, ORM proxy, SDK, or file stream?
- [ ] Who owns the source, who may mutate it, and which threads can access it?
- [ ] Does mapping snapshot deeply enough to cover important mutable elements?
- [ ] Is there a transaction, shared lock, or consistent API during reads?
- [ ] Which branch handles invalid, missing, or `null` inputs?

### Pure Core Side

- [ ] Does the function use only provided values, reading no clock/DB/random/global state?
- [ ] Does the function avoid mutating inputs or updating shared state?
- [ ] Does usage of `map`/`flatMap`/`reduce` obey relevant laws?
- [ ] Are overflow, precision, nulls, time, and domain invariants controlled?
- [ ] Can it be tested with value objects without infrastructure mocks?

### Orchestration / Effect Side

- [ ] Are conditional writes atomic at the real data store?
- [ ] Are not-found / conflict / timeout / unknown outcome distinguished?
- [ ] Do retries have idempotency and termination bounds?
- [ ] Do audits/events have appropriate ordering and consistency protocols?
- [ ] Are resources closed and cancellation handled?
- [ ] Do async callbacks have explicit threads and lifecycles?
- [ ] Are edges carrying secrets/PII minimized and protected?
- [ ] Do tests observe both final state and failure paths?

## 33. Common Misconceptions When Diagramming Functional Flows

| Misconception | Why it is dangerous | Correction |
| --- | --- | --- |
| “`map` means pure” | Callback may do I/O | Open and inspect callback implementation |
| “Getters just read RAM” | ORM lazy load / SDK network calls | Mark `R` and check source contract |
| “A record guarantees a consistent snapshot” | Source may race during reads | Transactions / ownership |
| “`List.copyOf` deep-copies beans” | Aliases to mutable elements remain | Map each bean to an immutable value |
| “Pure calculation means pure service” | Shell still loads/saves/audits | Label `P` and `R`/`W` separately |
| “Version check via Java `if` is atomic” | Race between read and write | Conditional write in DB |
| “Auditing after save is atomic” | Audit can fail after commit | Outbox / reconciliation |
| “Retrying an immutable command won't duplicate” | Retries can duplicate effects | Idempotency key / protocol |
| “Happy-path tests passing is enough” | Conflicts and unknown outcomes untested | Sequence / failure testing |
| “Parallel Stream preserves order” | Scheduling and side effects vary | Order contract / collector rules |
| “Regrouping side effects like pure functions” | Changes I/O trace | Apply algebraic laws only to `P` |
| “Snapshots are always the latest data” | Source can change immediately after capture | Version/validation at write time |
| “Every exception means not found” | Loses root cause | Separate error branch |
| “Splitting flow into many boxes is good design” | Omits ownership and atomicity | Attach contracts to each edge |
| “Many design patterns are enough” | Patterns don't create purity or transactions | Verify correctness and responsibilities |
| “Writing ‘atomic’ on a diagram makes it real” | Code/DB may lack support | Integration tests and verification |
| “Copying everything is fast and safe” | N+1 queries and allocations | Scope snapshots appropriately |
| “One diagram replaces all testing” | Does not test real runtime | Test core, adapters, integration |

## 34. Flow Analysis and Diagramming Exercises

### Exercise 1 — Classify Functions

Classify each call below as `P`, `R`, `W`, or a combination:

```java
Math.abs(-10);
Instant.now();
repository.load("O-1");
logger.info("saved");
discount(snapshot, 10);
```

**Requirement:** explain why an API name or having a return value does not determine purity.

### Exercise 2 — Turn ORM Getters into a Boundary

Draw the current flow:

```text
OrderEntity.getLines -> mapToLong -> sum
```

Add steps so the calculation no longer depends on a live ORM entity.

### Exercise 3 — Mutable Data

Suppose `OrderSnapshot` holds `List<MutableLine>` and calls `List.copyOf`. Can the entire graph be considered immutable? Fix the ownership diagram.

### Exercise 4 — Concurrent Source Updates

Thread A updates price/quantity while thread B builds a snapshot. What node must be added to the diagram to express consistency?

### Exercise 5 — Version Mismatch

Draw two branches after `saveIfVersionMatches`: success and conflict. Should a conflict emit a “saved successfully” audit event?

### Exercise 6 — Post-Commit Audit

Which diagram helps explain “DB committed but audit was not sent”? Suggest a redesign when reliable auditing is required.

### Exercise 7 — Not Found vs. Network Drop

`load` returns `Optional.empty()` when not found, but throws an exception on timeout. Draw both branches and explain why not to merge them into one.

### Exercise 8 — Clock in the Pure Core

A function `isExpired(deadline)` calls `Instant.now`. Redraw it so `isExpired` becomes a pure function over values.

### Exercise 9 — `count` and Side Effects

Why must you never draw “`map` calls callback exactly N times” just because `count` follows it?

### Exercise 10 — Parallel Reduction

Draw two partitions, a combiner, and a final value. Which laws must the combine operation satisfy to yield equivalent results?

### Exercise 11 — Asynchrony

A `thenApply` callback invokes an audit service. Which labels for threads, errors, and cancellation must be added?

### Exercise 12 — Resources

`Files.lines(path)` appears inside `flatMap`. Who is responsible for closing the resource? Mark open/close points on the diagram.

### Exercise 13 — Security Boundary

SDK data includes tokens and PII. Does the diagram feeding the pure core need to carry every field?

### Exercise 14 — Completeness

A flowchart has Load → Compute → Save boxes without noting versions, errors, or ownership. Is it ready for concurrency sign-off?

### Exercise 15 — Before-and-After Comparison

Pick a real service. Create a four-column table `Step`, `Effect`, `Owner`, `Verification`, then draw the pure boundary according to requirements.

## 35. Exercise Guidelines

**Exercise 1.** `Math.abs(-10)` is `P` on `int` values; `Instant.now()` is `R` (clock); `repository.load` is `R`; `logger.info` is `W`; `discount(snapshot,10)` can be `P` **if its implementation uses only the stable snapshot with no effects**. The name `discount` alone proves nothing.

**Exercise 2.** Add `[R] repository.load/projection` → `[B] mapper inside appropriate transaction` → `[V] OrderSnapshot` → `[P] calculateTotal`. The core accepts no entities/proxies.

**Exercise 3.** `List.copyOf` does not deep-copy `MutableLine`. Add `[B] map each MutableLine to an immutable LineValue` before building the snapshot List.

**Exercise 4.** Draw `[B] consistent read` backed by a transaction/shared lock/atomic snapshot API, plus version tracking if using optimistic concurrency. Simply wrapping in `new OrderSnapshot(...)` is not enough.

**Exercise 5.** Only success proceeds to a commit-success audit per contract. Conflict goes to the Conflict branch or reload+recompute if policy permits; never emit a commit-success audit on conflict.

**Exercise 6.** A sequence diagram clarifies ordering and failure points. When audit must be reliable, consider an in-transaction outbox with an idempotent delivery worker, or another infrastructure-backed consistency mechanism.

**Exercise 7.** `Optional.empty` means `NotFound` per contract; timeout is an infrastructure failure. Keep them separate so callers handle them differently; never swallow exceptions into empty.

**Exercise 8.** `[R] Clock.instant()` → `[V] now`, then `[P] isExpired(deadline,now)`. Injecting `Clock` improves dependency management, but reading the clock still belongs to `R`.

**Exercise 9.** Stream intermediate operations are lazy; `count` may optimize away mappers when the source size is known. If a callback has side effects, invocation count is not part of `count`'s contract.

**Exercise 10.** Workers use local accumulators; combining needs associativity and the right identity for the `reduce`/collector form used. Floating-point `double` has rounding errors so bitwise associativity cannot be assumed; reproducibility requires its own policy.

**Exercise 11.** Add callback registration vs. execution timing, executor/thread, exceptional completion, cancellation/timeout, and handling already-emitted audits on retry. Effectful async callbacks still belong to the shell.

**Exercise 12.** The boundary owning the resource must use `try-with-resources` or equivalent closing. Do not leak resource-backed streams outside without lifecycle management; with `flatMap`, verify both inner and outer stream closing per API contract.

**Exercise 13.** No. Snapshots should hold only authorized, necessary business fields; tokens/sessions stay in protected adapters, and audits/logs are redacted per policy.

**Exercise 14.** Not yet. Missing snapshot consistency, optimistic writes, conflict/unknown outcomes, and ownership; verify repository/DB contracts and write concurrency tests.

**Exercise 15.** A solid answer labels every step as P/R/W/B/C, states every state owner, transaction boundary, exception/retry policy, and tests or infrastructure evidence. You do not need a pretty drawing; you need a **verifiable model**.

## 36. Design Handoff Table Template

When evaluating a new flow, you can fill out this table:

| Step | Input → Output | Tag | Owner | Critical contract | Verification |
| --- | --- | --- | --- | --- | --- |
| Load | ID → Entity/DTO | R | Repository | NotFound ≠ Timeout | Integration test |
| Snapshot | Entity → immutable value | B | Adapter | Consistent read, validate | Mutation/concurrency test |
| Decide | Snapshot → Decision | P | Domain | Same input → same value | Unit/property test |
| Save | Decision → result | W | Repository | Atomic version check | DB integration test |
| Audit | Committed decision → event | W | Event/Outbox | Consistency/idempotency | Failure/retry test |
| Respond | Outcome → HTTP response | C | Controller | Status/error mapping | API test |

**Design evaluation is complete when every row has an owner and evidence**, not when every cell is labeled “pure”.

## 37. Summary

**Drawing transformation flows alongside state and side-effect boundaries** turns functional programming thinking into a practical architectural evaluation tool. Data-flow diagrams show where data moves; ownership maps show who can mutate it; sequence diagrams show when side effects occur; state diagrams show state transition conditions. An effect-inventory table connects those drawings to testable contracts.

Explicitly label **V (value), P (pure transformation), R (read external state), W (write effect), B (boundary), and C (control)**. Convert live DTOs/ORM beans at adapters into sufficiently immutable, consistent snapshots, place domain logic in a pure core, and orchestrate writes, audits, retries, and cancellation in an imperative shell. A mapper/record does not guarantee consistency; a port does not create transactions; an immutable command does not prevent duplicate retries; a lazy pipeline does not guarantee callback execution counts.

Functor/Monad laws, associativity of `reduce`/collectors, and purity help reason about **`P` steps**. They cannot be applied blindly to **`R`/`W` I/O traces**. Trade-offs around performance, copying overhead, concurrency, security, caching, and resources still require independent measurement and verification.

**Core principle:** a good diagram tells reviewers **which values are transformed, which states can change, which effects happen, who owns each boundary, and what happens when a step fails**. When you answer those five questions and link them to code and tests, diagrams become valuable design evidence rather than mere decoration.
