# Catching All Errors or Continuing After Errors Causes Silent Data Loss

In a reactive pipeline, an error is a terminal signal. When a `Flux` emits `onError`, that subscription terminates and cannot keep emitting subsequent elements. Hoping to make systems "more fault-tolerant," developers sometimes use `onErrorResume` returning `Mono.empty()`, `onErrorComplete()`, or `onErrorContinue()` across an overly broad scope. These approaches can make a request appear successful while a portion of the data was silently dropped without anyone knowing.

This lesson belongs to the **Common Pitfalls** chapter of the `REACTIVE_PROGRAMMING` module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. The focus here is distinguishing stream-terminating errors from per-record errors, avoiding catching all exceptions, and designing auditable continuation policies instead of silently discarding data.

After this lesson, you will be able to:

- Explain why `onError` terminates a subscription and cannot resume the original source on its own.
- Distinguish `doOnError`, `onErrorMap`, `onErrorResume`, `onErrorReturn`, and `onErrorComplete`.
- Identify how misusing `onErrorContinue` can drop elements or mask bugs.
- Place recovery inside each inner Publisher when isolating errors per record.
- Preserve success outcomes, per-element errors, and dead-letter info in an explicit data model.
- Retry only transient errors and understand the risk of replaying side effects.
- Test terminal errors, fallbacks, skipped items, and record counts with `StepVerifier`.

## 1. `onError` Is a Terminal Signal, Not a Data Element

Reactive Streams defines three primary signal types from Publisher to Subscriber:

- `onNext(value)`: emits an element.
- `onComplete()`: normal termination.
- `onError(error)`: termination due to error.

After `onError` or `onComplete`, a Publisher must not emit another `onNext` or a second terminal signal on the same subscription. This is the stream contract. Therefore, "catch the error and continue" can never mean telling a Publisher that already emitted `onError` to go back to emitting the next element.

```text
Publisher
   |
   +---- onNext(A) ----> downstream
   |
   +---- onNext(B) ----> downstream
   |
   +---- onError(E) ---> downstream
                           |
                           +-- subscription terminates
                           +-- no more onNext(C)
```

Recovery operators switch to a new Publisher branch or alter how the terminal signal is represented. They do not make the original source continue past the failure point.

### Example: Fallback Replaces the Remainder of the Source

```java
Flux<Integer> values = Flux.concat(
        Flux.just(1, 2),
        Flux.error(new IllegalStateException("source failed")),
        Flux.just(3, 4)
    )
    .onErrorResume(error -> Flux.just(99));
```

Downstream receives `1`, `2`, `99`, and then completes. When the source errors, the remainder of the original Publisher is cancelled; `3` and `4` are never emitted. `onErrorResume` replaces the error branch with `Flux.just(99)`.

This differs from skipping a single bad record in a dataset. If the business requirement is to process each record independently and still process remaining records, place the error-handling boundary around each record rather than placing a single fallback after the entire `Flux`.

## 2. Error-Handling Operators Do Not Share the Same Semantics

| Operator | Behavior | Risk When Misused |
|---|---|---|
| `doOnError` | Observes the error for logging, metrics, or audit; error still travels downstream. | Thinking logging an error means the error was handled. |
| `onErrorMap` | Replaces the exception with another exception and still emits `onError`. | Losing the error type or root cause if mapped poorly. |
| `onErrorResume` | Replaces the error branch with another Publisher. | An empty or default fallback can mask failed data. |
| `onErrorReturn` | Emits a replacement value and completes. | Dummy value may be mistaken for real data. |
| `onErrorComplete` | Turns the error into normal completion. | Downstream can no longer tell the stream failed. |
| `onErrorContinue` | For supporting upstream operators, drops the failing element and keeps processing others. | Dropped elements can vanish without an explicit failure outcome. |

Choose operators according to the business contract:

- If a failed operation means the request must fail, keep `onError` and map it at the appropriate boundary.
- If you need to change the exception type while still failing, use `onErrorMap`.
- If a reliable alternative source exists, use `onErrorResume` and record the fallback.
- If a valid default value exists, use `onErrorReturn` while clearly representing its default origin.
- Convert errors to completion only when the contract permits ignoring that error and the omission is observable.
- Use `onErrorContinue` only after verifying that upstream operators support its semantics and a policy exists to record dropped elements.

## 3. `doOnError` Only Observes; It Does Not Recover

A commonly misunderstood snippet:

```java
Flux<Order> orders = orderSource
    .doOnError(error -> log.error("Could not read order", error));
```

`doOnError` does not turn an error into data or completion. The Subscriber still receives `onError`; the WebFlux controller or caller still has to handle the error. This is usually the desired behavior when errors must propagate to the calling layer.

You can combine observation with recovery:

```java
Mono<Profile> profile = profileClient.find(userId)
    .doOnError(error -> metrics.increment("profile.primary.failed"))
    .onErrorResume(TemporaryProfileException.class,
        error -> profileCache.find(userId));
```

Placing `doOnError` before `onErrorResume` records the primary source's failure before it is replaced. If `doOnError` is placed only after `onErrorResume`, that hook observes errors escaping the fallback or unrecovered errors; it never sees the primary error that was successfully replaced.

Do not log the same exception at every layer. Pick one boundary responsible for logging, and emit separate metrics for fallback counts and fallback success rates. Never log sensitive payloads or credentials.

## 4. `onErrorResume(error -> Mono.empty())` Can Drop Data

The following code looks like it keeps the pipeline from stopping:

```java
Flux<Receipt> receipts = inputRecords
    .flatMap(this::createReceipt)
    .onErrorResume(error -> Mono.empty());
```

However, `onErrorResume` sits after `flatMap`, so it handles errors for the whole pipeline. When one inner Publisher fails, the error exits `flatMap`; the empty fallback replaces the rest of the chain with a Publisher that completes empty. Unprocessed records may never run, while downstream sees only normal completion.

If the goal is per-record error isolation, put recovery inside the `flatMap` mapper:

```java
Flux<Receipt> receipts = inputRecords
    .flatMap(record -> createReceipt(record)
        .onErrorResume(RecoverableRecordException.class, error -> {
            log.warn("Skipping record id={}", record.id(), error);
            return Mono.empty();
        }), 8);
```

Here, a `RecoverableRecordException` terminates only the inner Publisher of the current record. The outer `flatMap` can keep receiving and processing other records. Still, the failing record produces no `Receipt`; if you only log and skip, that record was never processed successfully. For imports, payments, auditing, or auditable processing, emit a structured failure outcome or persist the record to a dead-letter store.

### Recovery Position Determines Error Scope

```text
Recovery outside flatMap:

records -> flatMap(process) -> onErrorResume(empty)
                                  |
                                  +-- one error can replace the entire remainder

Recovery inside each inner Publisher:

records -> flatMap(record -> process(record)
                              -> onErrorResume(per-record policy))
                                  |
                                  +-- error is handled within record scope
```

Place the operator directly after the region to be protected. If per-element continuation is needed, the recovery scope must correspond to one element or one independent unit of work.

## 5. Never Catch All Exceptions and Pretend Success

Another anti-pattern is catching all errors and returning a default value:

```java
Mono<Account> account = accountClient.load(accountId)
    .onErrorResume(error -> Mono.just(Account.empty()));
```

This code collapses very different situations into the exact same result:

- Timeouts caused by slow upstream.
- Authentication or authorization errors.
- Invalid data.
- Programming errors like `NullPointerException`.
- Configuration errors or unrecoverable system failures.

The caller can no longer distinguish a real account from a synthetic default. If that default value drives subsequent decisions, the application can write corrupt data or grant wrong permissions.

Filter to the specific error types allowed to recover:

```java
Mono<Account> account = accountClient.load(accountId)
    .onErrorResume(TemporaryDependencyException.class, error ->
        accountCache.load(accountId)
    );
```

Errors not matching that exception type continue propagating downstream. If the fallback also fails, the fallback's error continues propagating; never assume the fallback source is guaranteed to succeed.

### Do Not Catch `Throwable` to Continue

Avoid `onErrorResume(Throwable.class, ...)` or catching any `Throwable` to convert every failure into valid data. `Throwable` includes critical JVM errors from which applications normally cannot recover safely. Catch only well-defined business/infrastructure exceptions, and let unexpected errors reach the application's error boundary.

## 6. `onErrorComplete` Can Hide Failures

`onErrorComplete()` replaces `onError` with `onComplete`. Downstream sees the stream finish normally even though the source failed:

```java
Flux<AuditEvent> events = auditSource
    .onErrorComplete();
```

If auditing is mandatory, this is dangerous: the application can proceed with a request without an audit record. If business rules truly allow omitting a secondary non-critical source, record the secondary source's failure explicitly:

```java
Flux<Recommendation> recommendations = recommendationClient.load(userId)
    .doOnError(error -> metrics.increment("recommendation.omitted"))
    .onErrorComplete(TemporaryRecommendationException.class);
```

In this example, only the selected transient error is converted into completion; other errors still propagate downstream. The metric indicates recommendation data was omitted. Consider returning an explicit status in the response if users or dependent systems need to know the result is partial.

`onErrorComplete` does not resume reading the source after the failing element. It simply ends the stream with completion instead of an error.

## 7. `onErrorContinue` Is Not a Safe "Ignore All Errors" Mode

`onErrorContinue` has special semantics. It asks supporting upstream operators to drop the failing element and continue processing other elements when a single element fails. It is not a general handler for any exception from any source.

Simple example:

```java
Flux<Integer> parsed = Flux.just("10", "bad", "20")
    .map(Integer::parseInt)
    .onErrorContinue((error, value) ->
        log.warn("Could not parse value={}", value, error)
    );
```

Because `map` supports these semantics, the value `"bad"` throwing `NumberFormatException` is skipped and the stream continues with `20`. Emitted results are `10`, `20`.

However, there are important limitations:

- Not all operators or sources support `onErrorContinue`.
- It acts on supporting upstream operators; its placement in the chain can obscure its blast radius.
- It drops the failing element from the stream without automatically producing a structured error outcome.
- Errors emitted directly by a source or outside a per-element callback are not necessarily continued.
- The error-recording callback itself can throw a new error.

Because scope and support vary by operator, do not slap `onErrorContinue` onto the end of a large pipeline expecting all errors to be safely skipped. Prefer isolating errors at the unit of work using `flatMap` and an explicit error policy.

## 8. Representing Per-Record Success and Failure Explicitly

When you must continue processing independent records without losing failure details, turn each record into an explicit outcome.

```java
enum ImportStatus {
    IMPORTED,
    REJECTED
}

record ImportOutcome(
    String recordId,
    ImportStatus status,
    String errorCode
) {}

Flux<ImportOutcome> importRecords(Flux<InputRecord> records) {
    return records.flatMap(record ->
        validateAndSave(record)
            .thenReturn(new ImportOutcome(
                record.id(), ImportStatus.IMPORTED, null
            ))
            .onErrorResume(RecoverableRecordException.class, error ->
                deadLetterStore.store(record, error)
                    .thenReturn(new ImportOutcome(
                        record.id(), ImportStatus.REJECTED,
                        classify(error)
                    ))
            ),
        8
    );
}
```

Each record yields one `ImportOutcome`:

- Success: `IMPORTED`.
- Rejectable record error: stored in the dead-letter store, then emits `REJECTED` with an error code.
- Unrecoverable error type: continues emitting the error and can terminate the pipeline.
- If storing to dead-letter fails: the dead-letter error propagates downstream, because the system could not guarantee persisting the failed record.

This provides an auditable continuation pattern: input count can be reconciled against success and failure outcomes. Do not put raw exception messages or sensitive data into `errorCode`; use stable classification codes.

### Preserving Order When Business Logic Requires It

`flatMap(..., 8)` allows up to eight inner Publishers active concurrently. Outcomes may emit in completion order rather than input order. If order must be preserved, use `concatMap` or `flatMapSequential` with suitable concurrency:

```java
Flux<ImportOutcome> ordered = records
    .concatMap(this::importOne);
```

Do not switch to `concatMap` merely to avoid errors; this is a choice about ordering and concurrency. Define the output stream's contract clearly.

## 9. Distinguishing Record Errors from System-Wide Errors

Not every failure should become a `REJECTED` outcome. Classify by scope:

| Error Category | Example | Typical Suitable Policy |
|---|---|---|
| Single-record data error | Bad format, missing required field | Mark record rejected, record reason, and continue other records if business permits. |
| Unprocessable business error | Order state does not allow transition | Return business rejection outcome or clear domain error. |
| Transient dependency error | Network timeout, connection reset | Bounded retry or verified fallback. |
| Sustained infrastructure failure | Database unavailable, pool exhausted | Stop/shed load, propagate error to caller; do not mark thousands of records rejected. |
| Programming or invariant error | `NullPointerException`, broken internal assumption | Let error surface, fix the bug, and alert. |
| Dead-letter write failure | Unable to store failing record | Do not claim record was safely quarantined; propagate error for handling. |

If the database goes down, marking thousands of records as rejected corrupts business data. That is a processing infrastructure failure, not a failure of each individual input record.

## 10. Retry Is Not "Continue After Error"

Retry resubscribes to the upstream Publisher per policy. With cold sources, upstream work usually re-runs from the beginning. If `Flux` already emitted some elements before failing, those elements are not retracted; the retry can re-emit them.

```java
Flux<String> events = Flux.concat(
        Flux.just("A", "B"),
        Flux.error(new IOException("connection lost"))
    )
    .retry(1);
```

Downstream may receive `A`, `B`, `A`, `B` before receiving the final error. If each element triggered a database write or message publish, retry can duplicate side effects.

Retry only transient failures, cap retry attempts, and apply backoff/jitter where suitable. For writes, require idempotency keys, deduplication, or transactions at business boundaries. Never retry validation errors, authorization errors, or rejections from bulkheads/circuit breakers.

### Scoping Retries Properly

If a single record can be retried independently, place retry inside that record's inner Publisher:

```java
Flux<ImportOutcome> outcomes = records.flatMap(record ->
    saveRecord(record)
        .retryWhen(Retry.max(2)
            .filter(TransientDatabaseException.class::isInstance))
        .thenReturn(ImportOutcome.imported(record.id()))
        .onErrorResume(RecoverableRecordException.class, error ->
            deadLetterStore.store(record, error)
                .thenReturn(ImportOutcome.rejected(record.id(), classify(error)))
        ),
    8
);
```

Retry is scoped to the current record. If retries are exhausted and the error falls under rejectable failures, the record is sent to the dead-letter store. Infrastructure errors not classified as record errors continue propagating downstream.

## 11. Recording Omitted Data and Partial Results

If business rules permit continuing without data from one branch, expose that in metrics or the returned result. Logging alone is insufficient when downstream needs to know the result is incomplete.

Example API response carrying data origin:

```java
enum DataOrigin {
    PRIMARY,
    CACHE,
    UNAVAILABLE
}

record ProfileResult(Profile profile, DataOrigin origin) {}

Mono<ProfileResult> loadProfile(String id) {
    return primaryClient.find(id)
        .map(profile -> new ProfileResult(profile, DataOrigin.PRIMARY))
        .onErrorResume(TemporaryDependencyException.class, error ->
            cache.find(id)
                .map(profile -> new ProfileResult(profile, DataOrigin.CACHE))
                .switchIfEmpty(Mono.just(
                    new ProfileResult(Profile.unavailable(id), DataOrigin.UNAVAILABLE)
                ))
        );
}
```

The caller can distinguish data from the primary source, cache, or an unavailable state. Ensure `Profile.unavailable` cannot be mistaken for a real profile; the result type can be modeled even more cleanly with a sealed result or `Either` per codebase conventions.

For import streams, per-record outcomes are usually better than returning just a success count. Record the record ID, error code, timestamp, correlation ID, and dead-letter status so failures can be investigated and replayed safely.

## 12. Testing to Catch Silent Data Loss

### Verifying That Fallback Replaces the Remainder of the Source

```java
Flux<Integer> source = Flux.concat(
    Flux.just(1, 2),
    Flux.<Integer>error(new IllegalStateException("broken")),
    Flux.just(3, 4)
).onErrorResume(error -> Flux.just(99));

StepVerifier.create(source)
    .expectNext(1, 2, 99)
    .verifyComplete();
```

The test proves `3` and `4` are not emitted after the error; the fallback replaces the remainder of the source.

### Verifying Per-Record Error Isolation

```java
Flux<String> raw = Flux.just("10", "bad", "20");

Flux<ParseOutcome> outcomes = raw.flatMap(value ->
    Mono.fromCallable(() -> Integer.parseInt(value))
        .map(number -> ParseOutcome.success(value, number))
        .onErrorResume(NumberFormatException.class, error ->
            Mono.just(ParseOutcome.failure(value, "INVALID_NUMBER"))
        ),
    4
);

StepVerifier.create(outcomes)
    .expectNextMatches(outcome -> outcome.isSuccess() && outcome.value() == 10)
    .expectNextMatches(outcome -> !outcome.isSuccess()
        && outcome.errorCode().equals("INVALID_NUMBER"))
    .expectNextMatches(outcome -> outcome.isSuccess() && outcome.value() == 20)
    .verifyComplete();
```

Here each element is handled inside its own inner Publisher. The `"bad"` record produces a structured error outcome; the two valid records still succeed. This example uses `flatMap` with synchronous sources so order is typically observed matching input, though if asynchronous inner Publishers finish at varying speeds, use `concatMap` or `flatMapSequential` when order must be guaranteed.

### Verifying That `onErrorContinue` Actually Drops Elements

```java
List<Object> skipped = new ArrayList<>();

Flux<Integer> values = Flux.just("1", "bad", "2")
    .map(Integer::parseInt)
    .onErrorContinue((error, value) -> skipped.add(value));

StepVerifier.create(values)
    .expectNext(1, 2)
    .verifyComplete();

assertThat(skipped).containsExactly("bad");
```

The test demonstrates that the stream completes while the failing element was dropped. If auditing is required, assert on the error list/dead-letter output as well rather than only asserting successful values.

### Verifying That Unrecovered Errors Still Propagate

```java
StepVerifier.create(
        Mono.<String>error(new SecurityException("denied"))
            .onErrorResume(TemporaryDependencyException.class,
                error -> Mono.just("fallback"))
    )
    .expectError(SecurityException.class)
    .verify();
```

The security error does not match the recovered exception type, so it continues downstream. This is an essential test to ensure fallbacks do not swallow out-of-scope errors.

### Reconciling Input and Outcome Counts

For an import batch, reconcile:

```text
received records
  = successful outcomes
  + rejected outcomes persisted to dead-letter
  + pending records tracked separately
```

If counts do not match, there must be an explanatory state such as failed pipeline, incomplete batch, or records awaiting retry. Never treat normal completion as proof that every record was processed.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Placing `onErrorResume` after the entire `flatMap` to skip errors | One inner error can replace the rest of the whole stream. | Put recovery inside the mapper if isolating per record. |
| Returning `Mono.empty()` for all errors | Failing records vanish; downstream does not know data was lost. | Emit an error outcome or write dead-letter before continuing. |
| Using `onErrorComplete()` on mandatory sources | Pipeline reports normal completion despite missing data. | Propagate errors or return an observable partial-result status. |
| Thinking `doOnError` handled the error | `onError` still travels downstream. | Use `onErrorMap` or `onErrorResume` if behavior must change. |
| Catching any `Throwable` | Serious errors and programming bugs get masked. | Recover only classified exceptions with explicit policies. |
| Putting `onErrorContinue` at the end of a big pipeline | Non-supporting upstream operators may still fail; dropped elements are hard to trace. | Prefer per-inner-Publisher recovery and explicit outcomes. |
| Retrying an entire pipeline with side effects | Data or transactions may execute multiple times. | Scope retries properly and use idempotency and deduplication. |
| Failing to record fallbacks or dropped data | System looks healthy while data quality degrades. | Emit metrics, structured logs, and source/outcome statuses. |
| Treating database outages as per-record errors | Thousands of records get marked rejected due to infrastructure failure. | Separate data errors from dependency/system-wide errors. |

## 14. Checklist for Designing Lossless Error Policies

Before shipping a pipeline to production, verify:

- Which errors terminate the entire request and which affect only a single record?
- Is the recovery operator placed immediately after the exact scope that produces the error?
- Can the fallback itself be empty or error; how are those cases handled?
- Are `onErrorResume`, `onErrorComplete`, or `onErrorReturn` masking failures?
- When an element is dropped, does the system persist its ID and reason for audit or replay?
- Is `onErrorContinue` truly needed, and do all relevant upstream operators support it?
- Are infrastructure failures being mistaken for per-record data errors?
- Do retries filter exceptions, cap attempts, and apply backoff?
- Are side effects idempotent or protected against duplicates?
- Does the final output reconcile input counts against success, rejected, and pending counts?
- Do metrics expose errors, fallbacks, dropped records, dead-letter writes, and retry exhaustion?
- Do tests cover terminal errors, per-record errors, fallback errors, and cancellation?

A fault-tolerant pipeline is not one that turns every exception into completion. It must preserve the boundary between stream-wide errors and per-element errors, recover only cases governed by explicit policy, and leave a trace for every rejected or substituted piece of data. By scoping recovery properly, modeling outcomes explicitly, and testing element counts, `Mono`/`Flux` applications can continue processing valid work without trading data integrity for false success.
