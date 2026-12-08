# Null Values and Representing Missing Data in Reactive Streams

In Java, **null** is commonly used to indicate a value that does not exist. This representation does not fit the Reactive Streams signal contract: a stream only emits non-**null** data elements, or terminates without emitting any elements. Therefore, when bringing data from databases, APIs, or legacy Java code into a reactive pipeline, you must convert the missing-data state into an explicit representation before emitting signals.

This lesson belongs to the **Signal Contract** chapter of the **REACTIVE_PROGRAMMING** module. The module focuses on reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; the examples use **Mono**, **Flux**, and Project Reactor operators to illustrate how to handle missing data while keeping the contract intact.

## The signal contract prohibits null elements

A **Publisher<T>** communicates with a **Subscriber<T>** through the following signals:

1. **onSubscribe(subscription)** notifies of subscription establishment.
2. **onNext(value)** emits a data element; this signal may occur zero or more times.
3. **onError(error)** terminates the stream with an error, or **onComplete()** terminates the stream normally. Either terminal signal is sent at most once, with no **onNext** following it.

**null** is not a valid element to send through **onNext**. Rule 2.13 of the Reactive Streams specification requires that calling a signal method with a **null** argument must throw a **NullPointerException**. A contract-compliant Publisher therefore cannot use **onNext(null)** to indicate that data does not exist.

This rule ensures every element in a pipeline has unambiguous meaning. When an operator receives a value, it does not have to guess whether **null** means valid data, missing data, or a programming error. Reactive libraries can validate and raise an error immediately at the boundary where **null** appears.

The following example is invalid in Reactor:

~~~java
Mono<String> name = Mono.just(null); // Throws NullPointerException
~~~

**Mono.just** requires a non-**null** value right when creating the publisher. Likewise, a transformation function inside **map** must not return **null**:

~~~java
Mono<String> normalized = Mono.just("  An  ")
    .map(value -> null); // Pipeline terminates with NullPointerException
~~~

If a transformation produces no data, represent that state with **Mono.empty()** or an explicit type such as **Optional**, depending on business semantics.

## Distinguishing missing data, empty streams, and errors

The three cases below differ in meaning and signals:

| Case | Representation | Observed signals |
|---|---|---|
| Data is present | **Mono.just(value)** or element in **Flux** | **onNext(value)**, followed possibly by **onComplete** |
| No result per business semantics | **Mono.empty()** | **onComplete**, no **onNext** |
| Unable to retrieve result due to failure | **Mono.error(error)** | **onError(error)** |

**Mono.empty()** does not hold a **null** value. It is a publisher that completes normally without emitting any elements. For **Flux**, **Flux.empty()** also completes without emitting elements; another **Flux** may emit multiple non-**null** elements before completing.

For example, looking up a user by ID can yield one of two outcomes:

~~~java
Mono<User> findUser(String id) {
    return repository.findById(id);
}
~~~

If the user is not found, the repository can return **Mono.empty()**. If the query fails due to an error, the publisher emits **onError**. You should not collapse both cases into **null**, because the caller would lose the ability to distinguish "does not exist" from "could not query."

When business logic requires treating "not found" as an error, you can turn the empty state into an error using **switchIfEmpty**:

~~~java
Mono<User> requiredUser = repository.findById(id)
    .switchIfEmpty(Mono.error(new UserNotFoundException(id)));
~~~

Conversely, if "not found" is a normal outcome, keep **Mono.empty()** or provide a fallback value using **defaultIfEmpty**:

~~~java
Mono<String> displayName = repository.findDisplayName(id)
    .defaultIfEmpty("Guest");
~~~

The default value must also be non-**null**. Use **switchIfEmpty** when you need to switch to another publisher, such as calling a fallback source; use **defaultIfEmpty** when you only need a direct fallback value.

## Converting nullable data into a valid publisher

Legacy Java code or external APIs may return **null**. Normalize the result right at the integration boundary, before passing it into downstream operators.

### Using Mono.justOrEmpty

When you already have a nullable value, **Mono.justOrEmpty** turns a non-**null** value into a single-element **Mono** and turns **null** into **Mono.empty()**:

~~~java
String nickname = legacyUserService.findNickname(userId);

Mono<String> nicknameMono = Mono.justOrEmpty(nickname);
~~~

This approach fits when the value has already been computed. Note that calling **findNickname** in the example above occurs immediately when constructing the pipeline, because Java evaluates arguments before invoking **justOrEmpty**.

### Using Mono.fromCallable for calls that should run upon subscription

If reading data needs to be deferred until subscription time, you can use **fromCallable**:

~~~java
Mono<User> userMono = Mono.fromCallable(
    () -> legacyDao.findById(userId)
);
~~~

In Reactor, if the **Callable** returns **null**, **Mono.fromCallable** completes empty. If the call throws an exception, the pipeline emits **onError**. Thus, both nullable results and errors are converted into valid signals without ever emitting **null**.

### Using Optional when absence needs to be delivered as data

Sometimes the business layer needs to receive a single result explicitly indicating that the operation completed and found no data. In that case, you can emit **Optional.empty()** as an element:

~~~java
Mono<Optional<User>> userResult = Mono.fromSupplier(
    () -> Optional.ofNullable(legacyDao.findById(userId))
);
~~~

**Optional.empty()** is a non-**null** Java object, so it can be validly emitted via **onNext**. This representation differs from **Mono.empty()**:

~~~java
Mono<User> noSignal = Mono.empty();

Mono<Optional<User>> oneSignal =
    Mono.just(Optional.<User>empty());
~~~

**noSignal** completes without emitting an element. **oneSignal** emits exactly one element—**Optional.empty()**—and then completes. This distinction is useful when an API needs to separate "no result was emitted" from "a result was emitted indicating no value."

Be careful when using **Mono.justOrEmpty** with **Optional**:

~~~java
Mono<User> flattened = Mono.justOrEmpty(Optional.<User>empty());
Mono<Optional<User>> preserved =
    Mono.just(Optional.<User>empty());
~~~

**justOrEmpty(Optional.empty())** becomes **Mono.empty()** and emits no **Optional**. **just(Optional.empty())** preserves **Optional.empty()** as an element. Choose whichever matches the contract required by the receiving layer.

## When you need to distinguish missing fields, explicit null, and present values

**Optional<T>** represents two states: present or absent. However, some protocols need to distinguish three states:

- **Missing:** the field does not appear in the input payload.
- **Explicit null:** the field is present and explicitly set to **null**.
- **Present:** the field is present with a specific value.

For example, in a profile update request, omitting the **nickname** field might mean "keep the current nickname," whereas **nickname: null** might mean "clear the current nickname." If both are converted to **Optional.empty()**, important business information is lost.

You can model three states with a dedicated type. The example below uses a Java 17 sealed interface and records:

~~~java
import java.util.Objects;

public sealed interface FieldValue<T>
        permits FieldValue.Missing,
                FieldValue.ExplicitNull,
                FieldValue.Present {

    record Missing<T>() implements FieldValue<T> {}

    record ExplicitNull<T>() implements FieldValue<T> {}

    record Present<T>(T value) implements FieldValue<T> {
        public Present {
            Objects.requireNonNull(value, "value");
        }
    }
}
~~~

The **Present** type actively rejects **null**. Because all three states are non-**null** objects, they can be emitted as normal Reactive Streams elements.

When reading a JSON tree with Jackson, you can inspect the field before constructing the element:

~~~java
Mono<FieldValue<String>> nickname = Mono.fromSupplier(() -> {
    if (!json.has("nickname")) {
        return new FieldValue.Missing<>();
    }

    JsonNode value = json.get("nickname");
    if (value == null || value.isNull()) {
        return new FieldValue.ExplicitNull<>();
    }

    return new FieldValue.Present<>(value.asText());
});
~~~

**Mono.fromSupplier** emits a non-**null** **FieldValue** in all three cases. The publisher only completes empty if the supplier itself produces no element under its own handling rules; in this example, every branch returns a state object. The business layer can handle each state without relying on **null** as an implicit signal.

## Choosing operators based on the meaning of missing data

Common operators behave differently when upstream emits no elements:

| Operator | Behavior when upstream is empty | Use case |
|---|---|---|
| **defaultIfEmpty(value)** | Emits the default value then completes | A simple fallback value exists |
| **switchIfEmpty(publisher)** | Subscribes to an alternate publisher | Query a fallback source or turn empty into an error |
| **filter(predicate)** | If no elements pass the predicate, result is empty | Exclude elements that do not satisfy a condition |
| **flatMap(mapper)** | Mapper may return **Mono.empty()** | A valid processing step that yields no result |
| **onErrorResume(mapper)** | Runs only on **onError** | Recover from errors according to business policy |

Do not confuse **onErrorResume** with **switchIfEmpty**. An empty publisher completed normally, so it does not trigger error handling. Conversely, an error does not automatically turn into an empty result.

For example, looking up a display name and falling back to a default name when none is present:

~~~java
Mono<String> displayName = repository.findDisplayName(userId)
    .filter(name -> !name.isBlank())
    .switchIfEmpty(Mono.defer(() -> settings.defaultDisplayName()));
~~~

**filter** can make the publisher empty if the name is blank. **switchIfEmpty** then subscribes to the fallback source. **Mono.defer** ensures the fallback publisher is created only when that branch is actually used.

With **flatMap**, return an empty publisher if a processing step produces no result:

~~~java
Mono<Profile> profile = repository.findUser(userId)
    .flatMap(user -> {
        if (!user.isActive()) {
            return Mono.empty();
        }
        return profileRepository.findByUserId(user.id());
    });
~~~

Here, an inactive user results in no profile being emitted. If you need to preserve the "inactive" reason as data for downstream processing, emit an explicit result type instead of using **Mono.empty()**.

**filter(Objects::nonNull)** is not a fix for a publisher that already violates the contract. If upstream called **onNext(null)**, the failure occurs at the signal boundary before **filter** ever has a chance to inspect the element. Normalize nullable data before creating or emitting from the publisher, using **justOrEmpty**, **fromCallable**, **Optional**, or a dedicated state type.

## Testing the difference between empty and Optional.empty

**StepVerifier** from Reactor Test lets you assert exact element counts and terminal signals. The two tests below express two different contracts:

~~~java
StepVerifier.create(Mono.<String>empty())
    .verifyComplete();

StepVerifier.create(Mono.just(Optional.<String>empty()))
    .expectNext(Optional.empty())
    .verifyComplete();
~~~

The first test asserts that the publisher completes without emitting an element. The second test asserts that the publisher emits an **Optional.empty()** before completing. You can also test nullable data returned from a **Callable**:

~~~java
StepVerifier.create(
        Mono.fromCallable(() -> (String) null)
    )
    .verifyComplete();
~~~

And test that a mapper returning **null** produces an error:

~~~java
StepVerifier.create(
        Mono.just("value").map(value -> (String) null)
    )
    .expectError(NullPointerException.class)
    .verify();
~~~

These tests protect the pipeline's contract at common failure boundaries: nullable results from legacy code, transformations returning **null**, and the difference between emitting no element vs. emitting an object representing absence.

## Guidelines for applying in production pipelines

When designing a reactive pipeline, clarify what missing data means before choosing a representation:

1. Use **Mono.empty()** when business logic says there is no result and empty completion conveys sufficient information.
2. Use **Mono.error(...)** when an operation fails or the absence of data must be treated as an error.
3. Use **Optional<T>** when presence or absence of a value must be emitted as a data element.
4. Use a dedicated state type such as **FieldValue<T>** when you need to preserve the distinction between an omitted field, an explicit null field, and a valued field.
5. Normalize **null** right at boundaries with libraries, APIs, or legacy Java code; do not let **null** enter operators.
6. Test both element counts and terminal signals to ensure the pipeline preserves the intended data semantics.

In Reactive Streams, missing data is expressed through stream structure or a non-**null** domain object. When representations are chosen based on business semantics, Publisher and Subscriber exchange data consistently, operators handle empty states predictably, and genuine errors remain clearly separated via **onError**.
