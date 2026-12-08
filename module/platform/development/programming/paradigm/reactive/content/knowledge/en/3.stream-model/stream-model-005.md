# No Elements, Empty Elements, and Null Values

In Java, a call can fail to find data, return a valid object containing no content, or return `null`. These three situations are easily treated as the same because all three can leave the program with no useful data to process. In Reactive Programming, they have distinct meanings: a publisher can complete without emitting an element, can emit an element carrying a domain-empty value, whereas `null` is not allowed to appear as a data signal in Reactive Streams.

Accurately distinguishing these three cases helps design the contracts of `Mono` and `Flux`, handle intentional absence of data, avoid null errors, and test pipelines accurately. This is part of the stream model in the Java ecosystem: data is transmitted via asynchronous signals, and each signal must have a clear meaning to the subscriber.

## 1. Three situations with different meanings

Consider a service looking up a user profile by ID:

1. Profile not found: no element is emitted.
2. Profile found, but display name is an empty string: one profile is emitted, though one data field contains no characters.
3. A legacy Java API returns `null`: the source does not provide a Java object; that result must be converted into a valid representation before entering a publisher.

| Situation | Meaning | Common representation in Reactor |
| --- | --- | --- |
| No elements | Publisher succeeds and terminates without `onNext` | `Mono.empty()` or `Flux.empty()` |
| Element with empty content | A valid value exists, even though its content has no data | `Mono.just("")`, `Mono.just(List.of())`, or an empty domain object |
| `null` value | No Java reference to an object | Convert to empty, `Optional`, or a domain result type before emitting |

The key point to remember is that **empty content does not equate to absence of an element**. An empty string is still a string. An empty list is still a list object. The publisher emits those values via `onNext` just as it emits a non-empty string or list.

## 2. A Publisher completes without emitting elements

Reactive Streams distinguishes data signals from terminal signals. `onNext(value)` delivers an element; `onComplete()` signals that the publisher finished normally; `onError(error)` signals termination due to an error. An empty publisher emits the completion signal without emitting any elements:

```mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Empty Publisher
    S->>P: subscribe
    P-->>S: onSubscribe
    P-->>S: onComplete
```

In Reactor, `Mono.empty()` is a publisher that emits no element and completes normally. `Flux.empty()` has the same meaning but carries the multi-element publisher type:

```java
Mono<User> missingUser = Mono.empty();
Flux<Order> noOrders = Flux.empty();
```

With `Mono<T>`, there are two distinct successful outcomes: emit exactly one element and complete, or complete immediately without emitting an element. Neither is an error. With `Flux<T>`, the publisher can emit zero elements, one element, or many elements before completing.

Empty completion also differs from cancelling a subscription. `onComplete` is a normal terminal signal from the publisher; `cancel()` is a request sent by the subscriber to stop receiving data. When a subscriber cancels, it should not be interpreted as an empty query result, nor should the subscriber wait for the publisher to emit `onComplete` to confirm cancellation.

A pipeline can also become empty because of an operator. For example, `filter` drops an element when a condition is false:

```java
Mono<User> activeUser = userRepository.findById(userId)
    .filter(User::isActive);
```

If the repository finds no user, the initial `Mono` is already empty. If a user is found but inactive, `filter` drops the element and the result is also `Mono.empty()`. Two paths can both produce an empty result; if business logic needs to distinguish them, keep separate status information rather than relying on a single empty publisher.

## 3. An element with empty content is still an element

A publisher can emit a value whose content is empty. For example:

```java
Mono<String> emptyText = Mono.just("");
Mono<List<String>> emptyList = Mono.just(List.of());
Flux<List<String>> oneEmptyList = Flux.just(List.of());
```

All the publishers above emit one element. The first element is an empty string; the second and third elements are empty lists. The subscriber receives `onNext` before `onComplete`:

```mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher with empty payload
    S->>P: subscribe
    P-->>S: onSubscribe
    P-->>S: onNext("")
    P-->>S: onComplete
```

Conversely, `Flux.fromIterable(List.of())` emits no elements because the input iterable has no elements to iterate:

```java
Flux<String> noTextItems = Flux.fromIterable(List.of());
Flux<List<String>> oneEmptyListItem = Flux.just(List.of());
```

The two expressions have different result types and different contracts:

- `Flux.fromIterable(List.of())` emits zero elements.
- `Flux.just(List.of())` emits one element, which is the empty list itself.

Similarly, `Mono.just(Optional.empty())` emits one element of type `Optional<String>` whose value is `Optional.empty()`. The `Optional.empty()` object is a non-null Java value; it is not an empty publisher signal.

This difference matters when designing APIs. If an empty list means the query succeeded with zero records, `Mono<List<T>>` can emit an empty list. If the contract represents each record via `Flux<T>`, having no records is represented by `Flux.empty()`. The two API shapes allow downstream to interpret the result differently.

## 4. null is not a valid Reactive Streams element

Java allows reference variables to hold `null`, but the Reactive Streams contract forbids publishers from emitting `null` via `onNext`. A subscriber must always receive a valid data object whenever there is an `onNext` signal. This spares downstream from having to check for null in every operator.

Reactor enforces that rule:

```java
Mono<String> invalid = Mono.just(null); // Invalid: Reactor rejects null.
```

`Mono.just(null)` typically throws `NullPointerException` immediately when creating the publisher. If an operator such as `map` returns null while the pipeline is running, Reactor turns that violation into an error signal instead of emitting `onNext(null)`:

```java
Mono<String> invalidMapping = Mono.just("user-42")
    .map(id -> (String) null); // Pipeline terminates with onError.
```

Do not use `null` as shorthand for "not found" inside a pipeline. Convert legacy API results at the integration boundary, where the meaning of null is clearly understood. Once converted, the remaining operators work only with valid signals.

## 5. Converting nullable results into a publisher

Reactor provides several ways to convert nullable data into a reactive representation.

### Using Mono.justOrEmpty

`Mono.justOrEmpty(value)` emits one element if `value` is non-null; if `value` is null, the publisher completes empty:

```java
User legacyResult = legacyUserService.findById(userId);

Mono<User> user = Mono.justOrEmpty(legacyResult);
```

If the input is `Optional<T>`, the corresponding overload emits the inner value when the Optional is present and completes empty when the Optional is empty:

```java
Optional<User> result = legacyUserService.findOptional(userId);

Mono<User> user = Mono.justOrEmpty(result);
```

Note that `Mono.justOrEmpty(legacyUserService.findById(userId))` evaluates the service call immediately when the expression is executed. If the blocking call itself needs to be deferred until subscription, `fromCallable` or `defer` can be used.

### Using Mono.fromCallable for calls that may return null

`Mono.fromCallable` invokes the function upon subscription. If the function returns a non-null value, the publisher emits that value; if the function returns null, the publisher completes empty. If the function throws an exception, the publisher terminates with `onError`:

```java
Mono<User> user = Mono.fromCallable(
    () -> legacyUserService.findById(userId)
);
```

This approach fits wrapping a synchronous API that may return null. If the call involves blocking I/O in a Reactor application, isolate it on an appropriate scheduler:

```java
Mono<User> user = Mono.fromCallable(
        () -> legacyUserService.findById(userId)
    )
    .subscribeOn(Schedulers.boundedElastic());
```

`subscribeOn` does not turn a blocking API into a non-blocking one; it moves the call to an appropriate thread pool to avoid blocking the event loop. If the source API already returns a non-blocking publisher, use that publisher directly.

### Using defer to create a publisher per subscription

`Mono.defer` accepts a supplier that creates a publisher upon subscription. This is useful when data reading or creating an alternative publisher needs to be deferred:

```java
Mono<User> user = Mono.defer(() ->
    Mono.justOrEmpty(legacyUserService.findById(userId))
);
```

Each subscription invokes the supplier to create the corresponding publisher. If the inner call is blocking, it still needs to be moved to an appropriate scheduler; `defer` only controls when the publisher is created.

## 6. Optional can be an emitted value or a way to represent absence

`Optional<T>` is a Java object that can represent the presence or absence of a value. When combining it with Reactor, distinguish two contracts:

```java
// Publisher emits an Optional, even when the Optional is empty.
Mono<Optional<User>> optionalAsValue = Mono.just(Optional.empty());

// Publisher emits User if Optional has a value; if empty, emits no element.
Mono<User> absenceAsEmpty = Mono.justOrEmpty(Optional.<User>empty());
```

In the first expression, the subscriber receives an `onNext` containing `Optional.empty()`. In the second expression, the subscriber receives no `onNext`; the publisher only sends `onComplete`. Which approach to choose depends on the desired contract:

- Use `Mono<Optional<T>>` when presence/absence needs to be handled as explicit data in every result, such as an aggregation API that must always emit a status.
- Use `Mono<T>` that can be empty when "no result" is modeled as a publisher completing without emitting an element.

Avoid wrapping `Optional` in multiple layers without a clear business reason. Choose one representation and keep it consistent across repository, service, and controller.

## 7. Handling empty publishers with the right operators

`defaultIfEmpty` provides a fallback value when a publisher completes without emitting an element. `switchIfEmpty` switches to another publisher in the same situation:

```java
Mono<User> user = userRepository.findById(userId)
    .defaultIfEmpty(User.guest());

Mono<User> requiredUser = userRepository.findById(userId)
    .switchIfEmpty(Mono.error(new UserNotFoundException(userId)));
```

These two operators only react to an empty publisher. They do not trigger when the publisher emits `""`, `List.of()`, or `Optional.empty()` as an element. They also do not replace error handling: if the source terminates with `onError`, the fallback of `switchIfEmpty` is not used.

If creating the fallback publisher is expensive or needs to happen right when data is missing, defer it with `defer`:

```java
Mono<User> user = userRepository.findById(userId)
    .switchIfEmpty(Mono.defer(() -> {
        auditService.recordMissingUser(userId);
        return Mono.error(new UserNotFoundException(userId));
    }));
```

The callback inside `defer` only runs when the source publisher completes empty and the fallback branch is subscribed. If a call with side effects is written directly as an argument to `switchIfEmpty`, that call may happen earlier than intended.

If an error needs to be turned into an empty completion, `onErrorComplete` can do that, though this is a separate semantic decision:

```java
Mono<User> bestEffortUser = userRepository.findById(userId)
    .onErrorComplete(RecoverableLookupException.class);
```

Only convert an error to empty when business logic genuinely considers that error equivalent to having no result. Otherwise, the conversion may mask system errors and mislead downstream into thinking the query succeeded with no data.

## 8. Aggregation operators can turn an empty stream into a single result

An empty source does not mean every downstream pipeline emits no value either. Some aggregation operators produce a value representing an empty result:

| Operator | When source `Flux` is empty | Result |
| --- | --- | --- |
| `count()` | No elements to count | `Mono<Long>` emits `0` |
| `collectList()` | No elements to collect | `Mono<List<T>>` emits an empty list |
| `hasElements()` | No elements | `Mono<Boolean>` emits `false` |
| `reduce(accumulator)` without seed value | No elements to combine | `Mono<T>` completes empty |
| `reduce(seed, accumulator)` with seed | No elements, seed preserved | `Mono<T>` emits seed |

Example:

```java
Flux<Integer> noNumbers = Flux.empty();

Mono<Long> total = noNumbers.count();             // Emits 0L.
Mono<List<Integer>> values = noNumbers.collectList(); // Emits List.of().
Mono<Boolean> hasValues = noNumbers.hasElements(); // Emits false.
Mono<Integer> noSum = noNumbers.reduce(Integer::sum); // Completes empty.
Mono<Integer> zeroSum = noNumbers.reduce(0, Integer::sum); // Emits 0.
```

These results do not contradict the fact that `Flux.empty()` emits no elements. Aggregation operators create a new publisher with its own output contract. For example, `collectList()` turns zero or more input elements into a single list; when the input has no elements, the resulting list is still a valid emitted value.

## 9. Mono<Void> is completion without payload

An operation may only need to signal completion without returning data. In Reactor, `Mono<Void>` commonly represents this kind of task:

```java
Mono<Void> saveAudit = auditRepository.save(event);
Mono<Void> sendNotification = notificationClient.send(event);

Mono<Void> workflow = saveAudit.then(sendNotification);
```

A `Mono<Void>` completes successfully without emitting an `onNext` carrying a value. Thus, in terms of signals, it completes empty even though the operation may have succeeded. Do not use `switchIfEmpty` on a `Mono<Void>` to conclude that the save or send operation failed: empty completion is the normal representation of success for the `Void` type.

If confirming a business outcome is required, return a type carrying data such as `Mono<SaveResult>`, or convert success/failure status into an explicit value. If only sequencing operations and preserving the completion contract is needed, `then` is the right operator.

## 10. Testing the differences with StepVerifier

When testing a pipeline, do not only check that it "does not throw." Verify whether the publisher emits elements, what values are emitted, and with which signal it terminates. With Reactor Test, `StepVerifier` expresses those expectations clearly:

```java
StepVerifier.create(Mono.<String>empty())
    .expectNextCount(0)
    .verifyComplete();

StepVerifier.create(Mono.just(""))
    .expectNext("")
    .verifyComplete();

StepVerifier.create(Mono.justOrEmpty((String) null))
    .expectNextCount(0)
    .verifyComplete();

StepVerifier.create(Mono.just(Optional.<String>empty()))
    .expectNext(Optional.empty())
    .verifyComplete();
```

The tests above verify four different contracts: a publisher emitting no elements; a publisher emitting an empty string; null converted to an empty publisher; and a publisher emitting an `Optional.empty()` object as an element. `Mono.just(null)` should not be used as a test case for empty because it violates the contract and throws an error.

Fallback branches can be tested separately:

```java
StepVerifier.create(Mono.<String>empty().defaultIfEmpty("unknown"))
    .expectNext("unknown")
    .verifyComplete();

StepVerifier.create(Mono.just("").defaultIfEmpty("unknown"))
    .expectNext("")
    .verifyComplete();
```

The second test demonstrates that `defaultIfEmpty` does not replace an empty string, because an empty string is still an emitted element. When testing a publisher that may fail, use `expectError...` to verify that the error is preserved or transformed as required by policy.

## 11. Choosing a representation matching the business contract

Before deciding to return `Mono.empty()`, an empty payload, or an `Optional`, determine the meaning of the result at the business layer. If a record is not found and the contract permits no result, an empty `Mono<T>` is the natural representation. If a query succeeds and returns a collection with zero records, `Mono<List<T>>` emitting an empty list may be appropriate. If a text field has no content while the object still exists, emit that object with the field as an empty string or the corresponding domain data type.

At the boundary with legacy Java libraries, convert `null` into empty or `Optional` upon ingestion. Do not let null travel deep into the pipeline and force every operator to handle it individually. With `Mono<Void>`, understand that payload-free completion is a valid successful outcome. With fallback and aggregation operators, check whether they react to empty completion, errors, or empty payloads.

When designing or reading a pipeline, trace the signals: is there an `onNext` or not, what does that payload contain, does the publisher end with `onComplete` or `onError`, and can it be cancelled before finishing? Thinking in terms of signals accurately distinguishes absence of data, data with empty content, and null values in the reactive stream model.
