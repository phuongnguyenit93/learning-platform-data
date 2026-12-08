# Retrying a Source and Distinguishing `retry` from `repeat`

In **REACTIVE_PROGRAMMING**, `Mono` and `Flux` describe asynchronous data sources under the `Publisher–Subscriber` contract. A subscription can finish normally with `onComplete` or fail with `onError`. Reactor offers two groups of operators that look similar because both can resubscribe to a source: **`retry` resubscribes when the source emits an error**, whereas **`repeat` resubscribes when the source completes normally**.

Confusing these two operators can make a task loop infinitely, prevent errors from being retried, or execute a business operation multiple times. Before using them in a pipeline, you need to understand which signal triggers resubscription, the actual execution count, how the source is recreated, and the impact on already-emitted data.

## 1. Subscription Lifecycle Determines When Resubscription Happens

A Publisher can emit zero or more `onNext` items, then finish with one of two terminal signals:

- `onComplete`: the source finished normally.
- `onError`: the source terminated due to an error.

`retry` and `repeat` react to different signals:

```text
                         subscribe
                             |
                             v
                         Publisher
                             |
                    onNext (0..n times)
                             |
                  +----------+----------+
                  |                     |
              onError               onComplete
                  |                     |
                retry                 repeat
                  |                     |
            resubscribe           resubscribe
```

`retry` resubscribes only when upstream emits `onError`. If the source completes successfully, `retry` forwards the completion signal downstream and stops. `repeat` resubscribes only when upstream emits `onComplete`. If the source emits an error, `repeat` forwards the error downstream and stops; it does not turn a failure into a fresh run.

## 2. `retry`: Resubscribing After an Error

`retry` fits when failures are likely transient, such as flaky network connectivity or a remote service returning a recoverable error. Upon receiving an error, Reactor cancels the current subscription and resubscribes to upstream according to the retry policy.

```java
Mono<String> response = Mono.fromCallable(() -> remoteClient.fetch())
    .retry(2);
```

`retry(2)` allows up to two retry attempts after the initial subscription. If the initial attempt and first retry fail, Reactor tries a second time. Maximum total executions are three. If all three fail, the final error is forwarded downstream.

| Configuration | Maximum Subscriptions |
|---|---:|
| `retry(0)` | 1 initial attempt, no retries |
| `retry(1)` | 1 initial + 1 retry = 2 |
| `retry(2)` | 1 initial + 2 retries = 3 |
| `retry(3)` | 1 initial + 3 retries = 4 |

With no arguments, `retry()` keeps resubscribing indefinitely whenever the source errors. This is generally unsuitable for business requests because the subscription may never finish and can hold resources indefinitely.

## 3. The Source Must Be Recreated on Each Retry

Retry works by resubscribing to the upstream Publisher. So that each subscription actually re-invokes the operation, use a lazy source like `Mono.defer` or `Mono.fromCallable`:

```java
AtomicInteger attempts = new AtomicInteger();

Mono<String> request = Mono.defer(() -> {
    int attempt = attempts.incrementAndGet();
    if (attempt < 3) {
        return Mono.error(new IOException("Temporary network failure"));
    }
    return Mono.just("OK");
}).retry(2);
```

`Mono.defer` invokes the factory on every subscription. Here, the first two attempts emit an error; the third returns `OK`. `retry(2)` resubscribes enough times (twice) and downstream receives a successful result.

If you compute a value or invoke a method eagerly during assembly using `Mono.just`, retrying may merely replay the pre-computed value instead of re-executing the work:

```java
// fetch() is invoked immediately at assembly time; Mono holds that result.
Mono<Response> eager = Mono.just(remoteClient.fetch())
    .retry(2);
```

In this case, `retry` still resubscribes to the Publisher, but the `fetch()` call already occurred beforehand. To defer the call until subscription time, use `fromCallable` or `defer`:

```java
Mono<Response> lazy = Mono.fromCallable(remoteClient::fetch)
    .retry(2);
```

Resubscribing also does not mean every kind of source replays the same data. With cold sources, each subscription typically triggers a fresh read or computation. With hot sources, items emitted before a new subscription starts may not be replayed unless the source has its own replay or storage mechanism.

## 4. `repeat`: Resubscribing After Completion

`repeat` is used when you want to re-run a Publisher after each normal completion. For example, a status-polling task returns a result and needs to run again several times:

```java
AtomicInteger runs = new AtomicInteger();

Mono<Integer> pollOnce = Mono.fromSupplier(runs::incrementAndGet);

Flux<Integer> polls = pollOnce.repeat(2);
```

`repeat(2)` resubscribes after two completions, in addition to the initial run. Thus, `polls` emits `1`, `2`, `3` and completes. The `2` is the number of additional repetitions, not the total run count.

With `Flux`, elements from each subscription are emitted sequentially in subscription order:

```java
Flux<Integer> cycles = Flux.just(1, 2)
    .repeat(1);
```

The output is `1, 2, 1, 2`. The source completes after two elements, so `repeat(1)` resubscribes once.

Unbounded `repeat()` does not cap the number of iterations. If the source completes very quickly or is empty, unbounded repeat can create a tight synchronous loop consuming CPU. For polling or periodic jobs, always include a delay or an explicit stopping condition.

## 5. Comparing `retry` and `repeat`

| Aspect | `retry` | `repeat` |
|---|---|---|
| Trigger signal | `onError` | `onComplete` |
| Purpose | Try again after failure | Run again after normal completion |
| Source emits error | Resubscribes up to retry limit | Forwards error downstream |
| Source completes | Completes downstream | Resubscribes up to repeat limit |
| Parameter `n` | Number of additional retry attempts | Number of additional repetitions |
| Risk when unbounded | Infinite loop on continuous errors | Infinite loop on continuous completions |

A quick sanity check is to ask: "Do I want to run again because the last attempt failed, or because the last attempt finished and I want a new cycle?" If it failed, use `retry`. If it finished and a new cycle is needed, use `repeat`.

## 6. Choosing Which Errors May Be Retried

Not every error can be fixed by repeating the same operation. Authentication errors, invalid input data, or business rule violations generally will not disappear on retry. Conversely, transient connection failures, timeouts, or certain service errors may recover after a pause.

In Reactor, `retryWhen` paired with `Retry` lets you specify a concrete policy:

```java
Mono<Profile> profile = Mono.defer(() -> profileClient.load(userId))
    .retryWhen(
        Retry.backoff(3, Duration.ofMillis(200))
            .maxBackoff(Duration.ofSeconds(2))
            .jitter(0.5)
            .filter(this::isTransient)
            .doBeforeRetry(signal ->
                log.warn(
                    "Retry attempt {} after failure",
                    signal.totalRetries() + 1,
                    signal.failure()
                )
            )
    );
```

This policy allows up to three retries, starting at a 200 ms wait, growing via backoff, capped at two seconds. `jitter` adds randomness to wait durations so many clients do not retry at the exact same instant. `filter` permits retries only for errors `isTransient` classifies as temporary.

Backoff helps avoid slamming a struggling service with bursts of requests. Jitter reduces the risk of clients synchronizing retries (thundering herd). Align retry limits and total wait time with higher-level request timeouts.

If an error fails `filter`, the retry policy stops retrying it and forwards the error downstream. When attempts are exhausted, Reactor also terminates with an error. You can customize the exhausted error via the `Retry` API, while preserving cause details for diagnostics.

## 7. Retry Can Replay Elements Already Emitted Before the Error

With `Mono`, there is at most one value, so prefix replay is less noticeable. With `Flux`, a source may emit many items before failing. On retry, Reactor resubscribes to upstream; earlier elements in the stream can be emitted again.

```java
Flux<Integer> retried = Flux.just(1, 2)
    .concatWith(Mono.<Integer>error(new IOException("connection lost")))
    .retry(1);
```

Each subscription to this cold source emits `1`, `2`, then fails. `retry(1)` resubscribes once, so downstream sees the sequence `1, 2, 1, 2` before receiving the error. The first two items already processed downstream in the initial run appear again.

This behavior matters when handling event streams, writing data, or executing side effects. If downstream already wrote a record before the source failed, retrying the whole pipeline may write that record a second time. Consider:

- Placing retry close to the safely retryable operation instead of wrapping a whole pipeline that already ran side effects.
- Using an idempotency key or deduplication mechanism at business boundaries when a request may be resent.
- Saving a checkpoint or offset when re-reading an event stream from a known position.
- Checking whether the operation succeeded server-side while the response was lost; a timeout does not prove the operation never ran.

Retry is a resubscription mechanism; it does not automatically guarantee exactly-once execution. Idempotency and deduplication must be designed at the business or storage layer.

## 8. Ordering `retry`, `repeat`, and Error Recovery

Operator placement decides what gets resubscribed. For example:

```java
Mono<Result> result = callRemote()
    .retry(2)
    .onErrorResume(error -> loadFallback());
```

The pipeline retries `callRemote` up to twice. If it still fails, `onErrorResume` switches to the fallback Publisher. This is usually the intent: try recovering the primary source first, then fall back.

Reversing the order changes the semantics:

```java
Mono<Result> result = callRemote()
    .onErrorResume(error -> loadFallback())
    .retry(2);
```

Errors from `callRemote` are turned into results from `loadFallback` if the fallback succeeds. In that case, the trailing `retry` sees no error to retry the primary source. It only retries if the fallback Publisher or a subsequent step errors.

`retry` and `repeat` can be combined, provided you define which signal each layer handles. Example:

```java
Mono<Status> onePoll = Mono.defer(statusClient::readStatus)
    .retryWhen(Retry.backoff(2, Duration.ofMillis(100)));

Flux<Status> polling = onePoll.repeat(4);
```

Each polling cycle retries transient errors up to twice. When a cycle completes successfully, `repeat(4)` triggers four more cycles. If a cycle still fails after retries, the error terminates the entire pipeline and `repeat` is not triggered for that failure.

## 9. `repeat` with Delays and Stopping Conditions

Polling usually needs a pause between runs to avoid hammering services continuously. Use `repeatWhen` to decide when to repeat based on completion signals:

```java
Flux<Status> polling = Mono.defer(statusClient::readStatus)
    .repeatWhen(completions ->
        completions
            .delayElements(Duration.ofSeconds(1))
            .take(4)
    );
```

This example waits one second after each completion and then emits a signal allowing a repetition, up to four extra repeats. The original source runs once, giving at most five cycles if all complete normally.

To stop when a business condition is met, use conditional operators such as `takeUntil` or inspect status per cycle:

```java
Flux<Status> untilReady = Mono.defer(statusClient::readStatus)
    .repeatWhen(completions ->
        completions.delayElements(Duration.ofSeconds(1))
    )
    .takeUntil(Status::isReady);
```

Here, the stream repeats until downstream receives a status with `isReady() == true`. Add an overall timeout if the condition might never become true, so the subscription does not live indefinitely.

## 10. Testing Subscription Counts and Trigger Signals

Do not assert only final values. Verify how many times the source is subscribed to ensure `retry` or `repeat` executes the expected number of times.

### Testing `retry`

```java
AtomicInteger attempts = new AtomicInteger();

Mono<String> retried = Mono.defer(() -> {
    int attempt = attempts.incrementAndGet();
    if (attempt < 3) {
        return Mono.<String>error(new IOException("temporary"));
    }
    return Mono.just("OK");
}).retry(2);

StepVerifier.create(retried)
    .expectNext("OK")
    .verifyComplete();

assertEquals(3, attempts.get());
```

The first two subscriptions fail and the third succeeds. The assertion verifies three total runs, matching one initial run plus two retries.

### Testing `repeat`

```java
AtomicInteger runs = new AtomicInteger();

Mono<Integer> repeated = Mono.fromSupplier(runs::incrementAndGet)
    .repeat(2);

StepVerifier.create(repeated)
    .expectNext(1, 2, 3)
    .verifyComplete();

assertEquals(3, runs.get());
```

The source completes normally after each value, so `repeat(2)` adds two extra subscriptions. Total executions are three.

### Verifying `repeat` Does Not Handle Errors

```java
AtomicInteger runs = new AtomicInteger();

Mono<Integer> failing = Mono.defer(() -> {
    runs.incrementAndGet();
    return Mono.<Integer>error(new IllegalStateException("failed"));
}).repeat(3);

StepVerifier.create(failing)
    .expectErrorMessage("failed")
    .verify();

assertEquals(1, runs.get());
```

The source emits `onError` on the first run, so `repeat(3)` does not resubscribe. This clearly tests the distinction between error and completion signals.

With `Retry.backoff` or delayed `repeatWhen`, use `StepVerifier.withVirtualTime` to test timing without waiting on wall-clock time. Build the pipeline inside the supplier passed to `withVirtualTime` so delay operators use the virtual scheduler.

## 11. Common Mistakes with `retry` and `repeat`

| Misuse | Consequence | Fix |
|---|---|---|
| Using `repeat` to handle errors | Failed source is never resubscribed | Use `retry` or `retryWhen` |
| Using `retry` for polling after completion | Normal completion does not trigger re-runs | Use `repeat` or `repeatWhen` |
| Using unbounded `retry()` on requests | Request may hold subscriptions forever | Set max attempts, backoff, and timeout |
| Retrying all error types | Repeats non-recoverable business failures | Filter errors with `Retry.filter` |
| Retrying a non-idempotent write | Can create duplicate records or transactions | Use idempotency keys, deduplication, or re-scope retry boundaries |
| Using `Mono.just(call())` expecting retry to re-invoke `call()` | Call already ran at assembly time; value is only replayed | Use `fromCallable` or `defer` |
| Ignoring elements emitted before an error in `Flux` | Downstream may receive duplicate prefixes after retry | Design checkpoints, deduplication, or tighter retry boundaries |
| Repeating an instant-completing source infinitely | Can create a hot loop burning CPU | Add delays, stopping conditions, or iteration caps |

## 12. Pre-Resubscription Checklist

Before adding `retry` or `repeat`, answer:

1. Is the source resubscribed due to `onError` or `onComplete`?
2. What is the maximum total executions: initial run plus how many additional subscriptions?
3. Is the Publisher lazy and does it recreate the operation on every subscription?
4. Which errors are recoverable and which must propagate downstream immediately?
5. Are backoff, jitter, timeout, or overall time limits needed?
6. Can the source emit data before failing, causing retries to replay earlier elements?
7. Are side effects idempotent or protected by deduplication keys?
8. If using `repeat`, what are the stopping condition and delay between cycles?
9. Do tests verify subscription counts, terminal signals, and cancellation behavior?

`retry` recovers from errors by resubscribing upstream; `repeat` starts a new cycle after upstream completes normally. Combined with lazy sources, attempt limits, error filtering, backoff, and subscription-count testing, you can build Reactor pipelines with predictable recovery and repetition behavior. Especially with `Flux`, account for elements emitted before an error and make sure side effects tolerate re-execution.
