# Using flatMap When Business Logic Requires Strict Ordering

## Why Can flatMap Break Business Ordering?

`flatMap` is a very useful operator when each input element needs to invoke another publisher, such as loading additional data over HTTP or from a database. It allows multiple inner publishers to run concurrently and merges their results. This improves utilization of I/O wait time, but the results are not necessarily emitted in the original source order.

The problem arises when order is part of the business rules. For example, an account receives balance updates sequentially; an order must go through ordered state transitions; or a device receives control commands where the next command may only execute after the previous one. If you use `flatMap` for these operations, inner publishers can complete in a different order than the received commands. A later command may be processed first, producing an invalid intermediate state or an incorrect final result.

In Project Reactor, you must distinguish three concepts: the order of elements from the source, the subscription/execution order of inner publishers, and the emission order sent downstream. `flatMap`, `flatMapSequential`, and `concatMap` define different policies for these three aspects. Choosing the right operator is an application semantics decision, not merely a performance optimization.

## flatMap Prioritizes Concurrency and Does Not Guarantee Ordering Across Branches

With `Flux<T>.flatMap(mapper)`, each source element is mapped to an inner publisher. Reactor can subscribe to multiple inner publishers simultaneously and merge their signals. Downstream signals still obey Reactive Streams rules, but elements from different inner publishers can interleave according to when they become ready to emit.

Suppose a source emits tasks A, B, and C in order. A takes 30 ms, B takes 20 ms, and C takes 10 ms. `flatMap` may emit results C, B, A because C finishes first, even though A was received first.

In the examples and tests below, the latency selector function is defined as follows:

```java
import java.time.Duration;

Duration latency(String key) {
    return switch (key) {
        case "A" -> Duration.ofMillis(30);
        case "B" -> Duration.ofMillis(20);
        default -> Duration.ofMillis(10);
    };
}
```

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<String> results = Flux.just("A", "B", "C")
    .flatMap(key -> Mono.delay(latency(key)).thenReturn(key));

// If latency(A)=30ms, latency(B)=20ms, latency(C)=10ms,
// results may arrive in order C, B, A.
```

`flatMap` does not invoke `onNext` callbacks concurrently on the same subscriber. Reactive Streams requires signals on a single subscription to be serialized. What can change is the order in which values from multiple inner publishers are merged: a branch that finishes or emits earlier can contribute data before another branch.

For inner publishers that emit multiple elements, the order within each individual branch is generally preserved, but branches can interleave with one another. For instance, branch A may emit `A1`, branch B emits `B1`, and then A emits `A2`. Do not rely on the source emission order to infer the overall result order after `flatMap`.

### When flatMap Is the Right Choice

`flatMap` is appropriate when tasks are independent and results can be processed in completion order:

- Calling multiple services to fetch independent data, such as loading avatars for multiple users.
- Sending multiple independent queries and matching results by ID.
- Processing independent events where completion order does not affect business state.
- Issuing multiple concurrent I/O operations with an explicit concurrency bound.

Example loading stock information for independent SKUs:

```java
Flux<StockView> stocks = skus.flatMap(
    sku -> inventoryClient.findBySku(sku)
        .map(stock -> new StockView(sku, stock.quantity())),
    16
);
```

Here, at most 16 inner publishers are subscribed concurrently within this subscription. If you only need the set of results and each SKU is independent, emission order does not matter. If the UI needs items sorted in the input SKU order, you can choose `flatMapSequential` or sort by key after collecting a bounded set.

The limit `16` applies only to this pipeline subscription. If 20 HTTP requests run this snippet simultaneously, the total number of active inner publishers can exceed 16. To limit load application-wide, you need a bulkhead, connection pool, or broader quota.

## Three Operators to Distinguish

| Operator | Subscribing Inner Publishers | Output Emission Order | Suitable Use Case |
|---|---|---|---|
| `flatMap` | Can subscribe to multiple branches at once | Based on ready signals from branches; may interleave | Independent work, prioritizing throughput |
| `flatMapSequential` | Subscribes to multiple branches at once within concurrency bound | Follows source element order; later branches may wait in a buffer | Need ordered output while still running independent I/O ahead |
| `concatMap` | Subscribes to the next branch only after the current branch completes | Follows source order, completing one branch entirely before the next | Order-dependent work or side effects that must run sequentially |

The most important distinction is between `flatMapSequential` and `concatMap`: both can emit results in source order, but only `concatMap` serializes subscribing to and executing inner publishers. `flatMapSequential` still lets branches run concurrently; it only preserves order when emitting results.

## flatMapSequential Preserves Output Order While Running Concurrently

`flatMapSequential` subscribes to inner publishers in source order and allows multiple branches to stay active simultaneously. However, results from later branches are held until preceding branches finish emitting. Therefore, downstream observes results in source order even though branches complete at different times.

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<String> orderedResults = Flux.just("A", "B", "C")
    .flatMapSequential(
        key -> Mono.delay(latency(key)).thenReturn(key),
        3, // At most three branches active concurrently.
        1  // Prefetch per branch.
    );
```

If C and B finish before A, their results are buffered. When A finishes, downstream receives A, then B and C in source order. This can create **head-of-line blocking**: a slow first branch causes ready results from later branches to wait.

`flatMapSequential` is suitable when operations can run concurrently without conflict, yet the API or user requires results in input order—for example, loading content for multiple independent items in parallel and displaying them in their original positions. It is not suitable for guaranteeing execution order of writes that depend on one another.

## concatMap Serializes Each Inner Publisher

`concatMap` subscribes to the next inner publisher only after the current inner publisher completes. Thus, a later branch never starts before the preceding branch finishes. This is the right choice when a subsequent operation depends on state produced by the previous one.

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<Receipt> receipts = commands.concatMap(command ->
    Mono.defer(() -> paymentClient.execute(command))
);
```

`Mono.defer` delays calling `paymentClient.execute` until the inner publisher is subscribed. `concatMap` subscribes to the next command only after the current command's publisher completes. If the publisher completes only after the payment system confirms the operation, commands are sent and confirmed sequentially in source order.

That final condition is critical: the inner publisher must represent the entire duration of the operation being serialized. If `paymentClient.execute` merely pushes a command onto a queue and completes immediately, `concatMap` only serializes enqueueing; it does not guarantee that the downstream system processes or commits each command in order. To guarantee ordering in an external system, you need an acknowledgement or completion signal that reflects when the business operation has actually been processed.

### What Happens When a concatMap Branch Never Completes?

Because `concatMap` waits for the current branch, if an inner publisher never completes, subsequent elements are never processed. For I/O that may hang, set an appropriate timeout and explicitly decide whether to retry, record the error and continue, or stop the entire chain.

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<CommandResult> results = commands.concatMap(command ->
    Mono.defer(() -> commandClient.execute(command))
        .timeout(Duration.ofSeconds(3))
        .map(CommandResult::success)
        .onErrorResume(error ->
            Mono.just(CommandResult.failure(command.id(), error)))
);
```

In this example, a command's error is converted into `CommandResult.failure`, so the inner publisher completes normally after emitting the failure result and `concatMap` can proceed to the next command. If `onErrorResume` were omitted, the error would terminate the chain and unprocessed commands would never be subscribed. Choose the policy based on business rules: whether the command stream may continue after an error or must stop immediately.

## Output Order Does Not Equal Side-Effect Order

This is the most dangerous misconception when choosing an operator. `flatMapSequential` may emit results in input order, yet the inner publishers are still subscribed concurrently. If the mapper writes to a database or sends commands to a remote service, a later branch's side effect can start or finish before an earlier branch's.

```java
// Output is ordered, but write operations can still run concurrently.
Flux<Receipt> orderedReceipts = commands.flatMapSequential(
    command -> paymentClient.execute(command),
    8
);
```

If business rules require command 2 to be sent only after command 1 has completed, use `concatMap`:

```java
Flux<Receipt> serializedReceipts = commands.concatMap(
    command -> Mono.defer(() -> paymentClient.execute(command))
);
```

Do not pick `flatMapSequential` just because a test's output shows A, B, C in order. Identify when side effects begin and when the inner publisher completes. If the target system processes asynchronously after accepting a command, you need a matching acknowledgement contract or a serialization mechanism at the target system itself.

## Ordering Is Only Meaningful Within the Defined Source Scope

`concatMap` preserves the order emitted to it by upstream. It does not restore business order that was already lost earlier. If the source originates from multiple producers, multiple partitions, or another `flatMap`, the input order may already differ from the original creation order.

For example, if commands are consumed from a multi-partition message broker, the broker may only guarantee ordering within each partition. A downstream `concatMap` still serializes in the order yielded by the consumer, but it cannot create a global order that the source does not provide.

When the business domain has a reliable sequence number, version, or timestamp, define the sort key and ordering boundary clearly. Do not rely on unsynchronized timestamps across machines to infer absolute order if the system does not guarantee clock synchronization. For transactions on the same aggregate, a system-owned sequence/version is usually a clearer choice.

## Serialize the Entire Stream or Only Per Key?

Not all commands need to run sequentially across the whole stream. For instance, commands for the same account must be ordered, while commands for two different accounts can run concurrently. Applying `concatMap` directly to the entire source serializes every account and can unnecessarily reduce throughput.

A useful pattern is grouping by key and serializing within each group:

```java
import reactor.core.publisher.Flux;

Flux<AccountResult> results = accountCommands
    .groupBy(AccountCommand::accountId)
    .flatMap(group -> group.concatMap(accountService::apply));
```

Each group has its own chain; `concatMap` processes commands for the same `accountId` sequentially, while different groups can progress concurrently. This pattern is appropriate only when the number of active groups is bounded and every group is subscribed and consumed. `groupBy` keeps groups alive until the source/group terminates; keys with very high or unbounded cardinality can spawn many groups and create memory pressure. Under heavy load, consider bounded partitioning, keyed queues, broker partitioning by aggregate, or serialization at the storage layer.

If you need to limit the number of concurrently processed accounts, you can set concurrency on the outer `flatMap`:

```java
Flux<AccountResult> results = accountCommands
    .groupBy(AccountCommand::accountId)
    .flatMap(
        group -> group.concatMap(accountService::apply),
        MAX_ACTIVE_ACCOUNTS
    );
```

This limit bounds the number of concurrently subscribed groups. When group count exceeds the limit, remaining groups must wait to be consumed; inspect `groupBy` behavior, prefetch, and actual key cardinality to avoid stalling upstream on unread groups. Do not pick an arbitrarily tiny limit if the source can produce many distinct keys in a short time.

## Why collectList Followed by sort Does Not Replace concatMap

A common workaround is collecting all results into a list and sorting them by input order. This can work for a small, finite dataset where only display order matters:

```java
import java.util.Comparator;
import java.util.List;
import reactor.core.publisher.Mono;

Mono<List<Result>> sortedResults = source
    .flatMap(this::loadIndependentResult)
    .collectList()
    .map(results -> results.stream()
        .sorted(Comparator.comparing(Result::sequence))
        .toList());
```

However, it does not guarantee that side effects execute sequentially. All `loadIndependentResult` calls can still run concurrently; only the final output is sorted. Moreover, `collectList()` must hold all elements in memory and emits nothing downstream until the source completes. For infinite or very large sources, this approach is unsuitable.

If execution order is required, use `concatMap`. If only display order is required after independent loading, keep a sequence number and sort when the dataset is bounded. Distinguish these two goals in the design up front.

## Why switchMap Is Unsuitable for Command Streams That Must Process Every Element

`switchMap` cancels the previous inner publisher when a new source element arrives and switches to the latest inner publisher. This behavior fits keyword search: stale query results are no longer needed once the user types a new term.

```java
Flux<SearchResult> searchResults = searchTerms
    .switchMap(term -> searchClient.search(term));
```

However, for payment commands, inventory updates, or audit writes, cancelling the old inner publisher when a new command arrives can leave an operation aborted mid-way. Reactor cancellation does not necessarily undo side effects already started in an external system. Do not use `switchMap` for work that must be processed completely and in order.

## Retries and Errors Can Alter the Command Sequence

With `concatMap`, an error from an inner publisher normally terminates the entire chain; subsequent elements are not processed. If the error is recovered inside the mapper to emit a normal result, `concatMap` can continue to the next command. If a retry sits inside the inner publisher, that branch holds the head of the chain until retry succeeds or attempts are exhausted.

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Flux<CommandResult> results = commands.concatMap(command ->
    Mono.defer(() -> commandClient.execute(command))
        .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
            .filter(this::isTransientFailure))
        .map(CommandResult::success)
        .onErrorResume(error ->
            Mono.just(CommandResult.failure(command.id(), error)))
);
```

Bounded retry preserves order because the next command is not subscribed until the current publisher finishes. Still, retrying write operations can cause duplicate side effects if the service processed the command but the response was lost. Use an idempotency key or version check at the target system; serialization alone does not provide safe repeatability.

If you need to halt the entire chain as soon as a command fails, let the error propagate outward. If you need to continue and record individual failures, convert the error into a domain result inside the branch. Avoid `onErrorContinue` as a default way to skip arbitrary errors, as it can leave the command stream continuing in an inconsistent business state.

## Testing Ordering with StepVerifier and Virtual Time

Tests should clearly prove the difference between completion order and source order. Use `StepVerifier.withVirtualTime` to simulate inner publishers with varying completion times without waiting on real wall-clock time:

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(() -> Flux.just("A", "B", "C")
        .flatMap(key -> Mono.delay(latency(key)).thenReturn(key)))
    .thenAwait(Duration.ofMillis(30))
    .expectNext("C", "B", "A")
    .verifyComplete();
```

The publisher is constructed inside the `withVirtualTime` supplier so time-based operators use the virtual scheduler. The output shows `flatMap` emitting in branch completion order in this example.

Test `flatMapSequential` with the same latencies:

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(() -> Flux.just("A", "B", "C")
        .flatMapSequential(
            key -> Mono.delay(latency(key)).thenReturn(key),
            3,
            1))
    .thenAwait(Duration.ofMillis(30))
    .expectNext("A", "B", "C")
    .verifyComplete();
```

All three branches are subscribed at once, yet results emit in source order. To test `concatMap`, the total time is the sum of each branch's latency because the next branch starts only after the previous one completes:

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(() -> Flux.just("A", "B", "C")
        .concatMap(key -> Mono.delay(latency(key)).thenReturn(key)))
    .thenAwait(Duration.ofMillis(60))
    .expectNext("A", "B", "C")
    .verifyComplete();
```

Beyond output order, tests for side effects should verify when the mapper is invoked or how many tasks are active concurrently. For instance, use an `AtomicInteger` to track concurrent active branches and verify that `concatMap` never has more than one active branch within the same subscription. With `flatMapSequential`, you can verify that multiple branches are subscribed before the first branch completes.

## Common Mistakes

- **Using `flatMap` for order-dependent commands:** Fast-completing branches can emit before earlier-received branches. Use `concatMap` if serialization is required.
- **Using `flatMapSequential` to protect side effects:** It preserves output order but still subscribes to branches concurrently. Use `concatMap` when side effects must execute one after another.
- **Confusing output order with commit order:** An inner publisher may complete when the request is sent or enqueued, not when the target system commits. Identify precisely what the terminal signal represents.
- **Using `concatMap` for everything:** Serializing independent tasks reduces throughput. Serialize only within the scope that actually has dependencies.
- **Using `switchMap` for commands that must all complete:** Previous publishers are cancelled when new commands arrive; external side effects may already have started.
- **Sorting after `collectList()` to fix execution order:** This only sorts final outputs and holds all data in memory; it does not serialize side effects.
- **Forgetting to bound `flatMap` concurrency:** Active inner publishers can exceed the target service's capacity, especially when multiple requests run the pipeline concurrently.
- **Allowing a `concatMap` branch to hang indefinitely:** Subsequent commands are blocked. Configure timeouts and bounded error/retry policies.
- **Retrying non-idempotent write operations:** Lost responses can cause commands to execute twice. Use idempotency keys or version checks at the target system.
- **Assuming `concatMap` restores order already lost upstream:** It only preserves the order of elements it receives. Establish sequence/partition guarantees at the source if global business order is needed.
- **Not testing subscription timing:** Tests checking only the final list can miss that side effects ran concurrently. Assert subscription timing and concurrency alongside output.

## Workflow for Choosing an Operator by Ordering Requirement

Before using `flatMap`, determine whether each source element triggers an independent operation or one that depends on the result/state of the preceding element. If order matters only for presenting results, `flatMapSequential` can run I/O concurrently and emit in source order. If side effects or target state must be updated sequentially, use `concatMap` and ensure the inner publisher completes only after the protected operation is confirmed.

Next, determine the ordering scope: the entire stream or only per key such as account ID, order ID, or aggregate ID. Avoid serializing the whole system if only elements sharing a key depend on one another. Bound concurrency across keys, manage group count, and check whether ordering is already guaranteed at the source.

Finally, decide how to handle errors, timeouts, retries, and cancellation. Retries must be bounded and writes must be idempotent; errors can either halt the whole chain or be converted into failure outcomes per business policy. Use `StepVerifier` with virtual time to prove output order, subscription timing, and active branch count. `flatMap` optimizes independent work; when business rules require strict ordering, choose the operator that expresses the exact degree of serialization rather than merely sorting results at the end.
