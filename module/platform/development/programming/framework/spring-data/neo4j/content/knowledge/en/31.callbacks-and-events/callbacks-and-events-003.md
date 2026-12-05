# ReactiveBeforeBindCallback and Asynchronous Processing

In Spring Data Neo4j (SDN), callbacks allow intervening in an entity at a specific point during the mapping and persistence process. For applications using reactive repositories or reactive templates, `ReactiveBeforeBindCallback<T>` allows preparing an entity with a `Publisher<T>`. The callback can call an asynchronous service, enrich metadata, or validate information before SDN converts the entity into a record to write to Neo4j.

Unlike synchronous callbacks that return the entity immediately, a reactive callback returns a publisher describing the work to complete. SDN waits for that publisher to emit the prepared entity before continuing to bind the data. As a result, the callback can participate in the same reactive pipeline without blocking threads via `block()` or calling `subscribe()` manually.

## 1. At which step does the callback run?

`ReactiveBeforeBindCallback` is invoked before a domain object is saved and before the entity is converted into a map record. The callback can return the input entity itself or a modified instance; the returned value is used to build the record written to Neo4j.

~~~mermaid
flowchart TD
    A[Reactive repository save] --> B[ReactiveBeforeBindCallback]
    B --> C[Perform asynchronous processing]
    C --> D[Emit prepared entity]
    D --> E[SDN maps entity to record]
    E --> F[Execute Cypher via reactive driver]
    F --> G[Emit saved entity]
~~~

For example, before saving a `Person` node, the application needs to look up classification data from a profile service. The callback calls that service, populates the result onto the entity, and returns the entity to SDN.

This callback runs inside the entity write flow. It is not a post-commit callback and is not the right place to send emails or publish notifications to external systems. If you need to react after saving, choose an application event or a domain event mechanism suited to your transaction requirements.

## 2. Distinguishing synchronous and reactive callbacks

SDN has two kinds of before-bind callbacks:

| Callback | Return type | Suitable context |
|---|---|---|
| `BeforeBindCallback<T>` | `T` | Imperative operations, synchronous processing |
| `ReactiveBeforeBindCallback<T>` | `Publisher<T>` | Reactive operations, may complete asynchronously |

The reactive callback resides in the package:

~~~java
import org.springframework.data.neo4j.core.mapping.callback.ReactiveBeforeBindCallback;
~~~

This API has been available since Spring Data Neo4j 6.0.2. When using reactive repositories, implement the reactive callback so SDN can compose the callback's work into the entity-saving publisher. Do not place a blocking call inside a reactive callback just to reuse a synchronous callback.

A synchronous callback can perform very fast in-memory transformations on an entity, whereas if you need to make HTTP calls, read an asynchronous cache, or query another reactive service, a reactive callback expresses the processing lifecycle accurately.

## 3. The ReactiveBeforeBindCallback contract

The interface has one primary method:

~~~java
public interface ReactiveBeforeBindCallback<T> extends EntityCallback<T> {

    Publisher<T> onBeforeBind(T entity);
}
~~~

Meaning of the elements:

- `T` is the entity type handled by the callback.
- The `entity` parameter is the domain object about to be saved.
- The resulting `Publisher<T>` emits the entity that will be used to bind into a record.
- The callback can re-emit the original entity or a different prepared instance.
- If the publisher terminates with an error, the save operation cannot proceed as if the callback succeeded.

In applications using Project Reactor, `Mono<T>` is typically returned because each callback invocation processes one entity and needs to emit exactly one entity:

~~~java
@Override
public Publisher<Person> onBeforeBind(Person entity) {
    return Mono.just(entity);
}
~~~

Do not return `Mono.empty()` if the goal is to skip processing while still saving the entity. An empty publisher emits no entity for SDN to continue binding. If no entity changes are needed, return `Mono.just(entity)`.

## 4. Registering a callback as a Spring bean

SDN detects beans implementing `ReactiveBeforeBindCallback` in the application context. You can register one using `@Component` or declare a bean in a configuration class. There is no need to invoke the callback manually from a repository method.

~~~java
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.data.neo4j.core.mapping.callback.ReactiveBeforeBindCallback;
import org.reactivestreams.Publisher;
import reactor.core.publisher.Mono;

@Component
@Order(100)
public class PersonBeforeBindCallback
        implements ReactiveBeforeBindCallback<Person> {

    @Override
    public Publisher<Person> onBeforeBind(Person entity) {
        entity.setNormalizedName(entity.getName().trim().toLowerCase());
        return Mono.just(entity);
    }
}
~~~

The example above only normalizes data in memory and performs no I/O. `@Order(100)` helps define the relative order when multiple callbacks apply. SDN invokes callbacks in order; you can use `Ordered` or `@Order` to control that order.

If multiple callbacks modify the same property, execution order affects the final value. Separate responsibilities or assign explicit ordering to prevent a later callback from unexpectedly overwriting an earlier callback's result.

## 5. Making asynchronous calls before saving

Suppose a profile service provides region and membership level information. The API client is already written in reactive style:

~~~java
import reactor.core.publisher.Mono;

public interface ProfileMetadataClient {

    Mono<ProfileMetadata> findByExternalKey(String externalKey);
}
~~~

Metadata DTO:

~~~java
public record ProfileMetadata(String region, String membershipLevel) {
}
~~~

The `Person` entity has two properties to be populated before saving. The callback calls the profile service and returns the updated entity:

~~~java
import java.time.Duration;

import org.reactivestreams.Publisher;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.data.neo4j.core.mapping.callback.ReactiveBeforeBindCallback;
import reactor.core.publisher.Mono;

@Component
@Order(200)
public class EnrichPersonBeforeBindCallback
        implements ReactiveBeforeBindCallback<Person> {

    private final ProfileMetadataClient metadataClient;

    public EnrichPersonBeforeBindCallback(
            ProfileMetadataClient metadataClient) {
        this.metadataClient = metadataClient;
    }

    @Override
    public Publisher<Person> onBeforeBind(Person person) {
        if (person.getExternalKey() == null
                || person.getExternalKey().isBlank()) {
            return Mono.just(person);
        }

        return Mono.defer(() ->
                metadataClient.findByExternalKey(person.getExternalKey()))
            .map(metadata -> {
                person.setRegion(metadata.region());
                person.setMembershipLevel(metadata.membershipLevel());
                return person;
            })
            .defaultIfEmpty(person)
            .timeout(Duration.ofSeconds(2));
    }
}
~~~

Processing flow:

1. If the entity has no external key, the callback immediately returns the original entity.
2. `Mono.defer` defers calling the client until the publisher is subscribed to.
3. When the service returns metadata, `map` populates the properties onto the entity.
4. `defaultIfEmpty` keeps the original entity if the service has no metadata.
5. `timeout` bounds the wait time for the result.
6. The publisher emits the prepared entity so SDN continues mapping and writing.

The example uses a mutable entity for illustration. If the domain model is immutable, create and return a new instance containing the updated properties instead of mutating the input object.

## 6. Do not block the reactive pipeline

A reactive callback must return a publisher describing the work. Do not wait for results using `block()`:

~~~java
// Avoid: blocking the thread inside the callback
ProfileMetadata metadata =
    metadataClient.findByExternalKey(person.getExternalKey()).block();
person.setRegion(metadata.region());
return Mono.just(person);
~~~

This approach turns an asynchronous call into a synchronous one, which can tie up a thread while waiting on the network and reduce application scalability.

Do not call `subscribe()` manually inside the callback:

~~~java
// Avoid: the callback does not wait for this work to finish
metadataClient.findByExternalKey(person.getExternalKey())
    .subscribe(metadata -> person.setRegion(metadata.region()));

return Mono.just(person);
~~~

In this incorrect example, `Mono.just(person)` may emit the entity before the metadata is fetched. SDN could bind and save the entity while the properties are still un-updated. Errors from an independently subscribed publisher also will not propagate back into the save operation.

Chain operations with `map`, `flatMap`, `switchIfEmpty`, or appropriate Reactor operators and return the complete publisher to SDN.

## 7. Handling missing data and external service errors

The callback must clearly define its policy when the supporting service finds no data or fails:

| Situation | Handling approach | Outcome for save operation |
|---|---|---|
| No external key | Return the original entity | Save continues |
| Service returns `Mono.empty()` | Use `defaultIfEmpty(entity)` if metadata is optional | Save continues with un-enriched entity |
| Service returns metadata | Update entity and emit it | Enriched entity is saved |
| Service errors and metadata is required | Let error propagate or translate to a business error | Save fails |
| Service errors but metadata is optional | May use `onErrorResume` and return original entity per policy | Save continues; fallback should be recorded |
| Service responds too slowly | Use `timeout` with an appropriate limit | Fails or falls back per policy |

For example, if metadata is only supplementary, the application can allow saving when the profile service is temporarily failing:

~~~java
return Mono.defer(() ->
        metadataClient.findByExternalKey(person.getExternalKey()))
    .map(metadata -> {
        person.setRegion(metadata.region());
        person.setMembershipLevel(metadata.membershipLevel());
        return person;
    })
    .defaultIfEmpty(person)
    .onErrorResume(error -> {
        // Record the error with appropriate logging/metrics.
        return Mono.just(person);
    });
~~~

Do not use silent fallbacks if metadata is mandatory for correctness. In that case, letting the error propagate tells the caller that the save operation did not complete. When using a fallback, record the error via logging or metrics and avoid letting the callback trigger uncontrolled side effects.

## 8. Callbacks and sequencing multiple asynchronous steps

If an entity requires multiple dependent preparation steps, compose them inside the same publisher so SDN only receives the entity once the entire chain completes:

~~~java
@Override
public Publisher<Person> onBeforeBind(Person person) {
    return Mono.defer(() -> metadataClient.findByExternalKey(person.getExternalKey()))
        .flatMap(metadata ->
            permissionClient.checkCanPersist(person.getExternalKey())
                .filter(Boolean::booleanValue)
                .switchIfEmpty(Mono.error(
                    new IllegalStateException("Person cannot be persisted")
                ))
                .map(allowed -> {
                    person.setRegion(metadata.region());
                    person.setMembershipLevel(metadata.membershipLevel());
                    return person;
                })
        );
}
~~~

Here, fetching metadata completes first, followed by checking persistence permission. If the permission check fails, the publisher emits an error and the entity does not proceed to the bind step.

Only add steps that are truly required for every save of this entity type. If a step applies only to a specific use case, consider performing it in the service before calling the repository rather than putting that logic into a shared callback.

## 9. Callback ordering and coordinating with auditing

SDN can discover multiple beans implementing `ReactiveBeforeBindCallback` and invoke them in order. Use `@Order` or implement `Ordered` when ordering affects the outcome.

For audit data such as creator, creation timestamp, modifier, and modification timestamp, use Spring Data Neo4j's auditing mechanism rather than rewriting the logic in every callback. In a reactive application, the actor provider must follow reactive style, such as `ReactiveAuditorAware<T>`, so resolving the auditor becomes part of the reactive flow.

Consider the ordering between data-enrichment callbacks and auditing callbacks. If one callback produces a property used by another callback, set explicit ordering and test the final result before writing.

## 10. A callback is not an application event

`ReactiveBeforeBindCallback` is suited for logic that needs to modify or prepare an entity before saving. Application events serve to notify other components of an occurrence so they can react, such as sending a notification or updating a secondary system.

| Need | Suitable mechanism |
|---|---|
| Normalizing or populating properties before binding | `ReactiveBeforeBindCallback` |
| Asynchronous metadata lookup required before saving | `ReactiveBeforeBindCallback` |
| Populating auditor information in a reactive flow | Reactive auditing |
| Notifying other components after an action | Application event or domain event |
| Handling changes tied to aggregate lifecycle and transaction | Domain events / `@DomainEvents` per aggregate design |

Application events can be processed asynchronously, but when executed asynchronously they are no longer suitable for guaranteeing modifications inside the entity-writing transaction. If reliable post-commit processing is required, choose an appropriate event/outbox mechanism instead of placing side effects into a before-bind callback.

## 11. Transaction impact and side effects

A reactive callback is composed into the entity-saving pipeline. If the callback emits an error before binding, the save operation cannot complete. If the callback calls an external service, that call does not automatically become part of the Neo4j transaction.

For example, Neo4j can roll back a transaction after a write step fails, whereas an HTTP request already sent to the profile service cannot automatically roll back alongside Neo4j. Therefore:

- Prefer metadata reads or checks that are safe to invoke repeatedly.
- Do not send payments, emails, or irreversible commands inside a before-bind callback.
- Do not assume the Neo4j transaction spans across an HTTP client.
- If the callback may be re-invoked due to retries, ensure external operations are idempotent.
- Keep timeouts finite so the entity-saving pipeline is not held open too long.

If supplementary data is required and can change between lookup and save, re-evaluate consistency boundaries. A callback only guarantees that data is fetched before the bind step; it does not create a distributed transaction between Neo4j and an external service.

## 12. Testing ReactiveBeforeBindCallback

You can test a callback in isolation without starting Neo4j. Use Reactor Test to verify the emitted entity and that errors propagate properly:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class EnrichPersonBeforeBindCallbackTest {

    @Test
    void shouldEnrichPersonBeforeBinding() {
        ProfileMetadataClient client = key ->
            Mono.just(new ProfileMetadata("North", "GOLD"));

        EnrichPersonBeforeBindCallback callback =
            new EnrichPersonBeforeBindCallback(client);

        Person person = new Person();
        person.setExternalKey("person-42");

        StepVerifier.create(Mono.from(callback.onBeforeBind(person)))
            .assertNext(saved -> {
                assertThat(saved.getRegion()).isEqualTo("North");
                assertThat(saved.getMembershipLevel()).isEqualTo("GOLD");
            })
            .verifyComplete();
    }
}
~~~

This is an illustrative test example; the `Person` class and client must provide corresponding constructors or setters in the project. Add tests for cases such as:

- No external key: the entity is emitted unchanged.
- Client returns an empty publisher: fallback follows policy.
- Client emits an error: error propagates or is intentionally handled by fallback.
- Client exceeds timeout: callback terminates according to policy.
- Multiple callbacks with defined order: final property values match expectations.
- When the callback errors, the repository does not emit a successfully saved entity.

In integration tests, use the reactive repository and verify that properties populated by the callback actually appear in Neo4j after the save completes.

## 13. Common errors

| Error | Consequence | Resolution |
|---|---|---|
| Implementing a synchronous callback for reactive save | Asynchronous work is not composed into the reactive pipeline | Use `ReactiveBeforeBindCallback<T>` |
| Calling `block()` inside a callback | Blocks threads and negates non-blocking benefits | Return a publisher and chain with Reactor operators |
| Calling `subscribe()` inside a callback | SDN may bind the entity before the sub-step finishes | Return the complete publisher from `onBeforeBind` |
| Returning `Mono.empty()` when only intending to skip enrichment | Emits no entity for SDN to bind | Return `Mono.just(entity)` |
| Not handling errors from supporting services | Save fails when callback errors | Explicitly choose fail-fast or fallback |
| Silently falling back on all errors | Loses critical data or hides incidents | Only fall back when metadata is optional and include logging/metrics |
| Multiple callbacks modifying the same property without order | Final value is unpredictable | Use `@Order` or consolidate logic |
| Triggering non-idempotent side effects before binding | Retries can send duplicate emails or payment commands | Move side effects out of the callback |
| Assuming HTTP client participates in Neo4j transaction | External effects cannot be rolled back | Design for idempotency/outbox or compensating actions |

## 14. Recommended implementation workflow

1. Identify which properties must be prepared before the entity is bound into a record.
2. Use `ReactiveBeforeBindCallback<T>` exclusively for the reactive persistence path.
3. Register the callback as a Spring bean so SDN discovers it automatically.
4. Return `Publisher<T>`; use `Mono<T>` for a single entity.
5. Use reactive clients and Reactor operators to chain asynchronous steps.
6. Define clear behavior when data is missing, the service errors, or a timeout occurs.
7. Use `@Order` when multiple callbacks have ordering dependencies.
8. Keep the callback focused on entity preparation; move post-save side effects to an appropriate event/outbox mechanism.
9. Test output, errors, timeouts, and verify that the callback actually completes before the entity is bound.

## 15. Self-check

1. At what point in the entity save process is `ReactiveBeforeBindCallback<T>` invoked?
2. Why does `onBeforeBind` return `Publisher<T>`?
3. What is the difference between `BeforeBindCallback<T>` and `ReactiveBeforeBindCallback<T>`?
4. Why should you not call `block()` or `subscribe()` inside the callback?
5. How does `Mono.empty()` differ from `Mono.just(entity)` for the bind step?
6. How do you handle external service errors when metadata is optional?
7. Why is `@Order` needed when multiple callbacks modify the same entity?
8. Why is a before-bind callback unsuitable for sending emails or processing payments?

`ReactiveBeforeBindCallback` enables completing asynchronous entity preparation before SDN builds the record for saving. Return a complete publisher, do not block threads, and do not subscribe manually; choose an explicit error policy, control callback ordering, and keep external non-transactional side effects in an appropriate mechanism.

References:

- [Spring Data Neo4j API – ReactiveBeforeBindCallback](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/mapping/callback/ReactiveBeforeBindCallback.html)
- [Spring Data Neo4j FAQ – Auditing and callbacks](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
