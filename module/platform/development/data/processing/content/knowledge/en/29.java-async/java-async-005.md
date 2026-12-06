# Choosing `thenApply`, `thenCompose`, or `thenCombine` Based on Data Relationships

In **DATA_PROCESSING**, a pipeline may read data from files, databases, or APIs, validate records, normalize them, join with reference tables, and aggregate results. Many steps are pure transformations on already-available data; some steps must **wait for asynchronous I/O that depends on a prior result**; other inputs can be **loaded independently and combined**. Java's `CompletableFuture` provides three ways to connect these steps:

- **`thenApply`**: given an already-available result, apply a **regular transformation function** to produce the next value.
- **`thenCompose`**: given an already-available result, use it to **initiate/select the next asynchronous operation**, and flatten the resulting Future into the chain.
- **`thenCombine`**: given **two data-independent `CompletionStage`s**, wait for both to succeed and combine **both values** into a single result.

This lesson in the **Java Async** chapter focuses on **choosing operators based on data relationships**, rather than syntax preferences or method names. The material sits within the **DATA_PROCESSING** module: normalization, filtering, transformation, grouping, joining, batch and event-stream processing, state, time windows, load control, error handling, and result verification. Examples use **Java 17**, combining `CompletableFuture`, Collections, the Stream API, `ExecutorService`, and controlled aggregations.

**Short rule:** Ask "Does the next step need the previous value to **compute a value** (`thenApply`), to **make an async call** (`thenCompose`), or is there **another independent source** to wait on and **join** (`thenCombine`)?" A correct dependency graph matters more than switching every operator to its `Async`-suffixed variant.

## 1. Three Data Relationships, Three Composition Styles

Suppose we are processing order `O42`:

~~~text
(A) Synchronous transformation on a result
    loadOrderAsync(O42) ---> normalizeOrder(Order)
                           thenApply(Order -> NormalizedOrder)

(B) Asynchronous task depending on a prior value
    loadOrderAsync(O42) ---> fetchCustomerAsync(order.customerId())
                           thenCompose(Order -> CompletionStage<Customer>)

(C) Two independent data sources then joined
    loadOrderAsync(O42) ---------------------+
                                             +--> enrich(Order, ExchangeRates)
    loadExchangeRatesAsync(snapshotId) -----+
                                            thenCombine
~~~

Decision table:

| Question | Choose | Input Function | Result |
|---|---|---|---|
| Have **one Future** and only need to transform its produced value? | `thenApply` | `Function<T,U>` | `CompletableFuture<U>` (when receiver is `CompletableFuture`) |
| Have **one Future**; next step must use `T` to call a service returning a Future/Stage? | `thenCompose` | `Function<T,? extends CompletionStage<U>>` | Future of **U**, without nested Futures |
| Have **two `CompletionStage`s** already determined that **do not need each other's result to start**? | `thenCombine` | `BiFunction<T,U,V>` | Future of result **V** after both succeed |
| Want to wait for **many Futures** and then collect their values? | `allOf` or combined `thenCombine` | Depends on strategy | `allOf` returns `CompletableFuture<Void>`; must extract each branch's result |
| Only care about whichever branch succeeds first? | `applyToEither` and related family, if contract fits | Single-value function | Not equivalent to joining all required data |

**"Independent" means independent in data-initialization requirements**, not necessarily independent in resources: two sources may share a database pool, network, and quota; `thenCombine` does not automatically solve overload.

## 2. Getting the Types Right: `T`, `U`, and `CompletionStage<U>`

In the snippet below, `loadOrderAsync`, `fetchCustomerAsync`, and `loadRatesAsync` are assumed APIs, fully defined in the practice program later. `Order` and `Customer` are data records; `NormalizedOrder` is the post-normalization value.

~~~java
CompletableFuture<Order> orderFuture =
        loadOrderAsync("O42");

// 1 -> 1 value: Order -> NormalizedOrder
CompletableFuture<NormalizedOrder> normalized =
        orderFuture.thenApply(this::normalizeOrder);

// 1 -> 1 stage: Order -> CompletionStage<Customer>
CompletableFuture<Customer> customer =
        orderFuture.thenCompose(
                order -> fetchCustomerAsync(order.customerId()));

// 2 independent stages -> 1 value:
CompletableFuture<ExchangeRates> rates =
        loadRatesAsync("rates-S42");

CompletableFuture<EnrichedOrder> enriched =
        orderFuture.thenCombine(
                rates,
                (order, table) -> enrich(order, table));
~~~

Here is the difference between a **value-producing function** and an **async-computation-producing function**:

~~~text
thenApply:
  CompletableFuture<T> + (T -> U)
         -> CompletableFuture<U>

thenCompose:
  CompletableFuture<T> + (T -> CompletionStage<U>)
         -> CompletableFuture<U>

thenCombine:
  CompletableFuture<T> + CompletionStage<U> + ((T,U) -> V)
         -> CompletableFuture<V>
~~~

When the receiver is `CompletableFuture<T>`, the Java API returns `CompletableFuture<U>` in these calls. When coding against the `CompletionStage<T>` interface, the return type of equivalent methods is `CompletionStage<U>`; call `toCompletableFuture()` only when specific operations require it and the implementation supports it appropriately.

### Do Not Infer Independence from Temporal Ordering

Suppose we must call the customer API using `customerId` **from `Order`**. You cannot properly call `fetchCustomerAsync` before reading `Order`, so this is a **dependent relationship** → `thenCompose`.

Conversely, if the daily exchange-rate table is known from `reportSnapshotId` **before** reading `Order`, it can be loaded in parallel with `Order` and combined via `thenCombine`. If the currency code or effective timestamp is known only **after reading `Order`**, loading the exact rate version is once again a dependent operation, so use `thenCompose` (optionally followed by `thenApply` on return).

## 3. `thenApply`: Processing an Already-Completed Value

Visualization:

~~~text
CompletionStage<RawOrder>
     |
     +-- thenApply(validateAndNormalize)
     |
CompletionStage<NormalizedOrder>
~~~

Code:

~~~java
CompletableFuture<List<String>> raw =
        CompletableFuture.completedFuture(
                List.of(" VN ", " SG ", "VN "));

CompletableFuture<List<String>> normalized =
        raw.thenApply(values -> values.stream()
                .map(String::trim)
                .filter(s -> !s.isEmpty())
                .toList());

System.out.println(normalized.join());
// [VN, SG, VN]
~~~

Here `thenApply` **does not initiate any new I/O task**. It takes a `List` and builds another `List` via the Java Stream API. Using `thenApply` is natural for short, pure transformations that run once data is available.

### What If the Transformation Function Returns a Future?

~~~java
CompletableFuture<Order> order = loadOrderAsync("O42");

// Wrong desired type: Future nested in Future.
CompletableFuture<CompletableFuture<Customer>> nested =
        order.thenApply(
                o -> fetchCustomerAsync(o.customerId()));
~~~

`thenApply` simply uses the **lambda's return value** as the result. If the lambda returns `CompletableFuture<Customer>`, the outer type becomes `CompletableFuture<CompletableFuture<Customer>>`. It **does not await the inner Future**, and outer error/timeout handling becomes convoluted.

Better:

~~~java
CompletableFuture<Customer> customer =
        order.thenCompose(
                o -> fetchCustomerAsync(o.customerId()));
~~~

**Never choose `thenCompose` just to "look more async."** If the callback returns `Customer` directly, `thenApply` is right; `thenCompose` requires the callback to return a `CompletionStage<Customer>`.

### Do Not Use `thenApply` for Long Blocking I/O

~~~java
CompletableFuture<Order> stage =
        orderFuture.thenApply(order -> {
            // WRONG if this is a long blocking call:
            return blockingHttpClient.getCustomer(order.customerId());
        });
~~~

This compiles, yet the callback performs **blocking** work and can occupy the thread completing the preceding stage. `thenApplyAsync(..., executor)` can offload blocking work to a dedicated pool, but **does not make a blocking I/O call non-blocking**. When an API actually returns a Future, prefer `thenCompose` to chain it.

## 4. `thenCompose`: Next Step Uses Previous Result to Open Another Stage

Example: load an order, then load the customer using the ID found in the order:

~~~java
CompletableFuture<Customer> customer =
        loadOrderAsync("O42")
                .thenCompose(order ->
                        fetchCustomerAsync(order.customerId()));
~~~

Flow:

~~~text
loadOrderAsync("O42")
           |
           v
       Order O42
           |
           v
fetchCustomerAsync(O42.customerId)
           |
           v
        Customer
~~~

The second stage **cannot be properly initiated** before `Order.customerId` is available. `thenCompose` chains the second stage into the overall result without creating a nested future.

### Two-Step Dependency Chain Example

~~~java
CompletableFuture<Invoice> invoice =
        loadOrderAsync("O42")
                .thenCompose(order ->
                        loadCustomerAsync(order.customerId())
                                .thenCompose(customer ->
                                        createInvoiceAsync(order, customer)));
~~~

There are two dependencies:

1. Loading the customer requires `order.customerId`.
2. Creating the invoice requires **both `order` and `customer`** once both are ready.

Data dependencies do not need to be expressed as `join` calls inside callbacks. Calling `join` inside a continuation to wait on another Future can **block threads** and cause deadlock/thread starvation if the pool is small or tasks have cyclic dependencies.

### Using `thenCompose` for Conditional Async Workflows

~~~java
CompletableFuture<RoutingResult> routed =
        validateAsync(raw)
                .thenCompose(validation -> {
                    if (validation.isValid()) {
                        return writeAcceptedAsync(validation.value());
                    }
                    return writeQuarantineAsync(validation.reason());
                });
~~~

Both branches return the same type `CompletionStage<RoutingResult>`. One of the two is chosen **after validation completes**; this is a **dependent, conditional** relationship, not two independent Futures suited for `thenCombine`.

**Business note:** `thenCompose` expresses activation ordering; it **does not automatically guarantee** that sink writes are transactional, idempotent, or committed under a shared checkpoint. The `writeAcceptedAsync` API must return a Future that completes according to the exact *commit receipt* contract defined by the system.

## 5. `thenCombine`: Two Independent Sources Then Joined

If we already know:

- `orderId = O42`;
- `ratesSnapshotId = rate-S42`;
- `Order` and the exchange-rate table can be read **without depending on each other's result**;

we can initiate both Futures immediately:

~~~java
CompletableFuture<Order> orderFuture =
        loadOrderAsync("O42");

CompletableFuture<Rates> ratesFuture =
        loadRatesAsync("rate-S42");

CompletableFuture<EnrichedOrder> enriched =
        orderFuture.thenCombine(
                ratesFuture,
                (order, rates) -> enrich(order, rates));
~~~

Diagram:

~~~text
Time --->
loadOrderAsync ------- Order -----------+
                                         +-- enrich() -> EnrichedOrder
loadRatesAsync --- Rates ---------------+
~~~

The `enrich` continuation is triggered when **both stages complete normally**. The two load calls can overlap if the source/executor allows it and both are genuinely initiated prior to combining.

### `thenCombine` Does Not Launch Futures for You

If you write:

~~~java
CompletableFuture<Order> a = loadOrderAsync("O42");
CompletableFuture<Rates> b = loadRatesAsync("rate-S42");
return a.thenCombine(b, this::enrich);
~~~

`a` and `b` have already been created/started by the `load...Async` methods depending on their implementation; `thenCombine` **only registers the dependency and join operation**. If one Future never completes, the combined stage may also wait forever without a timeout/cancellation policy.

### `thenCombine` Does Not Replace Join Semantics

A data join still requires defining:

- Same tenant/namespace?
- Which snapshot/version of the rate table?
- Using **as-of event time** or latest rate?
- How are missing/duplicate keys handled?
- Can reference data drift between the two fetches?
- Are result cardinality and rate-selection conditions guaranteed?

Both Futures completing successfully proves only that **two fetch operations returned results** per their contracts; it does not prove the data is **consistent on the same snapshot**.

## 6. When Reference Data Depends on Order, Use Compose, Not Direct Combine

Suppose `Rates` must be looked up by `currency` and `eventTime` inside `Order`, which are unknown before loading:

~~~java
CompletableFuture<EnrichedOrder> enriched =
        loadOrderAsync("O42")
                .thenCompose(order ->
                        loadRateAsync(
                                order.currency(),
                                order.eventTime())
                                .thenApply(rate ->
                                        enrich(order, rate)));
~~~

Flow:

~~~text
Order ID
   -> loadOrderAsync
   -> Order(currency, eventTime)
   -> loadRateAsync(currency, eventTime)
   -> Rate
   -> enrich(Order, Rate)
~~~

Here:

- `thenCompose` **awaits an async lookup that depends on Order**.
- `thenApply` **transforms the already-available Order + Rate into EnrichedOrder**.
- You cannot properly initiate `loadRateAsync(currency, eventTime)` upfront if the input lacks currency/eventTime.

### Yet You Can Still Use `thenCombine` Inside `thenCompose`

If after reading `Order`, you have **two lookups independent of each other**, though both require `Order` for their keys:

~~~java
CompletableFuture<EnrichedOrder> enriched =
        loadOrderAsync("O42")
                .thenCompose(order -> {
                    CompletableFuture<Rate> rateFuture =
                            loadRateAsync(order.currency(), order.eventTime());
                    CompletableFuture<Customer> customerFuture =
                            loadCustomerAsync(order.customerId());

                    return rateFuture.thenCombine(
                            customerFuture,
                            (rate, customer) ->
                                    enrich(order, rate, customer));
                });
~~~

**Dependency graph**:

~~~text
loadOrder
   |
   +---- loadRate(order.currency,time) -------+
   |                                          +--> enrich
   +---- loadCustomer(order.customerId) ------+
~~~

Combining **outer `thenCompose` + inner `thenCombine`** clarifies that both lookups **depend on Order** yet are **independent of each other** once Order is known. There is no need to force the whole pipeline into a single operator.

## 7. Choose by Dependency Graph (DAG), Not by Code Length

Consider three source steps and two transformation steps:

~~~mermaid
flowchart TD
  A["loadOrderAsync(orderId)"] --> B["normalizeOrder(order)"]
  B --> C["loadPriceAsync(order.sku, order.time)"]
  A --> D["loadCustomerAsync(order.customerId)"]
  C --> E["computeRevenue(order, price)"]
  D --> F["buildOutput(revenue, customer)"]
  E --> F
~~~

An attempt with `CompletableFuture` might look like:

~~~java
CompletableFuture<Order> order = loadOrderAsync(orderId);

CompletableFuture<Order> normalized =
        order.thenApply(this::normalizeOrder);

CompletableFuture<Price> price =
        normalized.thenCompose(o ->
                loadPriceAsync(o.sku(), o.eventTime()));

CompletableFuture<Customer> customer =
        normalized.thenCompose(o ->
                loadCustomerAsync(o.customerId()));

CompletableFuture<Output> output =
        price.thenCombine(
                customer,
                (p, c) -> makeOutput(p, c));
~~~

However, `makeOutput(p, c)` **has lost its reference to `Order`** if `Output` needs `Order`; you must carry context forward or structure a nested stage appropriately:

~~~java
CompletableFuture<Output> output =
        normalized.thenCompose(o -> {
            CompletableFuture<Price> p =
                    loadPriceAsync(o.sku(), o.eventTime());
            CompletableFuture<Customer> c =
                    loadCustomerAsync(o.customerId());

            return p.thenCombine(c,
                    (priceValue, customerValue) ->
                            makeOutput(o, priceValue, customerValue));
        });
~~~

**Design around returned data**: every step must have all values required to compute accurately, not just wait on the right number of Futures. When many context fields flow through a pipeline, define intermediate records such as `OrderContext`, `PricedOrder`, or `EnrichedOrder` instead of mutable variables outside callbacks.

## 8. `thenApply` Differs from `thenApplyAsync`; Same for Compose/Combine

Key overloads:

~~~java
future.thenApply(fn);
future.thenApplyAsync(fn);
future.thenApplyAsync(fn, executor);

future.thenCompose(fn);
future.thenComposeAsync(fn);
future.thenComposeAsync(fn, executor);

future.thenCombine(other, fn);
future.thenCombineAsync(other, fn);
future.thenCombineAsync(other, fn, executor);
~~~

These answer two **different** questions:

1. **What is the data relationship?** → Apply, Compose, or Combine.
2. **Where and under what execution policy does the continuation run?** → Non-Async, default Async, or Async with `Executor`.

| Variant | Continuation Scheduling | Note |
|---|---|---|
| `thenApply(fn)` | May run on the thread completing the previous stage or the thread registering/completing it as appropriate | No guaranteed thread name |
| `thenApplyAsync(fn, ex)` | Submits callback to `ex` | Requires an executor with clear capacity/lifecycle |
| `thenCompose(fn)` | Callback creates the next stage upon prior completion; no separate executor specified | Returned stage decides where actual I/O/work runs |
| `thenComposeAsync(fn, ex)` | Callback creating the next stage is scheduled on the executor | Does not make blocking inner I/O non-blocking |
| `thenCombine(other, fn)` | Callback runs after both inputs complete normally, no executor specified | May run on a completion-related thread |
| `thenCombineAsync(other, fn, ex)` | Combining callback is scheduled on the executor | Useful when combining is CPU-bound or thread isolation is needed |

Overloads `...Async(fn)` **without an executor** use `CompletableFuture`'s default asynchronous execution facility, typically `ForkJoinPool.commonPool()` (though runtimes may use another mechanism depending on specification and configuration). Never rely on specific thread names.

### "Async" Does Not Guarantee Faster Execution

For `String::trim` or reading a field, submitting callbacks to a thread pool can add scheduling overhead. Conversely, running heavy CPU work or blocking I/O on a source's completion thread can stall other stages. Measure and allocate resources according to actual workload characteristics.

### Never Block in a Callback on the Same Small Pool

If a pool has only one worker and a callback calls `join` to wait for another task **submitted to that exact same pool**, the system can enter **thread starvation/deadlock**:

~~~java
future.thenApply(value -> {
    CompletableFuture<Result> next =
            CompletableFuture.supplyAsync(
                    () -> slowWork(value), singleThreadExecutor);
    return next.join(); // Risks blocking the worker needed to run next.
});
~~~

Prefer `thenCompose(value -> CompletableFuture.supplyAsync(..., executor))` to express **asynchronous dependencies without blocking threads via `join`**. `thenCompose` cannot fix **logical dependency cycles** or an already saturated executor; inspect the entire DAG and capacity.

## 9. A Single Future Can Serve as Input to Multiple Branches

A `CompletableFuture<T>` differs from `Stream<T>`:

- `Stream` is a **one-shot** pipeline that generally cannot execute two terminal operations.
- `CompletableFuture` represents a **result that becomes available**; multiple dependent stages can register callbacks on the same Future, each receiving the result upon completion.

Valid example:

~~~java
CompletableFuture<Order> orderFuture = loadOrderAsync("O42");

CompletableFuture<String> idFuture =
        orderFuture.thenApply(Order::id);

CompletableFuture<String> regionFuture =
        orderFuture.thenApply(Order::region);

CompletableFuture<Summary> combined =
        idFuture.thenCombine(regionFuture, Summary::new);
~~~

There is no "CompletableFuture already consumed" error as with the Stream API. However, **callbacks can execute concurrently**, and mutating a shared mutable object held inside the Future's result introduces data races. Use **immutable records** or proper synchronization/ownership.

### Shared Results Can Be Mutable

If `CompletableFuture<List<Order>>` completes with a mutable `ArrayList`, two dependent callbacks receive **references to the exact same `List`**, not automatic deep copies. Never let callback A remove elements while callback B aggregates over the list.

If you need a snapshot:

~~~java
CompletableFuture<List<Order>> immutableSnapshot =
        rawFuture.thenApply(List::copyOf);
~~~

`List.copyOf` creates an unmodifiable collection over those references, **not a deep copy** of mutable `Order` elements. Use immutable models and pinned source manifests for reproducible logic.


## 10. Java 17: Standalone Program Using All Three Operators Properly

This example simulates a pipeline that fetches an `Order` and an independent exchange-rate snapshot, normalizes the `Order` (synchronous transform), and then invokes a customer lookup requiring `customerId` from the `Order`. Once all data is ready, it computes USD revenue and creates a report row. Data fetches are simulated using `CompletableFuture.supplyAsync` on an executor; **no real network/DB calls are made**.

Save the full code to `AsyncRelationDemo.java`:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class AsyncRelationDemo {

    record Order(
            String id,
            String customerId,
            String region,
            String currency,
            BigDecimal amount) {}

    record Customer(String id, String tier) {}

    record Rates(
            String snapshotId,
            Map<String, BigDecimal> toUsd) {}

    record ReportRow(
            String orderId,
            String region,
            String customerTier,
            BigDecimal usdAmount) {}

    static CompletableFuture<Order> loadOrderAsync(
            String orderId, ExecutorService io) {
        return CompletableFuture.supplyAsync(() -> {
            if (!"O42".equals(orderId)) {
                throw new IllegalArgumentException("Unknown order");
            }
            return new Order(
                    "O42", "C7", " sg ", "sgd",
                    new BigDecimal("200.00"));
        }, io);
    }

    static CompletableFuture<Rates> loadRatesAsync(
            String snapshotId, ExecutorService io) {
        return CompletableFuture.supplyAsync(
                () -> new Rates(
                        snapshotId,
                        Map.of(
                                "SGD", new BigDecimal("0.75"),
                                "USD", BigDecimal.ONE)),
                io);
    }

    static CompletableFuture<Customer> loadCustomerAsync(
            String customerId, ExecutorService io) {
        return CompletableFuture.supplyAsync(() -> {
            if (!"C7".equals(customerId)) {
                throw new IllegalArgumentException(
                        "Unknown customer");
            }
            return new Customer("C7", "GOLD");
        }, io);
    }

    static CompletableFuture<BigDecimal> loadSpotRateAsync(
            String currency, ExecutorService io) {
        return CompletableFuture.supplyAsync(() -> {
            if (!"SGD".equals(currency)) {
                throw new IllegalArgumentException(
                        "Unknown currency");
            }
            return new BigDecimal("0.75");
        }, io);
    }

    static Order normalize(Order order) {
        Objects.requireNonNull(order, "order");
        return new Order(
                order.id().trim(),
                order.customerId().trim(),
                order.region().trim().toUpperCase(Locale.ROOT),
                order.currency().trim().toUpperCase(Locale.ROOT),
                order.amount());
    }

    static ReportRow build(
            Order order, Rates rates, Customer customer) {
        BigDecimal rate = rates.toUsd().get(order.currency());
        if (rate == null) {
            throw new IllegalArgumentException(
                    "Rate missing: " + order.currency());
        }

        BigDecimal usd = order.amount()
                .multiply(rate)
                .setScale(2, RoundingMode.HALF_EVEN);

        return new ReportRow(
                order.id(), order.region(),
                customer.tier(), usd);
    }

    public static void main(String[] args) {
        ExecutorService io = Executors.newFixedThreadPool(3);
        try {
            // Two independent sources: Order and Rates.
            CompletableFuture<Order> normalized =
                    loadOrderAsync("O42", io)
                            .thenApply(AsyncRelationDemo::normalize);

            CompletableFuture<Rates> rates =
                    loadRatesAsync("FX-S42", io);

            // Customer depends on Order's id (compose).
            // Rates and Customer can be joined (combine).
            CompletableFuture<ReportRow> row =
                    normalized.thenCompose(order -> {
                        CompletableFuture<Customer> customer =
                                loadCustomerAsync(
                                        order.customerId(), io);

                        return rates.thenCombine(
                                customer,
                                (rateSnapshot, c) ->
                                        build(order, rateSnapshot, c));
                    });

            // Case where rate lookup actually requires currency
            // from Order -> compose, cannot start early.
            CompletableFuture<BigDecimal> dependentRate =
                    normalized.thenCompose(order ->
                            loadSpotRateAsync(order.currency(), io));

            System.out.println("ROW=" + row.join());
            System.out.println(
                    "DEPENDENT_RATE=" + dependentRate.join());
            System.out.println(
                    "RATE_SNAPSHOT=" + rates.join().snapshotId());
        } finally {
            io.shutdown();
        }
    }
}
~~~

Run with Java 17:

~~~text
javac --release 17 AsyncRelationDemo.java
java AsyncRelationDemo
~~~

The final output is **deterministic** in this example (independent of which thread runs first):

~~~text
ROW=ReportRow[orderId=O42, region=SG, customerTier=GOLD, usdAmount=150.00]
DEPENDENT_RATE=0.75
RATE_SNAPSHOT=FX-S42
~~~

### Why Did This Example Choose These Operators?

1. `loadOrderAsync` and `loadRatesAsync` are **started separately** because the order source and rates snapshot are independent once both IDs are known.
2. `thenApply(AsyncRelationDemo::normalize)` transforms `Order` into a normalized `Order` **without opening a new Future**.
3. `normalized.thenCompose(...)` needs `Order`'s `customerId` to call `loadCustomerAsync`.
4. Inside the callback, `rates.thenCombine(customer, ...)` takes **two results independent of each other once Order is available**, and then calls `build(order, rates, customer)`.
5. `dependentRate` illustrates a case where the rate **cannot be preloaded** because the currency comes from `Order`; `thenCompose` is right here.
6. One `CompletableFuture<Order> normalized` can feed **two dependent stages** (`row` and `dependentRate`); it is not one-shot like a Java Stream.
7. `BigDecimal` is used for monetary math with explicit scale and rounding—never `double` for currency amounts.
8. `io.shutdown()` is called after `join` on the branches in the example. In production, enforce deadline/shutdown policies and handle any Futures that may still be running after timeout.
9. Results are **printed**, not committed to a database or broker; do not call this an exactly-once pipeline or checkpointed job.

## 11. Wrong Choices That Still Compile

### Mistake 1 — `thenApply` Creating a Nested Future

~~~java
CompletableFuture<CompletableFuture<Customer>> nested =
        loadOrderAsync("O42")
                .thenApply(order ->
                        loadCustomerAsync(order.customerId()));
~~~

If you expected `CompletableFuture<Customer>` and the code returns `CompletableFuture<CompletableFuture<Customer>>`, replace `thenApply` with `thenCompose`. Calling `join` twice to "patch" nested Futures obscures flow unnecessarily and can block threads.

### Mistake 2 — `thenCompose` for Ordinary Computation

~~~java
// Callback returns BigDecimal, not CompletionStage<BigDecimal>:
future.thenCompose(order ->
        order.amount().multiply(rate)); // type error
~~~

Use `thenApply(order -> order.amount().multiply(rate))`. Do not wrap plain values in `CompletableFuture.completedFuture(value)` just to make every step look like `thenCompose` when no stage selection or real Future is involved.

### Mistake 3 — `thenCombine` When the Second Stage Needs the First Stage's Result

~~~java
CompletableFuture<Order> order = loadOrderAsync("O42");

// Cannot know the right customerId before having Order.
// These are NOT two independent sources ready to join.
CompletableFuture<Customer> customer =
        loadCustomerAsync("UNKNOWN");
~~~

Do not force `thenCombine` just because there are two `load...Async` calls. Use `order.thenCompose(o -> loadCustomerAsync(o.customerId()))` or an equivalent structure preserving the true dependency.

### Mistake 4 — Launching Futures "in Parallel" Yet Waiting Sequentially

~~~java
Order o = loadOrderAsync("O42").join();
Rates r = loadRatesAsync("FX-S42").join();
return enrich(o, r);
~~~

These two calls are **initiated sequentially** because the second starts only after the first `join` finishes. If they are truly independent, initiate both first:

~~~java
CompletableFuture<Order> o = loadOrderAsync("O42");
CompletableFuture<Rates> r = loadRatesAsync("FX-S42");
return o.thenCombine(r, this::enrich);
~~~

Even when started early, actual overlap depends on the source and executor. `thenCombine` does not turn a blocking API into a non-blocking one.

### Mistake 5 — Hiding Side Effects Inside `thenApply`

~~~java
CompletableFuture<Void> saved = orderFuture.thenApply(order -> {
    database.save(order);  // may block or have unclear commit semantics
    return null;
});
~~~

This may run, yet `Void` does not prove `save` produced a durable receipt if the API only enqueues asynchronously. If `saveAsync` returns `CompletionStage<CommitReceipt>`, use `thenCompose` so the final Future reflects actual commit completion.

## 12. Selection Table by Input Count and Data Relationship

| Pipeline Scenario | Data Relationship | Solution |
|---|---|---|
| Parse raw JSON bytes into a DTO | Have `RawBytes` → `DTO` | `thenApply(parse)` |
| Trim, normalize ID, validate locally | Have `Order` → `NormalizedOrder` | `thenApply(normalize)` |
| Use `customerId` to read customer via async API | Customer lookup depends on `Order` | `thenCompose` |
| Use `eventTime` to look up as-of rate via async API | Lookup depends on record | `thenCompose` |
| Rule/config version already known from run manifest | Config loads independently of Orders | `thenCombine` |
| Load Orders snapshot and reference concurrently | Both sources independent if snapshot keys known | `thenCombine` |
| After reading `Order`, call rate and customer concurrently | Both depend on `Order`, independent of each other | Outer `thenCompose` + inner `thenCombine` |
| Validate returns `CompletableFuture<Decision>` | Async stage | `thenCompose` |
| Validate returns synchronous `Decision` | Pure computation | `thenApply` |
| Two Futures can return independently, need both | AND-join | `thenCombine` |
| One Future fails, query fallback async automatically | Error-dependent async workflow | `exceptionallyCompose` (Java 12+) or `handle` + compose |
| Wait on 10 partitions | Many required Futures | `allOf` + extract results, with bounded in-flight limit |
| Only log on completion | Observation, no value transform | `whenComplete`, no error recovery |
| Convert errors into valid result with reason | Success/failure as data | `handle` or `exceptionally` per contract |

## 13. How Do Errors Propagate Across Composition Operators?

### `thenApply`: Error Upstream or Inside Mapper

~~~java
CompletableFuture<Integer> failed =
        CompletableFuture.<String>failedFuture(
                new IllegalArgumentException("INVALID_INPUT"))
                .thenApply(String::length);
~~~

The mapper is not invoked because upstream completed **exceptionally**. The `failed` Future continues carrying the failure.

If the mapper throws an exception, the dependent Future also completes exceptionally:

~~~java
CompletableFuture<Integer> parsed =
        CompletableFuture.completedFuture("oops")
                .thenApply(Integer::parseInt);
// parsed completes exceptionally with NumberFormatException.
~~~

### `thenCompose`: Error in First Stage or Second Stage

~~~java
CompletableFuture<Customer> customer =
        loadOrderAsync("O42")
                .thenCompose(order ->
                        loadCustomerAsync(order.customerId()));
~~~

- If `loadOrderAsync` fails, the `thenCompose` callback is not called.
- If the callback creates a Future and that Future fails, the resulting Future from `thenCompose` carries the error.
- If the callback itself throws an exception or returns `null` instead of a valid stage, the composition cannot complete normally.

### `thenCombine`: One Required Branch Missing

~~~java
CompletableFuture<Output> combined =
        left.thenCombine(right, this::join);
~~~

- The `join` function runs only when **both** inputs complete normally.
- If one branch fails, the combined stage cannot produce a normal join result.
- **Do not assume immediate fail-fast when the first branch fails** while the other is still pending: exact completion timing and propagation details of the dependent stage should not replace overall timeouts.
- `thenCombine` does not cancel the remaining query, roll back written outputs, or quarantine the broken branch.

### Distinguishing Exception-Handling Methods

| Method | Receives What? | What Can It Do? |
|---|---|---|
| `exceptionally(ex -> fallback)` | Exception (when upstream fails) | Recover with a **value of type T** |
| `handle((value, ex) -> result)` | Value or exception | Turn both success and failure into a result |
| `whenComplete((value, ex) -> sideEffect)` | Value or exception | Observe/run side cleanup; **does not replace** failure by default |
| `exceptionallyCompose(ex -> fallbackStage)` | Exception | Recover with a **`CompletionStage<T>`** |
| `thenApply/thenCompose` | Value on success | Do not handle upstream exceptional completions directly |

**Do not recklessly use `exceptionally(ex -> null)`** just to keep the pipeline moving: `null` can hide severe data corruption. In `DATA_PROCESSING`, separate transient retries, validation errors, missing references, permanent poison records, and unknown-outcome sinks.

## 14. Treating Errors as Data: Never Hide Failed Records

Example converting into an explicit result type:

~~~java
record Outcome<T>(T value, String errorCode) {
    static <T> Outcome<T> ok(T value) {
        return new Outcome<>(value, null);
    }

    static <T> Outcome<T> failed(String errorCode) {
        return new Outcome<>(null, errorCode);
    }

    boolean success() {
        return errorCode == null;
    }
}

CompletableFuture<Outcome<ReportRow>> inspected =
        rowFuture.handle((row, error) -> {
            if (error == null) {
                return Outcome.ok(row);
            }
            // In production, classify and persist cause/correlation.
            return Outcome.failed("ENRICHMENT_FAILED");
        });
~~~

Returning `Outcome.failed` is **a processing outcome**, not automatically a durable DLQ record. If the source was already ACKed while the failed output sits only in heap, a crash will lose the record. You need an error envelope with source identity, retry budget, durable side output/quarantine, and a checkpoint policy.

### Choose Fallbacks by Semantics, Not Just Compilability

A failed exchange-rate lookup **must not** automatically fall back to `BigDecimal.ONE` and publish wrong revenue. A valid fallback might be a **verified cached snapshot** with version and TTL, or transitioning the record to `WAITING_REFERENCE`.

A missing display email field might legitimately fall back to `"unknown"` if the contract allows it. The two cases differ because their business impact differs. `exceptionally`/`handle` are merely mechanisms; **data semantics are decided by the application**.

## 15. Timeout Does Not Mean Underlying Work Has Stopped

`CompletableFuture` provides:

~~~java
CompletableFuture<Result> query =
        fetchAsync()
                .orTimeout(3, TimeUnit.SECONDS);
~~~

When the deadline expires, `orTimeout` completes the Future exceptionally with `TimeoutException`. However:

- `orTimeout` **mutates the receiver `CompletableFuture` itself**; if multiple dependent stages share that Future, understand the blast radius.
- A Future timeout **does not guarantee cancelling the actual HTTP/DB task**. Background work may keep running, consuming resources, or producing side effects.
- For business-critical queries, distinguish **task deadline**, **pipeline deadline**, and **commit deadline**.
- If a single consumer needs a private timeout without altering a shared Future, use `source.copy().orTimeout(...)` (Java 9+) and handle the derived Future; this still does not cancel the running source.
- `completeOnTimeout(fallback, timeout, unit)` completes normally with a fallback on expiration; use only when that fallback is **approved by business rules**.

### Shared Exchange-Rate Snapshot Example

~~~java
CompletableFuture<Rates> ratesShared =
        loadRatesAsync("FX-S42");

// Only this report branch times out after 2 seconds,
// without forcing other branches to see ratesShared timed out.
CompletableFuture<Rates> ratesForReport =
        ratesShared.copy()
                .orTimeout(2, TimeUnit.SECONDS);
~~~

Do not fall back to the latest rate if the report requires snapshot `FX-S42`. A lookup timeout proves only that **no result arrived within the deadline**, not that the rate record does not exist.

## 16. Cancellation and Retry Are Not Orchestrated by Composition Alone

`CompletableFuture.cancel(boolean)` transitions the Future into the cancelled state if successful, yet does not guarantee the underlying I/O task, remote transaction, or worker actually stops. Specifically, `CompletableFuture` does not use the `mayInterruptIfRunning` flag to interrupt executing tasks, unlike `FutureTask`.

~~~java
CompletableFuture<Result> running = startAsyncWork();
boolean markedCancelled = running.cancel(true);
// Do not assume the remote DB rolled back or HTTP stopped.
~~~

To cancel physically, the client/transport needs a cancellation API, and you must handle **unknown outcomes** for writes that may have already completed on the server.

### Retries Must Classify Errors

- **Transient:** connection drop, 503, temporary pool exhaustion — bounded retry with backoff/jitter.
- **Permanent input error:** bad schema, unparseable amount — fix at source or quarantine with reason.
- **Reference missing:** need exact version of reference data, do not default to latest.
- **Sink timeout after write:** may have committed — look up commit receipt/idempotency key before retrying.
- **Business conflict:** same `eventId` with differing payload/revision — handle conflict/correction rather than overwriting silently.

Java 17 includes `exceptionallyCompose` to return a fallback asynchronous stage:

~~~java
CompletableFuture<Customer> recovered =
        loadCustomerAsync(customerId)
                .exceptionallyCompose(error ->
                        loadCustomerFromVerifiedCacheAsync(customerId));
~~~

Valid only if the fallback cache has matching version, freshness, and access permissions. Never write `exceptionally(error -> null)` to let every pipeline report "success" when output is actually missing.

## 17. `CompletableFuture` Does Not Throttle Load or Provide Backpressure

A mistake when processing millions of records:

~~~java
List<CompletableFuture<Enriched>> tasks =
        millionOrders.stream()
                .map(o -> loadCustomerAsync(o.customerId())
                        .thenApply(c -> enrich(o, c)))
                .toList();
~~~

This code can instantiate massive numbers of Futures, callbacks, network requests, and pending outputs simultaneously. **`thenCompose` solves dependency, not in-flight limits**. **`thenCombine` joins two results, not Future creation rates**.

Important bounds to enforce:

- In-flight records/bytes, including raw payloads and decoded objects.
- HTTP/DB requests, connections, per-tenant/key rate limits, and source partitions.
- Executor worker count **and queue capacity**. `Executors.newFixedThreadPool` typically uses an unbounded queue.
- Retry attempts, backoff scheduling, deadlines, task timeouts, and physical transport cancellation.
- Result staging/response buffer sizes and source offset gaps awaiting commit.
- DLQ capacity and retention for unrecoverable errors.

### For Finite Batches, Processing in Waves Is Easy to Reason About

~~~text
Input N records, maxInFlight=B

Wave 1: 0..B-1       -> start B pipelines -> wait/validate
Wave 2: B..2B-1      -> start B pipelines -> wait/validate
Wave 3: ...          -> start at most B -> wait/validate
~~~

Waves keep **concurrently initialized pipelines** bounded, though they can suffer **head-of-line blocking** if one record in a wave is slow. For long-running event streaming, you need demand/admission control, bounded queues, per-key state, and per-partition commit frontiers; never load an unbounded stream into a `List` to run waves.

## 18. Java 17: Bounded Async Batch Program

The following example creates at most two pipelines before waiting on a wave. Each pipeline calls `fetchFactAsync`, uses the `Fact`'s currency to start `fetchRateAsync` (**`thenCompose`**), and then builds `PricedFact` (**`thenApply`**). No real network calls are made.

Save as `BoundedAsyncBatchDemo.java`:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class BoundedAsyncBatchDemo {
    record Fact(String id, String currency, BigDecimal amount) {}
    record PricedFact(String id, BigDecimal usdAmount) {}

    static CompletableFuture<Fact> fetchFactAsync(
            Fact fact, ExecutorService io) {
        return CompletableFuture.supplyAsync(() -> fact, io);
    }

    static CompletableFuture<BigDecimal> fetchRateAsync(
            String currency, ExecutorService io) {
        return CompletableFuture.supplyAsync(() -> {
            return switch (currency) {
                case "USD" -> BigDecimal.ONE;
                case "SGD" -> new BigDecimal("0.75");
                default -> throw new IllegalArgumentException(
                        "Unknown currency: " + currency);
            };
        }, io);
    }

    static CompletableFuture<PricedFact> process(
            Fact fact, ExecutorService io) {
        return fetchFactAsync(fact, io)
                .thenCompose(read ->
                        fetchRateAsync(read.currency(), io)
                                .thenApply(rate ->
                                        new PricedFact(
                                                read.id(),
                                                read.amount()
                                                        .multiply(rate)
                                                        .setScale(2,
                                                                RoundingMode.HALF_EVEN))));
    }

    static List<PricedFact> runWaves(
            List<Fact> input, int maxInFlight,
            ExecutorService io) {
        if (maxInFlight <= 0) {
            throw new IllegalArgumentException("maxInFlight <= 0");
        }
        List<PricedFact> result = new ArrayList<>();

        for (int from = 0; from < input.size();
                from += maxInFlight) {
            int to = Math.min(input.size(),
                    from + maxInFlight);

            List<CompletableFuture<PricedFact>> wave =
                    input.subList(from, to).stream()
                            .map(fact -> process(fact, io))
                            .toList();

            CompletableFuture<?>[] all =
                    wave.toArray(new CompletableFuture<?>[0]);

            CompletableFuture.allOf(all).join();

            for (CompletableFuture<PricedFact> task : wave) {
                result.add(task.join());
            }
        }
        return List.copyOf(result);
    }

    public static void main(String[] args) {
        List<Fact> input = List.of(
                new Fact("E1", "USD", new BigDecimal("100.00")),
                new Fact("E2", "SGD", new BigDecimal("200.00")),
                new Fact("E3", "USD", new BigDecimal("50.00")),
                new Fact("E4", "SGD", new BigDecimal("80.00")),
                new Fact("E5", "USD", new BigDecimal("20.00")));

        ExecutorService io = Executors.newFixedThreadPool(3);
        try {
            List<PricedFact> priced = runWaves(input, 2, io);

            BigDecimal total = priced.stream()
                    .map(PricedFact::usdAmount)
                    .reduce(BigDecimal.ZERO, BigDecimal::add)
                    .setScale(2, RoundingMode.HALF_EVEN);

            System.out.println("OUTPUT=" + priced);
            System.out.println("TOTAL_USD=" + total);
            System.out.println("OUTPUT_COUNT=" + priced.size());
        } finally {
            io.shutdown();
        }
    }
}
~~~

With Java 17:

~~~text
javac --release 17 BoundedAsyncBatchDemo.java
java BoundedAsyncBatchDemo
~~~

Output:

~~~text
OUTPUT=[PricedFact[id=E1, usdAmount=100.00], PricedFact[id=E2, usdAmount=150.00], PricedFact[id=E3, usdAmount=50.00], PricedFact[id=E4, usdAmount=60.00], PricedFact[id=E5, usdAmount=20.00]]
TOTAL_USD=380.00
OUTPUT_COUNT=5
~~~

**Interpreting the limits accurately:** Each wave launches at most two pipelines; `allOf` finishes normally when every pipeline in the wave succeeds. `join` sits solely in the **batch driver**, never blocking a callback holding a pool worker needed by other tasks. If a wave fails, the method throws an exception and does not return a partial result; the example omits quarantine/sink transactions. The entire input still resides in RAM. If multiple callers invoke `runWaves` concurrently, limiting two pipelines per caller does **not** limit the whole application to two requests. Production requires shared admission control, durable results/side outputs, and separate checkpoint/commit tracking.

## 19. How `thenCombine` and `allOf` Differ for Multi-Source Fan-in

### Two Typed Results

~~~java
CompletableFuture<Enriched> joined =
        ordersFuture.thenCombine(
                ratesFuture, this::enrich);
~~~

`thenCombine` directly passes **two normally completed values** to `BiFunction<T,U,V>`, making it ideal for joining two data branches.

### Three or More Sources

~~~java
CompletableFuture<A> a = fetchAAsync();
CompletableFuture<B> b = fetchBAsync();
CompletableFuture<C> c = fetchCAsync();

CompletableFuture<Report> result =
        CompletableFuture.allOf(a, b, c)
                .thenApply(ignored ->
                        buildReport(a.join(), b.join(), c.join()));
~~~

`allOf` accepts a set of Futures and returns `CompletableFuture<Void>`. It **does not carry a result list**; inside the callback that runs only after `allOf` completes normally, `a`/`b`/`c` have already succeeded so calling `join()` there does not block further. On failure, `allOf` skips the success `thenApply` callback; to inspect **all errors**, collect per-branch outcomes instead of only catching a single `CompletionException`.

`allOf` does not throttle load. For ten thousand Futures, enforce admission limits before creating them rather than calling `allOf` over everything at once.

### Combining Compose and Combine in Larger Graphs

~~~java
CompletableFuture<Report> report =
        fetchOrderAsync(orderId)
                .thenCompose(order -> {
                    CompletableFuture<Price> price =
                            fetchPriceAsync(order.sku(), order.eventTime());
                    CompletableFuture<Customer> customer =
                            fetchCustomerAsync(order.customerId());

                    return price.thenCombine(customer,
                            (p, c) -> buildReport(order, p, c));
                });
~~~

Here both lookups **depend on `Order`** yet are **independent of each other**. If a reference snapshot is already known from the run manifest before `Order`, starting that lookup **before** `fetchOrderAsync` or outside `thenCompose` can shorten the critical path, provided the snapshot contract remains valid.

## 20. Distinguishing Data Dependency from Control Dependency

A step needing data from the previous step:

~~~text
Parse raw -> Order.customerId -> Customer lookup
~~~

This is a **data dependency**. `thenCompose` expresses it clearly because the next Future must be constructed from `Order`.

A step needing only confirmation that the previous step finished, **without needing its value**:

~~~text
Write audit record -> then publish signal
~~~

This is a **control dependency**; you can still use `thenCompose(receipt -> publishAsync(...))` when the follow-up is async, or `thenRun`/`thenAccept` when the callback returns no value and the contract is satisfied. Never use `thenCombine` to run publish concurrently with audit if publish must happen **after commit**.

### Conditional Tasks: Choosing Only One Branch

~~~java
CompletableFuture<RouteReceipt> routed =
        validateAsync(raw)
                .thenCompose(validation -> {
                    if (validation.valid()) {
                        return writeAcceptedAsync(validation.value());
                    }
                    return writeQuarantineAsync(validation.reason());
                });
~~~

Use `thenCompose` because the validation result determines **which stage to run**. Launching both `writeAcceptedAsync` and `writeQuarantineAsync` and calling `thenCombine` would trigger both side effects, violating routing semantics.

### Composition Cannot "Fix" Cyclic Dependencies

If A needs B's output and B needs A's output, the DAG **contains a cycle** with no starting input. `thenCompose` cannot break a dependency cycle; `thenCombine` can wait forever. Fix the state model, bootstrap mechanism, or dependency decomposition first.

## 21. Future Completion Order Differs from Source Offset and Business Version Order

A source `P0` has three events:

~~~text
P0 offset 10: slow lookup -> done after 900 ms
P0 offset 11: fast lookup -> done after 50 ms
P0 offset 12: fast lookup -> done after 70 ms
~~~

Each event's `thenApply/thenCompose` chain can finish **out of offset order**. `thenCombine` enforces only the join dependency **within one processing unit**, not that offset 10 finishes before offset 11.

### Source Commit Frontier

Suppose the sink state is:

~~~text
offset 10 -> PENDING
offset 11 -> COMMITTED
offset 12 -> COMMITTED
~~~

If the checkpoint stores `nextOffset` for the partition, never advance it to `13` while offset `10` lacks a **durable main result or durable routed failure record** per policy. The safe frontier is `10`, assuming offsets before `10` were processed safely.

**Completed Future count does not equal ACKable record count**, and a completed Future proves commit only when the API **defines completion by durable receipt**.

### Per-Key/Version State Updates

Account A has deltas:

~~~text
A version 10: balance += 100
A version 11: balance -= 20
A version 12: balance += 50
~~~

If v12 finishes its lookup before v11, it must not be applied to keyed state before v11 when the contract requires contiguous versions. You can form a dependency chain:

~~~java
CompletableFuture<State> afterV11 =
        afterV10.thenCompose(state ->
                applyVersionAsync(state, eventV11));

CompletableFuture<State> afterV12 =
        afterV11.thenCompose(state ->
                applyVersionAsync(state, eventV12));
~~~

The chain enforces **per-key** ordering, yet does not prove an exactly-once sink effect or detect duplicate/missing versions automatically. You still need sequence checks, conditional state revisions, snapshots/checkpoints, per-key backpressure, and failure handling if a stage fails.

**Do not needlessly serialize the whole cluster.** Independent keys can run concurrently, though cross-key business invariants still need proper transactions/protocols.

## 22. Streaming: Composing Futures Does Not Create Event-Time Windows

In a micro-batch:

~~~text
Event E1: eventTime=10:03, arrival=10:04
Event E2: eventTime=10:01, arrival=10:06
Event E3: eventTime=10:02, arrival=11:00  (late)
~~~

You can use `thenCompose` to look up reference data by event time, and `thenCombine` with an independently loaded config snapshot. Yet neither operator automatically:

- assigns events into tumbling/session windows;
- emits watermarks or enforces allowed lateness;
- manages keyed/window state across batches;
- closes windows when data is complete;
- emits retractions/corrections when late events arrive after provisional results;
- provides crash checkpoint/restore.

### Source Records and References Must Align in Time

If E1 needs the price effective at `10:03`, `fetchPriceAsync` must receive the right `sku, eventTime, referenceSnapshot/version`. Fetching "the latest rate when the callback finishes" can yield different numbers on replay. That discrepancy is a **time/reference contract** issue, not a bug in `thenCombine`.

### Late-Completing Async Lookups Must Not Alter Event Time

E3 is processed at `11:00`, yet `eventTime=10:02` still belongs to window `[10:00,10:05)` per policy. Never overwrite the event timestamp with processing time simply because the lookup Future finished late.

## 23. Batch and Distributed: Future Joins Are Not Global Data Joins

Suppose there are three workers:

~~~text
Worker A: VN partial=120
Worker B: VN partial=80
Worker C: SG partial=90
~~~

Each worker can use Java Streams and `CompletableFuture` to fetch data, join references, and compute a partial. Yet `thenCombine` between two Futures inside **one JVM** does not route A's and B's `VN` partials to the same global reducer.

A correct result requires a distributed step:

~~~text
A VN=120 ----+
             +--> shuffle/merge by region --> VN=200
B VN=80 -----+

C SG=90 -------------------------------> SG=90
~~~

A global report requires:

1. Immutable source/chunk/partition manifests or explicit offset ranges.
2. Stable chunk IDs and attempt identities so retries do not create duplicate partials.
3. Key partitioning/shuffle or coordinator-side merge at the business grain.
4. Associative aggregation and proper identities (sum, count, min/max), with dedicated policies for distinct/average.
5. Reconciliation that all required chunks committed, followed by atomic publication of the output version.

### Aggregations That Break When Merging Results

If each worker returns an average and the coordinator averages those averages, the result is wrong whenever worker counts differ. Merge `(sum, count)` or weighted statistics instead. If each worker returns a distinct SKU count, summing those counts double-counts SKUs appearing on multiple workers.

**Launching Futures concurrently does not guarantee a correct merge algorithm.** The mathematical properties of the aggregation matter more than scheduling.

## 24. Side Effects and Output Publication Must Follow Commit Receipts

This is a dangerous pattern:

~~~java
CompletableFuture<Void> saved =
        dataFuture.thenApply(data -> {
            sink.writeAsync(data); // IGNORES the write Future!
            return null;
        });
~~~

`saved` can complete right after **sending the request** while the actual write is unfinished. If the caller commits the source offset when `saved` finishes, a crash causes data loss.

Better:

~~~java
CompletableFuture<CommitReceipt> saved =
        dataFuture.thenCompose(
                data -> sink.writeAsync(data));
~~~

Now the resulting Future reflects completion of `writeAsync`. Still ask: does the write API complete when **enqueued**, when **ACKed**, or when **durably committed**? Only a `CommitReceipt` type and matching contract define durability.

### Publication Barrier

A batch may execute:

~~~text
Input snapshot
  -> asynchronous fetch/normalize/join
  -> collect complete results
  -> write staging objects with checksums
  -> all required sink commits acknowledged
  -> validate counts/aggregates/side outputs
  -> atomic publish result manifest
~~~

Do not use `allOf` over Futures representing merely "write enqueued" to declare publication complete. If a side effect already occurred yet the Future timed out, verify the receipt/idempotency key before replaying.

## 25. Practice Identifying Data Relationships: Choosing Operators in Concrete Scenarios

Do not just memorize method names; analyze what information is **available at the start** and what **the callback returns**.

| Requirement | Already Available | Still Dependent | Choice and Reason |
|---|---|---|---|
| Normalize region code from `Order` | `Order` | No | `thenApply`: `Order` → `Order` |
| Parse JSON into a DTO | Raw JSON | No | `thenApply`: `String` → `DTO` |
| Get element count of a `List` from Future | `List` | No | `thenApply`: `List` → `int` |
| Load customer by `customerId` inside `Order` | `Future<Order>` | `customerId` after `Order` | `thenCompose` |
| Look up rate by currency/event time inside `Order` | `Future<Order>` | Rate key after `Order` | `thenCompose` |
| Load Order `O42` and rates snapshot `S42` | Both `O42` and `S42` known | No | Start both Futures, `thenCombine` |
| Load profile and feature flags for known tenant | Profile key and tenant known | No | `thenCombine` when both results needed |
| After `Order`, load price and customer by two distinct keys | Keys known after `Order` | Two lookups independent of each other | Outer `thenCompose`, inner `thenCombine` |
| After validation, write accepted or quarantine | Validation result | Route chosen afterward | `thenCompose` choosing **one** Future |
| Format `ReportRow` as JSON | `ReportRow` | No | `thenApply` |
| Write JSON async and get receipt | JSON | Sink write depends on JSON | `thenCompose` |
| Need both config and schema at known versions | Both source IDs known | No | `thenCombine` or `allOf` |
| One lookup fails, fall back to versioned async cache | Error outcome | Fallback triggered on error | `exceptionallyCompose`, not `thenCombine` |
| Convert failure into `Outcome<T>` | Completion result or exception | No | `handle` |
| Log when stage completes | Completion signal | No value change needed | `whenComplete`, not recovery |
| Wait for 20 partition reports | 20 Futures (existing) | No | `allOf` with bounded admission and checks |
| Only need one fastest response | Two truly equivalent alternatives | No need to join both | `applyToEither` family when semantics allow |
| Update same account from v10 → v11 | Prior state version | Next version depends on prior commit | `thenCompose` in per-key chain |

### Quick Self-Check Question

Suppose you already have:

~~~java
CompletableFuture<Order> order = fetchOrderAsync(id);
CompletableFuture<Rules> rules = fetchRulesAsync(ruleSnapshotId);
~~~

You want to produce a `PricedOrder` requiring `Order`, `Rules`, and a `Rate` looked up using `Order.currency`.

A valid graph:

~~~text
orderId -> fetchOrder -> Order --------+---- fetchRate(Order.currency) -> Rate
                                      |                                  |
ruleSnapshotId -> fetchRules ---------+----------------------------------+--> price
~~~

One expression:

~~~java
CompletableFuture<PricedOrder> priced =
        order.thenCompose(o -> {
            CompletableFuture<Rate> rate =
                    fetchRateAsync(o.currency(), o.eventTime());

            CompletableFuture<OrderRules> joined =
                    rules.thenApply(r -> r.forOrder(o));

            return rate.thenCombine(
                    joined,
                    (rateValue, rulesValue) ->
                            calculate(o, rateValue, rulesValue));
        });
~~~

Here `rules` can start early, while `rate` must wait for `Order`. `r.forOrder(o)` is a pure value transformation, so it uses `thenApply`. The API/type names `OrderRules` and `calculate` are **pseudo-code for reading relationship structure**, not a standalone program.

## 26. Test Matrix for `thenApply`, `thenCompose`, and `thenCombine`

| Test Case | Setup | Expected Outcome |
|---|---|---|
| Apply pure transform | Future succeeds with `Order` | Produces `NormalizedOrder` |
| Apply returning nested stage | Lambda returns `CompletableFuture<T>` | Type is Future of Future; reveals need for Compose |
| Apply callback throws | Malformed data parse | Dependent Future exceptional |
| Apply upstream fails | Raw Future exceptional | Mapper not invoked |
| Apply Async executor | Callback with explicit executor | Scheduled on given executor, no thread-name assumptions |
| Compose dependent lookup | `CustomerId` known only after `Order` | Customer not fetched before `Order` |
| Compose flatten | Callback returns `CompletionStage<Customer>` | Final Future is `Customer`, not nested |
| Compose inner stage fails | Customer lookup 404/error | Dependent Future exceptional |
| Compose callback throws | No valid currency | Dependent Future exceptional |
| Compose callback returns null | Invalid stage | Does not complete normally |
| Compose conditional route | Validation PASS/FAIL | Only matching route executes |
| Combine two succeeding inputs | `Order` and `Rates` | Join receives both values |
| Combine slow input | `Rates` slower than `Order` | Combiner runs only after both succeed |
| Combine one failing input | Rate error | Success combiner not called |
| Combine pending branch | One Future fails, one still pending | Timeout/cancellation policy prevents infinite wait |
| Combine already completed | Two completed Futures | Correct result even if callback runs early |
| Two Futures launched via `join` sequentially | B fetched only after A joins | No overlap expected |
| Two Futures launched before Combine | A/B independent | Overlap allowed, verified empirically |
| Shared Future multiple dependents | Same `Order` split into two branches | Valid, not one-shot |
| Shared mutable result | Two callbacks mutate shared `List` | Race/aliasing detected |
| `allOf` three Futures | A/B/C succeed | Builds report from all three |
| `allOf` one failing Future | B fails | Success callback skipped, error handled |
| `orTimeout` timeout | Lookup never returns | Branch expires; underlying I/O not auto-cancelled |
| Shared Future with `orTimeout` | Multiple dependents | Understand receiver/shared impact |
| Timeout on `copy()` | One slow branch | Does not time out shared source via copy |
| `completeOnTimeout` | Slow Rate API | Never use invalid business fallback |
| Cancel during I/O | Cancel Future | Never assume remote transaction rolled back |
| Single-thread executor + blocking join | Task waits on inner task on same pool | Test detects deadlock/starvation |
| Fixed pool + overload | Many callers | Realistic bounded admission/queue |
| Wave size 2 | 5 Facts | Never creates more than 2 pipelines per wave |
| Wave results | E1..E5 | 5 outputs, sum `380.00` |
| Wave one task fails | Unsupported currency | Partial result never published |
| Wrong data snapshot | Rates snapshot differs from run manifest | Preflight mismatch, never join blindly |
| Temporal join | EventTime `10:03` | Exact as-of rate, not latest from late callback |
| Keyed state order | A v11 slow, v12 fast | v12 never committed before v11 per contract |
| Offset gap | P0 offset 10 pending, 11/12 done | Checkpoint never advances past unsafe record |
| Sink enqueue vs committed | API completes Future on enqueue | Never treated as durable receipt |
| Unknown sink outcome | Timeout after DB commit | Idempotency key/receipt lookup before retry |
| Parallel branch fail | One API fails, another still running | Cleanup/retry budget does not rely on auto-cancel |
| Empty batch | `List.of()` | Valid empty output, no spurious records |
| Duplicate event | Replay same `eventId` | Idempotent sink avoids double count |
| Numeric collector | `BigDecimal` 2 decimals | Reconciles exact scale/rounding |
| Main Java demo | `O42` + `FX-S42` + `C7` | `USD=150.00`, tier `GOLD` |
| Bounded demo | 5 Facts, wave 2 | Total `380.00` and count `5` |

### Writing Tests Independent of the Scheduler

Never write a test asserting "A must run before B because on my machine `thenApply` always runs on the same thread." Instead, use **incomplete `CompletableFuture` instances** completed manually in tests, asserting on:

- whether callbacks ran or did not run before dependencies completed;
- correctness of the final result;
- proper propagation and classification of errors;
- zero side effects on unchosen branches;
- no publication while any required input remains unresolved.

Manual completion example:

~~~java
CompletableFuture<Integer> left = new CompletableFuture<>();
CompletableFuture<Integer> right = new CompletableFuture<>();
CompletableFuture<Integer> sum =
        left.thenCombine(right, Integer::sum);

left.complete(20);
assert !sum.isDone();
right.complete(22);
assert sum.join() == 42;
~~~

This test does not rely on which thread executes the callback; it tests the **AND relationship between two inputs**. In production suites, use an explicit assertion library instead of Java `assert`, which is disabled by default without `-ea`.

## 27. Operational Observability: Measuring Data Dependencies and Durable Outcomes

| Metric | Question Answered |
|---|---|
| `async_pipeline_created_total` | How many pipelines/records were accepted? |
| `async_pipeline_in_flight` | How many pipelines are still incomplete? |
| `async_input_bytes_in_flight` | How many raw/decoded bytes are currently held? |
| `async_executor_queue_depth` | Is the executor queue approaching capacity? |
| `async_executor_active_threads` | Is the worker pool saturated? |
| `async_stage_duration_seconds{stage}` | How long do parse, lookup, combine, and write stages take? |
| `async_stage_failures_total{type}` | Which failures occur: validation, reference, timeout, sink? |
| `async_stage_timeout_total` | Which tasks exceeded deadlines? |
| `async_dependency_wait_seconds` | How much time is spent waiting on required data? |
| `async_lookup_cache_hit_ratio` | Is caching reducing API dependencies and load? |
| `async_retries_total{category}` | Are retries transient or permanent? |
| `async_sink_unknown_outcomes_total` | How many timeouts left commit status unknown? |
| `async_sink_commits_total` | Number of durable results written, not merely enqueued |
| `async_source_checkpoint_gaps` | Are earlier offsets pending while later ones finished? |
| `async_key_version_conflicts_total` | Are keyed states hitting version gaps or duplicates? |
| `async_result_reconciliation_mismatch_total` | Do post-merge group/window totals reconcile? |
| `async_deadline_exceeded_total` | How often are end-to-end SLAs violated? |
| `async_live_slo_violations_total` | Are backfills/retries impacting live traffic? |

Scope metric labels to bounded cardinality (stage type, outcome, source type). Avoid putting `customerId`, `eventId`, or raw request IDs into metric labels. Use access-controlled tracing, logs, and audits for per-record inspection.

### Distinguishing Wait Time from Execution Time

High end-to-end pipeline latency may come from:

- Waiting for A to complete before knowing the key to launch B (**dependency wait**).
- Waiting in an executor queue (**queue wait**).
- Slow Rate API (**remote I/O**).
- Waiting on the slower branch in `thenCombine` (**join wait**).
- Enqueued sink waiting to commit (**durability wait**).

Optimize at the real bottleneck: prefetch truly independent sources, scale capacity within valid quotas, cache versioned references, or improve algorithms. **Do not blindly switch every `thenApply` to `thenApplyAsync`** when the bottleneck is the database.

## 28. Common Pitfalls to Avoid

1. **Choosing `thenCompose` for every step because it sounds async.** If the callback returns a plain `U`, use `thenApply`.
2. **Using `thenApply` with a callback returning a Future.** Creates nested Futures with messy error/timeout handling.
3. **Using `thenCombine` when Future B's key comes from A's result.** B is not genuinely independent.
4. **Blocking with `join` inside a callback on a small executor.** Risks starvation/deadlock.
5. **Failing to launch both Futures before Combine.** Creating B after joining A eliminates overlap.
6. **Assuming `thenCombine` executes two APIs itself.** It only registers the result dependency.
7. **Assuming `thenCombine` guarantees a valid relational join.** You still need key, cardinality, and reference snapshot semantics.
8. **Assuming `thenCompose` makes two I/O steps transactional.** It only sequences dependent stages.
9. **Assuming `thenApplyAsync` makes blocking I/O non-blocking.** It only moves the callback onto an executor.
10. **Failing to assign dedicated executors for blocking/CPU-heavy tasks.** Can starve threads completing other stages.
11. **Forgetting to close executor/service lifecycles.** Threads, queues, and resources can leak.
12. **Passing a mutable `List`/`Map` to multiple dependents unprotected.** Causes races; no automatic deep copy occurs.
13. **Masking all exceptions with null/zero fallbacks.** Data is wrong while the pipeline reports success.
14. **Retrying writes after timeout without checking receipts.** Can double-apply effects.
15. **Assuming `cancel(true)` reliably stops HTTP/DB work.** Future cancellation is not remote cancellation.
16. **Treating `orTimeout` as isolated to one consumer.** It mutates the receiver, affecting shared Futures.
17. **Assuming `allOf` returns a `List` of results.** It returns `Void` and does not bound Future count.
18. **Creating one Future per record on unbounded input.** Exhausts RAM and connection pools.
19. **Using a fixed pool without queue/client limits.** Fixed threads do not mean bounded workload.
20. **Omitting overall pipeline deadlines and retry budgets.** A pending branch can stall a join indefinitely.
21. **Failing to separate commit receipts from "request queued."** Causes premature source ACKs.
22. **Failing to track contiguous offset frontiers.** Later events finishing early corrupt checkpoints.
23. **Applying state delta v12 before v11.** Breaks state invariants even when both Futures succeed.
24. **Assigning event time from callback completion time.** Corrupts windows on slow lookups or late events.
25. **Fetching latest reference data when an as-of snapshot is required.** Replays produce inconsistent results.
26. **Treating Java `CompletableFuture` as a distributed streaming engine.** Futures lack shuffling, watermarks, and checkpoints.
27. **Summing worker-local distinct counts.** Global distinct is wrong when keys overlap.
28. **Publishing results right after `toList` or `allOf` in RAM.** Output is not yet durable.
29. **Equating an exceptionally completed Future with a non-retryable source error.** Classify errors and keep provenance.
30. **Testing only log thread order.** Data relationships are the invariant that must be tested.

## 29. Runbook for Designing and Implementing an Async DAG

### Phase A — Modeling

1. Specify the **grain** of sources and outputs: `Order`, `LineItem`, `Customer`, price snapshot, window, aggregate.
2. Draw the DAG and label every edge: **value transform**, **dependent async call**, or **independent input join**.
3. Pin source/rule/reference snapshots and event-time semantics needed for reproducibility.
4. Type each stage using immutable records, avoiding unprotected mutable context.
5. Choose `thenApply`, `thenCompose`, `thenCombine` by **callback type and dependency**, not guessed performance.

### Phase B — Orchestration

6. Launch genuinely independent sources early; avoid blocking joins inside callbacks.
7. Assign appropriate executors for CPU-bound/blocking callbacks; manage pool queues/lifecycles.
8. Bound records/bytes/in-flight work and per-tenant/key quotas.
9. Define timeouts, retry budgets, transient/permanent error policies, and transport-level cancellation.
10. Use `handle`/`exceptionallyCompose` deliberately; never mask invalid data with meaningless defaults.

### Phase C — Commit and Operations

11. Design sink write Futures to complete on **durable commit receipts** when used for checkpointing.
12. Add idempotency/result revisions and handle unknown outcomes.
13. For offset-based sources, track the contiguous committed frontier; for state, validate per-key versions.
14. For streaming, manage watermarks/windows/late data outside `CompletableFuture`.
15. For batch/distributed runs, merge valid chunk attempts, reconcile counts/sums, and publish immutable result versions.
16. Instrument metrics for dependency wait, executor queue, remote I/O, in-flight load, and sink commits.

### Phase D — Verification

17. Unit-test relationships using manually completed Futures, independent of the scheduler.
18. Inject failures: stage failure, missing rate, timeout, cancellation, unknown sink outcome, post-crash retry.
19. Load-test concurrency, hot keys, queue saturation, p95/p99 latency, and backpressure.
20. Reconcile outputs against logical events and a sequential reference implementation.
21. Verify security: never log secrets or raw PII; enforce ACLs and retention on intermediate results and failure stores.
22. Publish results and ACK sources only after acceptance criteria pass—never upon merely "building the DAG."

## 30. Final Checklist and Quick Rules

- [ ] Identified what is an **available value**, what is a **subsequent stage to open**, and what is an **independent source**.
- [ ] Lambda returns **plain `U`** → choose `thenApply`.
- [ ] Lambda returns **`CompletionStage<U>` depending on `T`** → choose `thenCompose`.
- [ ] Two stages can start independently, need both `T` and `U` → choose `thenCombine`.
- [ ] With many stages, use `allOf`/typed combinations and bound in-flight work.
- [ ] If lookup B needs a key from A, do not pretend B is independent.
- [ ] If A is followed by two mutually independent lookups, use outer `thenCompose` + inner `thenCombine`.
- [ ] Never perform blocking `join` inside a callback holding a pool worker needed by remaining tasks.
- [ ] Choose `thenApplyAsync`/`thenComposeAsync`/`thenCombineAsync` for real scheduling needs, without changing data semantics.
- [ ] Executors have clear lifecycles, bounded queues/admission, and proper backpressure.
- [ ] Data shared across multiple Future branches is immutable or properly owned/synchronized.
- [ ] Errors are classified: invalid input, missing reference, timeout, transient 503, sink conflict.
- [ ] `exceptionally`/`handle` never hide errors that require quarantine or retry.
- [ ] `orTimeout` and `completeOnTimeout` are scoped properly; understand they can mutate the receiver.
- [ ] Cancellation is never treated as remote rollback; unknown sink commit outcomes have explicit policies.
- [ ] Source/rule/reference versions are pinned for replay and result comparison.
- [ ] `thenCombine` is never treated as proof of correct join keys/cardinality/time semantics.
- [ ] In-flight limits cover records/bytes/API keys and per-tenant/partition quotas.
- [ ] In batch, results publish only after all required inputs/chunks/side outputs complete.
- [ ] In streaming, offset frontiers rely on durable results, not raw Future completion.
- [ ] In stateful processing, enforce per-key versions and duplicate/gap/late policies.
- [ ] With event time, callback completion never overwrites event timestamps.
- [ ] In distributed processing, implement shuffle/merge, stable chunk IDs, and idempotent output.
- [ ] Tests cover all three composition operators, errors/timeouts, nested Futures, races, and empty inputs.
- [ ] Reconciliation checks count/sum/dedup at the target grain, with latency/in-flight/sink-commit metrics.

**Key takeaway:** In Java 17, `thenApply` is the choice when the next step **computes a value from a value**; `thenCompose` when the next step **uses the prior value to launch a dependent Future**; `thenCombine` when **two initialization-independent Futures** supply two values to merge. Composition operators describe **data relationships and activation ordering**—they do not automatically provide transactions, backpressure, checkpoints, or business correctness. In **DATA_PROCESSING**, draw the DAG first, pick operators by callback types, pin snapshots/versions, bound load, rely on durable commit receipts, and reconcile results before publishing.
