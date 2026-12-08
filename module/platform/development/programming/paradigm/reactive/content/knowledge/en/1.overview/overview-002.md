# Overview

## From manual updates to change propagation through dependency relationships

In a conventional program, when data changes, the developer often has to manually locate related values and update them in the right order. This approach works for small workflows, but becomes hard to maintain when a single change affects many calculations, UI views, or services. Reactive thinking shifts the focus toward describing dependency relationships: when an input changes, values derived from that input are recomputed and new signals continue propagating to interested components.

This is an important shift in reactive programming. Instead of remembering every place that needs updating, we identify the data source, the transformations depending on that source, and the consumers of the result. In the Java ecosystem, Project Reactor provides publishers and operators to represent such streams of changes. The library itself does not automatically track every variable in a program; the required relationships must be modeled explicitly in the pipeline.

### 1. The problem with manual updates

Consider an order summary screen. The subtotal depends on item quantity and unit price:

\[
\text{subtotal} = \text{quantity} \times \text{unitPrice}
\]

If the quantity or unit price changes, the subtotal must be recalculated. In imperative code, the program typically updates each field and then calls a calculation method:

~~~java
import java.math.BigDecimal;

final class OrderSummary {
    private int quantity;
    private BigDecimal unitPrice;
    private BigDecimal subtotal;

    void changeQuantity(int nextQuantity) {
        quantity = nextQuantity;
        recalculate();
    }

    void changeUnitPrice(BigDecimal nextUnitPrice) {
        unitPrice = nextUnitPrice;
        recalculate();
    }

    private void recalculate() {
        subtotal = unitPrice.multiply(BigDecimal.valueOf(quantity));
    }
}
~~~

This code can work fine. However, every data-modification path must remember to call **recalculate()**. When discounts, shipping fees, and taxes are added, the calculation function can grow longer; when a new update path is introduced, the developer must remember to invoke the relevant steps correctly. If one branch forgets to recalculate or calculates in the wrong order, the UI might display an outdated subtotal while the quantity has changed.

A common fix is to centralize all calculations into a single function. That reduces formula duplication, but the program still has to actively call the function at every point that can alter an input. When multiple components are interested in a value, manually calling updates on each component also easily creates tight coupling.

### 2. Viewing data as a dependency network

Instead of treating data fields as independent cells, we describe which value is derived from which values. For an order, the relationships might be:

~~~text
Quantity ─────┐
              ├──> Subtotal ───> Discount ────┐
Unit price ───┘                               ├──> Total payment
Shipping method ──────> Shipping fee ─────────┘
~~~

Quantity and unit price are input data. Subtotal is derived from those two inputs; discount depends on subtotal and promotion rules; total payment depends on discount and shipping fee. The connecting lines represent dependency relationships.

When quantity changes, the change can propagate along the outgoing edges from the quantity node: subtotal is recalculated, discount rules are reapplied, and total payment is updated. When the shipping method changes, the shipping fee branch is recalculated and affects total payment. Branches that do not depend on the changed data do not need recalculation.

In a simple model, the dependency graph should be acyclic. If A depends on B, B depends on C, and C depends on A, the program has no clear evaluation order; changing one value can trigger infinite update loops. Reactive systems need to detect and prevent cycles or clearly define special semantics for such cases.

### 3. From update calls to propagation mechanisms

A reactive model typically has three types of components:

| Component | Role | Example in an order |
| --- | --- | --- |
| Source | Emits changes or new values | Quantity, unit price, shipping method |
| Derived value | Computed from one or more other sources | Subtotal, discount, shipping fee |
| Observer / consumer | Receives results to display or perform work | Checkout screen, invoice generation service |

When a source emits a new value, dependent components receive the signal and execute the declared transformation. The new result then becomes the input for the next step. That chain creates change propagation.

This process can be visualized through the following steps:

1. A source emits a new value, for example quantity changes from 2 to 3.
2. Calculations directly depending on quantity recognize the change and produce new results.
3. Calculations depending on the newly produced results continue executing.
4. Consumers receive the final results to update the UI, persist data, or send notifications.

The key point is that each step knows which data it depends on. As a result, calculation logic can be composed into a pipeline rather than scattering update commands across multiple processing branches.

### 4. Observer and Publisher–Subscriber

A familiar implementation of change propagation is the Observer pattern. Observing objects register with an event-emitting subject; when state changes, the subject notifies the observers. This pattern separates the source of changes from the components reacting to them.

Reactive Streams extends this signal-passing idea to asynchronous data streams. A Publisher emits signals according to a contract; a Subscriber receives the subscription, requests the number of elements it wants to consume, and handles elements, errors, or completion. The Subscription allows the subscriber to request more data or cancel the subscription. The data-request mechanism forms the basis for backpressure when the consumer processes slowly.

A simple Observer typically notifies that an object has changed; the observer may have to read the state again to learn the new value. A publisher in Reactive Streams directly emits elements over time and adheres to a signal protocol. With Project Reactor, we usually represent sources and transformations using **Mono** or **Flux**, then connect them with operators.

One should not assume that merely using Publisher–Subscriber makes every Java object automatically reactive. A regular field like **order.quantity** does not automatically emit an event when assigned a new value. We need to feed changes into an observable source, or use a state management mechanism that supports change notifications.

### 5. Modeling dependency relationships with Reactor

Suppose a system receives two update streams: quantity and unit price. Once both sources have emitted at least one value, each time either source emits a new value, we want to regenerate the order summary from the latest values of both sources.

**Flux.combineLatest** fits this relationship. The operator retains the most recent value from each source and invokes the combiner function whenever a new update arrives:

~~~java
import java.math.BigDecimal;

import reactor.core.publisher.Flux;

record OrderAmounts(
    BigDecimal subtotal,
    BigDecimal shipping,
    BigDecimal total
) {}

Flux<Integer> quantityUpdates = getQuantityUpdates();
Flux<BigDecimal> unitPriceUpdates = getUnitPriceUpdates();

Flux<OrderAmounts> orderAmounts =
    Flux.combineLatest(
        quantityUpdates,
        unitPriceUpdates,
        (quantity, unitPrice) -> {
            BigDecimal subtotal =
                unitPrice.multiply(BigDecimal.valueOf(quantity));
            BigDecimal shipping =
                subtotal.compareTo(new BigDecimal("500.00")) >= 0
                    ? BigDecimal.ZERO
                    : new BigDecimal("30.00");
            BigDecimal total = subtotal.add(shipping);

            return new OrderAmounts(subtotal, shipping, total);
        }
    );

orderAmounts.subscribe(System.out::println);
~~~

In the example, **getQuantityUpdates()** and **getUnitPriceUpdates()** represent methods returning publishers from actual data sources. They need to emit initial values so **combineLatest** has enough data to compute the first result. Afterward, when quantity or unit price changes, the operator uses the latest value from the changed source along with the most recent value from the other source to create a new **OrderAmounts**.

The dependency relationship is expressed directly in the pipeline: order amounts depend simultaneously on quantity and unit price. Shipping fee and total are computed from subtotal. If a new rule is added, we can extract the calculation into a separate **map** step or combine an additional publisher, depending on the business structure.

The example above illustrates how to model streams. In a real application, you must determine how sources provide initial values, how errors are handled, and when completion occurs. If only one source emits data while the other emits nothing, **combineLatest** cannot yet produce a result. When one source completes after having emitted a value, its last value can still be used to combine with subsequent updates from the remaining source.

### 6. Push, pull, and recomputation timing

There are two common ways to obtain derived values:

- **Pull:** when a consumer needs a result, it actively reads inputs and computes the value at that moment. This approach suits cases where computation is cheap and results do not need to be kept continuously up to date.
- **Push:** when an input changes, the source sends signals to dependent steps so they recompute and forward new results. This approach suits cases where multiple consumers need immediate notification when changes occur.

Many systems combine both. A source may push change notifications, while consumers only read or query details when needed. Which model to choose depends on change frequency, computation cost, desired latency, and the number of consumers.

In Reactor, stream transformation operators typically execute when signals flow through. Declaring a pipeline does not necessarily mean work is already running; with cold sources, subscription triggers consumption. Consumers can also subscribe independently, so you must consider whether each subscription re-triggers work or queries the source again.

### 7. Keeping results consistent when multiple inputs change together

Change propagation requires clear consistency rules. Suppose quantity and unit price are updated together in a single business operation. If they are emitted as two separate events, **combineLatest** may produce an intermediate result from the new quantity and old unit price, and then produce another result when the new unit price arrives. That intermediate result may be valid with respect to the event stream, but inappropriate if business rules require the two fields to change atomically.

When multiple fields form a single update unit, consider emitting a composite object instead of emitting each field independently:

~~~java
record OrderInput(int quantity, BigDecimal unitPrice) {}

Flux<OrderInput> orderInputUpdates = getOrderInputUpdates();

Flux<OrderAmounts> orderAmounts =
    orderInputUpdates.map(input -> {
        BigDecimal subtotal =
            input.unitPrice().multiply(BigDecimal.valueOf(input.quantity()));
        BigDecimal shipping =
            subtotal.compareTo(new BigDecimal("500.00")) >= 0
                ? BigDecimal.ZERO
                : new BigDecimal("30.00");
        return new OrderAmounts(
            subtotal,
            shipping,
            subtotal.add(shipping)
        );
    });
~~~

Each **OrderInput** element contains a consistent set of values. When an event arrives, the pipeline computes the result from that exact dataset, avoiding intermediate states caused by field-by-field updates. In systems with transactions or data versioning, a version number, effective timestamp, or transaction identifier can be added so consumers can verify ordering and consistency.

In addition, pay attention to:

- **Dependency cycles:** avoid letting derived results feed back to modify the very source that produced them without a clear stopping rule.
- **Duplicate updates:** if a source re-emits the same value, consider an operator like **distinctUntilChanged** when ignoring repeated values aligns with business rules.
- **Side effects:** keep computation steps as pure transformations whenever possible; place data writes or notifications in deliberate locations.
- **Consumption demand:** if a consumer is slow, choose a backpressure strategy suited to the data's meaning and resource limits.
- **Lifecycle:** cancel subscriptions when a consumer no longer needs data to avoid continuing processing or holding resources unnecessarily.

### 8. When is the change-propagation model useful?

This model is useful when multiple results depend on a set of frequently changing inputs: event-driven dashboards, order pricing computed from multiple components, workflow states aggregated across steps, or services needing to react to data arriving from multiple sources.

Before designing a pipeline, identify which data sources are primary data, which values are merely derived results, which consumers need to receive changes, and which updates must be treated as a single consistent unit. Then choose the appropriate stream combination and consumption policy. If data rarely changes and is only used in one place, direct updates may be simpler; if multiple components need to react over time, explicit dependency relationships make the system easier to extend and control.

This provides the foundation for continuing to learn how to combine multiple publishers with operators, coordinate execution on schedulers, handle errors in pipelines, and test signal propagation in Project Reactor.
