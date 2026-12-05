# Reactive Chains Not Executing or Losing Transaction Scope

In Spring Data Neo4j (SDN), reactive repositories and `ReactiveNeo4jClient` return `Mono` or `Flux`. These values describe asynchronous work; they do not run a query at the moment they are created. If you discard a publisher, fail to chain it into the pipeline, or manually call `subscribe()` in the middle of a service, the query may never run, errors may not reach the caller, and operations may execute outside the intended transaction. Spring's reactive transactions bind to Reactor Context, so all operations needing the same transaction must be composed within the same managed pipeline.

This lesson belongs to the **SPRING_DATA_NEO4J** module, where the graph data layer is built via node entities, relationships, repositories, and Cypher. We use `Person`, `Movie`, and `ACTED_IN` to spot forgotten publishers, pick the right `map`/`flatMap`/`then` operators, configure `ReactiveNeo4jTransactionManager`, preserve Reactor Context, and test commit/rollback.

## 1. Publishers Only Describe Work; Subscription Triggers Execution

Reactor follows a lazy model. When calling a method that returns `Mono` or `Flux`, the application receives a description of a processing pipeline. Queries run only when a subscriber requests data or completion signals.

```mermaid
flowchart TD
    A[Call repository or ReactiveNeo4jClient] --> B[Create Mono / Flux]
    B --> C{Is publisher composed and subscribed?}
    C -->|No| D[No query is executed]
    C -->|Yes| E[Subscription starts]
    E --> F[Reactor Context attached to subscriber]
    F --> G[Reactive transaction / Driver executes]
    G --> H[onNext, onError, or onComplete]
    H --> I[Commit or rollback per transaction]
```

The following example creates a publisher without subscribing:

```java
Mono<Person> pending = personRepository.save(person);
// No query has executed merely because the pending variable was created.
```

If the publisher is returned from a controller or composed further down the chain, the framework subscribes at the appropriate boundary. If merely assigned to a variable and discarded, the work is skipped.

With `ReactiveNeo4jClient`, `fetch().one()`, `fetch().first()`, `fetch().all()`, and `run()` return publishers. Per SDN documentation, database interaction occurs only when the publisher is subscribed to; a publisher created from a client query also should not be reused across multiple subscriptions. When re-execution is needed, create a fresh publisher from a new query call or wrap creation in an appropriate `defer`.

## 2. Common Mistake: Calling save and Discarding the Publisher

The following code looks like imperative code but does not save `Person`:

```java
public Mono<Person> create(Person person) {
    personRepository.save(person); // Publisher is ignored.
    return Mono.just(person);
}
```

`save()` returns `Mono<Person>`. Because no operator attaches this publisher to the return value, the save operation is never subscribed to. `Mono.just(person)` merely emits the in-memory object without proving the database saved anything.

Fix by returning the publisher directly:

```java
public Mono<Person> create(Person person) {
    return personRepository.save(person);
}
```

Or transform the result after saving:

```java
public Mono<PersonView> create(Person person) {
    return personRepository.save(person)
        .map(PersonView::from);
}
```

If you only need to wait for completion without emitting a value, use `then()`:

```java
public Mono<Void> delete(String personId) {
    return personRepository.deleteById(personId)
        .then();
}
```

`then()` produces a publisher that completes after the source publisher completes. It preserves ordering and error signals while dropping the source's `onNext` values.

## 3. Choosing Properly Between map, flatMap, and then

Three operators commonly determine whether a publisher executes as intended:

| Operator | Use when | Result |
|---|---|---|
| `map` | Synchronously transforming an emitted value | `T` to `R` |
| `flatMap` | Producing another asynchronous publisher from a value | `T` to publisher of `R`, then composing the result |
| `then` | Running the next publisher after the source completes | Drops source values, waits for the next step |
| `thenReturn` | Waiting for source completion then emitting a fixed value | Drops source values, emits `R` |
| `concatMap` | For `Flux`, running inner publishers sequentially per item | Preserves processing order |

### 3.1. Use map Only for Synchronous Data Transformation

```java
return personRepository.findById(personId)
    .map(person -> new PersonView(
        person.getPersonId(),
        person.getName()
    ));
```

The function inside `map` should perform a synchronous transformation, not return a `Mono` or `Flux`.

### 3.2. Use flatMap When the Next Step Accesses the Database

```java
return personRepository.findById(personId)
    .flatMap(person -> {
        person.setName(newName);
        return personRepository.save(person);
    });
```

`flatMap` chains the publisher returned by `save()` into the main pipeline. The caller receives the result only after the save signals completion.

### 3.3. Nested Publisher Mistake with map

The following produces `Mono<Mono<Person>>`:

```java
return Mono.just(person)
    .map(personRepository::save);
```

The inner publisher is just an object carried inside `onNext`; it is not composed, so the save query never executes. Use `flatMap`:

```java
return Mono.just(person)
    .flatMap(personRepository::save);
```

### 3.4. Use then to Sequence Multiple Operations

If two nodes must be saved in order:

```java
return personRepository.save(person)
    .then(movieRepository.save(movie))
    .then();
```

The query saving `Movie` starts only after the publisher saving `Person` completes. The trailing `then()` converts the result into `Mono<Void>`.

## 4. Do Not Call subscribe() Inside a Service

A serious mistake is manually subscribing to a child publisher and returning a different publisher:

```java
public Mono<Person> create(Person person) {
    personRepository.save(person).subscribe();
    return Mono.just(person);
}
```

Calling `subscribe()` creates an independent subscription. The service loses visibility into whether saving finished, errors from the child subscription may not reach the caller, and the operation does not automatically join the outer chain's transaction. The outer transaction may finish before the detached save completes.

Compose publishers instead of manually subscribing:

```java
public Mono<Person> create(Person person) {
    return personRepository.save(person);
}
```

In a WebFlux application, controllers return `Mono`/`Flux` so the framework manages subscriptions. In workers or schedulers, return the publisher to the lifecycle-owning component or subscribe at the proper composition root with full error handling, cancellation, and observability. Never create ad-hoc side subscriptions inside repositories/services.

## 5. Do Not Use block() to Turn Reactive into Imperative

`block()` waits for a publisher to complete by blocking the thread and creating a synchronous subscription:

```java
public Person create(Person person) {
    return personRepository.save(person).block();
}
```

This introduces several problems:

- Blocking event-loop threads in WebFlux degrades throughput for other requests.
- Subscriptions created by `block()` do not inherit another chain's transactional Reactor Context like normal composed operators do.
- Calling it on the same thread pool needed for the publisher to complete can cause deadlocks or timeouts.
- Reactive errors are thrown synchronously at the block point, losing the benefits of error signals and composition.

Keep methods reactive end-to-end:

```java
public Mono<Person> create(Person person) {
    return personRepository.save(person);
}
```

Switch to blocking only at dedicated integration boundaries, such as adapters forced to use synchronous APIs running on a scheduler designated for blocking work. Never use `block()` to work around an unsubscribed publisher bug.

## 6. Multiple Operations Must Reside in the Same Pipeline

Suppose a use case updates a person and creates an audit node. Both operations must succeed or roll back together:

```java
@Service
public class PersonService {

    private final ReactivePersonRepository people;
    private final ReactiveAuditRepository audits;

    public PersonService(
            ReactivePersonRepository people,
            ReactiveAuditRepository audits) {
        this.people = people;
        this.audits = audits;
    }

    @Transactional(transactionManager = "reactiveTransactionManager")
    public Mono<Person> rename(String personId, String newName) {
        return people.findById(personId)
            .switchIfEmpty(Mono.error(
                new PersonNotFoundException(personId)
            ))
            .flatMap(person -> {
                person.setName(newName);
                return people.save(person);
            })
            .flatMap(saved -> {
                AuditEvent event = AuditEvent.personRenamed(
                    saved.getPersonId(),
                    saved.getName()
                );

                return audits.save(event).thenReturn(saved);
            });
    }
}
```

`findById`, `save(person)`, and `save(event)` are composed into the same publisher returned by the transactional method. When invoked through the Spring proxy with the right reactive transaction manager, all SDN operations participate in the same reactive transaction.

`ReactivePersonRepository`, `ReactiveAuditRepository`, `PersonNotFoundException`, and `AuditEvent` are application-defined types. The core point is that every repository call returns a publisher, and that publisher must be returned or further composed.

If any step errors and the error escapes the transaction boundary, Spring can roll back prior changes in the transaction. If an error is caught and converted into completion inside the transaction, commit/rollback behavior changes; a later section explains this ordering.

## 7. Reactive Transactions Use Reactor Context

Imperative Spring transactions typically bind to the current thread. Reactive transactions use `ReactiveTransactionManager` and Reactor Context. The transaction context travels with the subscription rather than being pinned to a single thread.

This means:

- Database operations participating in a transaction must stay inside the same reactive pipeline/context.
- Switching threads via Reactor operators like `publishOn` or `subscribeOn` does not automatically drop Reactor Context; Reactor Context propagates along the subscriber chain.
- Creating a detached subscription via `subscribe()` or `block()` breaks away from the parent subscription and can lose transaction context.
- Using `ThreadLocal`, imperative `SecurityContextHolder`, or blocking APIs to read state inside a reactive flow is not equivalent to reading Reactor Context.

```mermaid
flowchart TD
    A[Caller subscribes] --> B[Spring transaction interceptor]
    B --> C[ReactiveTransactionManager opens transaction]
    C --> D[Transaction resource placed in Reactor Context]
    D --> E[Repository call 1]
    E --> F[Repository call 2]
    F --> G[ReactiveNeo4jClient call]
    G --> H{Pipeline finishes?}
    H -->|onComplete| I[Commit]
    H -->|onError| J[Rollback per rollback rules]
    H -->|cancel| K[Rollback]
```

Spring Framework identifies a reactive transaction when a transactional method returns a reactive type such as `Publisher`/`Mono`/`Flux`, and then applies `ReactiveTransactionManager`. Operations that must share the transaction must execute within the same Reactor Context.

## 8. Choosing the Right ReactiveNeo4jTransactionManager

SDN provides `ReactiveNeo4jTransactionManager` to manage reactive transactions with the Neo4j Java Driver. When an application has both imperative and reactive transaction managers, specify the target manager explicitly to avoid picking the wrong one.

Explicit configuration example:

```java
import org.neo4j.driver.Driver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.transaction.ReactiveNeo4jTransactionManager;
import org.springframework.data.neo4j.repository.config.EnableReactiveNeo4jRepositories;

@Configuration
@EnableReactiveNeo4jRepositories(
    basePackages = "com.example.graph.repository",
    transactionManagerRef = "reactiveTransactionManager"
)
public class ReactiveNeo4jConfiguration {

    @Bean
    ReactiveNeo4jTransactionManager reactiveTransactionManager(Driver driver) {
        return new ReactiveNeo4jTransactionManager(driver);
    }
}
```

In a Spring Boot application, auto-configuration may already provide the required SDN beans. Declare manual configuration only when the project needs explicit control over repository scanning or transaction managers; avoid creating duplicate beans colliding with Boot-configured beans.

`@EnableReactiveNeo4jRepositories` has a `transactionManagerRef` attribute that defaults to the `reactiveTransactionManager` bean. When multiple managers exist, configure explicit names and ensure the manager shares the exact same `Driver` instance as reactive clients/repositories.

## 9. @Transactional Must Wrap a Publisher-Returning Method

A reactive transactional method should return `Mono` or `Flux`:

```java
@Transactional(transactionManager = "reactiveTransactionManager")
public Mono<Person> updateName(String personId, String newName) {
    return people.findById(personId)
        .switchIfEmpty(Mono.error(new PersonNotFoundException(personId)))
        .flatMap(person -> {
            person.setName(newName);
            return people.save(person);
        });
}
```

Do not write a `void` method or return a synchronous entity while creating reactive publishers inside:

```java
@Transactional(transactionManager = "reactiveTransactionManager")
public void updateName(String personId, String newName) {
    people.findById(personId)
        .flatMap(person -> {
            person.setName(newName);
            return people.save(person);
        });
}
```

The method above both discards the publisher and fails to return a reactive type. The transaction interceptor cannot manage an asynchronous lifecycle around a discarded publisher. Return `Mono<Void>` or `Mono<Person>`:

```java
@Transactional(transactionManager = "reactiveTransactionManager")
public Mono<Void> updateName(String personId, String newName) {
    return people.findById(personId)
        .switchIfEmpty(Mono.error(new PersonNotFoundException(personId)))
        .flatMap(person -> {
            person.setName(newName);
            return people.save(person);
        })
        .then();
}
```

When multiple transaction managers exist, `@Transactional`'s `transactionManager` attribute selects the right bean. Transactional methods must be invoked through the Spring proxy; calling another transactional method via `this.someMethod()` within the same object (self-invocation) bypasses the proxy in default proxy mode.

## 10. Using TransactionalOperator for Explicit Transactions

`TransactionalOperator` is helpful when the transaction boundary is defined at a reactive chain level rather than via method annotations:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

@Service
public class PersonGraphWriter {

    private final ReactivePersonRepository people;
    private final ReactiveAuditRepository audits;
    private final TransactionalOperator transaction;

    public PersonGraphWriter(
            ReactivePersonRepository people,
            ReactiveAuditRepository audits,
            TransactionalOperator transaction) {
        this.people = people;
        this.audits = audits;
        this.transaction = transaction;
    }

    public Mono<Person> rename(String personId, String newName) {
        Mono<Person> work = people.findById(personId)
            .switchIfEmpty(Mono.error(new PersonNotFoundException(personId)))
            .flatMap(person -> {
                person.setName(newName);
                return people.save(person);
            })
            .flatMap(saved -> audits.save(
                AuditEvent.personRenamed(saved.getPersonId(), saved.getName())
            ).thenReturn(saved));

        return work.as(transaction::transactional);
    }
}
```

`TransactionalOperator` takes a publisher and wraps the entire chain in a transaction. Create the operator from the `ReactiveNeo4jTransactionManager` configured for the target database:

```java
@Bean
TransactionalOperator neo4jTransactionalOperator(
        ReactiveNeo4jTransactionManager reactiveTransactionManager) {
    return TransactionalOperator.create(reactiveTransactionManager);
}
```

Spring recommends `TransactionalOperator` for programmatic transaction management in reactive flows.

## 11. Why Do Transactions Appear Detached?

Several code patterns cause database operations to leave the parent transaction:

| Code pattern | Problem | Fix |
|---|---|---|
| `repository.save(x);` then returning `Mono.just(x)` | Publisher discarded, query never runs | Return publisher or compose with `flatMap`/`then` |
| `repository.save(x).subscribe()` inside service | New subscription; errors and lifecycle detach | Return publisher to caller |
| `repository.save(x).block()` inside reactive flow | Blocking and separate synchronous subscription | Compose with `flatMap`/`then` |
| `map(x -> repository.save(x))` | Produces `Mono<Mono<T>>` | Use `flatMap` |
| Calling imperative `Neo4jClient`/`Neo4jTemplate` in reactive flow | Uses imperative transaction/separate blocking path | Use `ReactiveNeo4jClient`/`ReactiveNeo4jTemplate` |
| Using standalone Java Driver reactive session inside Spring transaction | Raw Driver API does not join Spring transactions automatically | Use SDN reactive client or manage Driver transactions separately |
| Selecting `Neo4jTransactionManager` instead of reactive manager | Transaction binds per thread | Use `ReactiveNeo4jTransactionManager` |
| Calling `@Transactional` method via self-invocation | Bypasses Spring proxy | Call through another bean or use `TransactionalOperator` |
| Creating a second Driver for custom client | Transaction manager and client do not share resources | Use the same Driver bean configured for SDN |

SDN provides `ReactiveNeo4jClient` to integrate with Spring-managed transactions. The raw Java Driver does not automatically join Spring application-level transactions; therefore, if sharing a transaction with repositories is required, use SDN's reactive client/template or manage the whole transaction explicitly at the Driver layer without mixing the two mechanisms.

## 12. Switching Schedulers Does Not Automatically Drop Reactor Context

A common misconception is that calling `publishOn()` or `subscribeOn()` breaks reactive transactions. That is false for Reactor-native operators: Reactor Context binds to the subscriber and propagates through subscription mechanics without relying on a fixed thread.

Example switching schedulers inside the same pipeline:

```java
return people.findById(personId)
    .publishOn(Schedulers.parallel())
    .flatMap(person -> {
        person.setName(newName);
        return people.save(person);
    });
```

Switching schedulers does not create a new subscription. However, avoid offloading blocking work or `ThreadLocal`-dependent code onto reactive schedulers just to work around transaction errors. Imperative APIs cannot see Reactor Context.

Situations where context truly gets lost:

- Calling `subscribe()` manually, creating a new subscription.
- Using `block()`, creating an independent subscription.
- Switching to `CompletableFuture.supplyAsync(...)` or a custom executor without proper context propagation.
- External non-Reactor callbacks creating and subscribing to publishers independently.
- Relying on `ThreadLocal` or imperative `SecurityContextHolder` to locate state in a reactive flow.
- Placing `contextWrite` in the wrong position and expecting upstream operators to see values outside their context scope.

Reactor Context is immutable and attached to the subscriber. `contextWrite` affects operators upstream of its placement; operator ordering matters. Never manually tamper with internal keys used by Spring to hold transactions.

## 13. Distinguishing Lost Transaction Scope from Rolled-Back Transactions

Not every case of missing data indicates lost transaction scope. Distinguish these situations:

| Symptom | Possible cause | How to check |
|---|---|---|
| Node missing in database | Save publisher was never subscribed | Add `doOnSubscribe`, verify publisher is returned to caller |
| Node saved, audit node missing | Second publisher ignored or ran in separate subscription | Check `flatMap`/`then` and transaction boundary |
| Both operations run, only one commits | Separate transactions or one step failed after commit | Check reactive transaction manager and cause chain |
| Earlier changes vanish after an error | Transaction rolled back as designed | Check whether `onError` escaped the transaction boundary |
| Method reports success yet transaction rolls back | Error swallowed by `onErrorResume`, or cancellation occurred | Check operator order, cancellation, and transaction logs |
| Query does not participate in intended transaction | Different Driver/client or wrong manager used | Verify shared Driver bean and right transaction manager |

## 14. onErrorResume Can Cause a Transaction to Commit

The transaction manager decides commit/rollback based on the publisher's terminal signal and rollback rules. If an error is converted into a value or completion before crossing the transaction boundary, the transaction sees success and attempts to commit.

Example swallowing an error inside the transaction:

```java
return updatePerson()
    .then(writeAudit())
    .onErrorResume(ex -> Mono.empty())
    .as(transaction::transactional);
```

If `writeAudit()` emits an error but `onErrorResume` turns it into `onComplete`, the transaction operator sees the chain finish normally and tries to commit. If the earlier error was purely application-level and Neo4j has not marked the native transaction as failed, prior changes may commit. If Neo4j already marked the transaction as failed, commit still fails and rolls back. Therefore, never swallow errors when business rules demand atomicity across both operations.

If you require rollback first and then a fallback value, place error handling outside the transaction boundary:

```java
return updatePerson()
    .then(writeAudit())
    .as(transaction::transactional)
    .onErrorResume(ex -> {
        log.warn("Graph update rolled back", ex);
        return Mono.empty();
    });
```

In the second example, the transaction operator sees the error and rolls back before the outer `onErrorResume` provides a fallback. If errors must surface to the caller, do not swallow them; log via `doOnError` and let the error signal continue.

By default Spring rolls back on unchecked exceptions and `Error`; checked exceptions require appropriate rollback rules. When designing reactive flows, ensure errors actually reach the transaction boundary instead of being converted into completion beforehand.

## 15. Cancellation Can Roll Back a Transaction

In Reactive Streams, subscribers can cancel a subscription. Operators such as `take(1)`, `next()`, or `timeout(...)` can send cancellation upstream.

With Spring reactive transactions, cancellation triggers rollback. Thus, if a `Flux` runs inside a transaction and downstream takes only a subset and cancels, the transaction is not considered successfully completed. For multi-element publishers, consume the full output so the transaction can finish normally.

Example requiring caution:

```java
return people.findAll()
    .as(transaction::transactional)
    .take(1);
```

`take(1)` takes one item and cancels the source. If the goal is retrieving a single person, use a bounded query or a repository method returning a single result. If the goal is processing an entire write batch, consume the full stream and terminate with `then()` or `thenReturn(...)`.

Do not use `take`, `next`, or timeouts to truncate a write stream inside a transaction while expecting the entire write to commit. Cancellation semantics are clearly documented in Spring's `TransactionalOperator` guide.

## 16. Retries Must Create a Fresh Transaction per Attempt

When a reactive use case needs retries, placement of `retryWhen` is critical. To give each attempt a fresh transaction, wrap the work in the transaction first and put retry outside:

```java
return Mono.defer(this::performGraphUpdate)
    .as(transaction::transactional)
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(200))
            .filter(this::isRetryable)
    );
```

Each retry resubscribes to the transactional publisher, opening a fresh transaction. Do not place retry inside the transaction boundary if the intent is re-running the entire unit of work in a new transaction:

```java
// Retry sits inside the transaction boundary.
return Mono.defer(this::performGraphUpdate)
    .retryWhen(retryPolicy)
    .as(transaction::transactional);
```

The second placement retries the inner publisher within the same already-opened transaction; an errored or rollback-only transaction is unsuitable to keep using. Retry only transient errors, with bounded attempts and idempotent operations. Use business keys/uniqueness constraints to avoid creating duplicate nodes or relationships when a prior commit outcome is uncertain.

`Mono.defer(...)` recreates the work on every subscription. If reusing a one-shot publisher from `ReactiveNeo4jClient`, construct a new query publisher inside the defer supplier instead of reusing a previously subscribed publisher.

## 17. Testing with StepVerifier

`StepVerifier` subscribes to a publisher and asserts emitted signals. It is the standard way to test reactive repositories/services without calling `.block()`.

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import reactor.test.StepVerifier;

class PersonServiceTest {

    @Autowired
    PersonService personService;

    @Test
    void shouldRenamePerson() {
        StepVerifier.create(
                personService.rename("P-100", "An Nguyen")
            )
            .assertNext(person -> {
                assertThat(person.getPersonId()).isEqualTo("P-100");
                assertThat(person.getName()).isEqualTo("An Nguyen");
            })
            .verifyComplete();
    }
}
```

The test class needs a configured Spring context, a Neo4j test database, and the `P-100` fixture. `verifyComplete()` actually subscribes and waits for chain completion; merely creating a `Mono` in a test will not execute queries.

### 17.1. Verifying Data After Transaction Completion

After calling the service, read back via the repository to confirm committed state:

```java
StepVerifier.create(
        personService.rename("P-100", "An Nguyen")
            .then(personRepository.findById("P-100"))
    )
    .assertNext(person ->
        assertThat(person.getName()).isEqualTo("An Nguyen")
    )
    .verifyComplete();
```

In this example, the read follows the transactional publisher returned by the service; the service transaction completes before the verification query starts. If you want an even stricter check of independent transaction boundaries, split the verification read into a subsequent subscription/assertion.

### 17.2. Verifying Rollback When a Publisher Emits an Error

```java
StepVerifier.create(
        personService.renameAndFail("P-100", "Temporary Name")
    )
    .expectError(TestFailure.class)
    .verify();

StepVerifier.create(personRepository.findById("P-100"))
    .assertNext(person ->
        assertThat(person.getName()).isNotEqualTo("Temporary Name")
    )
    .verifyComplete();
```

`renameAndFail` is a test fixture method designed to update the node and then emit `TestFailure` before the transaction completes. The subsequent read confirms the change rolled back. In real tests, ensure no outer test transaction or shared fixture skews observations.

## 18. Diagnosing Pipelines with Logs and Checkpoints

When unsure whether a query was subscribed to or where it failed, add temporary instrumentation:

```java
return people.findById(personId)
    .doOnSubscribe(subscription -> log.debug("findById subscribed"))
    .doOnNext(person -> log.debug("Person received: {}", person.getPersonId()))
    .doOnError(error -> log.error("findById failed", error))
    .checkpoint("PersonService.rename.findById");
```

Signals help isolate the stage:

- No `doOnSubscribe`: publisher was never subscribed or the code building it never ran.
- Subscribed but no `onNext`: query may have returned empty, is still pending, or was canceled; check `switchIfEmpty`, timeouts, and Driver logs.
- `onError` fired: read the cause chain and transaction manager logs.
- `onNext` fired yet no commit: check downstream steps, cancellation, rollback-only state, and commit errors.

`checkpoint()` attaches an identifiable marker to reactive stack traces. `Hooks.onOperatorDebug()` can assist in development environments but adds overhead; do not enable it globally in production without care. Never log sensitive parameters or tokens.

## 19. Common Mistakes

| Symptom | Cause | Fix |
|---|---|---|
| Repository method returns `Mono` but no query runs | Publisher never subscribed or discarded | Return publisher to caller and compose completely |
| `save()` does not persist data | Called `save()` and ignored return value | `return save(...)`, `flatMap`, or `then` |
| Method returns `Mono<Mono<T>>` | Used `map` with a publisher-returning function | Use `flatMap` |
| Logs claim success yet database unchanged | Called `subscribe()` manually without awaiting error/commit | Remove nested subscribe; return one pipeline |
| Event loop stalls | Called `.block()` in WebFlux | Keep reactive end-to-end |
| Two operations do not roll back together | One publisher runs outside parent subscription/transaction | Compose them inside the transaction boundary |
| Transaction is not applied | Imperative manager used or method returns non-reactive type | Use `ReactiveNeo4jTransactionManager` and return `Mono`/`Flux` |
| Transaction annotation has no effect | Self-invocation bypasses Spring proxy | Invoke through proxy bean or use `TransactionalOperator` |
| Context lost after switching schedulers | Code relies on ThreadLocal or creates detached subscription/async task | Use Reactor Context-aware flow and avoid imperative APIs |
| Data changed even though one step errored | `onErrorResume` swallowed error inside transaction | Place fallback outside transaction or mark rollback-only |
| Flux transaction rolls back when taking one item | Downstream sends cancel via `take`/`next` | Consume full publisher or limit query on server |
| Retry keeps reusing failed transaction | `retryWhen` placed inside transaction boundary | Place retry outside transaction so each attempt opens a new one |
| `ReactiveNeo4jClient` does not join transaction | Different client/Driver or detached publisher used | Use SDN client with shared Driver/manager bean |

## 20. Checklist for Reactive Pipelines and Transactions

- Every repository/`ReactiveNeo4jClient` call returns a publisher that is composed or returned to the caller.
- Never ignore publishers from `save`, `delete`, `run`, or `fetch`.
- Use `map` for synchronous transforms; `flatMap` for inner publishers; `then` for completion ordering.
- Never call `subscribe()` or `block()` inside reactive services.
- `@Transactional` methods return `Mono`/`Flux` and are invoked through the Spring proxy.
- Select `ReactiveNeo4jTransactionManager`, not the imperative manager.
- Repositories, reactive clients, and the transaction manager share the same `Driver` instance.
- Operations requiring atomicity reside within the same reactive pipeline/context.
- Do not assume switching schedulers with Reactor operators automatically drops Reactor Context.
- Do not rely on `ThreadLocal` or imperative APIs to read reactive transaction context.
- Do not swallow errors inside a transaction when rollback is required.
- Check for cancellation when using `take`, `next`, `timeout`, or downstream subscribers.
- Place retries outside the transaction boundary when a fresh transaction per attempt is required.
- Use `StepVerifier` to verify success, error, cancellation, and rollback.
- Log subscriptions, signals, and checkpoints without exposing sensitive data.

## 21. Practice Exercises

1. Write a method that calls `ReactivePersonRepository.save()` and discards the publisher; use `StepVerifier` to prove no save occurs.
2. Fix the method by returning the publisher and verify the persisted data after commit.
3. Create a `Mono<Mono<Person>>` bug with `map`, then fix it using `flatMap`.
4. Chain two write operations with `then()` and verify the second starts only after the first completes.
5. Write a service with an internal `subscribe()`; observe that errors fail to propagate to the caller, then remove the nested subscription.
6. Call `.block()` inside a WebFlux handler and replace it with reactive composition.
7. Configure `ReactiveNeo4jTransactionManager` and specify `transactionManagerRef` for reactive repositories.
8. Write a `@Transactional` method returning `Mono<Person>` that updates `Person` and creates an `AuditEvent` in the same transaction.
9. Intentionally fail the audit step; use `StepVerifier` to verify the `Person` update rolled back.
10. Place `onErrorResume` before and after `TransactionalOperator`; observe the commit/rollback difference.
11. Use `take(1)` on a transactional `Flux` and observe cancellation; then fix it to consume full output.
12. Switch schedulers via `publishOn` and verify Reactor Context still propagates within the same pipeline.
13. Create a detached `CompletableFuture`/executor and contrast it with a publisher composed via `flatMap`.
14. Write a retry outside `TransactionalOperator` and verify each attempt gets a fresh transaction.
15. Add `doOnSubscribe`, `doOnError`, and `checkpoint()` to determine whether a query was never subscribed or failed during execution.

Upon completion, you should be able to spot forgotten publishers, compose database operations with the right Reactor operators, and understand how Spring reactive transactions bind to Reactor Context. Keep operations in a single pipeline, use the right reactive transaction manager, control error/cancel signals, and test with `StepVerifier` to confirm actual commit or rollback.

## References

- [Spring Data Neo4j 8.1 — Neo4jClient](https://docs.spring.io/spring-data/neo4j/reference/8.1/appendix/neo4j-client.html)
- [Spring Data Neo4j 8.1.2 API — ReactiveNeo4jTransactionManager](https://docs.spring.io/spring-data/data-neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/ReactiveNeo4jTransactionManager.html)
- [Spring Data Neo4j 8.1.2 API — EnableReactiveNeo4jRepositories](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/repository/config/EnableReactiveNeo4jRepositories.html)
- [Spring Framework — Understanding reactive transaction management](https://docs.spring.io/spring/reference/7.0/data-access/transaction/declarative/tx-decl-explained.html)
- [Spring Framework — Programmatic transaction management and TransactionalOperator](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html)
- [Spring Framework — Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html)
- [Project Reactor — Introduction to reactive programming](https://projectreactor.io/docs/core/release/reference/reactiveProgramming.html)
- [Project Reactor — Reactor Context](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html)
