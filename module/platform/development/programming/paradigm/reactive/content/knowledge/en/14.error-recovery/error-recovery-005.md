# Skipping a Failed Element by Placing Recovery in the Right Spot

In a data stream, a single invalid element should sometimes not stop the entire process. For example, an import batch may contain one malformed line while the remaining lines still need to be processed; an event stream may contain one record missing a required field while other events remain valid. To skip only the failed element, recovery logic must be placed at the scope of that element.

In Project Reactor, an error is normally a terminal signal: when an operator emits `onError`, the subscription terminates and unprocessed upstream elements will not continue flowing through the pipeline. `onErrorResume` replaces the remainder of a failed Publisher; it does not automatically return to the source to try the next item. Reactor provides `onErrorContinue` so certain upstream operators can skip the offending element and continue, yet its behavior depends on operator support and its blast radius can be hard to see. A more controllable approach for many situations is isolating each element into an inner Publisher and recovering right inside that inner Publisher.

This topic belongs to the **Errors and Recovery** chapter of REACTIVE_PROGRAMMING. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure, while practicing `Mono`, `Flux`, operator composition, schedulers, error handling, and pipeline testing in the Java ecosystem. When designing recovery, identify where errors originate, which slice of data is affected, and whether subsequent elements can safely continue.

## Default Behavior: An Operator Error Terminates the Subscription

Consider a stream of strings to parse into integers:

```java
Flux<String> rawValues = Flux.just("10", "20", "bad", "40");

Flux<Integer> parsed = rawValues
    .map(Integer::parseInt);
```

When `map` processes `"bad"`, `Integer.parseInt` throws `NumberFormatException`. Reactor turns the exception into `onError`; `parsed` terminates immediately at that point. The trailing value `"40"` is not processed in this subscription.

```text
Source:      10 ── 20 ── bad ── 40 ──|
map(parse):  10 ── 20 ── X
                         error terminates stream
```

This is the proper Reactive Streams behavior: a subscription terminates with either `onComplete` or `onError`. To continue to the next element, each element's failure must be converted into a local outcome before it becomes a terminal error for the whole stream.

## Placing `onErrorContinue` After an Operator That Can Fail

`onErrorContinue` allows supporting upstream operators to skip the failing element and keep processing subsequent elements. Example:

```java
import reactor.core.publisher.Flux;

Flux.just("10", "20", "bad", "40")
    .map(Integer::parseInt)
    .onErrorContinue((error, value) ->
        System.err.println("Skip value=" + value + ": " + error.getMessage())
    )
    .subscribe(System.out::println);
```

Expected output:

```text
10
20
40
```

When `map` processes `"bad"`, the `onErrorContinue` hook receives the exception and the offending input value. Because the hook is placed after `map`, it can influence the upstream `map` operator. `map` supports this continuation mode, so the failed element is skipped and `"40"` is still processed.

Placement is critical. If `onErrorContinue` is placed before the error-prone operator, the hook lies upstream of that operator and does not configure downstream operators:

```java
Flux.just("10", "bad", "40")
    .onErrorContinue((error, value) -> logSkipped(value, error))
    .map(Integer::parseInt);
```

In this pipeline, `map` comes after the hook. An error thrown inside `map` is not configured to be skipped by the preceding hook; the error still terminates the subscription. The rule for reading pipelines is: if using `onErrorContinue`, place it after the upstream operator that may throw and confirm that operator supports continuation mode.

### Scope and Limitations of `onErrorContinue`

`onErrorContinue` is not a universal catch-all for exceptions everywhere. It applies only to upstream operators that support continuation mode when an error arises while processing a single element. Do not assume every operator, external Publisher, or callback supports this behavior.

Limitations to remember:

- The hook affects supporting operators upstream of it; its scope can be wider than a single `map` call, making it harder for readers to spot.
- It does not generally turn source errors into skippable errors. For example, a connection error or terminal error emitted by the source Publisher can still terminate the stream.
- It is not a recovery mechanism for errors in the final Subscriber's callbacks.
- If the error-handling callback itself throws an exception, the pipeline may terminate with the new error or produce a dropped error depending on context.
- If skipping an element breaks data consistency, letting the pipeline continue can produce incorrect business results.

Because `onErrorContinue`'s blast radius can be hard to track in long pipelines, Reactor recommends considering local error handling inside an inner Publisher. This makes it obvious which item is recovered and avoids implicitly altering the behavior of other upstream operators.

## Per-Element Recovery Using `flatMap` or `concatMap`

To isolate errors, turn each input element into its own Publisher. Place `onErrorResume` inside that Publisher so only the current element's outcome is replaced:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<String> rawValues = Flux.just("10", "20", "bad", "40");

Flux<Integer> parsed = rawValues.concatMap(raw ->
    Mono.fromCallable(() -> Integer.parseInt(raw))
        .onErrorResume(NumberFormatException.class, error -> {
            System.err.println("Skip value=" + raw + ": " + error.getMessage());
            return Mono.empty();
        })
);
```

Each `raw` produces an independent `Mono`. If parsing succeeds, the Mono emits an integer. If parsing fails, `onErrorResume` inside the inner Mono turns that error into `Mono.empty()`. The inner Publisher finishes normally without emitting a value; `concatMap` moves on to the next source element. The output still contains `10`, `20`, `40`.

Recovery scope diagram:

```text
raw:       10       bad       40
            |        |         |
            v        v         v
          Mono     Mono      Mono
          parse    parse     parse
            |        |         |
          value    empty     value
            \        |        /
             +---- concatMap ----> 10, 40
```

`concatMap` subscribes to and waits for the current inner Publisher to finish before moving to the next element. This preserves input order and avoids concurrency. If elements are independent and can be processed concurrently, use `flatMap`:

```java
Flux<Integer> parsedConcurrently = rawValues.flatMap(raw ->
    Mono.fromCallable(() -> Integer.parseInt(raw))
        .onErrorResume(NumberFormatException.class, error -> Mono.empty())
);
```

`flatMap` may emit results in the completion order of inner Publishers rather than input order. If you need to bound concurrent processing, pass an appropriate `concurrency` to `flatMap`'s overload, such as `flatMap(mapper, 8)`. Avoid excessive concurrency when each inner Publisher calls external services or holds resources.

### Why Not Place `onErrorResume` Outside `flatMap`?

An outer placement handles errors for the entire `flatMap` chain, not individual inner Publishers:

```java
Flux<Integer> stopsAtFirstBadItem = rawValues
    .concatMap(raw -> Mono.fromCallable(() -> Integer.parseInt(raw)))
    .onErrorResume(NumberFormatException.class, error -> Mono.empty());
```

When `"bad"` fails, the inner Mono emits `onError`; `concatMap` forwards that error downstream and terminates the chain. The outer `onErrorResume` replaces the entire remainder with an empty Publisher via `Mono.empty()`. `"40"` is never processed because the source was cancelled after the error. To skip only the failed element, place `onErrorResume` inside the mapper, directly on the inner Publisher representing that element.

| Recovery Placement | Scope Replaced | Are Subsequent Elements Processed? |
|---|---|---|
| `onErrorResume` after the entire `map`/`concatMap` | The entire failed upstream Publisher | Usually no; the source has terminated due to error |
| `onErrorResume` inside the inner Publisher of `flatMap`/`concatMap` | Only the work for the current element | Yes, if the inner turns the error into a normal completion |
| `onErrorContinue` after a supporting operator | The failing element at supporting upstream operators | Yes, within the operator's supported scope |

## Choosing Whether to Skip, Replace, or Mark Failed Elements

Skipping a failed element is not always the best policy. Three common options exist:

1. **Skip:** return `Mono.empty()` if the element cannot be used and no replacement output is needed.
2. **Replace with a fallback value:** return a business-meaningful value, such as a record carrying status `INVALID`.
3. **Preserve a result with error status:** emit a result type such as `Either`, `Result`, or a record containing the original data and the error so downstream steps can decide.

Example replacing a failed element with a status-bearing result:

```java
record ParseResult(String raw, Integer value, String error) {
    static ParseResult success(String raw, int value) {
        return new ParseResult(raw, value, null);
    }

    static ParseResult failure(String raw, Throwable error) {
        return new ParseResult(raw, null, error.getMessage());
    }
}

Flux<ParseResult> results = rawValues.concatMap(raw ->
    Mono.fromCallable(() -> ParseResult.success(raw, Integer.parseInt(raw)))
        .onErrorResume(NumberFormatException.class, error ->
            Mono.just(ParseResult.failure(raw, error))
        )
);
```

The pipeline still emits one result per input element. Malformed items are preserved as `ParseResult.failure`, allowing the application to write error reports or route failed data to a separate processing stream. This fits scenarios requiring auditing or reconciliation of received record counts.

Do not replace errors with a default value like `0` if `0` is valid data and downstream cannot distinguish real values from fallback values. If a fallback is needed, use a data type that explicitly carries status or attach metadata to the result.

## Recover Only Expected Error Types

When skipping elements, restrict which exception types are handled. For instance, `NumberFormatException` may indicate malformed input data; `IllegalStateException` from a lower-level component may indicate a programming bug or invalid system state. Catching every `Throwable` and returning `Mono.empty()` can hide serious defects.

```java
Mono<Record> parseRecord(String line) {
    return Mono.fromCallable(() -> parser.parse(line))
        .onErrorResume(InvalidRecordException.class, error -> {
            auditInvalidLine(line, error);
            return Mono.empty();
        });
}
```

Expected data errors are skipped after recording. Other errors continue propagating downstream and terminate the stream. If recording the audit also fails, explicitly decide whether an audit failure should fail the pipeline; never silently swallow secondary failures if the system requires a complete audit trail.

## Distinguishing Element-Processing Errors from Source Errors

Per-element recovery fits errors raised while processing an individual value, such as parsing, validating, or transforming. It does not solve terminal errors of the source itself, such as connection drops, timeouts, or broker subscription closures.

| Error Type | Examples | Typical Handling |
|---|---|---|
| Single-element data error | Unparseable string, missing required field | Recover in inner Publisher or `onErrorContinue` if supported |
| Independent per-element call error | A single lookup API call fails | `onErrorResume` inside inner Publisher; fall back or skip element |
| Source terminal error | Stream connection closed, broker emits error | `retry`, `onErrorResume` at source level, or fail pipeline per policy |
| Programming/infrastructure error | Unexpected null, misconfiguration, database unavailable | Usually propagate, alert, or halt processing; do not skip automatically |

If an API call sits inside `flatMap`, that call can be recovered individually so other elements continue. However, if the outer source Publisher of `flatMap` emits `onError`, the mapper receives no more elements; the error must be handled at the source level.

## Recording Skipped Elements and Maintaining Observability

A pipeline that skips data without recording it can appear to succeed even though part of the input was lost. Track the count of failed items, error types, data source, and correlation IDs; avoid logging full sensitive payloads.

```java
AtomicLong skipped = new AtomicLong();

Flux<Integer> parsed = rawValues.concatMap(raw ->
    Mono.fromCallable(() -> Integer.parseInt(raw))
        .onErrorResume(NumberFormatException.class, error -> {
            skipped.incrementAndGet();
            log.warn("Invalid numeric input; sourceId={}", sourceId(raw));
            return Mono.empty();
        })
);
```

The `skipped` metric helps detect sudden spikes in malformed data rates. In systems requiring reconciliation, write failed records to a dead-letter stream or separate store instead of merely incrementing a counter. If writing to the dead-letter target fails, define whether the main pipeline must stop or use another durable mechanism.

## Testing Recovery Behavior with `StepVerifier`

Tests must prove that the failed element is skipped at the right scope and subsequent elements are still processed. Example with `onErrorResume` inside an inner Publisher:

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class PerElementRecoveryTest {
    @Test
    void skipsOnlyTheInvalidItem() {
        Flux<String> source = Flux.just("10", "bad", "30");

        Flux<Integer> result = source.concatMap(raw ->
            Mono.fromCallable(() -> Integer.parseInt(raw))
                .onErrorResume(NumberFormatException.class, error -> Mono.empty())
        );

        StepVerifier.create(result)
            .expectNext(10, 30)
            .verifyComplete();
    }
}
```

The test confirms that `"bad"` does not stop `"30"` and the stream finishes normally. Add tests for `ParseResult.failure`-style fallbacks, unrecovered error types, and ordering when using `concatMap`.

If choosing `onErrorContinue`, test with the exact supporting operator and hook placement intended for production:

```java
Flux<Integer> result = Flux.just("10", "bad", "30")
    .map(Integer::parseInt)
    .onErrorContinue((error, value) -> recordSkipped(value, error));

StepVerifier.create(result)
    .expectNext(10, 30)
    .verifyComplete();
```

This test locks in the expected behavior of the current pipeline, though it does not prove `onErrorContinue` can handle errors from every operator. When modifying the pipeline or upgrading Reactor versions, re-verify operator support and consider migrating to local recovery inside inner Publishers.

## Common Design Mistakes

**Placing `onErrorResume` after the entire stream and expecting the next element to continue.** By the time the error arrives there, the upstream Publisher has terminated. To isolate errors per element, place recovery inside an inner Publisher.

**Placing `onErrorContinue` before the error-producing operator.** The hook does not configure operators downstream of it. If using this mechanism, place it after supporting upstream operators and test the actual position.

**Assuming `onErrorContinue` supports every operator.** It is conditional behavior dependent on operator support. Do not use it as a general-purpose error-catching mechanism.

**Catching and skipping every exception.** This can mask programming or infrastructure bugs. Recover only error types backed by an explicit business policy.

**Using unbounded `flatMap` for slow work.** Many inner Publishers may run concurrently and hold resources. Set an appropriate concurrency limit or use `concatMap` if sequential execution is needed.

**Skipping elements without metrics or auditing.** The system may silently lose data. Record counts, error types, and relevant correlation IDs.

**Confusing element errors with source errors.** Inner Publisher recovery cannot make a source that emitted a terminal signal emit new items. Handle source errors at the appropriate level.

## Self-Check

1. Why does `onErrorResume` placed after `map(Integer::parseInt)` not automatically skip only the malformed string and continue to the next element?
2. With `onErrorContinue`, why is the hook normally placed after the operator that can fail?
3. What limitations keep `onErrorContinue` from being treated as a general recovery mechanism?
4. Why does placing `onErrorResume` inside the inner Publisher of `concatMap` isolate errors per element?
5. When should `flatMap` be used instead of `concatMap`, and what needs to be controlled?
6. When should an element be skipped, replaced with a fallback, or emitted as a status-bearing failure result?
7. How do you test that elements after a failed element are still processed and the stream completes normally?

By placing recovery at the right scope, you can skip a failed data element while keeping valid elements flowing, without masking source errors or altering the behavior of other parts of the Reactor pipeline.
