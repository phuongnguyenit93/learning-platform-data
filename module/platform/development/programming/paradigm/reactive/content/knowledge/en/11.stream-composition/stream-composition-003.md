# Stream Composition

## `concatMap`: Processing Inner Streams Sequentially and Preserving Order

In the **REACTIVE_PROGRAMMING** module, we learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure. We practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. When an input element needs to trigger an inner Publisher, we must decide whether the inner Publishers run concurrently or one after another. Reactor provides `concatMap` to process inner streams sequentially and emit results in the order of the input stream.

`concatMap` subscribes to the next inner Publisher only after the current inner Publisher completes. If an inner Publisher emits multiple elements, all elements of that inner stream are emitted before moving to the next input element. This composition style is useful when order carries business meaning, such as processing state transitions of the same workflow, writing sequentially to a target system, or calling a service that allows only one active operation at a time.

In exchange, a slow inner Publisher keeps subsequent elements waiting their turn. Therefore, `concatMap` is a choice about ordering and concurrency level, not a way to increase throughput for every pipeline.

### Learning Objectives

After this lesson, you will be able to:

- Explain how `concatMap` subscribes to and awaits each inner Publisher.
- Distinguish input order, execution order, and result emission order.
- Choose between `concatMap`, `flatMap`, and `flatMapSequential`.
- Use `concatMap` with inner `Mono` and `Flux` in asynchronous workflows.
- Understand the roles of prefetch, demand, errors, and cancellation.
- Place per-element error handling or delayed error handling according to business policy.
- Test serialization and result ordering using Reactor Test.

## 1. The problem when composing multiple inner Publishers

Suppose an order stream emits orders in the order they are received. For each order, the application needs to call a service to verify and record the result:

~~~java
Flux<Order> orders = orderRepository.findPending();

Flux<Receipt> receipts =
    orders.flatMap(order ->
        fulfillmentClient.process(order)
    );
~~~

`flatMap` allows multiple inner Publishers to be active concurrently. If order A takes 500 ms while order B takes 100 ms, B's result can be emitted before A's. This is usually fine when tasks are independent and throughput matters more than order. However, if the target service requires processing in exact sequence, out-of-order completion can create unpredictable state.

We can picture three input elements A, B, C with different processing times:

~~~mermaid
sequenceDiagram
    participant U as Input stream
    participant A as Process A
    participant B as Process B
    participant C as Process C
    participant D as Result stream
    U->>A: A
    U->>B: B
    U->>C: C
    B-->>D: B completes first
    C-->>D: C completes next
    A-->>D: A completes last
~~~

If the output must follow the order A, B, C, we need to choose an operator that expresses that policy. `concatMap` processes A first; only when A's inner Publisher completes does it subscribe to B's inner Publisher, and then C's.

## 2. How concatMap works

Basic syntax:

~~~java
Flux<R> result =
    source.concatMap(value -> createPublisher(value));
~~~

The mapper function takes an element from the source and returns an inner Publisher. `concatMap` coordinates the inner Publishers in sequence:

1. Receives the first element from the source.
2. Invokes the mapper function to create the inner Publisher.
3. Subscribes to that inner Publisher.
4. Forwards the inner Publisher's elements downstream according to demand.
5. Waits for the inner Publisher to complete.
6. Only then processes the next inner Publisher.
7. Terminates the result stream when the input source completes and the last inner Publisher has completed; if an error occurs under the default policy, emits `onError`.

~~~mermaid
flowchart TD
    S[Source: A, B, C] --> Q[concatMap]
    Q --> A[Subscribe inner A]
    A --> AW[Wait for inner A to complete]
    AW --> B[Subscribe inner B]
    B --> BW[Wait for inner B to complete]
    BW --> C[Subscribe inner C]
    C --> CW[Wait for inner C to complete]
    CW --> O[Emit results in order A, B, C]
~~~

The key point is that `concatMap` has only one inner Publisher subscribed at a time. This keeps the emission order aligned with the source element order observed by the operator.

### Example with inner Mono

If each order produces exactly one receipt:

~~~java
Flux<Receipt> receipts =
    orderRepository.findPending()
        .concatMap(order ->
            fulfillmentClient.process(order)
        );
~~~

Suppose `process(order)` returns `Mono<Receipt>`. Each order's inner Publisher emits at most one receipt or completes empty. `concatMap` waits for the current Mono to finish before starting the next Mono.

### Example with inner Flux

If each order produces multiple audit records:

~~~java
Flux<AuditRecord> auditRecords =
    orders.concatMap(order ->
        auditClient.recordsFor(order.id())
    );
~~~

Suppose `recordsFor` returns `Flux<AuditRecord>`. With inputs A, B, C, all audit records for A are emitted before any records for B; all records for B are emitted before records for C.

This is a notable difference from simply sorting output elements after all work has run: `concatMap` serializes the subscription of inner Publishers as well, not just the final output order.

## 3. What does preserving order mean?

`concatMap` preserves the order of input elements in the sequence they are emitted to the operator. It does not invent business order if the input source lacks a deterministic order to begin with.

For example, a database query without `ORDER BY` does not guarantee rows are always returned in order of order creation. If processing must follow creation time, the source must provide that order:

~~~java
Flux<Order> orders =
    orderRepository.findPendingOrderByCreatedAtAsc();

Flux<Receipt> receipts =
    orders.concatMap(fulfillmentClient::process);
~~~

If the input source was already merged from multiple concurrent streams, the order `concatMap` preserves is the order observed after that merge. It cannot recover an original order that was lost before elements reached `concatMap`.

Three kinds of order should be distinguished:

- **Source order:** the order in which elements are emitted from the upstream Publisher.
- **Start and execution order:** `concatMap` starts inner Publishers in source order and keeps only one inner Publisher active at a time.
- **Result order:** all elements from one inner Publisher are emitted before results from the next inner Publisher are emitted.

If the inner Publisher performs external side effects, sequential subscription usually keeps the initiation order of operations under control. However, it does not by itself guarantee that transactions on remote systems are durably committed or can be rolled back when a subscription is cancelled.

## 4. Comparing concatMap, flatMap, and flatMapSequential

All three operators take a mapper function returning an inner Publisher, yet their execution policies differ:

| Operator | Inner Publisher subscription | Result emission order | When appropriate |
|---|---|---|---|
| `flatMap` | Can be concurrent | Can interleave, no guarantee to follow source order | Independent tasks, prioritizing throughput |
| `flatMapSequential` | Can be concurrent | Follows source order | Wanting concurrent execution while needing ordered output |
| `concatMap` | One by one, one inner at a time | Follows source order | Tasks requiring serialization of the entire process |

Example:

~~~java
Flux<Result> concurrent =
    source.flatMap(this::asyncOperation, 8);

Flux<Result> concurrentOrdered =
    source.flatMapSequential(this::asyncOperation, 8);

Flux<Result> sequential =
    source.concatMap(this::asyncOperation);
~~~

With `flatMapSequential`, inner Publishers can be subscribed and processed concurrently. If the second inner Publisher completes before the first, the second result must wait to be emitted in the right order. This can increase buffering when an earlier inner Publisher is slow.

With `concatMap`, the second inner Publisher is not even subscribed until the first inner Publisher completes. Thus, it serializes the execution of inner Publishers as well, not only the result emission order.

If the requirement is solely to preserve display order of results while taking advantage of concurrent I/O, `flatMapSequential` may be a better fit. If the operation itself must execute sequentially, choose `concatMap`.

## 5. Applications in business workflows

### Writing state changes sequentially

Suppose an order aggregate receives state-change commands. Each change must finish writing before processing the next command:

~~~java
Flux<OrderCommand> commands = commandSource.forOrder(orderId);

Flux<OrderState> states =
    commands.concatMap(command ->
        orderRepository.load(orderId)
            .flatMap(state -> state.apply(command))
            .flatMap(orderRepository::save)
    );
~~~

In the example, each command's inner Publisher consists of loading state, applying the command, and saving the new state. `concatMap` waits for that entire chain to complete before handling the next command. This prevents two commands from the same stream from racing to update the same state if they are emitted in proper order.

If many independent orders need to be processed concurrently, you should not unnecessarily serialize all orders system-wide. You can group by aggregate key and serialize within each group, while processing different groups concurrently. That approach requires bounding the number of active groups and carefully managing group lifecycles.

### Calling an API sequentially

A partner API has a restriction allowing only one in-flight request per session:

~~~java
Flux<ApiResponse> responses =
    requests.concatMap(request ->
        partnerClient.send(request)
            .timeout(Duration.ofSeconds(3))
    );
~~~

The next request is only sent after the current request's Publisher completes or errors. The timeout ensures a request does not hold the turn forever if the service stops responding. However, a timeout does not guarantee the partner did not process the request; send operations need an idempotency key if retries may duplicate calls.

### Processing files in order

If each file must have its metadata read and then written to storage in list order:

~~~java
Flux<StoredFile> stored =
    files.concatMap(file ->
        fileService.readMetadata(file)
            .flatMap(metadata ->
                storageClient.store(file, metadata)
            )
    );
~~~

The entire operation for the current file must complete before starting the next file. This is helpful when the storage or business workflow requires sequential execution, though it can reduce throughput if each file has long I/O.

## 6. Empty, multi-element, and non-terminating inner Publishers

`concatMap` waits for the inner Publisher to finish, regardless of how many elements it emits.

- If the inner is a `Mono<T>` emitting one element, that element is forwarded and then the inner completes.
- If the inner is `Mono.empty()`, there is no output element and the operator moves on to the next source element.
- If the inner is a `Flux<T>` emitting multiple elements, all elements are emitted in the inner's order before moving on.
- If the inner never completes, subsequent source elements will not be processed.

Example where an empty inner Publisher does not block subsequent elements:

~~~java
Flux<String> values =
    Flux.just("A", "B", "C")
        .concatMap(value ->
            value.equals("B")
                ? Mono.empty()
                : Mono.just(value.toLowerCase())
        );
~~~

The result is `a`, `c`. For B, the inner completes empty, so `concatMap` continues to C.

A non-terminating source can block the entire chain:

~~~java
Flux<Event> events =
    commands.concatMap(command ->
        eventBus.eventsFor(command)
    );
~~~

If `eventsFor` is a long-lived stream that never completes, the next command will never be processed. When you need to consume only part of an inner stream, you must specify an explicit termination condition such as `take(n)`, `next()`, `timeout`, or an appropriate business condition. Do not arbitrarily truncate a stream if doing so drops needed data.

## 7. Errors in concatMap

Under default behavior, if an inner Publisher emits `onError`, the result stream also terminates with an error. Pending source elements are not processed further under the usual fail-fast policy.

~~~java
Flux<Result> results =
    source.concatMap(this::process);
~~~

If `process(B)` fails, `concatMap` emits the error downstream and cancels further processing of the pipeline. This is appropriate when a single failure requires the entire workflow to stop.

If an error only affects one element and subsequent elements must still continue, place recovery inside the mapper function:

~~~java
Flux<ProcessingResult> results =
    source.concatMap(item ->
        process(item)
            .map(ProcessingResult::success)
            .onErrorResume(error ->
                Mono.just(ProcessingResult.failure(item, error))
            )
    );
~~~

Then, an error of one inner is turned into a result value. The inner completes normally after recovery, so `concatMap` moves on to the next source element.

If you want to delay error emission until queued elements are processed, Reactor provides `concatMapDelayError` variants. Choose the overload and delay policy matching whether errors should be reported after each inner or after the remaining source has been processed. Delaying errors can help finish more work, yet does not fix errors or guarantee every business task succeeds.

Do not place `onErrorContinue` as a blanket way to ignore errors without understanding which operators support it and which elements get dropped. Per-element recovery with `onErrorResume` inside the mapper generally expresses the policy more clearly.

## 8. Demand, prefetch, and buffering

`concatMap` only subscribes to one inner Publisher at a time, but that does not mean upstream is always requested for exactly one element. Reactor may prefetch a number of source elements and hold them in a queue while the current inner is running.

An overload allows tuning prefetch:

~~~java
Flux<Result> results =
    source.concatMap(this::process, 1);
~~~

The prefetch parameter controls how many source elements are requested ahead to wait for processing. It is **not** the number of inner Publishers running concurrently. With `concatMap`, the number of subscribed active inners remains one.

Low prefetch can reduce the number of queued elements, yet can make upstream wait for demand more frequently and reduce efficiency when the source has latency. High prefetch can improve the chance of keeping the pipeline busy, yet uses more memory if inners process slowly.

Distinguish between:

- **Inner concurrency:** number of simultaneously active inner Publishers; `concatMap` keeps it at one.
- **Upstream prefetch:** number of source elements that can be requested and queued in advance.
- **Downstream demand:** number of result elements the Subscriber is ready to receive.

Backpressure coordinates these demand quantities according to the Publisher–Subscriber contract. Still, if upstream is a non-Reactive-Streams-compliant source or has an unbounded buffering adapter, using `concatMap` alone is not enough to guarantee system-wide memory remains bounded.

## 9. Cancellation and schedulers

When the final Subscriber cancels the subscription, `concatMap` cancels upstream and the active inner Publisher according to pipeline cancellation mechanics. Pending elements waiting in the queue will no longer be processed. However, cancellation cannot undo side effects already executed by external systems.

For instance, a request already sent to a partner may still be processed on the partner's side even if the subscription was cancelled. For write or payment operations, idempotency and state reconciliation mechanisms are required.

`concatMap` does not choose a scheduler by itself. An inner can be an asynchronous Publisher emitting signals on its own thread. If downstream steps need to switch to another scheduler, use `publishOn`; if an inner wraps a blocking task, isolate that task:

~~~java
Flux<Result> results =
    source.concatMap(item ->
        Mono.fromCallable(() -> legacyService.process(item))
            .subscribeOn(Schedulers.boundedElastic())
    );
~~~

Here, each blocking task runs on the bounded elastic scheduler. Even though tasks use this scheduler, `concatMap` still subscribes to the next inner only after the current inner completes. The scheduler changes where execution occurs, not the sequential policy.

If an inner hangs, all subsequent elements have to wait. Place a timeout at the appropriate spot if the business logic has time bounds:

~~~java
Flux<Result> results =
    source.concatMap(item ->
        remoteClient.call(item)
            .timeout(Duration.ofSeconds(2))
    );
~~~

A timeout turns an overly slow inner into an error; afterward, the stream stops or continues depending on the chosen error-handling approach.

## 10. Testing order and serialization

Use `StepVerifier` to verify that results are emitted in source order. For example, each inner takes a simulated duration:

~~~java
Flux<String> result =
    Flux.just("A", "B", "C")
        .concatMap(value ->
            Mono.delay(Duration.ofMillis(100))
                .map(ignored -> value)
        );

StepVerifier.withVirtualTime(() -> result)
    .expectSubscription()
    .thenAwait(Duration.ofMillis(300))
    .expectNext("A", "B", "C")
    .verifyComplete();
~~~

Because the inners run sequentially, the total virtual time is around 300 ms. If `concatMap` were replaced by `flatMap`, the Monos could run concurrently and the completion order could differ.

You can check the number of active inners to prove maximum concurrency is one:

~~~java
AtomicInteger active = new AtomicInteger();
AtomicInteger maxActive = new AtomicInteger();

Flux<Integer> result =
    Flux.range(1, 4)
        .concatMap(value ->
            Mono.defer(() -> {
                int current = active.incrementAndGet();
                maxActive.accumulateAndGet(current, Math::max);

                return Mono.delay(Duration.ofMillis(10))
                    .map(ignored -> value)
                    .doFinally(signal -> active.decrementAndGet());
            })
        );

StepVerifier.withVirtualTime(() -> result)
    .thenAwait(Duration.ofMillis(40))
    .expectNext(1, 2, 3, 4)
    .verifyComplete();

assertThat(maxActive.get()).isEqualTo(1);
~~~

`Mono.defer` places the counter increment at the moment the inner is subscribed. `doFinally` decrements the counter when the inner completes, errors, or is cancelled. The test verifies that no two inners are active simultaneously.

Additional cases worth testing:

- An inner completes empty; the next source element is still processed.
- An inner emits multiple elements; its group of results finishes before the next group.
- An inner emits an error; verify the stream stops or recovers according to policy.
- Cancellation occurs while an inner is running; verify the inner receives cancellation and queued elements are not processed.
- An inner does not complete; verify timeout or cancellation policy works.
- Prefetch changes; inspect buffer levels and demand behavior under increased load.

## 11. Common misconceptions

- **`concatMap` merely sorts results after all inners have run:** it subscribes to inners one by one; the next inner does not start until the previous inner finishes.
- **Prefetch is concurrency:** prefetch controls how many upstream elements are requested in advance; the number of active inners in `concatMap` remains one.
- **`flatMapSequential` is equivalent to `concatMap`:** flatMapSequential lets inners run concurrently and then emits results in order; concatMap serializes the inner subscriptions themselves.
- **`concatMap` creates business order from any arbitrary source:** it only preserves the order of elements emitted to the operator; the source must establish the proper order beforehand.
- **An inner emitting one element is enough to move to the next inner:** if the inner is a Flux, concatMap waits for the inner to complete, not just for the first element.
- **An empty inner stops the pipeline:** an empty inner completes normally; concatMap proceeds to the next source element.
- **A non-terminating inner does not affect subsequent elements:** a non-terminating inner holds the turn and blocks all elements behind it.
- **Serialization means safe rollback:** cancellation or error does not undo side effects already confirmed by external systems.
- **Using concatMap is always better than flatMap:** serialization can drastically reduce throughput when tasks are independent.

## 12. Practice exercise

A system receives inventory update commands for the same product code. Each command must read the current quantity, apply the change, and write the new result. The source emits commands in the order received:

~~~java
Flux<InventoryCommand> commands =
    commandRepository.findForProduct(productId);
~~~

Design the pipeline and explain:

1. Why can `flatMap` cause two commands to read the same stale state and overwrite each other's results?
2. Write a pipeline using `concatMap` to read, apply the command, and save state in order.
3. If the save operation returns `Mono<Void>`, how can the pipeline still emit the new state after saving succeeds?
4. If one command fails due to invalid data but subsequent commands must still be processed, where should `onErrorResume` be placed?
5. If a command calling an external service hangs, how should timeout be used so it does not block subsequent commands indefinitely?
6. What does the prefetch parameter mean in this problem? Does it increase the number of commands being processed concurrently?
7. If different products need to be processed concurrently while keeping operations for the same product sequential, how can the stream be organized by product key?

**Hint:** use `concatMap` to chain read, update, and save for each command. If continuing after an individual command's error is required, convert the error into a business result inside the mapper. For multiple independent products, you can group by `productId`, use `concatMap` within each group, and limit the number of concurrently processed groups; you must control the number of groups and fully consume the groups.

## Conclusion

`concatMap` composes inner Publishers in order: it waits for the current inner to complete before subscribing to the next inner. As a result, output elements preserve source order and asynchronous tasks are serialized. This choice fits when execution order is a business requirement, though it can lower throughput and cause a slow inner to block later elements. Distinguish concurrency from prefetch, handle errors and timeouts with explicit policies, and test ordering, cancellation, and active inner count so that your Reactor pipeline behaves predictably.
