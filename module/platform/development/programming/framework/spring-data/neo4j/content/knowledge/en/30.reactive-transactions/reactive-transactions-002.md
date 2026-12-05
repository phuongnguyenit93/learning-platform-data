# @Transactional on Methods Returning a Publisher

In a reactive Spring Data Neo4j application, a service method typically returns a `Mono<T>` or `Flux<T>` instead of waiting for an immediate result. When `@Transactional` is placed on a method returning a reactive publisher, Spring opens a reactive transaction for the subscription and keeps the transaction active throughout the pipeline until the publisher completes, emits an error, or is cancelled.

With `SPRING_DATA_NEO4J`, this mechanism allows multiple repository or `ReactiveNeo4jClient` operations to participate in the same transaction without blocking threads. Reactive transactions are propagated via the Reactor Context rather than relying on `ThreadLocal` like imperative transactions. Therefore, all database operations must reside in the returned publisher; calling `subscribe()` or `block()` manually inside a service can cause operations to run outside the intended transaction.

## 1. The publisher is the execution boundary of a reactive transaction

`Mono<T>` describes a pipeline that can emit at most one element or complete empty; `Flux<T>` describes a pipeline that can emit multiple elements. Both are Reactive Streams `Publisher`s. Creating a publisher typically only describes the work, while the actual work executes when a subscriber subscribes.

For a Spring-managed method annotated with `@Transactional` that returns a reactive type, the transaction is bound to the subscription:

```mermaid
flowchart TD
    A[Caller invokes service method] --> B[Method returns Mono or Flux]
    B --> C[Caller subscribes]
    C --> D[Spring opens reactive transaction]
    D --> E[Pipeline executes Neo4j operations]
    E --> F{How does the publisher end?}
    F -->|Complete| G[Commit]
    F -->|Error| H[Rollback according to rollback rules]
    F -->|Cancel| I[Rollback]
```

Key points to remember:

- Calling the method and receiving a `Mono` does not mean the transaction has started or data has been written.
- The transaction begins when the publisher is subscribed to and is wrapped by the transactional interceptor.
- Reactive operations within the pipeline share the transaction context.
- When the pipeline completes normally, Spring commits the transaction.
- When the pipeline emits an error, Spring applies the rollback rules.
- When the subscription is cancelled before completion, the reactive transaction is rolled back.

A publisher can generally be subscribed to multiple times. Each subscription is a separate execution and can create a new transaction. Therefore, do not return a write-performing publisher to multiple subscribers unless you intentionally want the operation to run multiple times.

## 2. Configuring ReactiveNeo4jTransactionManager

Reactive transactions require a `ReactiveTransactionManager`. Spring Data Neo4j provides `ReactiveNeo4jTransactionManager`, which works with the reactive Neo4j driver and Reactor's transaction context.

The application needs appropriate reactive Neo4j configuration, including the reactive driver, reactive mapping/repositories, and the reactive transaction manager. Spring Boot can auto-configure these beans when reactive dependencies and connection settings are properly declared; with manual configuration, you must register `ReactiveNeo4jTransactionManager` using the active driver and database selection.

Do not confuse the two transaction managers:

| Transaction manager | Model | Used with |
|---|---|---|
| `Neo4jTransactionManager` | Imperative, transaction bound to thread | `Neo4jRepository`, `Neo4jTemplate`, imperative `Neo4jClient` |
| `ReactiveNeo4jTransactionManager` | Reactive, transaction bound to Reactor Context | Reactive repositories, `ReactiveNeo4jTemplate`, `ReactiveNeo4jClient` |

If the application has only one reactive transaction manager, Spring can select the appropriate manager for methods returning reactive types. If multiple transaction managers exist, specify the manager explicitly in the annotation to avoid selecting the wrong one:

```java
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Mono;

@Transactional(transactionManager = "reactiveNeo4jTransactionManager")
public Mono<Void> deletePerson(Long id) {
    return people.deleteById(id);
}
```

The name `reactiveNeo4jTransactionManager` in the example is the bean name configured by the application. Replace it with the actual bean name in your application context. Adding the annotation does not automatically create a transaction manager if the application has not configured reactive transaction infrastructure.

## 3. Illustrative reactive repository and entity

A `Person` entity using a Neo4j-generated ID:

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    private String name;
    private String email;

    protected Person() {
    }

    public Person(String name, String email) {
        this.name = name;
        this.email = email;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getEmail() {
        return email;
    }

    public void rename(String name) {
        this.name = name;
    }
}
```

A reactive repository returns publishers instead of synchronous results:

```java
import org.springframework.data.neo4j.repository.ReactiveNeo4jRepository;

public interface PersonRepository
        extends ReactiveNeo4jRepository<Person, Long> {
}
```

Repository read and write operations return `Mono` or `Flux`, allowing them to be composed into a pipeline. Do not call an imperative repository inside a reactive method just to fetch an entity synchronously; doing so can block threads and will not participate in the reactive transaction context.

## 4. @Transactional on a method returning Mono

Example of renaming a person:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Mono;

@Service
public class PersonService {

    private final PersonRepository people;

    public PersonService(PersonRepository people) {
        this.people = people;
    }

    @Transactional
    public Mono<Person> renamePerson(Long id, String newName) {
        return people.findById(id)
            .switchIfEmpty(Mono.error(
                new PersonNotFoundException(id)
            ))
            .flatMap(person -> {
                person.rename(newName);
                return people.save(person);
            });
    }
}
```

When the caller subscribes to `renamePerson(...)`, Spring opens a reactive transaction. `findById` and `save` are in the same pipeline and therefore share the same transaction context. If saving succeeds and the pipeline completes, the transaction commits. If `Person` does not exist, `switchIfEmpty` emits an error and the transaction rolls back according to the rollback rules.

`switchIfEmpty(Mono.error(...))` is critical when a missing entity is a business error. `Mono.empty()` by itself is a normal completion, not an error; if the service returns empty without converting it to an error, the transaction may commit prior operations.

## 5. @Transactional on a method returning Flux

`Flux` can emit multiple entities within a single pipeline:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Flux;

@Service
public class PersonReadService {

    private final PersonRepository people;

    public PersonReadService(PersonRepository people) {
        this.people = people;
    }

    @Transactional(readOnly = true)
    public Flux<Person> findPeople() {
        return people.findAll();
    }
}
```

The read transaction is kept open while the `Flux` is consumed. When the source completes, the transaction finishes. If the subscriber cancels before the source completes, the reactive transaction may roll back because the publisher did not finish cleanly.

Avoid opening a transaction for an unbounded `Flux` or an indefinitely long stream if keeping a transaction open that long is unnecessary. Long transactions increase resource retention time and may hold locks longer than needed. For large datasets, consider pagination or batch processing with short transactions per batch.

`readOnly = true` expresses read-only intent and allows the transaction infrastructure to apply appropriate optimizations. Do not treat this attribute as an authorization mechanism or a substitute for avoiding write operations in the pipeline.

## 6. Multiple Neo4j operations in the same reactive transaction

A use case may need to save an entity and then create a relationship using `ReactiveNeo4jClient`. Chain the operations with Reactor operators so they remain part of the same pipeline:

```java
import org.springframework.data.neo4j.core.ReactiveNeo4jClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Mono;

@Service
public class PersonGraphService {

    private final PersonRepository people;
    private final ReactiveNeo4jClient neo4jClient;

    public PersonGraphService(
        PersonRepository people,
        ReactiveNeo4jClient neo4jClient
    ) {
        this.people = people;
        this.neo4jClient = neo4jClient;
    }

    @Transactional
    public Mono<Person> createAndConnect(
        String name,
        String email,
        String friendEmail
    ) {
        Person person = new Person(name, email);

        return people.save(person)
            .flatMap(saved -> neo4jClient.query("""
                    MATCH (p:Person {email: $personEmail})
                    MATCH (friend:Person {email: $friendEmail})
                    CREATE (p)-[:KNOWS]->(friend)
                    """)
                .bind(saved.getEmail()).to("personEmail")
                .bind(friendEmail).to("friendEmail")
                .run()
                .thenReturn(saved));
    }
}
```

`people.save(person)` and the relationship creation query are both composed into a single returned publisher. When `run()` completes, `thenReturn(saved)` emits the saved entity; Spring only commits when the entire pipeline completes. If the relationship creation query emits an error, the transaction can roll back the earlier `Person` save as well.

The example assumes `email` is a unique business key on `Person`; if using this pattern in an application, enforce uniqueness with a constraint:

```cypher
CREATE CONSTRAINT person_email_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.email IS UNIQUE;
```

If `friendEmail` does not exist, `MATCH` creates no relationship but also emits no error. If that is a required business condition, design the query to explicitly report when the target is missing, or inspect the result before completing the pipeline to proactively emit an error and trigger a rollback.

## 7. Reactive transactions use the Reactor Context

Spring's imperative transactions typically bind resources to `ThreadLocal`. A reactive pipeline can switch across multiple threads due to `publishOn`, `subscribeOn`, or schedulers; therefore, reactive transactions cannot rely on the current thread.

Spring stores transaction state in the Reactor Context. Standard Reactor operators propagate the context along the pipeline, allowing reactive operations on different threads to still participate in the same transaction.

```mermaid
flowchart TD
    A[Reactive service] --> B[Publisher chain]
    B --> C[Reactor Context]
    C --> D[Reactive transaction state]
    D --> E[Reactive Neo4j driver session]
    E --> F[(Neo4j transaction)]
    B --> G[publishOn / subscribeOn]
    G --> H[Another thread]
    H --> C
```

Because the transaction is bound to the context:

- Do not manually store transactions or sessions in `ThreadLocal` variables.
- Do not assume two operators execute on the same thread.
- Use reactive repositories, reactive templates, or reactive clients throughout the pipeline.
- Do not switch to an imperative API and expect it to automatically participate in the reactive transaction.
- Asynchronous operations must be returned or composed into the managed publisher.

Switching schedulers does not by itself lose the transaction context when standard Reactor operators are used. However, spawning threads manually or calling APIs that do not integrate with Reactor can break the link to the context and detach the operation from the transaction.

## 8. Do not call subscribe() or block() inside a transactional service

This is a common mistake:

```java
@Transactional
public Mono<Void> updatePerson(Long id, String newName) {
    people.findById(id)
        .flatMap(person -> {
            person.rename(newName);
            return people.save(person);
        })
        .subscribe();

    return Mono.empty();
}
```

Calling `subscribe()` creates an independent subscription. Spring's transactional interceptor only manages the publisher returned by the method, which here is `Mono.empty()`. The pipeline saving the entity runs detached and may not participate in the method's transaction.

Another mistake is blocking the pipeline:

```java
@Transactional
public Person updatePerson(Long id, String newName) {
    return people.findById(id)
        .map(person -> {
            person.rename(newName);
            return person;
        })
        .flatMap(people::save)
        .block();
}
```

`block()` waits synchronously for the result, occupies a thread, and defeats the purpose of reactive execution. The method also no longer returns a Publisher for Spring to apply reactive transaction semantics.

Return the pipeline directly instead:

```java
@Transactional
public Mono<Person> updatePerson(Long id, String newName) {
    return people.findById(id)
        .switchIfEmpty(Mono.error(new PersonNotFoundException(id)))
        .flatMap(person -> {
            person.rename(newName);
            return people.save(person);
        });
}
```

The caller at the application boundary (such as the WebFlux runtime or a test subscriber) will subscribe. The service only describes the work and returns the Publisher for Spring to manage.

## 9. Rollback on error, empty, and cancellation

A reactive transaction finishes based on the publisher's signals. Distinguish between these cases:

| Signal | Meaning | Typical transaction behavior |
|---|---|---|
| `onComplete` | Pipeline completed normally | Commit |
| `onError` | Pipeline terminated with an error | Rollback according to rollback rules |
| `cancel` | Subscriber no longer wants more items | Rollback the unfinished reactive transaction |
| `Mono.empty()` then complete | Emits no element but has no error | Commit unless marked rollback-only |

Spring applies `@Transactional` rollback rules: by default, it rolls back on `RuntimeException` and `Error`; checked exceptions do not automatically roll back unless configured via `rollbackFor`. In a reactive pipeline, exceptions are typically propagated as `onError` signals, and the exception type still governs rollback according to the configured rules.

Example requiring rollback for a checked exception:

```java
@Transactional(rollbackFor = ImportValidationException.class)
public Mono<Void> importPerson(PersonInput input) {
    return people.save(toPerson(input))
        .flatMap(saved -> validateImport(input, saved));
}
```

If you use `onErrorResume` to turn an error into a normal result inside the transactional pipeline, the transaction interceptor may only see `onComplete` and commit. If you want a rollback, let the error cross the transaction boundary or mark the transaction rollback-only using the appropriate transaction mechanism before recovering from the error.

With `Flux`, operators such as `take(1)`, `next()`, or early subscriber cancellation can cancel upstream. If a transaction wraps a sequence of writes and is cancelled, the transaction may roll back even though some elements were already emitted earlier. Do not treat emitted items as proof that data has been committed.

## 10. Controlling transactions with TransactionalOperator

`@Transactional` works well when the transaction boundary aligns with a service method. When you need to apply a transaction to a publisher created elsewhere, or want to compose transactions explicitly, use `TransactionalOperator`.

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.ReactiveTransactionManager;
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

@Service
public class PersonImportService {

    private final PersonRepository people;
    private final TransactionalOperator transactionalOperator;

    public PersonImportService(
        PersonRepository people,
        ReactiveTransactionManager transactionManager
    ) {
        this.people = people;
        this.transactionalOperator = TransactionalOperator.create(transactionManager);
    }

    public Mono<Person> importPerson(String name, String email) {
        return people.save(new Person(name, email))
            .flatMap(saved -> validate(saved).thenReturn(saved))
            .as(transactionalOperator::transactional);
    }

    private Mono<Void> validate(Person person) {
        return Mono.empty();
    }
}
```

`TransactionalOperator` takes a reactive transaction manager and wraps a publisher via `.as(transactionalOperator::transactional)`. When subscribed, the pipeline runs inside the transaction managed by the operator. If the application has multiple transaction managers, inject the specific `ReactiveNeo4jTransactionManager` rather than an ambiguous manager.

You do not need to use both `@Transactional` and `TransactionalOperator` to wrap the same work unless you have a specific reason involving propagation or nested boundaries. Choose one clear management approach to avoid unintended nested transactions.

## 11. Proxies and self-invocation

In Spring's default proxy mode, `@Transactional` is applied when the call passes through a Spring proxy. Calling a transactional method from another method in the same object via `this.method()` bypasses the proxy, so the annotation on the target method may not take effect as expected.

Example:

```java
import reactor.core.publisher.Mono;

public Mono<Void> process(Long id) {
    return this.updateInTransaction(id, "New name");
}

@Transactional
public Mono<Void> updateInTransaction(Long id, String newName) {
    return people.findById(id)
        .flatMap(person -> {
            person.rename(newName);
            return people.save(person);
        })
        .then();
}
```

If `process()` and `updateInTransaction()` are in the same bean, self-invocation bypasses the transactional proxy. A clearer approach is to place the transaction boundary on a public method invoked from another bean, or move the transactional operation into a separate Spring-injected service.

## 12. Testing reactive transactions

In tests, subscribe to and verify the Publisher using Reactor Test instead of calling `block()` in the service. For example:

```java
import org.junit.jupiter.api.Test;
import reactor.test.StepVerifier;

@Test
void renamePersonEmitsUpdatedEntity() {
    StepVerifier.create(personService.renamePerson(existingId, "An Nguyen"))
        .expectNextMatches(person -> "An Nguyen".equals(person.getName()))
        .verifyComplete();
}
```

For rollback tests, create a pipeline that performs a change and then emits an error, subscribe with `StepVerifier`, and then read the data again in a new transaction to verify that the change was rolled back. Use an isolated test database and ensure assertions run after the subscription terminates.

A test that merely calls the method and checks that a `Mono` object was created does not prove that the query ran or that the transaction committed. Reactive tests must subscribe to trigger the pipeline.

## 13. Common pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| Operations in the method are not in the same transaction | Using an imperative transaction manager for a reactive publisher | Configure `ReactiveNeo4jTransactionManager` |
| Query runs but the service transaction does not wrap it | Calling `subscribe()` inside the method | Return the publisher and let the caller subscribe |
| Thread is blocked or fails when calling `block()` | Blocking the reactive pipeline | Compose with `flatMap`, `then`, `map` and return a Publisher |
| No rollback when entity does not exist | Returning `Mono.empty()` as normal completion | Use `switchIfEmpty(Mono.error(...))` if that is a business error |
| Error occurred but transaction still committed | `onErrorResume` swallowed the error before the transactional boundary | Let the error propagate or mark rollback-only |
| Transaction rolled back when client disconnects | Subscription was cancelled before publisher completed | Clarify cancellation behavior and avoid cancelling write pipelines mid-way |
| Annotation has no effect on internal method call | Self-invocation bypasses the Spring proxy | Call through the bean proxy or move the method to another service |
| Wrong transaction manager chosen when multiple exist | Manager not specified in annotation or operator | Specify the appropriate `ReactiveNeo4jTransactionManager` bean |
| Transaction holds resources too long | A long or unbounded `Flux` inside a transaction | Split into batches and use short transactions per unit of work |
| Test does not see updated data | Test did not subscribe to the Publisher | Use `StepVerifier` or a subscriber at the test boundary |

## 14. Self-check

1. When a `@Transactional` method returns a `Mono`, does the transaction start at method invocation time or when the publisher is subscribed to?
2. Does Spring propagate reactive transaction state via `ThreadLocal` or Reactor Context?
3. Why can calling `subscribe()` inside a transactional service cause write operations to run outside the expected transaction?
4. What is the difference between `Mono.empty()` and `Mono.error(...)` with respect to rollback?
5. What happens if a transactional `Flux` is cancelled before completing?
6. When do you need to explicitly specify `transactionManager` in `@Transactional`?
7. Why does `@Transactional` not apply as expected when a method calls another method on the same bean?
8. When is `TransactionalOperator` more suitable than the annotation?
9. Why can subscribing to a Publisher twice perform write operations twice?

For methods returning `Mono` or `Flux`, `@Transactional` manages transactions per subscription and via the Reactor Context. Use `ReactiveNeo4jTransactionManager`, keep all database operations inside the returned pipeline, let errors cross the transaction boundary when rollback is required, and avoid manual subscription or blocking. When you need explicit publisher-level boundaries, use `TransactionalOperator`; when the transaction is the responsibility of a service method, the annotation is usually easier to read and maintain.

## References

- [Spring Framework — Reactive transaction management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-decl-explained.html)
- [Spring Framework — Using `@Transactional` with reactive return types](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html)
- [Spring Data Neo4j — Reactive transactions](https://docs.spring.io/spring-data/neo4j/reference/transactions.html)
- [Spring Data Neo4j — `ReactiveNeo4jTransactionManager` API](https://docs.spring.io/spring-data/neo4j/docs/current/api/org/springframework/data/neo4j/core/transaction/ReactiveNeo4jTransactionManager.html)
- [Spring Framework — `TransactionalOperator` API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/reactive/TransactionalOperator.html)
