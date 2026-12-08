# Dependency Graphs and Change Propagation

In Functional Reactive Programming (FRP), a value can be defined in terms of other values and automatically update when its inputs change. Instead of calling functions one by one in an imperative command sequence to recompute UI or business state, we describe dependency relationships among values. The system tracks those relationships, identifies which parts are affected when an input changes, and propagates the new results to observers.

A dependency graph is the structure used to describe and execute these relationships. Nodes represent data sources or derived values; directed edges indicate that one value requires another value to be computed. When a source node changes, the system marks or recomputes dependent nodes in a valid order. This organization avoids recomputing the entire state when only one input changes, while clarifying where consistency, dependency cycles, and subscription lifecycles must be handled.

This topic belongs to the **Functional Reactive** chapter of `REACTIVE_PROGRAMMING`. The module covers asynchronous event streams, the Publisher–Subscriber contract, and backpressure in Reactive Streams, alongside practicing Mono, Flux, operator composition, schedulers, error handling, and pipeline testing in Java. Dependency graphs add an important perspective: how derived values are recomputed and how changes propagate in a reactive system.

## What Does a Dependency Graph Represent?

A dependency graph consists of the following components:

- **Source node:** a value supplied from outside, such as product price, quantity, tax rate, or user state.
- **Derived node:** a value computed from one or more other nodes using a function, such as subtotal, tax, or invoice total.
- **Dependency edge:** a directed relationship from an input value to the value that needs it.
- **Observer/consumer:** a component that subscribes to receive new values when a node it cares about changes.

For example, an invoice has unit price, quantity, and tax rate:

```mermaid
flowchart TD
    P[Unit price] --> S[Subtotal before tax]
    Q[Quantity] --> S
    S --> T[Tax amount]
    R[Tax rate] --> T
    S --> G[Total payment]
    T --> G
    G --> O[Invoice display]
```

In this graph, `Subtotal before tax` depends on unit price and quantity. `Tax amount` depends on subtotal and tax rate. `Total payment` depends on subtotal and tax amount. When unit price changes, the system can identify affected nodes by following edges from `Unit price`: subtotal, tax amount, total payment, and invoice display.

The graph describes data relationships, not necessarily threads or execution timing. A system may compute nodes synchronously, asynchronously, push-based, pull-based, or via a hybrid approach.

## Derived Values Should Be Described by Functions

FRP encourages expressing derived values as functions of current inputs. Example:

```java
import java.math.BigDecimal;

final class InvoiceCalculator {
    record InvoiceInputs(
        BigDecimal unitPrice,
        int quantity,
        BigDecimal taxRate
    ) {}

    record InvoiceView(
        BigDecimal subtotal,
        BigDecimal tax,
        BigDecimal total
    ) {}

    static InvoiceView calculate(InvoiceInputs input) {
        BigDecimal subtotal = input.unitPrice()
            .multiply(BigDecimal.valueOf(input.quantity()));
        BigDecimal tax = subtotal.multiply(input.taxRate());
        BigDecimal total = subtotal.add(tax);
        return new InvoiceView(subtotal, tax, total);
    }
}
```

`calculate` is a pure function: the same `InvoiceInputs` yields the same `InvoiceView`, and the function neither mutates its input nor produces external side effects. Purity allows the system to recompute a derived node whenever inputs change without worrying that an earlier calculation silently altered other state.

If a derivation function both computes a value and sends an email, writes to a database, or mutates a global variable, recomputation may repeat side effects. Therefore, separate the two: compute derived values with pure functions, then perform side effects at a clearly managed boundary.

## Propagating Changes from a Source Node

When `unitPrice` changes, a graph-tracking system can perform the following general steps:

1. Update the new value at the source node.
2. Find derived nodes reachable via dependency paths from that source node.
3. Mark affected nodes as needing recomputation, or place them in a computation queue.
4. Compute nodes in an order guaranteeing that each node's inputs already have their new values.
5. Publish the new snapshot or values to observers once related state has stabilized according to system policy.

For an acyclic graph, topological order is a valid evaluation order for derived nodes: a node is computed only after the nodes it depends on. The system does not necessarily have to recompute every node in the graph; it can recompute only the subset of nodes in the affected region.

```text
Unit price change
      |
      v
Mark subtotal for recomputation
      |
      v
Compute new subtotal
      |
      +------> Compute new tax amount
      |                  |
      +------------------+----> Compute new total payment
                                      |
                                      v
                               Update display
```

If multiple nodes depend on the same input, they form branches. Independent branches can be computed in parallel if the system ensures consistent input reads and prevents publishing misleading intermediate states.

## Push, Pull, and Hybrid Models

A dependency graph can be executed using several strategies. Each strategy balances latency, computation volume, and state-tracking overhead differently.

| Strategy | How It Works | Advantages | Considerations |
|---|---|---|---|
| Push | When a source changes, notifications propagate down to dependent nodes and trigger computation | Derived values update early; observers receive changes quickly | May compute branches with no active observers; rapid consecutive changes can trigger redundant computations |
| Pull | When a consumer needs a value, the system checks and recomputes nodes marked stale | Avoids computing unused branches | Consumer may have to wait for computation at read time |
| Push-pull | Changes push invalidation state downward; values are computed only on demand or at a stabilization phase | Combines avoiding redundant work with controlled updates | Requires managing dirty state, caching, and computation order |

### Push: update immediately when the source changes

In the push model, changes at a source node are forwarded to derived nodes. Each notified node can recompute and notify downstream nodes. This model fits when observers need new values quickly and the number of dependent branches is bounded.

If a source emits a dense burst of changes, eager push can recompute the same node many times. For example, a user drags a quantity slider through values 2, 3, 4, 5; if every change triggers computation and rendering, the system may do extensive work when ultimately only value 5 matters.

### Pull: compute only on read demand

In the pull model, when a source changes, the system marks affected derived nodes as stale/dirty. Only when an observer requests a value does the system recompute the necessary nodes. If a branch has no consumer, it may never be computed.

Pull suits values queried infrequently or graphs with many rarely used branches. In return, the first read after invalidation may incur the computation cost.

### Push-pull: mark first, compute upon stabilization

A hybrid strategy pushes invalidation signals immediately when a source changes, but defers computing values until demand arises or until the end of a transaction/batch. As a result, multiple related changes can be coalesced into a single computation.

The key distinction is that invalidation and recomputation are separate concerns. A node may be marked dirty multiple times within a batch yet only need to be recomputed once after all inputs finish updating.

## Avoiding Glitches When Multiple Inputs Change

A glitch is an inconsistent intermediate value that appears when dependent branches update at different times. Consider the graph:

```mermaid
flowchart TD
    A[Input A] --> C[Node C = A + B]
    B[Input B] --> C
    C --> D[Node D = C * 2]
```

Suppose a business operation updates both A and B simultaneously. If the system publishes the new A first, node C may be computed using the new A and the old B. Then the new B arrives and C is computed again. A consumer observing D might receive an intermediate value that corresponds to no intended business snapshot.

To avoid glitches, a system can use one or more techniques:

- **Transaction/batch:** group related updates, apply all inputs, and then compute and publish derived values.
- **Stabilization phase:** mark dirty nodes first, then compute in topological order after all changes in the current turn have been recorded.
- **Version/snapshot:** attach a version to input data and publish results only when dependencies are computed from the same valid snapshot.
- **Coalesce:** merge consecutive invalidations so each node recomputes only once per processing turn.

Evaluating in topological order alone is not enough if inputs change across separate turns and intermediate results are still published. A transaction boundary or stabilization rule is needed to determine when a new snapshot is considered complete.

### Distinguishing a glitch from intentional partial updates

Not every intermediate value is a bug. A dashboard might intentionally display each change as soon as it arrives. In that case, `price` updating before `quantity` is a valid observed state of two independent streams. A glitch only occurs when the application treats multiple changes as one atomic logical update, yet the system publishes an old/new mix as though it were a complete snapshot.

Define input semantics clearly: do fields change independently, or is a group of fields updated as a transaction? If atomic calculation is required, emit a new state object containing all related fields or use a transaction/batch mechanism at the source.

## Dynamic Dependency Graphs

In some applications, the set of dependencies changes based on data. For example, a tax value may depend on customer type: domestic customers use tax rate A, while international customers use tax rate B. When the conditional branch changes, the effective dependency graph changes as well.

```text
customerType ──> select tax branch
                    |
          ┌─────────┴─────────┐
          v                   v
   domesticRate          internationalRate
          └─────────┬─────────┘
                    v
                taxAmount
```

A system supporting dynamic dependency tracking must update edges when the execution branch changes: unsubscribe from old dependencies and subscribe to new dependencies. If old edges remain, changes in an unused branch can trigger unnecessary recomputations; if new edges are omitted, the result will not update when the new dependency changes.

With dynamic graphs, pay attention to:

- Removing old dependencies when a branch no longer reads them.
- Registering new dependencies when a branch starts using them.
- Avoiding listener/subscription leaks from discarded branches.
- Handling dependency changes within the same transaction to avoid publishing half-old, half-new snapshots.
- Detecting new cycles that may appear after edges are restructured.

## Dependency Cycles and Feedback Loops

Dependency graphs used for derived computations are normally expected to be DAGs (directed acyclic graphs). When A depends on B and B depends on A, no topological order exists to compute each node once.

```mermaid
flowchart LR
    A[Node A] --> B[Node B]
    B --> A
```

Cycles can cause infinite recomputation, continuous change emission, or undefined initial values. If a problem genuinely requires feedback, it must be modeled explicitly with a time rule or convergence algorithm, such as using the previous step's value, delaying by one tick, bounding iteration count, or solving for a fixed point with a convergence criterion.

Avoid accidentally creating cycles by having an observer receive a derived value and write back to the very source it depends on. If input normalization is needed, place normalization rules at the data ingestion boundary or separate input state from derived state.

## Incremental Computation and Caching Derived Values

When a source node changes, recomputing the entire graph can be wasteful. Incremental computation only recomputes nodes within the affected dependency region. A derived node can retain its computed value and dependency version state to check whether its cache is still valid.

For example, if `shippingAddress` changes but the invoice total depends only on price, quantity, and tax rate, the system does not need to recompute the invoice total. It only needs to update the shipping branch and values that actually depend on the address.

Common techniques include:

1. **Dirty marking:** mark affected derived nodes as stale.
2. **Memoization:** cache pure function results by input values or dependency versions.
3. **Equality check:** if the new value equals the old value under comparison rules, further propagation can be halted.
4. **Coalescing:** group multiple changes before recomputing.
5. **Subgraph recomputation:** traverse only the dependent subgraph from changed sources to observers needing updates.

Equality suppression must use the right semantics. If two objects differ in identity yet are equal by value, identity comparison may emit unnecessary changes. Conversely, if a comparator ignores a meaningful field, the system may fail to notify about a genuinely needed change.

Caches also require a clear lifecycle. If the graph retains references to observers or unused dependencies, objects may not be garbage collected. When a consumer unsubscribes, the system must remove unneeded listeners/edges or retain them only when a long-lived owner is explicitly defined.

## Connecting Graph Ideas with `Flux.combineLatest`

In Reactor, `Flux.combineLatest` combines changing streams and computes a value from the latest element of each source. This is a useful way to express a value derived from multiple event streams:

```java
import java.math.BigDecimal;
import reactor.core.publisher.Flux;

Flux<BigDecimal> priceChanges = priceEvents();
Flux<Integer> quantityChanges = quantityEvents();

Flux<BigDecimal> subtotalChanges = Flux.combineLatest(
    priceChanges,
    quantityChanges,
    (price, quantity) -> price.multiply(BigDecimal.valueOf(quantity))
);
```

`combineLatest` waits for each source to emit at least one value; thereafter, each time one source emits a new value, it combines that new value with the latest value from the other source. The result is a stream of subtotals changing with the inputs.

This is a latest-value stream combination operation, not a complete FRP dependency graph. It does not inherently provide multi-source transactions or guarantee that two independent streams update atomically. If `priceChanges` and `quantityChanges` are two separate streams, a change in one source can produce an intermediate subtotal with one side's new value and the other side's old value. If business logic requires a consistent snapshot, emit an object containing both `price` and `quantity` as one update unit or group them through an appropriate synchronization mechanism.

Example using a unified state stream:

```java
record InvoiceInputs(BigDecimal price, int quantity) {}

Flux<InvoiceInputs> inputChanges = invoiceInputEvents();

Flux<BigDecimal> subtotalChanges = inputChanges
    .map(input -> input.price()
        .multiply(BigDecimal.valueOf(input.quantity())));
```

Each `InvoiceInputs` element is a complete snapshot. When price or quantity changes, the source emits a new state object. Downstream computes the subtotal from the same snapshot and therefore never mixes two different input versions.

## Distinguishing Value Graphs from Event Streams

An FRP graph typically describes time-varying values and the relationships among them. An event stream describes occurrences emitted over time. The two concepts can work together, but they are not identical:

| Aspect | Value/Behavior in FRP | Event Stream in Reactive Streams |
|---|---|---|
| Meaning | Current value and how it changes over time | Sequence of emitted signals/elements |
| Querying | Can read current value depending on the model | Usually consumes elements as they are emitted |
| Dependency relationships | Can be tracked as a graph among derived values | Described by operator chains and composed Publishers |
| Backpressure | Depends on the FRP system and update mechanism | Has the Reactive Streams demand contract if the Publisher complies |
| Consistency | May support transactions, glitch-free propagation, or snapshots | Depends on how streams are combined and designed synchronization policies |

Reactor `Flux` is an event-stream abstraction under Reactive Streams. Using `map`, `combineLatest`, `scan`, or `share` can approximate some dependency relationships, but it does not automatically provide all the semantics of an FRP signal graph such as dynamic dependency tracking, transactional propagation, or glitch freedom.

## Error Handling in a Dependency Graph

If a function computing a derived node throws an exception, the system must determine how far the error propagates. Options include:

- Mark the derived node in an error state and propagate the error to dependent observers.
- Retain the most recent value along with metadata indicating stale/error if the UI needs to keep showing old data.
- Use an explicit, meaningful fallback value if business rules permit.
- Isolate errors within one branch so independent branches continue operating.

Do not replace an error with a default value that consumers cannot distinguish from valid data. For instance, if tax calculation fails, setting tax to 0 can make the invoice display an incorrect total with no warning.

In Reactor, an error inside a regular `map` is a terminal error for the subscription. If individual elements or branches must recover independently, isolate them using an inner Publisher and place `onErrorResume` in the proper scope. If a source stream emits a terminal error, downstream operators do not automatically continue receiving new elements from that terminated subscription.

## Observer and Dependency Lifecycle

Registering an observer creates reference links among sources, derived nodes, and consumers. When a consumer is no longer interested, it must unsubscribe to avoid:

- Sources continuing to emit data to a consumer that has left the screen.
- Old listeners holding references to views or services no longer in use.
- Graph branches continuing to compute despite having no observers.
- Multiple subscriptions creating duplicate side effects or duplicate listeners.

In Reactor, subscribing returns a `Disposable` allowing cancellation of a subscription:

```java
import reactor.core.Disposable;

Disposable subscription = subtotalChanges.subscribe(this::renderSubtotal);

// When the screen or component no longer needs the data:
subscription.dispose();
```

Disposing the subscription stops consumption on that branch and propagates cancellation upstream per operator contracts. If a stream is shared with other consumers, cancellation by one consumer does not necessarily cancel the shared source while other consumers remain. With a custom dependency graph, track observer counts and detach edges/listeners when no owners remain.

## Testing Change Propagation

A test for a dependency graph should verify not only final values, but also update scope and whether intermediate states are allowed to appear.

### Testing a pure derivation function

```java
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class InvoiceCalculationTest {
    @Test
    void derivesSubtotalTaxAndTotalFromOneSnapshot() {
        InvoiceCalculator.InvoiceInputs input = new InvoiceCalculator.InvoiceInputs(
            new BigDecimal("100.00"),
            2,
            new BigDecimal("0.10")
        );

        InvoiceCalculator.InvoiceView view = InvoiceCalculator.calculate(input);

        assertEquals(new BigDecimal("200.00"), view.subtotal());
        assertEquals(new BigDecimal("20.0000"), view.tax());
        assertEquals(new BigDecimal("220.0000"), view.total());
    }
}
```

This test verifies that the pure derivation function computes all values from a single input snapshot. In a real project, `BigDecimal` scale can be normalized according to currency rules and an appropriate comparator used when scales differ but numeric values are equivalent.

### Testing a derived value stream

```java
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

record PriceQuantity(BigDecimal price, int quantity) {}

class DerivedStreamTest {
    @Test
    void emitsDerivedValueForEachCompleteInputSnapshot() {
        Flux<BigDecimal> subtotals = Flux.just(
                new PriceQuantity(new BigDecimal("10"), 2),
                new PriceQuantity(new BigDecimal("12"), 2)
            )
            .map(input -> input.price()
                .multiply(BigDecimal.valueOf(input.quantity())));

        StepVerifier.create(subtotals)
            .expectNext(new BigDecimal("20"), new BigDecimal("24"))
            .verifyComplete();
    }
}
```

The test uses a complete input snapshot for each update, so each subtotal is computed from a consistent pair of price and quantity. For pipelines combining multiple independent streams via `combineLatest`, explicitly test the initial value, update order, and any intermediate states that may be emitted.

### Testing batching and glitches

If the system supports transactions or batching, write tests that update multiple sources in the same transaction and verify that observers only receive a snapshot after the transaction ends. When using virtual time or custom schedulers, control schedulers in tests to avoid depending on `Thread.sleep`.

Cases to verify:

- Changing one source recomputes only derived nodes that depend on it.
- A node with multiple upstreams publishes results only after transaction inputs stabilize.
- Multiple invalidations in the same batch do not cause the same node to recompute redundantly.
- Dynamic dependencies are added and removed properly when conditional branches change.
- Cycles are detected or handled by defined feedback rules.
- Unsubscribed observers stop receiving signals and do not hold unnecessary resources.
- Errors in one branch propagate or recover within the designed scope.

## Common Design Mistakes

**Recomputing the whole graph when one input changes.** This is easy to implement but wasteful for large graphs. Track dependencies and recompute only affected regions when optimization is needed.

**Using derivation functions with side effects.** Recomputation can invoke side effects multiple times. Keep computation functions pure and perform side effects at a separate boundary.

**Assuming topological order automatically eliminates all glitches.** If inputs change across multiple turns and intermediate values are published immediately, consumers can still observe mixed old/new snapshots. Transactions, a stabilization phase, or versioning are required.

**Mistaking `combineLatest` for a multi-source transaction.** It combines the latest values whenever any stream emits; it does not ensure independent streams update atomically.

**Failing to detach dynamic dependencies.** Stale listeners or edges can cause redundant computations and retain references, leading to memory leaks.

**Allowing unintended cycles.** Cycles can cause infinite updates or non-convergence. Use a DAG for derived values or model feedback with explicit time/convergence rules.

**Leaving state and observers unbounded.** Caches, dependencies, and subscriptions can hold data longer than necessary. Manage lifecycles and unsubscribe when consumers depart.

**Swallowing computation errors with ambiguous fallbacks.** A default value can appear valid even though the actual result could not be computed. Preserve error state or metadata clear enough for consumers to handle.

## Self-Check

1. What roles do source nodes, derived nodes, and dependency edges play in a graph?
2. Why should functions computing derived values be pure and free of side effects?
3. How do push, pull, and push-pull models differ regarding computation timing?
4. How do glitches occur when two inputs change together while branches update separately?
5. Why is topological order alone insufficient to guarantee consistent snapshots if the system publishes intermediate values?
6. When is dynamic dependency tracking needed, and what happens if old edges are not removed?
7. Why do dependency cycles cause problems for computing derived values?
8. How does `Flux.combineLatest` help combine multiple changing streams, and why does it not automatically guarantee multi-source transactions?
9. When an observer unsubscribes, what relationships must the system release or update?

By modeling data as a dependency graph, you can trace propagation paths from sources to derived values, recompute only affected parts, and control when snapshots are published. Combining pure functions, batching, dependency tracking, and observer lifecycles makes reactive systems more predictable when multiple values change simultaneously.
