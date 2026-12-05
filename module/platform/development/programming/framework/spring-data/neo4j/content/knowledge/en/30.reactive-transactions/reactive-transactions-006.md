# Limiting Concurrent Execution on the Same Session or Transaction

## Lesson objectives

After this lesson, you will be able to:

- Distinguish the scopes of Neo4j `Driver`, `ReactiveSession`, and `ReactiveTransaction`.
- Explain why multiple queries should not run concurrently on the same session or transaction.
- Identify Reactor operators that can introduce concurrency such as `flatMap`, `flatMapSequential`, `Mono.zip`, and `parallel()`.
- Serialize database operations with `concatMap` when they must share a single transaction.
- Create independent transactions for work that can run concurrently and bound the concurrency level.
- Understand the role of Reactor Context, `@Transactional`, and session lifecycle in Spring Data Neo4j (SDN) applications.

## 1. Why limit concurrency on the same session?

Reactive programming allows a single flow to handle multiple asynchronous tasks without blocking threads waiting for each result. In Project Reactor, operators like `flatMap` or `Mono.zip` can subscribe to multiple inner publishers at the same time.

However, Reactor's concurrency capability does not mean a single Neo4j session or transaction can be used concurrently by multiple queries.

The Neo4j Java Driver has clear resource boundaries:

- `Driver` is thread-safe and shared across multiple threads.
- `Session` is not thread-safe; do not share a session across multiple concurrent execution flows.
- A session can have at most one active transaction at a time.
- A transaction is a scoped unit of work; statements within the same transaction must be coordinated along a sequential execution flow.

In the reactive API, sessions and transactions are operated through publishers. This eliminates thread blocking, but it does not turn a single session/transaction into a resource capable of running multiple queries concurrently.

The idea that a transaction is confined to a single execution flow does not mean forcing the entire reactive pipeline onto one fixed OS thread. The reactive Driver can handle asynchronous callbacks across I/O threads. What must be avoided is multiple independent publisher branches driving the same session or transaction at the same time.

For example, a transaction is updating an order and inventory. If two branches inside the same transaction use the session to submit queries simultaneously, the application is asking a single transactional resource to process overlapping operations. This is unsafe usage and can lead to execution errors or unpredictable behavior.

## 2. Distinguishing Driver, Session, and Transaction

The three objects have distinct roles:

| Component | Role | Usage rule |
| --- | --- | --- |
| `Driver` | Manages connections and connection pool | Create a single shared bean for the application |
| `ReactiveSession` | Working channel to Neo4j; manages causal consistency and transactions | Do not share to run multiple concurrent database flows |
| `ReactiveTransaction` | Groups statements into a single commit or rollback unit | Only one active transaction per session; do not drive concurrently from multiple branches |

A session can execute multiple transactions sequentially. For example, once the first transaction commits, the session can start the next transaction. However, you cannot open multiple concurrent transactions on the same session.

To have multiple concurrent transactions, you need multiple independent sessions. Sessions are lightweight to create; the driver borrows connections from the pool as needed. The application does not need to manage physical connections manually.

In SDN, `ReactiveNeo4jTransactionManager` manages transactions and the corresponding reactive resources. When using repositories inside a reactive transaction, you do not need to manually create a session for each query. What matters is keeping operations participating in the same transaction within one pipeline and preventing them from overlapping.

## 3. How Reactor Context holds a transaction

Spring's reactive transactions do not rely on `ThreadLocal` like imperative transactions. `ReactiveTransactionManager` binds the transaction and its resources into the Reactor Context.

When a reactive method is annotated with `@Transactional`, the transaction typically starts only when the publisher is subscribed to. Repository operations participate in the transaction if they run within the same Reactor Context and the same reactive pipeline.

The `@Transactional` examples in this lesson assume the application has configured `ReactiveNeo4jTransactionManager` and reactive transaction management appropriate for the Spring Boot/SDN version in use. Do not assume every Boot configuration auto-creates a reactive transaction manager; check the auto-configuration of your project's version.

Example:

```java
@Transactional
public Mono<Void> updatePerson(String id, String newName) {
    return personRepository.findById(id)
        .switchIfEmpty(Mono.error(
            new IllegalArgumentException("Person not found")
        ))
        .flatMap(person -> {
            person.setName(newName);
            return personRepository.save(person);
        })
        .then();
}
```

The read and save calls participate together in the method's reactive transaction. When the publisher completes successfully, the transaction commits; when an error occurs, the transaction rolls back according to the transaction manager's rules.

Switching schedulers with `publishOn()` or `subscribeOn()` does not by itself create a new session or transaction. Reactor Context propagates along the subscription. Therefore, you cannot use a thread switch to split operations into independent transactions.

Similarly, calling `subscribe()` inside a transactional method creates a separate subscription. The new flow does not automatically join the original pipeline's transaction. Return the publisher to the caller and let the framework manage subscriptions.

## 4. Which Reactor operators can create concurrent queries?

Distinguish sequential operators from operators that can subscribe to multiple inner publishers simultaneously:

| Operator | Behavior | When sharing a single transaction |
| --- | --- | --- |
| `concatMap` | Subscribes to and waits for each inner publisher to complete before moving to the next item | Suitable for serializing queries |
| `flatMap` | Can subscribe to multiple inner publishers concurrently | Avoid using to run overlapping database calls on the same transaction |
| `flatMapSequential` | Subscribes to multiple inner publishers concurrently while emitting results in source order | Does not solve the shared-session issue |
| `Mono.zip` | Subscribes to sources to wait for combined results | Do not use to run queries in parallel on the same transaction |
| `parallel()` / `runOn()` | Splits work across multiple rails and schedulers | Do not use to share a single session/transaction |

A common point of confusion is that `flatMapSequential` preserves output ordering yet can still execute inner publishers concurrently. Output emission order does not equal query execution order.

`concatMap` is the clear choice when multiple database operations must share a single transaction. It moves to the next operation only after the previous publisher finishes.

## 5. Serializing multiple operations in the same transaction with concatMap

Suppose we need to update the status of multiple people in a single transaction. The business requirement is that all updates must commit or roll back together.

You can write:

```java
import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@Service
public class PersonBatchService {

    private final PersonRepository personRepository;

    public PersonBatchService(PersonRepository personRepository) {
        this.personRepository = personRepository;
    }

    @Transactional
    public Mono<Void> activatePeople(List<String> ids) {
        return Flux.fromIterable(ids)
            .concatMap(id -> personRepository.findById(id)
                .switchIfEmpty(Mono.error(
                    new IllegalArgumentException("Missing person: " + id)
                ))
                .flatMap(person -> {
                    person.setActive(true);
                    return personRepository.save(person);
                }))
            .then();
    }
}
```

Execution flow:

1. Read the first person.
2. Update and save that person.
3. Wait for the save operation to complete.
4. Move to the next person.
5. Complete the publisher only after all items have been processed.

Because the operations are in the same transactional pipeline, they participate in the same transaction. `concatMap` ensures that multiple inner repository operations do not run concurrently on that transactional resource.

If one item raises an error and the error propagates out, the transaction can roll back all prior changes. This is the right choice when the business requirement is a single atomic unit.

### 5.1. Chaining dependent operations with flatMap

Not every use of `flatMap` creates contention. When the source emits only one item and the next operation depends on the previous result, `flatMap` forms a dependent sequence:

```java
@Transactional
public Mono<Order> createOrder(Order order) {
    return orderRepository.save(order)
        .flatMap(savedOrder ->
            inventoryRepository.reserve(
                savedOrder.getProductId(),
                savedOrder.getQuantity()
            ).thenReturn(savedOrder)
        );
}
```

The reserve call is only subscribed to after `save(order)` emits a result. This is a sequential flow across dependent steps, even though it uses `flatMap`.

What to avoid is using `flatMap` over a multi-element source to issue multiple database operations simultaneously inside one transaction.

## 6. Unsafe pattern: flatMap over multiple items in the same transaction

The following example is easy to misunderstand:

```java
@Transactional
public Flux<Person> activatePeople(List<String> ids) {
    return Flux.fromIterable(ids)
        .flatMap(id -> personRepository.findById(id)
            .flatMap(person -> {
                person.setActive(true);
                return personRepository.save(person);
            }), 8);
}
```

The parameter `8` allows up to eight inner publishers to be active concurrently. If all repository calls join the outer reactive transaction, those branches share the same transaction/session attached to the Reactor Context.

This is not how you create eight independent transactions. It simply creates multiple processing branches participating in the same transaction.

Potential consequences:

- Multiple queries attempt to use the same session/transaction simultaneously.
- Errors due to accessing a resource that does not support concurrent use.
- Unpredictable read/write ordering.
- Difficulty determining which branch caused an error and when rollback occurred.
- Failure to achieve the expected transaction independence.

If you need a single transaction for the whole batch, change `flatMap` to `concatMap`. If you need true parallel processing, design each branch with its own transaction and session.

## 7. Running concurrently with independent transactions

Some tasks do not depend on each other, such as updating the status of different customers. If they do not all have to commit or roll back together, each task can run in its own transaction.

One way to organize this with Spring is to place the transactional operation in a separate bean:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Mono;

@Service
public class PersonWriter {

    private final PersonRepository personRepository;

    public PersonWriter(PersonRepository personRepository) {
        this.personRepository = personRepository;
    }

    @Transactional
    public Mono<Person> activateOne(String id) {
        return personRepository.findById(id)
            .switchIfEmpty(Mono.error(
                new IllegalArgumentException("Missing person: " + id)
            ))
            .flatMap(person -> {
                person.setActive(true);
                return personRepository.save(person);
            });
    }
}
```

The coordinating bean does not open a transaction around the entire batch:

```java
import java.util.List;

import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

@Service
public class PersonBatchCoordinator {

    private final PersonWriter personWriter;

    public PersonBatchCoordinator(PersonWriter personWriter) {
        this.personWriter = personWriter;
    }

    public Flux<Person> activateIndependently(List<String> ids) {
        return Flux.fromIterable(ids)
            .flatMap(personWriter::activateOne, 8);
    }
}
```

In this structure:

- The coordinator has no `@Transactional`.
- Each call to `activateOne()` goes through the Spring proxy of the `PersonWriter` bean.
- Each inner publisher is subscribed to inside `flatMap` and opens its own transaction.
- The transaction manager allocates a corresponding session/transaction resource for each branch.
- The argument `8` bounds the number of concurrently active inner publishers.

Keep the two beans separate so calls pass through the transactional proxy. If you call another `@Transactional` method via `this.activateOne()` in the same class, self-invocation bypasses the proxy and the annotation may not apply as intended.

Do not place `@Transactional` on the coordinator in this example. If the coordinator already has a transaction and the inner methods use the default `REQUIRED` propagation, branches may join the outer transaction instead of creating independent transactions.

### 7.1. Choosing an appropriate concurrency level

The value `8` is only an example, not a default setting suited for every system. The limit must consider:

- The connection pool and the number of sessions that can be opened.
- The number of concurrent transactions Neo4j can handle.
- The level of contention on nodes or relationships.
- The duration of each transaction.
- Load from other requests in the application.

Avoid using unbounded `flatMap` over a large list. Excessive concurrency can exhaust the connection pool, increase wait times, cause lock contention, or overload the database.

## 8. One transaction or multiple independent transactions?

The two sequential/concurrent processing approaches carry different business meanings:

| Requirement | Structure |
| --- | --- |
| All operations must commit or roll back together | Single transaction, use `concatMap` |
| Each item can succeed or fail independently | One transaction/session per item, use bounded `flatMap` |
| Later steps depend on earlier results | Chain with `flatMap` on Mono or `concatMap` on Flux |
| Multiple read-only queries not needing a shared snapshot/transaction | Can run independently with separate publishers/transactions |
| Multiple queries must read prior writes in the same business unit | Keep in the same transaction and serialize |
| Need to combine results from multiple independent tasks | Run independent publishers and combine with `collectList()`, `zip()`, or an appropriate operator |

When splitting into multiple transactions, batch-wide atomicity is lost. Some branches may commit successfully before another branch fails. If the business logic needs to recover the entire batch, you must design compensation logic, progress state tracking, or keep a single transaction.

## 9. Mono.zip and read branches in the same transaction

`Mono.zip()` is useful for combining results from multiple independent sources:

```java
Mono<Customer> customer = customerRepository.findById(customerId);
Mono<Account> account = accountRepository.findById(accountId);

return Mono.zip(customer, account)
    .map(tuple -> new CustomerAccountView(
        tuple.getT1(),
        tuple.getT2()
    ));
```

If both publishers execute outside a shared reactive transaction, each operation can use its own transaction/session according to repository mechanics. This can be a reasonable choice when simply combining two independent results.

However, if this code is inside a `@Transactional` method and both repositories use the same transaction manager, the operations share the same Reactor Context and transactional resource. `zip()` subscribes to both sources concurrently, so you should not use this approach to issue multiple parallel queries on the same session/transaction.

If you need to stay in the same transaction, serialize them:

```java
@Transactional
public Mono<CustomerAccountView> loadConsistently(
        String customerId,
        String accountId) {

    return customerRepository.findById(customerId)
        .flatMap(customer ->
            accountRepository.findById(accountId)
                .map(account ->
                    new CustomerAccountView(customer, account)
                )
        );
}
```

Here, the account query starts only after the customer query emits a result. Both operations remain in the same transaction.

## 10. Manual sessions must be created within the reactive lifecycle

When using the Neo4j Java Driver directly, do not create a `ReactiveSession` and store it in a singleton service field to be shared across multiple requests.

A session should be created and closed per subscription. Reactor provides the `usingWhen` pattern to manage asynchronous resources created by the Driver:

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.reactivestreams.ReactiveSession;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux.usingWhen(
    Mono.fromSupplier(() -> driver.session(ReactiveSession.class)),
    session -> runWork(session),
    session -> Mono.from(session.close()),
    (session, error) -> Mono.from(session.close()),
    session -> Mono.from(session.close())
);
```

The example above illustrates the lifecycle:

1. Create the session when the publisher is subscribed to.
2. Run reactive work on that session.
3. Close the session upon successful completion.
4. Close the session on error or cancellation.

If multiple tasks need to run concurrently, each branch must have its own session. Do not pass the same `session` variable into multiple inner publishers of `flatMap`.

With SDN repositories, you typically do not need to manage sessions manually. Let `ReactiveNeo4jTransactionManager` and SDN abstractions manage this lifecycle.

## 11. Backpressure does not mean limiting concurrent queries

Backpressure controls the rate at which a publisher emits data and a subscriber requests data. It prevents a producer from pushing data faster than a consumer can process it.

However, backpressure does not automatically ensure that only one query is running on a session. For example:

- `limitRate()` adjusts the number of items requested from upstream.
- `flatMap(..., concurrency)` limits how many inner publishers are subscribed to concurrently.
- `concatMap()` serializes subscriptions to inner publishers.

If the requirement is not to run database operations concurrently on the same transaction, use `concatMap()`. Do not rely on `limitRate()` as a substitute for concurrency control.

## 12. Testing concurrency limits

Tests should verify both scenarios:

- Multiple operations within the same transaction execute sequentially and roll back together when one fails.
- Multiple independent tasks receive separate transactions and concurrency does not exceed the configured limit.

Use `StepVerifier` to subscribe and check reactive outcomes. For integration tests, use a dedicated Neo4j test database, not a shared development database.

Example verifying a sequential pipeline:

```java
StepVerifier.create(
        personBatchService.activatePeople(List.of("p-1", "p-2"))
    )
    .verifyComplete();
```

This example verifies that the publisher completes. To verify atomicity, add assertions that re-read data after intentionally making one item emit an error and verify that changes in the transaction rolled back.

For concurrent execution, check the number of active independent transactions/sessions using appropriate test instrumentation or logs. Do not just measure elapsed time; a fast test does not prove that publishers used separate resources.

## 13. Common pitfalls

| Pitfall | Consequence | Resolution |
| --- | --- | --- |
| Using `flatMap` for multiple queries in one transaction | Multiple branches share the same session/transaction concurrently | Use `concatMap` |
| Thinking `flatMapSequential` serializes execution | Inner publishers can still run concurrently | Use `concatMap` if serialization is required |
| Using `Mono.zip()` for multiple queries in one transaction | Sources are subscribed concurrently in the same context | Chain queries sequentially or separate transactions |
| Calling `publishOn()` to create a new transaction | Thread changes but Reactor Context still carries the current transaction | Create independent transactions/sessions |
| Calling `subscribe()` inside a transactional service | Creates a subscription detached from the original pipeline | Return the publisher to the caller |
| Holding a ReactiveSession in a singleton | Multiple requests can access the same session | Create sessions per subscription and close with `usingWhen` |
| Opening multiple transactions on one session | Violates the one-active-transaction-per-session limit | Use a separate session for each concurrent transaction |
| Placing `@Transactional` on a coordinator meant to run independently | Branches may join the outer transaction | Remove the outer transaction or design propagation intentionally |
| Using self-invocation for transactional methods | Call bypasses the Spring proxy | Move the writer into a separate bean |
| Setting concurrency too high | Increases pressure on the pool and database | Choose an appropriate limit and monitor load |
| Splitting transactions while still expecting batch-wide atomicity | Some branches may commit before another branch fails | Keep a single sequential transaction or design compensation |

## 14. Self-check questions

1. Why can `Driver` be shared while `ReactiveSession` should not be shared across multiple concurrent branches?
2. How many active transactions can a session have at the same time?
3. Are Spring's reactive transactions stored in ThreadLocal or Reactor Context?
4. Why does `publishOn()` not create a new transaction or session?
5. How does `concatMap()` differ from `flatMap()` in how it subscribes to inner publishers?
6. Why does `flatMapSequential()` not guarantee that queries execute sequentially?
7. When should you use a single transaction with `concatMap()`?
8. When should you use multiple independent transactions/sessions with bounded `flatMap()`?
9. Why is `@Transactional` omitted from the coordinator in the concurrent example?
10. How does backpressure differ from concurrency control?
11. When managing ReactiveSession manually, why should you create and close the session with `usingWhen()`?
12. If one branch among multiple independent transactions fails, what happens to branches that have already committed?

## References

- [Neo4j Java Driver – Reactive API](https://neo4j.com/docs/java-manual/current/reactive/)
- [Neo4j Java Driver – Transactions](https://neo4j.com/docs/java-manual/current/transactions/)
- [ReactiveSession API – Neo4j Java Driver](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/reactivestreams/ReactiveSession.html)
- [Spring Framework – Reactive Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-decl-explained.html)
- [Spring Data Neo4j – ReactiveNeo4jTransactionManager API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/ReactiveNeo4jTransactionManager.html)

## Conclusion

The reactive API allows multiple publishers to run concurrently, yet a Neo4j session can only have one active transaction at a time and a session is not a resource to be shared across parallel database flows. In SDN, repository operations sharing the same Reactor Context participate in the current reactive transaction; switching schedulers does not create a new transaction.

When multiple operations must commit or roll back together, keep them in a single transaction and use `concatMap()` or chain dependent steps in order. When tasks can succeed independently, give each branch its own transaction/session and use `flatMap()` with an explicit concurrency limit. Do not use `flatMapSequential()`, `Mono.zip()`, or `publishOn()` as a substitute for separating transactions. Designing proper resource boundaries lets reactive pipelines take advantage of concurrency while preserving consistency and error control.
