# Mono and Flux: Cardinality, Empty Results, and Errors

In Reactor, **Mono** and **Flux** represent asynchronous sequences of signals. Choosing the right return type tells callers how many elements an operation may produce, when the operation ends, and how errors propagate. This is an essential foundation when building RSocket interactions such as request-response, request-stream, fire-and-forget, and request-channel.

After this lesson, you will be able to:

- Distinguish the cardinality of Mono and Flux.
- Recognize a publisher that completes empty versus a publisher that terminates with an error.
- Choose the right operators to handle absent values or errors.
- Design return types for RSocket handlers and verify behavior with StepVerifier.

## 1. Reactive Sequences Are Built from Signals

A Reactive Streams publisher sends signals to a subscriber. After the subscribe signal, the publisher can emit zero or more values, and then terminate with exactly one terminal signal:

1. **onSubscribe**: establishes the subscription and the data request mechanism.
2. **onNext**: emits an element.
3. **onComplete**: terminates normally.
4. **onError**: terminates due to an error.

A publisher can complete immediately without emitting any onNext. This is a valid outcome, commonly called an **empty completion**. onComplete and onError are mutually exclusive; after either signal, the publisher must not emit further data.

~~~mermaid
flowchart TD
    A[Publisher] --> B[onSubscribe]
    B --> C{Has element?}
    C -->|Yes| D[onNext]
    D --> C
    C -->|No more elements| E[onComplete]
    C -->|Error occurred| F[onError]
~~~

With Flux, a publisher can emit several elements and then encounter an error. The elements already emitted still reached the subscriber; the error terminates the rest of the sequence. With Mono, the sequence can emit at most one element: either emit one element and complete, or terminate with an error without emitting an element.

## 2. Mono and Flux Differ in Element Count

**Mono<T>** represents an asynchronous result of zero to one element. **Flux<T>** represents an asynchronous sequence of zero to many elements.

| Type | Cardinality | Normal Outcomes |
|---|---:|---|
| **Mono<T>** | 0..1 | One value then completion, or empty completion |
| **Flux<T>** | 0..N | Zero values, one value, or many values then completion |

Examples:

~~~java
Mono<String> oneName = Mono.just("An");
Mono<String> noName = Mono.empty();

Flux<String> names = Flux.just("An", "Binh", "Chi");
Flux<String> noNames = Flux.empty();
~~~

The type name does not guarantee that the publisher definitely has data. A method returning Mono<Customer> can still fail to find a customer and return Mono.empty(). A method returning Flux<Event> can still have no events to emit.

### Mono<Void> Is a Completion-Only Result

Mono<Void> is commonly used for operations where the caller only needs to know whether the sequence completed or errored, without receiving a business value. Examples include writing audit logs, sending commands, or deleting data.

~~~java
Mono<Void> deleteProduct(String id) {
    return repository.deleteById(id);
}
~~~

If an operation originally returns a value but the calling layer does not need that value, you can use then() to convert it into Mono<Void>:

~~~java
Mono<Void> saveAudit(AuditEvent event) {
    return auditRepository.save(event).then();
}
~~~

Mono<Void> completes normally without emitting onNext. Therefore, do not test or inspect it by waiting for a value; observe completion or error instead.

### Reactive Streams Does Not Use null as an Element

An onNext signal must not carry null. For this reason, Mono.just(null) is invalid and Reactor will throw an error. When a data source may return null or an empty Optional, convert that state into an empty publisher:

~~~java
Mono<Product> findLegacyProduct(String id) {
    Product product = legacyLookup(id);
    return Mono.justOrEmpty(product);
}

Mono<Product> findOptionalProduct(String id) {
    Optional<Product> product = legacyOptionalLookup(id);
    return Mono.justOrEmpty(product);
}
~~~

This representation keeps the sequence compliant with the reactive contract: if a value exists, emit the value; if no value exists, complete empty.

## 3. Understanding Empty Completion Properly

An empty publisher is not a failed publisher. It has finished its work normally, but has no elements to emit.

Situations that commonly produce an empty result:

- A query finds no matching record.
- filter discards all elements.
- A flatMap function returns Mono.empty().
- The data source is an empty list or stream.
- An API is designed to represent an optional result.

~~~java
Mono<Product> product = repository.findById(id)
    .filter(Product::isPublished);

Flux<Product> availableProducts = repository.findAll()
    .filter(Product::isAvailable);
~~~

In the first example, a nonexistent product or an unpublished product can both result in Mono.empty(). In the second example, if no products are available, the Flux completes without emitting any elements.

### Using defaultIfEmpty and switchIfEmpty

defaultIfEmpty(value) emits a default value if the source completes empty. This operator fits when there is a business-valid default value:

~~~java
Mono<String> displayName = repository.findName(userId)
    .defaultIfEmpty("Guest");
~~~

switchIfEmpty(publisher) switches to another publisher if the source completes empty. This fits when a fallback lookup or an alternate processing branch is needed:

~~~java
Mono<Product> findProduct(String id) {
    return primaryRepository.findById(id)
        .switchIfEmpty(
            Mono.defer(() -> archiveRepository.findById(id))
        );
}
~~~

Mono.defer defers creating the fallback publisher until the fallback branch is actually chosen. This is useful when creating the source has a cost or side effects.

These two operators handle only empty completion. They do not handle onError.

### Turning Empty into Explicit Information

Sometimes the business layer does not want an absent result to pass further downstream. You can convert empty into a domain error or a result object with an explicit status:

~~~java
Mono<Product> getRequiredProduct(String id) {
    return repository.findById(id)
        .switchIfEmpty(Mono.error(
            new ProductNotFoundException(id)
        ));
}
~~~

Choosing among empty, error, and a result object depends on the API contract:

- Use empty when "no result" is a normal outcome that the caller can handle.
- Use a domain error when the request cannot be fulfilled according to business rules.
- Use a result object when the caller needs to distinguish multiple states, such as FOUND, NOT_FOUND, or NOT_VISIBLE.

Do not mechanically convert every not-found case into an error. Conversely, do not let empty pass through multiple layers if the caller requires a mandatory result.

### Some Operators That Change Cardinality

| Operator | Input | Output | When Source Is Empty |
|---|---|---|---|
| next() | Flux<T> | Mono<T> | Mono.empty() |
| singleOrEmpty() | Flux<T> | Mono<T> | Mono.empty(); errors if more than one element |
| collectList() | Flux<T> | Mono<List<T>> | Emits an empty list |
| count() | Flux<T> | Mono<Long> | Emits 0 |
| hasElements() | Flux<T> | Mono<Boolean> | Emits false |

For example, collectList() turns an empty Flux into a Mono containing an empty list. It does not produce an empty Mono. This distinction is critical when designing API return types.

~~~java
Mono<List<Product>> allProducts = repository.findAll()
    .collectList();

Mono<Long> productCount = repository.findAll()
    .count();

Mono<Boolean> hasProducts = repository.findAll()
    .hasElements();
~~~

Do not use singleOrEmpty() if the source may have multiple elements and you want the first element. In that case, use next() or an appropriate limiting operator.

## 4. Error Is a Distinct Terminal Signal

onError indicates the sequence cannot continue normally. It differs from empty completion:

| Situation | Terminal Signal | Meaning |
|---|---|---|
| Data not found and that is a valid outcome | onComplete without onNext | No value present |
| Database read failed | onError | Did not complete successfully |
| Flux emitted several elements then source failed | onError after onNext signals | Elements before the error were emitted; the rest terminated |

Error publishers can be created using Mono.error or Flux.error:

~~~java
Mono<Product> failedLookup =
    Mono.error(new IllegalStateException("Catalog unavailable"));

Flux<Event> failedStream =
    Flux.error(new IllegalStateException("Stream unavailable"));
~~~

Errors can also occur during operator execution, such as inside a function passed to map, flatMap, or when calling the data source.

### Common Error-Handling Approaches

| Operator | Effect |
|---|---|
| doOnError(...) | Observes the error for logging or metrics; the error continues propagating |
| onErrorReturn(value) | Replaces the error with a fixed value and completes |
| onErrorResume(error -> publisher) | Switches to a fallback publisher when an error occurs |
| onErrorMap(error -> newError) | Transforms the current error into another error |
| onErrorComplete() | Converts an error into normal completion, with no replacement value |
| retryWhen(...) | Resubscribes to the source according to a retry policy |

Example using a fallback value:

~~~java
Mono<Price> getPrice(String productId) {
    return priceClient.fetch(productId)
        .onErrorReturn(Price.unavailable());
}
~~~

Example using a fallback source:

~~~java
Mono<Product> getProduct(String id) {
    return primaryRepository.findById(id)
        .onErrorResume(
            PrimaryStoreException.class,
            error -> cacheRepository.findById(id)
        );
}
~~~

Example translating an infrastructure error into a domain error:

~~~java
Mono<Product> getProduct(String id) {
    return repository.findById(id)
        .onErrorMap(
            DataAccessException.class,
            error -> new CatalogUnavailableException(error)
        );
}
~~~

doOnError is suitable for side effects such as logging. Do not use it to replace values or recover a stream, because it does not consume the error.

onErrorComplete can be useful when an error is permitted to be ignored by the contract, but use it carefully: it makes the caller see a normal completion outcome. If an error is swallowed, the system might report success even though data was not processed.

### Retry Requires Bounds and Conditions

Retry fits transient errors, such as a brief service call interruption. Do not retry all errors, and do not retry operations with side effects unless the operation is safe to run multiple times.

~~~java
Mono<Response> callRemoteService() {
    return remoteClient.call()
        .retryWhen(
            Retry.backoff(3, Duration.ofMillis(200))
                .filter(this::isTransientFailure)
        );
}
~~~

The snippet above retries up to three times after the initial call, with increasing wait intervals. Choose retry conditions, attempt counts, and wait durations based on the service contract. For write or payment commands, ensure an idempotency mechanism before retrying.

## 5. Empty and Error Must Be Handled by the Right Operators

switchIfEmpty and onErrorResume address two different signals. Combine them when business logic has both a "no data" branch and a "data source failed" branch:

~~~java
Mono<Product> getProduct(String id) {
    return primaryRepository.findById(id)
        .switchIfEmpty(
            Mono.defer(() -> archiveRepository.findById(id))
        )
        .onErrorResume(
            CatalogUnavailableException.class,
            error -> cacheRepository.findById(id)
        );
}
~~~

In this example:

- If the primary store completes empty, the system searches the archive store.
- If the sequence emits CatalogUnavailableException, the system falls back to the cache.
- If the fallback source is also empty, the final result can still be empty.
- If the fallback source emits an error, that error continues propagating to the caller unless handled further.

Operator order affects which errors are caught. An onErrorResume only handles errors originating upstream of it. If the fallback publisher itself emits an error, that operator does not automatically catch errors from its own fallback branch.

Avoid the following misconceptions:

| Misconception | Correct Understanding |
|---|---|
| Using onErrorResume to handle data not found | Empty is not an error; use switchIfEmpty or defaultIfEmpty |
| Using switchIfEmpty to recover when the database fails | Errors go through onError; use onErrorResume if recovery is possible |
| Assuming Mono<T> always has a value | Mono can complete empty |
| Assuming Mono<Void> emits a null value | Mono<Void> completes without emitting onNext |
| Using onErrorComplete for all errors | Can hide errors that need to be reported |
| Calling block() inside a reactive processing chain | Can block threads and break the asynchronous model |

## 6. Applying Cardinality to RSocket Interactions

RSocket has multiple interaction models. The Java publisher type should reflect the number of messages the handler expects to process or return.

| RSocket Model | Common Reactor Data Shape | Meaning |
|---|---|---|
| Request-response | Mono<Response> | One request and at most one response value at the application layer |
| Request-stream | Flux<Response> | One initial request and a sequence of responses |
| Fire-and-forget | Mono<Void> on the handler | Processing that produces no response payload |
| Request-channel | Flux<Request> → Flux<Response> | Bidirectional request stream and response stream |

With request-response, define the not-found case clearly. If the API needs to reply to every request, it can return a status-bearing DTO or emit a domain error:

~~~java
@MessageMapping("catalog.product.get")
public Mono<ProductResponse> getProduct(ProductRequest request) {
    return productService.findById(request.id())
        .map(ProductResponse::found)
        .switchIfEmpty(Mono.just(ProductResponse.notFound()));
}
~~~

With request-stream, an empty Flux means the stream terminated normally without emitting any responses. This can make sense when there are no new events, but if the caller needs to distinguish "no data" from "invalid subscription", the application contract must represent those two states separately:

~~~java
@MessageMapping("quotes.watch")
public Flux<Quote> watchQuotes(QuoteRequest request) {
    return quoteService.watch(request.symbol());
}
~~~

With fire-and-forget, a handler can return Mono<Void> to represent that asynchronous processing on the receiving side has completed or encountered an error in the handler pipeline:

~~~java
@MessageMapping("audit.record")
public Mono<Void> recordAudit(AuditRequest request) {
    return auditService.record(request);
}
~~~

On the sending side, the fireAndForget(...) API also returns Mono<Void>. Completion of this publisher indicates that the send operation according to the client API has completed; it is not a response confirming that server-side business processing has finished. If processing confirmation from the server is needed, choose an interaction model with an appropriate response.

With request-channel, both the input Flux and output Flux can be empty or emit multiple elements. The handler must handle input stream completion, errors, and flow-control demand according to the channel contract:

~~~java
@MessageMapping("telemetry.ingest")
public Flux<IngestResult> ingest(Flux<TelemetryEvent> events) {
    return events
        .filter(TelemetryEvent::isValid)
        .flatMap(telemetryService::process);
}
~~~

Choosing Mono or Flux is an application-layer cardinality decision. RSocket protocol rules and Spring's handler mapping conventions still must be followed; do not rely solely on the return type to assume every business state has been conveyed completely.

## 7. Testing Empty and Error with StepVerifier

StepVerifier lets you describe the signals a publisher must emit. The following tests verify both values and terminal signals:

~~~java
@Test
void monoEmitsOneValueAndCompletes() {
    StepVerifier.create(Mono.just("RSocket"))
        .expectNext("RSocket")
        .verifyComplete();
}

@Test
void monoCanCompleteEmpty() {
    StepVerifier.create(Mono.<String>empty())
        .verifyComplete();
}

@Test
void monoCanFail() {
    StepVerifier.create(
            Mono.<String>error(
                new IllegalStateException("unavailable")
            )
        )
        .expectError(IllegalStateException.class)
        .verify();
}

@Test
void fluxCanEmitValuesBeforeFailing() {
    StepVerifier.create(
            Flux.concat(
                Flux.just("event-1", "event-2"),
                Flux.error(new IllegalStateException("stream failed"))
            )
        )
        .expectNext("event-1", "event-2")
        .expectErrorMessage("stream failed")
        .verify();
}
~~~

When testing fallback logic, test each branch separately: source with value, empty source, failing source, and fallback source also failing. That way, tests reflect the sequence's contract rather than verifying only a single happy path.

## 8. Process for Choosing Return Types and Handling Results

When designing a service or RSocket handler, answer the following questions in order:

1. How many elements can a single call produce? Choose Mono for 0..1 and Flux for 0..N.
2. Is no data a normal outcome? If yes, preserve empty and let the calling layer decide; if not, convert it into a domain error or status DTO.
3. Which errors are recoverable? Apply fallbacks or retries only for errors with a clear policy.
4. What does the caller need to know on completion? A value, an empty list, a completion status, or an error?
5. Does the return type match the RSocket interaction model? In particular, distinguish a response payload from Mono<Void>, which only expresses completion.

Keep the contract consistent across repository, service, and handler. If the repository uses empty to represent not found, the service must clearly decide whether to preserve that state or transform it into another business outcome. The RSocket handler must then convey the exact state the client needs to know.

## 9. Takeaways

- Mono<T> emits at most one element; Flux<T> emits zero or more elements.
- Empty completion is normal termination without onNext.
- Error is a separate terminal signal; Flux may already have emitted data before encountering an error.
- defaultIfEmpty and switchIfEmpty handle empty; onErrorReturn and onErrorResume handle error.
- Mono<Void> represents completion without a response value.
- With RSocket, the return type must fit the interaction model, and the business contract must explicitly define what empty means.
