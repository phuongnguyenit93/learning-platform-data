# Distinguishing Error, Completion, and Subscription Cancellation for Transactions

In reactive Spring Data Neo4j (SDN), a transaction does not end as soon as a service method returns a `Mono` or `Flux`. The publisher only describes the work; the transaction is actually opened and executed when a subscriber consumes the publisher. The final outcome depends on the signal observed at the transaction boundary: completion (`onComplete`), error (`onError`), or subscription cancellation (`cancel`).

These three signals have different meanings. Normal completion allows commit; errors enter the transaction management rollback rules; cancellation causes Spring to roll back since version 5.3 because the transaction has not been confirmed as completed. Some Reactor operators such as `take`, `next`, and `timeout` can trigger cancellation without the calling code realizing it. Understanding operator ordering around the transaction boundary is essential to avoid committing partial data or triggering unexpected rollbacks.

## 1. A reactive transaction starts when the publisher is subscribed to

A reactive method typically returns a publisher without running any Cypher query yet:

```java
@Transactional
public Mono<Void> register(Person person) {
    return personRepository.save(person)
        .flatMap(saved -> auditRepository.recordCreated(saved.getId()))
        .then();
}
```

When `register(person)` is called, Spring creates a publisher with a transaction boundary. Only when a subscriber subscribes to the returned publisher does Spring open the transaction and execute the reactive operations in the Reactor chain. When the chain ends, Spring handles the transaction according to the termination signal.

This leads to three consequences:

- If the publisher is never subscribed to, no database operations run and no transaction is opened.
- Each subscription to a cold reactive publisher can re-execute the operations and create a new transaction. Do not accidentally subscribe repeatedly to a write-performing publisher.
- Reactive transactions are bound to the Reactor Context. Operations that must share the same transaction must reside in the same chain and preserve that context.

With SDN, reactive repositories typically extend `ReactiveNeo4jRepository`; repository operations, `ReactiveNeo4jTemplate`, and `ReactiveNeo4jClient` can participate in transactions managed by `ReactiveNeo4jTransactionManager`.

## 2. The three termination signals and transaction outcomes

Reactive Streams defines two terminal signals, `onComplete` and `onError`; `cancel` is a request from the subscriber to stop the publisher. Spring's transaction boundary reacts to all three states:

| Signal received by the transaction boundary | Meaning | Typical outcome |
|---|---|---|
| `onComplete` | The work chain completed normally | Commit, unless the transaction has been marked rollback-only |
| `onError` | The work chain ended with an error | Rollback according to transaction rollback rules; `TransactionalOperator` rolls back when an error reaches it |
| `cancel` | Subscriber stopped consuming before the publisher completed | Rollback in Spring Framework 5.3 and later |

With `Mono<T>`, a successful result typically emits `onNext(value)` followed by `onComplete`. With `Mono<Void>`, there is no `onNext`; the `onComplete` signal indicates the work is done. With `Flux<T>`, the publisher can emit multiple `onNext` signals before emitting `onComplete`.

Receiving one or more `onNext` items does not mean the transaction has committed. Only when the transaction boundary receives the appropriate completion signal and the commit succeeds are the changes confirmed.

## 3. onComplete — normal completion and commit

When all operations in the chain complete normally, the publisher emits `onComplete`. Spring invokes commit on the reactive transaction manager, unless the transaction was marked rollback-only or commit itself fails.

Example service saving a node and writing an audit record in the same transaction:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Mono;

@Service
public class PersonRegistrationService {
    private final PersonRepository personRepository;
    private final AuditRepository auditRepository;

    public PersonRegistrationService(
            PersonRepository personRepository,
            AuditRepository auditRepository) {
        this.personRepository = personRepository;
        this.auditRepository = auditRepository;
    }

    @Transactional
    public Mono<Void> register(Person person) {
        return personRepository.save(person)
            .flatMap(saved -> auditRepository.recordCreated(saved.getId()))
            .then();
    }
}
```

Assume `recordCreated` returns `Mono<Void>` and uses the same reactive transaction manager. When saving the person and writing the audit both succeed, the chain emits `onComplete`; the transaction is committed. `.then()` waits for the audit write publisher to finish before emitting completion.

Do not call `subscribe()` inside a service method to run part of the work and then return a different publisher. A detached publisher may run outside the transaction or after the transaction has already finished.

## 4. onError — error propagated to the transaction boundary

When an operation emits `onError`, the chain ends with an error. With `@Transactional`, Spring applies the annotation's rollback rules. By default, `RuntimeException` and `Error` trigger rollback; checked exceptions do not trigger rollback by default. You can declare `rollbackFor` for checked exceptions that require rollback.

```java
@Transactional
public Mono<Void> register(Person person) {
    return personRepository.save(person)
        .flatMap(saved -> auditRepository.recordCreated(saved.getId()))
        .then(Mono.error(new IllegalStateException("Audit validation failed")));
}
```

`IllegalStateException` is an unchecked exception. When the error propagates out of the method's publisher, the transaction interceptor receives it and rolls back the changes belonging to that transaction.

If the error is a checked exception:

```java
import java.io.IOException;

@Transactional(rollbackFor = IOException.class)
public Mono<Void> importPerson(Person person) {
    return personRepository.save(person)
        .then(Mono.error(new IOException("Invalid import record")));
}
```

When using `@Transactional`, check the rollback rules of your Spring Framework version. Spring Framework 6.2 and later also support configuring default rollback for all exceptions via `@EnableTransactionManagement(rollbackOn = RollbackOn.ALL_EXCEPTIONS)`; this setting applies at the transaction annotation infrastructure level.

With `TransactionalOperator`, when an error reaches the operator, the operator executes the rollback path. If you need to handle a business error while still rolling back, you can mark rollback-only inside the callback before recovering to a result.

## 5. Distinguishing doOnError, onErrorMap, and onErrorResume

Error-handling operators do not all have the same impact on the signal received by the transaction boundary:

| Operator | Behavior | What the transaction boundary usually receives |
|---|---|---|
| `doOnError` | Only observes/logs the error; does not consume it | `onError` |
| `onErrorMap` | Transforms the exception into another type and propagates it | `onError` with the new exception |
| `onErrorResume` | Switches to a fallback publisher | May be `onComplete` if the fallback publisher completes normally |
| `onErrorReturn` | Replaces the error with a success value | `onComplete` after the fallback value |
| `onErrorComplete` | Converts the error into a completion | `onComplete` |

`doOnError` is suitable for logging or metrics without changing the outcome:

```java
return writePerson(person)
    .doOnError(error -> log.error("Person write failed", error))
    .as(transactionalOperator::transactional);
```

`onErrorMap` still propagates the error to the transaction boundary:

```java
return writePerson(person)
    .onErrorMap(
        Neo4jException.class,
        error -> new PersonPersistenceException("Cannot save person", error)
    )
    .as(transactionalOperator::transactional);
```

By contrast, `onErrorResume` can make the transaction boundary see a normal completion. Operator placement determines whether the transaction sees the error; the next section explains this specifically.

## 6. onErrorResume inside vs. outside the transaction boundary

The two code snippets below have different semantics.

### Error recovery inside the transaction

```java
Mono<Void> result = writePerson(person)
    .onErrorResume(BusinessRuleException.class, error -> {
        log.warn("Registration rejected: {}", error.getMessage());
        return Mono.empty();
    })
    .as(transactionalOperator::transactional);
```

`onErrorResume` sits before the transaction boundary. When `BusinessRuleException` occurs, the operator replaces the error with `Mono.empty()`. The transactional operator receives `onComplete` and therefore takes the commit path unless the transaction was marked rollback-only or the database rejects the commit.

This can be appropriate if the error is simply an accepted business case and earlier changes should be kept. However, if partial data was written and a full rollback is required, do not simply swallow the error and return `Mono.empty()`.

### Error recovery after the transaction boundary

```java
Mono<Void> result = writePerson(person)
    .as(transactionalOperator::transactional)
    .onErrorResume(BusinessRuleException.class, error -> {
        log.warn("Registration rolled back: {}", error.getMessage());
        return Mono.empty();
    });
```

Here `TransactionalOperator` receives the error first. It rolls back the transaction before forwarding the error to the downstream `onErrorResume`. The final publisher can still complete normally so the caller receives a fallback result, while the transaction has been rolled back.

With `@Transactional` methods, the same rule applies relative to the proxy boundary:

- If the service method uses `onErrorResume` internally and returns a normally completing publisher, the interceptor only sees completion.
- If the caller places `onErrorResume` after calling the transactional method, the transaction interceptor has already observed the error and processed the rollback before the caller recovers.

Do not pick placement out of habit. Decide explicitly whether that error is allowed to keep prior changes or must roll back everything.

## 7. Marking rollback-only when recovering to a result

Sometimes a service must return a normal business result while still rolling back the changes already made. With `TransactionalOperator`, use the callback API to mark the transaction rollback-only:

```java
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

public Mono<RegistrationResult> register(Person person) {
    return transactionalOperator.execute(status ->
        writePerson(person)
            .thenReturn(RegistrationResult.success())
            .onErrorResume(BusinessRuleException.class, error -> {
                status.setRollbackOnly();
                return Mono.just(RegistrationResult.rejected(error.getMessage()));
            })
    ).single();
}
```

Here the error is converted into a `RegistrationResult` so the caller can handle it; `setRollbackOnly()` ensures the transaction still takes the rollback path when the callback finishes. `execute(...)` returns `Flux<T>`, so `.single()` fits when the callback is designed to emit exactly one result.

If you do not need to recover an error into a business result, the simplest approach is to let the error propagate outside the transaction boundary. Only use rollback-only when there is a specific requirement to return a normal result after rolling back.

## 8. cancel — subscriber stops before the publisher completes

Cancellation is neither `onError` nor `onComplete`. The subscriber sends a `cancel()` request to stop receiving data. The publisher does not send a new terminal signal back to the subscriber to explain why it stopped.

Spring Framework handles cancellation with rollback since version 5.3. The reason is that the transaction cannot know whether the subscriber stopped because it got enough data, because the user lost interest, because of a timeout, or because an upstream component encountered an issue. Rollback produces deterministic behavior: a transaction commits only when the publisher completes in full.

Situations that commonly produce cancellation:

- `take(n)` stops after receiving n elements.
- `next()` takes only the first element from a `Flux`.
- `timeout(...)` stops upstream when the duration expires.
- An HTTP client closes the connection while WebFlux is streaming a response.
- A subscriber explicitly calls `dispose()` or `cancel()`.

If a transaction wraps a multi-element `Flux`, the full output must be consumed for the transaction to complete. Receiving the first element does not mean the entire transaction has committed.

## 9. take and next operators can cause unexpected rollback

Suppose a repository returns `Flux<Person>` and that publisher is wrapped in a transaction:

```java
Flux<Person> transactionalPeople = personRepository.findAll()
    .as(transactionalOperator::transactional);

return transactionalPeople.take(10);
```

`take(10)` sits downstream of the transactional publisher. Once it receives 10 elements, it cancels the upstream subscription. The transaction boundary receives the cancellation and rolls back according to Spring Framework 5.3+ semantics.

Similarly:

```java
return personRepository.findAll()
    .as(transactionalOperator::transactional)
    .next();
```

`next()` only needs one element and therefore cancels the remainder of the transaction-wrapped publisher. Do not use this pattern if the goal is to read the whole stream inside a transaction.

Operator order matters too. If you place `take(10)` before the transaction boundary:

```java
return personRepository.findAll()
    .take(10)
    .as(transactionalOperator::transactional);
```

The transaction boundary only sees the `take(10)` publisher complete normally after 10 elements; it does not receive the cancellation that `take` sends upstream to the source. Therefore the transaction can commit the work of the bounded publisher. For read-only queries, this usually just means reading 10 items. For a multi-element write pipeline, this could form a valid transaction covering only the first 10 items, though it must be designed intentionally.

If you only need a single record, use a repository method returning `Mono<T>`, `findFirst...`, `findById`, or a Cypher query with `LIMIT 1` instead of opening a transaction for a large `Flux` and calling `next()` downstream.

## 10. timeout and client disconnect

`timeout(Duration)` can emit a timeout error downstream and cancel the upstream subscription. When `timeout` sits after a transactional publisher, the transaction boundary receives cancellation and rolls back:

```java
return writePerson(person)
    .as(transactionalOperator::transactional)
    .timeout(Duration.ofSeconds(3));
```

This situation produces two signals on opposite sides: downstream may receive `TimeoutException`, while the upstream transactional publisher receives cancellation. Do not rely solely on the controller exception to infer whether the transaction committed or rolled back.

In WebFlux, an endpoint returning `Flux<T>` can hold a transaction open for as long as data is streamed to the client. If the client disconnects before the stream finishes, cancellation can cause the transaction to roll back. Avoid using a single long-lived transaction to stream large datasets to clients; consider batching or finishing the transaction before streaming over the network.

## 11. Reading an entire Flux without buffering everything in memory

If you need to process every element, chain the processing operation and wait for the source to complete. `then()` ignores emitted values while still waiting for the publisher to finish:

```java
public Mono<Void> rebuildSearchIndex() {
    return personRepository.findAll()
        .concatMap(person -> searchIndexWriter.update(person))
        .then()
        .as(transactionalOperator::transactional);
}
```

`concatMap` processes each element in order and waits for the current processing publisher to complete before moving to the next element. `.then()` emits completion only after the entire source has finished. Therefore the transaction boundary can commit after all index updates complete.

Do not use `collectList()` just to avoid cancellation if the dataset is large; that operator holds the entire result in memory. If you need to process a huge number of records, split into pages/windows or batches and place transactions per batch when business semantics allow.

## 12. Retries and the transaction boundary

Retries can create new subscriptions. The placement of `retryWhen` determines whether each attempt gets its own transaction or multiple attempts run inside the same transaction.

Placing retry outside the transactional publisher:

```java
public Mono<Void> saveWithRetry(Person person) {
    return Mono.defer(() -> writePerson(person)
            .as(transactionalOperator::transactional))
        .retryWhen(Retry.max(2)
            .filter(this::isTransientFailure));
}
```

Each retry resubscribes to the transactional publisher, so a new attempt can open a new transaction after the previous attempt rolled back. Use `Mono.defer` to recreate the pipeline for each subscription.

If you place retry inside the transaction boundary:

```java
return writePerson(person)
    .retryWhen(Retry.max(2))
    .as(transactionalOperator::transactional);
```

Attempts execute inside the same transaction boundary. After a database error, the transaction may already be marked for rollback or no longer be in a usable state to continue. Do not assume an inner retry will create a new transaction.

Only retry transient, recoverable failures. Write operations should be idempotent or guarded by a business key to avoid creating duplicate data when an earlier attempt succeeded in the database but the client did not receive confirmation.

## 13. Observing outcomes with doFinally and doOnCancel

Reactor provides `doFinally` to observe the termination signal type:

```java
return writePerson(person)
    .as(transactionalOperator::transactional)
    .doFinally(signal -> {
        switch (signal) {
            case ON_COMPLETE -> metrics.record("tx.complete");
            case ON_ERROR -> metrics.record("tx.error");
            case CANCEL -> metrics.record("tx.cancel");
        }
    });
```

`doFinally` is useful for logging and metrics because it distinguishes completion, error, and cancellation. This callback only observes the signal; it does not alter the transaction outcome and does not replace `setRollbackOnly()`.

You can use `doOnCancel` to record cancellations specifically:

```java
return repository.findAll()
    .as(transactionalOperator::transactional)
    .doOnCancel(() -> log.warn("Person stream was cancelled"));
```

Do not invoke new database write operations inside `doFinally` or `doOnCancel` expecting them to participate in the transaction that just ended. The transaction has already entered its completion or cleanup phase.

## 14. Testing completion, error, and cancellation

In reactive code, `StepVerifier` helps control subscriptions and terminal signals. Tests should verify both downstream signals and the graph state after the transaction finishes.

### Testing completion leading to commit

```java
StepVerifier.create(service.register(person))
    .verifyComplete();

StepVerifier.create(personRepository.findById(person.getId()))
    .expectNextCount(1)
    .verifyComplete();
```

This test verifies that the publisher completed and the node was saved. In a real test, also query the audit state to verify that the entire group of changes committed together.

### Testing error leading to rollback

```java
StepVerifier.create(service.registerAndFail(person))
    .expectError(IllegalStateException.class)
    .verify();

StepVerifier.create(personRepository.findById(person.getId()))
    .verifyComplete();
```

`registerAndFail` should emit an unchecked exception after the write operation but before the transaction finishes. After the publisher terminates with an error, query again to confirm the node does not exist.

### Testing cancellation

```java
StepVerifier.create(service.writeManyAndStream())
    .thenRequest(1)
    .expectNextCount(1)
    .thenCancel()
    .verify();
```

After cancellation, inspect the database to verify that changes belonging to the transaction were rolled back. Do not merely check that the subscriber stopped receiving items; verify Neo4j's state after cleanup.

### Testing recovered errors

Write two tests for the two `onErrorResume` placements:

1. Recover from the error inside the transaction and verify that completion enters the commit path.
2. Recover from the error outside the transaction and verify that the transaction rolled back before the fallback was emitted.

This is a straightforward check to catch bugs caused by placing operators in the wrong position.

## 15. Decision table for common operators

| Operator/scenario | Signal the transaction boundary may receive | Notes |
|---|---|---|
| `doOnError` | `onError` | Logs/metrics only; does not consume the error |
| `onErrorMap` | `onError` | Error still propagates; rollback rules still apply |
| `onErrorResume` before boundary | `onComplete` if fallback completes | Transaction may commit unless marked rollback-only |
| `onErrorResume` after boundary | Boundary already received the error | Fallback runs after the transaction handles rollback |
| `onErrorComplete` before boundary | `onComplete` | No error remains for the boundary to handle |
| `take(n)` after boundary | `cancel` once n items arrive | Rollback in Spring 5.3+ |
| `next()` after boundary | `cancel` after first item | Rollback in Spring 5.3+ |
| `timeout()` after boundary | `cancel` sent to upstream transaction | Transaction rolls back; downstream usually gets timeout error |
| Subscriber consumes entire `Flux` | `onComplete` | Commit unless rollback-only |
| Subscriber cancels manually | `cancel` | Rollback in Spring 5.3+ |
| `retryWhen` outside boundary | Each attempt resubscribes to transactional publisher | Each attempt can use a new transaction |

## 16. Common pitfalls and resolutions

| Symptom | Possible cause | Resolution |
|---|---|---|
| Partial write still commits | `onErrorResume` swallowed the error before the transaction boundary | Let error propagate, move recovery outside the boundary, or call rollback-only |
| Only reading part of a Flux causes transaction rollback | `take`/`next` triggers downstream cancellation | Use a bounded query returning `Mono`/finite `Flux` or consume the whole stream |
| Client receives fallback while data rolled back | `onErrorResume` is placed after the transaction boundary | This is valid semantics; distinguish API response from database outcome |
| Checked exception does not roll back | `@Transactional` uses default rollback rules | Declare `rollbackFor` or configure default rollback on all exceptions if supported |
| Timeout causes rollback with no database error seen | `timeout` cancels the upstream transactional publisher | Set appropriate timeouts and understand cancellation semantics |
| Retry cannot recover the transaction | Retry is inside the boundary or transaction is already rollback-only | Place retry outside the transaction so each attempt gets a fresh transaction |
| Transaction runs but does not finish | Publisher was not subscribed to or chain was detached | Return publisher from service and chain all operations together |
| Metrics only record errors and miss cancels | Only using `doOnError` | Use `doFinally` to distinguish `ON_COMPLETE`, `ON_ERROR`, `CANCEL` |
| WebFlux holds transaction open while streaming response | Transaction wraps a long publisher dependent on client speed | Use batching/windowing or finish the transaction before streaming over the network |

## 17. Process for designing safe reactive transactions

1. Identify which Neo4j operations must commit or roll back together.
2. Place `@Transactional` or `TransactionalOperator` around the exact publisher containing those operations.
3. Explicitly decide which errors must roll back; configure rollback rules for checked exceptions if needed.
4. Do not swallow errors before the transaction boundary if rollback is still required.
5. If you must return a fallback after rollback, place recovery after the boundary or mark rollback-only inside the callback.
6. Check operators that can cancel such as `take`, `next`, and `timeout` and their placement relative to the boundary.
7. With `Flux`, consume the full output if the transaction should complete normally.
8. Place retries outside the boundary when each attempt requires a new transaction.
9. Use `doFinally` to observe outcomes; do not use observation hooks to control commit/rollback.
10. Test completion, error, cancellation, and graph state after each scenario.

## 18. Self-check

1. Why does calling a method returning a `Mono` not mean the transaction has started?
2. What is the difference between `onComplete`, `onError`, and `cancel`?
3. Why does `onNext` not prove that a transaction has committed?
4. How does `doOnError` differ from `onErrorResume` with respect to the signal received by the transaction boundary?
5. What happens when `onErrorResume` is placed before the transaction boundary?
6. How can you return a fallback while still rolling back the transaction?
7. Why can `take(10)` after a transactional publisher cause a rollback?
8. Why did Spring Framework 5.3 change cancellation handling to rollback?
9. Why is retrying outside the transaction boundary generally safer than retrying inside the same transaction?
10. How do you use `doFinally` to distinguish completion, error, and cancellation?

## References

- [Spring Framework — Programmatic Transaction Management: TransactionalOperator and Cancel Signals](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html)
- [Spring Framework — Using @Transactional with reactive return types](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html)
- [Spring Framework — Rollback rules for @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html)
- [Spring Data Neo4j — Reactive Transactions](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Project Reactor — Error Handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html)
