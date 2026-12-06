# Using `map`, `flatMap`, and `concatMap` Based on Concurrency and Ordering Requirements

In an RSocket application using Reactor, data typically flows through `Mono<T>` or `Flux<T>` pipelines. The three operators `map`, `flatMap`, and `concatMap` all transform data, yet they have distinct semantics regarding return types, inner publisher subscription, concurrency level, and emission ordering.

- Use **`map`** when each element is synchronously transformed into exactly one other value.
- Use **`flatMap`** when each element produces another publisher and the inner publishers can execute concurrently.
- Use **`concatMap`** when each element produces another publisher but must be processed sequentially, preserving source order.

Choosing the right operator clarifies data flow design, leverages concurrency where appropriate, and prevents reordering business operations on the same resource.

## 1. Three Operators Solve Three Different Needs

Suppose an RSocket requester receives quotes from a server and needs to transform them or call another service to enrich the data.

| Operator | Transformation Function | Inner Publisher | Result Ordering | Concurrency Level |
|---|---|---|---|---|
| `map` | `T -> R` | Creates no inner publisher | Preserves source order | Processes element-by-element in the pipeline; does not introduce async concurrency itself |
| `flatMap` | `T -> Publisher<R>` | Yes | Does not guarantee source order | Can subscribe to multiple inner publishers concurrently |
| `concatMap` | `T -> Publisher<R>` | Yes | Preserves source order | Subscribes to inner publishers sequentially, waiting for the current one to finish |

Overview diagram:

```text
Source: A, B, C

map:
  A -> a'
  B -> b'       => a', b', c'
  C -> c'

flatMap:
  A -> publisher A --\
  B -> publisher B ----> results may interleave based on completion time
  C -> publisher C --/

concatMap:
  A -> publisher A -> completes
  B -> publisher B -> completes   => results A then B then C
  C -> publisher C -> completes
```

Key point: `flatMap` and `concatMap` do not differ merely in speed. They express two different processing contracts: allowing independent tasks to run concurrently versus enforcing completion in order.

## 2. `map`: Synchronous One-to-One Transformation

`map` applies a synchronous function to each emitted value. Each input produces exactly one output if the function succeeds. The operator does not subscribe to a new publisher and does not turn a blocking call into an asynchronous one.

```java
Flux<QuoteView> views = quoteService.streamQuotes("ACME")
    .map(quote -> new QuoteView(
        quote.symbol(),
        quote.price(),
        quote.updatedAt()));
```

In this example, each `Quote` is converted into a `QuoteView`. Element count and ordering still match the source. This is suitable for transformations such as:

- Converting a DTO to a view model.
- Normalizing strings or units of measurement.
- Extracting a field from an object.
- Computing a pure value from input data.
- Converting a `Payload` to a decoded object, with proper ownership management.

### `map` Does Not Make Code Asynchronous

The following snippet still invokes a synchronous method on the executing thread:

```java
Flux<QuoteView> views = quotes
    .map(quote -> blockingRiskClient.lookup(quote.symbol()));
```

If `lookup(...)` blocks the thread waiting on network or I/O, `map` is blocked as well. `map` does not automatically shift work onto another thread. For asynchronous I/O returning `Mono`/`Flux`, use `flatMap` or `concatMap` depending on concurrency and ordering requirements. For blocking APIs, isolate them on a suitable scheduler or replace them with non-blocking clients.

### Errors in a map Function

If the mapper function throws an exception, the pipeline terminates with `onError` unless a downstream error-handling operator is present:

```java
Flux<Integer> parsed = Flux.just("10", "20", "invalid")
    .map(Integer::parseInt)
    .onErrorResume(NumberFormatException.class, error -> Flux.empty());
```

In this example, the parse error on the third element terminates the `map` source; `onErrorResume` turns the error into an empty publisher. Source elements after the failing element are not processed further in that pipeline.

## 3. `flatMap`: Calling Inner Publishers and Allowing Concurrency

`flatMap` is used when the transformation function returns a `Publisher`. Reactor subscribes to the inner publishers and merges their emitted elements into a single result stream.

For example, each quote needs to call another RSocket route to fetch a risk score:

```java
Flux<EnrichedQuote> enriched = quoteService.streamQuotes("ACME")
    .flatMap(quote -> requester
        .route("risk.score")
        .data(new RiskRequest(quote.symbol()))
        .retrieveMono(RiskScore.class)
        .map(score -> new EnrichedQuote(quote, score)));
```

Each `Quote` creates an independent RSocket request-response call. Requests can overlap; whichever response returns first can be emitted first.

Suppose the source emits `A`, `B`, `C`, but the inner publishers complete in the order `B`, `C`, `A`. `flatMap` may emit results in that completion order. Therefore, never assume the output preserves input order.

```text
Source:         A -------- B -------- C
Inner request:  [------ A ------]
                    [-- B --]
                         [--- C ---]
Output:             B       C       A
```

This is an advantage when operations are independent and latencies vary: instead of waiting for A to finish before starting B, the pipeline can process multiple requests concurrently.

## 4. Limiting Concurrency and Prefetch in flatMap

You should not open unbounded concurrency toward a downstream service. Reactor provides overloads to bound the number of concurrently subscribed inner publishers:

```java
Flux<EnrichedQuote> enriched = quoteService.streamQuotes("ACME")
    .flatMap(quote -> loadRiskScore(quote)
        .map(score -> new EnrichedQuote(quote, score)),
        8, 1);
```

In the `flatMap(mapper, concurrency, prefetch)` overload:

- `concurrency = 8` caps the maximum number of active concurrent inner publishers.
- `prefetch = 1` adjusts how many elements are requested ahead from each inner publisher in this example.
- Appropriate values depend on downstream latency, throughput, memory, and server resource limits.

`concurrency` is not a thread count. It is the limit on how many inner publishers are processed concurrently. An inner publisher may execute on the same thread or another thread depending on the scheduler and source implementation.

`flatMap` also does not spawn a new thread per element. It coordinates subscriptions and merges results. If you need to switch execution contexts, use schedulers and operators such as `publishOn`/`subscribeOn` deliberately.

Without bounding concurrency, a fast source can spawn many pending RSocket requests, increasing active streams, memory usage, and server load. Choose a limit aligned with the called service's capacity.

## 5. `concatMap`: Serializing Inner Publishers and Preserving Order

`concatMap` also takes a mapper returning a publisher, but it subscribes to the next inner publisher only after the current one completes. Consequently, results preserve source order.

```java
Flux<CommandResult> results = commandStream
    .concatMap(command -> requester
        .route("devices.command")
        .data(command)
        .retrieveMono(CommandResult.class));
```

If the source emits `A`, `B`, `C`, A's inner publisher must complete before B is subscribed to; B completes before C is subscribed to. Output is emitted in the order A, B, C.

```text
Source:         A -------- B -------- C
Inner request:  [------ A ------]
                              [-- B --]
                                      [--- C ---]
Output:                  A       B       C
```

`concatMap` is suitable when operations have ordering dependencies, such as:

- Writing device control commands in sequence.
- Updating the state of the same aggregate.
- Sending events in a business-required order.
- Executing the next operation based on the result of the previous one.
- Calling a downstream API with a concurrency limit of one request at a time.

The trade-off is that one slow inner publisher forces subsequent elements to wait. This is an intentional cost to preserve order and avoid contention on the same resource.

## 6. Comparing with a Practical RSocket Example

Suppose a client receives inventory update commands from an RSocket stream. Each command needs to invoke `inventory.apply` and receive a `CommandResult`.

### Transforming Data with map

```java
Flux<InventoryCommand> commands = requester
    .route("inventory.commands")
    .data(new CommandSubscription("warehouse-1"))
    .retrieveFlux(InventoryCommand.class)
    .map(this::normalizeCommand);
```

`normalizeCommand` is a synchronous transformation. No second RSocket request is opened by this operator.

### Issuing Independent Requests with flatMap

```java
Flux<CommandResult> results = commands
    .flatMap(command -> requester
        .route("inventory.apply")
        .data(command)
        .retrieveMono(CommandResult.class),
        16);
```

Up to 16 request-response inner publishers can be active concurrently. If commands are independent and the server handles them safely in parallel, this can increase throughput. Output is not guaranteed to follow source command order.

### Preserving Order with concatMap

```java
Flux<CommandResult> results = commands
    .concatMap(command -> requester
        .route("inventory.apply")
        .data(command)
        .retrieveMono(CommandResult.class));
```

Each command is sent after the previous request completes. If commands update the same SKU or aggregate and ordering is part of the business rules, `concatMap` expresses that requirement clearly.

## 7. Using map, flatMap, and concatMap with Mono

These operators can also be used on `Mono`:

```java
Mono<OrderView> view = requester
    .route("orders.read")
    .data(new OrderQuery(orderId))
    .retrieveMono(Order.class)
    .map(this::toView);
```

With `Mono`, `map` transforms one response value into another value. `flatMap` is used when the first result needs to trigger another asynchronous operation:

```java
Mono<OrderDetails> details = requester
    .route("orders.read")
    .data(new OrderQuery(orderId))
    .retrieveMono(Order.class)
    .flatMap(order -> requester
        .route("customers.read")
        .data(new CustomerQuery(order.customerId()))
        .retrieveMono(Customer.class)
        .map(customer -> new OrderDetails(order, customer)));
```

Here, the request to fetch the customer starts only after the order is received because it depends on `customerId`. `flatMap` on `Mono` does not create multiple concurrent elements from a single value, yet it is still necessary to chain asynchronous publishers without creating a `Mono<Mono<T>>`.

If you need to run two independent requests concurrently and combine the results, using `Mono.zip(...)` usually expresses intent more clearly:

```java
Mono<OrderDashboard> dashboard = Mono.zip(
        loadOpenOrders(customerId),
        loadCreditLimit(customerId))
    .map(tuple -> new OrderDashboard(tuple.getT1(), tuple.getT2()));
```

## 8. When Should You Choose Which Operator?

| Scenario | Choose | Reason |
|---|---|---|
| Convert DTO, normalize, or compute value synchronously | `map` | One input to one output, no inner publisher needed. |
| Each element calls an independent RSocket request | `flatMap` | Can process multiple requests concurrently. |
| Each element invokes a publisher but exact order is needed | `concatMap` | Runs next inner publisher only after the current one completes. |
| Combine one result with a request depending on it | `flatMap` on `Mono` | Chains two asynchronous steps. |
| Process commands sequentially on the same device | `concatMap` | Prevents competing commands and preserves order. |
| Process independent telemetry with load limits | `flatMap` with concurrency | Leverages parallelism while bounding concurrent requests. |

Do not choose `flatMap` just because it has "flat" in the name or assume it is always faster. If operations must run sequentially, concurrency can corrupt business state despite higher throughput.

## 9. Source Order vs. Completion Order

`flatMap` merges results from inner publishers as they emit. If each inner publisher emits only one value, order usually reflects whichever publisher completes first. If inner publishers emit multiple values, elements from different inner publishers can interleave.

Example:

```java
Flux<String> result = Flux.just("A", "B", "C")
    .flatMap(value -> delayedResult(value));
```

Do not test output assuming `A, B, C` unless the inner publishers are designed to complete in that exact order. If you need concurrent execution while still emitting results in source order, Reactor provides the `flatMapSequential` operator; it subscribes to inner publishers concurrently while buffering out-of-turn results to emit in source order. The main focus of this article is that `flatMap` does not preserve order and `concatMap` preserves order via sequential processing.

`concatMap` preserves source output order because inner publishers are processed one after another. If inner publishers emit multiple values, all values from A are emitted before B's values begin.

## 10. Backpressure and Buffering

Reactor propagates demand from subscribers back to upstream. Operators may prefetch a batch of elements to keep the pipeline fed, so backpressure does not mean every element is requested only at the exact moment downstream calls `request(1)`.

- `map` generally forwards demand in a one-input/one-output relationship.
- `flatMap` manages demand for the source and inner publishers; `concurrency` and `prefetch` affect how many tasks/values can be held concurrently.
- `concatMap` processes inner publishers sequentially but can prefetch and buffer source elements while the current inner publisher is running.

Do not treat operators as having zero memory cost. When downstream is slow or inner publishers have high latency, queues can accumulate. Make sure to:

1. Limit `flatMap` concurrency according to downstream capacity.
2. Pick a reasonable prefetch for element size and latency.
3. Bound buffers on sources that can emit faster than consumers.
4. Define an overflow policy if the source is hot and cannot backpressure.
5. Monitor active RSocket streams, pending requests, latency, and memory.

Reactor backpressure integrates with RSocket `request-stream`/`request-channel` demand at runtime. When a pipeline opens additional request-response calls via `flatMap`, each inner request is a separate interaction; limit concurrency so you do not create too many concurrent streams on the connection.

## 11. Error Handling and Error Scope

When a `map` mapper throws an exception or a `flatMap`/`concatMap` inner publisher emits an error, the pipeline usually terminates with `onError`. Active publishers may be cancelled as the error propagates downstream.

Example handling errors per inner request inside `flatMap`:

```java
Flux<CommandResult> results = commands
    .flatMap(command -> applyCommand(command)
        .onErrorResume(error -> Mono.just(
            CommandResult.failed(command.id(), error.getMessage()))),
        8);
```

Here, one command's error is converted into a failure result so other commands can continue. If `onErrorResume` is placed outside `flatMap`, a single inner error can terminate the entire pipeline and switch to a shared fallback.

With `concatMap`, if an inner publisher emits an error, the sequential chain terminates by default and subsequent elements are not processed. If the business requires continuing after per-element errors, place error handling inside the mapper:

```java
Flux<CommandResult> results = commands
    .concatMap(command -> applyCommand(command)
        .onErrorResume(error -> Mono.just(
            CommandResult.failed(command.id(), error.getMessage()))));
```

Decide whether an error is a per-element failure or a whole-stream failure. Do not turn every transport/authentication error into a normal business result if callers need to distinguish them.

## 12. Retries: Inside or Outside the Mapper?

The placement of `retryWhen` determines retry scope:

```java
// Retry individual inner request per command.
Flux<CommandResult> perCommandRetry = commands
    .flatMap(command -> applyCommand(command)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(100))),
        8);

// Retry the entire source pipeline if an error escapes.
Flux<CommandResult> wholePipelineRetry = commands
    .flatMap(this::applyCommand, 8)
    .retryWhen(Retry.backoff(2, Duration.ofMillis(100)));
```

Retrying the whole pipeline can resubscribe to the source and replay elements already processed before the error, depending on whether the source is replayable. This can duplicate side effects. Retrying only the inner publisher narrows the scope, though it can still repeat an operation if the server processed the request before the connection failed.

For write commands or financial operations, use idempotency keys and design the server to deduplicate. Retries do not create exactly-once semantics on their own.

## 13. Cancellation and Resources

When downstream cancels the subscription, Reactor propagates cancellation upstream. With `flatMap`, active inner publishers can be cancelled; with `concatMap`, the current inner publisher and associated upstream sources are cancelled. The RSocket runtime can send `CANCEL` frames for running streams if the interaction has already been opened.

Cancellation does not roll back already executed side effects. If a request has already written data or sent a command to a device, cancelling the publisher does not automatically undo that action.

When a pipeline handles `Payload`/`ByteBuf`, cancellation and discards must also be accounted for in cleanup. If an operator discards allocated elements, ensure reference-counted resources are released per the ownership contract; do not release an outbound payload after transferring ownership to the RSocket runtime.

## 14. Using concatMap When Key-Based Serialization Is Needed

`concatMap` serializes the entire stream. If you need sequential processing within each group (such as per device) while still allowing different devices to run in parallel, you can group by key and process each group with `concatMap`:

```java
Flux<CommandResult> results = commandStream
    .groupBy(DeviceCommand::deviceId)
    .flatMap(group -> group.concatMap(command ->
        deviceService.apply(command)));
```

In this example, commands for the same `deviceId` are processed in order within their group; different groups can run concurrently via the outer `flatMap`. Watch the number of groups and group lifecycles; `groupBy` on very high cardinality or unbounded keys can retain many groups and cause memory pressure.

If order must be preserved across the entire source, using `concatMap` directly is simpler. If serialization per aggregate is needed, define the key and group-management policy clearly.

## 15. Testing Ordering and Concurrency with StepVerifier

`StepVerifier` can verify output ordering, completion, and errors. With `concatMap`, use sources with deterministic results to assert ordering:

```java
Flux<String> sequential = Flux.just("A", "B", "C")
    .concatMap(value -> delayedResult(value));

StepVerifier.create(sequential)
    .expectNext("A-result", "B-result", "C-result")
    .verifyComplete();
```

With `flatMap`, do not assert ordering if inner publishers have varying completion times. Instead, check the result set or control schedulers/test publishers to test concurrency deterministically.

Example checking the maximum concurrent tasks using counters in a test fixture:

```java
AtomicInteger active = new AtomicInteger();
AtomicInteger maxActive = new AtomicInteger();

Flux<Integer> concurrent = Flux.range(1, 20)
    .flatMap(value -> Mono.defer(() -> {
        int current = active.incrementAndGet();
        maxActive.accumulateAndGet(current, Math::max);

        return Mono.delay(Duration.ofMillis(10))
            .map(ignored -> value)
            .doFinally(signal -> active.decrementAndGet());
    }), 4);

StepVerifier.create(concurrent)
    .expectNextCount(20)
    .verifyComplete();

assertThat(maxActive.get()).isLessThanOrEqualTo(4);
```

The test uses concurrency `4`, so active concurrent inner publishers never exceed that limit. For tests running on parallel schedulers, use thread-safe counters and avoid assertions tied to overly tight timing.

Scenarios to test:

1. `map` preserves element count and ordering when the mapper succeeds.
2. `map` emits an error when the mapper throws an exception.
3. `flatMap` allows inner publishers to run concurrently within configured bounds.
4. `flatMap` is not assumed to preserve source ordering.
5. `concatMap` subscribes to inner publishers sequentially and preserves output ordering.
6. Inner errors are handled at the proper scope—per element or whole pipeline.
7. Cancellation stops running inner publishers and releases resources.
8. Retries do not trigger unintended duplicate side effects.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `map` when the mapper returns `Mono<T>` | Result becomes `Flux<Mono<T>>`; inner publisher is not flattened. | Use `flatMap` or `concatMap`. |
| Using `flatMap` while expecting source ordering | Output can emit in inner publisher completion order. | Use `concatMap` if sequential order is needed; consider `flatMapSequential` for concurrency with source output order. |
| Using `concatMap` for completely independent and slow tasks | Throughput drops because every inner publisher waits in turn. | Use `flatMap` with bounded concurrency. |
| Setting `flatMap` concurrency too high | Too many concurrent RSocket requests/streams, increasing load and memory. | Set concurrency/prefetch according to downstream capacity. |
| Thinking `flatMap` creates threads automatically | Misunderstands execution model and can block the event loop. | Use non-blocking clients; choose explicit schedulers for blocking work. |
| Using `concatMap` and expecting later elements to bypass a hung inner publisher | Pipeline stalls per sequential semantics. | Set appropriate timeouts/cancellations or choose concurrency if business allows. |
| Placing `onErrorResume` outside when only wanting to skip one element's error | A single inner error can terminate the entire stream before fallback. | Handle errors inside the `flatMap`/`concatMap` mapper. |
| Retrying the entire pipeline with side effects | Source may re-execute and repeat already succeeded operations. | Retry inner publishers carefully and use idempotency keys. |
| Leaving hot-source buffers unbounded | Queued data grows and can exhaust memory. | Use backpressure, bounded buffers, and overflow policies. |

## 17. Operator Selection Workflow

Before writing a pipeline, answer three questions:

1. **Does the transformation function return a publisher?** If no, usually use `map`. If yes, choose `flatMap` or `concatMap`.
2. **May the inner publishers run concurrently?** If yes, use `flatMap` and bound concurrency. If no, use `concatMap`.
3. **Must the output preserve source ordering?** If yes, `concatMap` is the clear choice; if concurrency is needed while still emitting output in order, consider `flatMapSequential`.

Applied example:

```java
Flux<CommandResult> pipeline = requester
    .route("devices.{deviceId}.commands", deviceId)
    .data(new CommandSubscription())
    .retrieveFlux(DeviceCommand.class)
    .map(this::validateAndNormalize)       // synchronous transformation
    .concatMap(command -> deviceService.apply(command)); // preserve device order
```

If each command is independent and the server supports concurrent processing, replace `concatMap` with `flatMap(command -> deviceService.apply(command), concurrency)` to increase throughput while accepting that output no longer follows source order.

## Conclusion

`map` is for synchronous one-to-one transformations. `flatMap` chains inner publishers and enables concurrent processing, suited to independent requests without guaranteeing output order. `concatMap` processes inner publishers sequentially and preserves source order, suited to commands or order-dependent side effects. In RSocket pipelines, weigh concurrency, prefetch, backpressure, errors, retries, and cancellation alongside business semantics. Choosing operators by concurrency and ordering requirements keeps reactive data flows both efficient and predictable.
