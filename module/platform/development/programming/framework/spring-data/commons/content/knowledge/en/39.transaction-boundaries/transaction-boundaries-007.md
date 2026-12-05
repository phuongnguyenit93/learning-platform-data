# Reactive Transactions Rely on Context Rather Than Thread-Bound Assumptions

A reactive chain may start processing on an HTTP server thread, continue on a driver thread, and run data transformation steps on another scheduler. Conversely, a single thread can serve multiple different requests. Therefore, a thread name is not enough to determine whether data operations belong to the same transaction.

In the **Transaction Boundaries** chapter of the **SPRING_DATA_COMMONS** module, this lesson focuses on maintaining a reactive unit of work via execution context and pipeline structure. Repository and CRUD abstractions help describe data operations; transaction coordination also depends on the transaction manager, store module, driver, and how publishers are chained together.

## 1. Changing How Transaction Scope Is Identified

### 1.1. Imperative Models Typically Bind Resources to Threads

With Spring's imperative transactions, `PlatformTransactionManager` usually manages resources bound to the executing thread. Within that scope, compatible data access components can look up the current transactional resource.

This model does not mean that manually spawning a new thread carries over the old thread's transaction.

### 1.2. Reactive Models Attach State to the Subscriber Context

With `ReactiveTransactionManager`, Spring uses **Reactor Context** to maintain transaction state instead of relying on thread-local attributes. Participating operations must execute within a pipeline carrying the appropriate transaction context. This is the core difference described in [Spring's declarative transaction mechanism](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-decl-explained.html).

They can be contrasted as follows:

| Question | Typical imperative transaction | Reactive transaction |
| --- | --- | --- |
| Management abstraction | `PlatformTransactionManager` | `ReactiveTransactionManager` |
| Where state is bound | Typically the current thread | Reactor Context of the subscriber chain |
| Scope to trace | Synchronous calls across the transactional boundary | The pipeline actually subscribed and executed |
| Is being on the same thread proof of the same transaction? | Still must check resources and configuration | No |
| Does switching threads create a new transaction? | No; nor does the current transaction automatically propagate to the new thread | No; switching schedulers in a standard Reactor pipeline does not detach context |

From this come two practical principles:

- Do not conclude "same transaction" merely because two log lines show the same thread name.
- Do not conclude "lost transaction" merely because two steps of a pipeline show different thread names.

You must inspect the transactional boundary, subscription, context, and actual data access resources.

## 2. Separating Pipeline Assembly from Execution

Consider the call:

```java
Mono<Reservation> result = reservationService.reserve(command);
```

With typical lazy data pipelines, this call primarily constructs and returns a description of work. It does not mean update statements have executed and the transaction has committed.

```text
Assemble pipeline
        |
        v
Return Mono or Flux
        |
        v
A subscriber subscribes to execute
        |
        v
Establish or join reactive transaction
        |
        v
Execute data operations within that scope
        |
        v
Complete, error, or cancel -> handle transaction termination accordingly
```

In a WebFlux application, the web infrastructure typically handles the final subscription to the returned publisher. The service layer should return the pipeline to the caller instead of calling `subscribe()` itself to trigger work and returning another success value.

### 2.1. `Mono.defer` Defers Work Creation per Subscription

```java
Mono<Reservation> work = Mono.defer(() -> {
    // Create objects and processing steps for this subscription.
    return buildReservationPipeline();
});
```

`buildReservationPipeline()` here represents a function returning the business pipeline, not an internal call that subscribes on its own.

`defer` is useful when work creation must happen at execution time or when each subscription needs fresh mutable objects. It does not start a transaction on its own; an appropriate transactional boundary is still required.

### 2.2. One Publisher Variable Does Not Mean One Execution

If a publisher is cold and performs data writes, subscribing twice can execute the business operation twice. Each execution may have its own transaction scope if it does not join an enclosing transaction.

Therefore, do not subscribe once "just to log" and then return that publisher for WebFlux to subscribe to again. For operations that must prevent duplicates, an idempotency strategy or corresponding business constraint is required; transactions do not automatically recognize separate subscriptions as the same request.

## 3. Understanding Reactor Context Well Enough to Keep the Right Scope

Reactor Context is contextual data attached to a subscriber. It is not a global variable, not a shared field on a service, and not a `ThreadLocal` manually copied by the application.

Context is immutable: an update operation produces a new context. `contextWrite` supplies context to the corresponding upstream portion at subscription time; `deferContextual` reads the context at execution time. You can review the context propagation model in the [Reactor Context documentation](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html).

The following example uses only request metadata to observe that principle:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<String> requestId = Mono.just("start")
        .publishOn(Schedulers.parallel())
        .flatMap(ignored -> Mono.deferContextual(context -> {
            String id = context.get("requestId");
            return Mono.just(id);
        }))
        .contextWrite(context -> context.put("requestId", "req-42"));
```

In this pipeline, the step after `publishOn` can still read the subscription's metadata. However, the `requestId` key is purely illustrative metadata; putting a string named `transactionId` into the context does not create a database transaction.

Actual transaction state is coordinated and managed by Spring and the data access components. Applications should not manually construct, modify, or copy internal keys to simulate transaction propagation.

Also avoid replacing the entire context with an empty context just to add custom metadata, as doing so can strip information needed by other libraries. When adding application data, preserve the existing context and use keys that avoid collisions.

## 4. Choosing a Transaction Manager Matching the Store and API

A method returning `Mono` does not prove that everything inside uses reactive data access.

For example, wrapping a blocking JPA call in `Mono.fromCallable` does not turn JPA into a reactive repository. `JpaTransactionManager` does not automatically become a transaction manager for R2DBC just because a return value is wrapped in `Mono`.

| Execution component | Transaction management direction to evaluate |
| --- | --- |
| Blocking JPA or JDBC | Imperative transaction with an appropriate manager |
| Spring Data R2DBC | Reactive transaction with a manager managing the right `ConnectionFactory` |
| Reactive MongoDB | Reactive transaction manager for MongoDB with a transaction-capable deployment |
| HTTP or email API | Does not automatically join the repository's local transaction |
| Another store with reactive repositories | Check that store's own transaction capabilities and integration |

Spring Data Commons provides shared abstractions; it does not promise that every store has the same isolation level, transaction scope, or multi-record transaction support.

### 4.1. Illustrative Configuration with R2DBC

The following sections assume:

1. The application uses Spring Data R2DBC and an appropriate R2DBC driver.
2. The database supports the required transactional operations.
3. Repositories in the example share a consistently managed `ConnectionFactory`.
4. Entities, schema, and repository scanning are already configured.

A minimal conceptual transaction configuration:

```java
import io.r2dbc.spi.ConnectionFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.r2dbc.connection.R2dbcTransactionManager;
import org.springframework.transaction.ReactiveTransactionManager;
import org.springframework.transaction.reactive.TransactionalOperator;

@Configuration
public class ReactiveTransactionConfiguration {

    @Bean("reactiveTransactionManager")
    ReactiveTransactionManager reactiveTransactionManager(
            ConnectionFactory connectionFactory) {
        return new R2dbcTransactionManager(connectionFactory);
    }

    @Bean
    TransactionalOperator transactionalOperator(
            @Qualifier("reactiveTransactionManager")
            ReactiveTransactionManager transactionManager) {
        return TransactionalOperator.create(transactionManager);
    }
}
```

This snippet assumes the application has only one suitable `ConnectionFactory` to inject here. If multiple factories exist, specify the exact factory and manager for each repository group; do not choose based on what database name the developer has in mind.

If the environment already auto-configures a corresponding manager, use or customize the existing configuration instead of creating unintended duplicate beans.

With R2DBC, connection acquisition must go through transaction-capable infrastructure. Manually obtaining an independent connection via low-level APIs and using it directly can bypass the resource managed by Spring. See also [R2DBC connection control and transactions](https://docs.spring.io/spring-framework/reference/data-access/r2dbc.html#r2dbc-connection).

## 5. Keeping the Entire Unit of Work in One Pipeline

Suppose the stock reservation operation needs to:

1. Read the product's inventory.
2. Check and decrement available stock.
3. Save the updated inventory.
4. Create the reservation record.

Desired invariant: if creating the reservation fails, do not leave behind only the stock decrement from that same execution.

Two illustrative repositories:

```java
import org.springframework.data.repository.reactive.ReactiveCrudRepository;

public interface InventoryRepository
        extends ReactiveCrudRepository<Inventory, Long> {
}
```

```java
import org.springframework.data.repository.reactive.ReactiveCrudRepository;

public interface ReservationRepository
        extends ReactiveCrudRepository<Reservation, Long> {
}
```

Assumed domain:

- `Inventory.reserve(quantity)` checks for positive quantity, rejects if stock is insufficient, and updates the inventory object.
- `Inventory.getId()` returns the product ID in this simple example.
- `Reservation.pending(productId, quantity)` creates a new entity with a new-entity detection strategy suited to R2DBC mapping.
- Entities and schema are mapped to the same database.

Service using `TransactionalOperator`:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

@Service
public class ReservationService {

    private final InventoryRepository inventory;
    private final ReservationRepository reservations;
    private final TransactionalOperator transactions;

    public ReservationService(
            InventoryRepository inventory,
            ReservationRepository reservations,
            TransactionalOperator transactions) {
        this.inventory = inventory;
        this.reservations = reservations;
        this.transactions = transactions;
    }

    public Mono<Reservation> reserve(ReserveCommand command) {
        return reservationWork(command)
                .as(transactions::transactional);
    }

    private Mono<Reservation> reservationWork(ReserveCommand command) {
        return Mono.defer(() -> {
            if (command.quantity() <= 0) {
                return Mono.error(new IllegalArgumentException(
                        "Reservation quantity must be positive"));
            }

            return inventory.findById(command.productId())
                    .switchIfEmpty(Mono.error(
                            new IllegalArgumentException(
                                    "Inventory not found")))
                    .flatMap(item -> {
                        item.reserve(command.quantity());
                        return inventory.save(item);
                    })
                    .flatMap(savedInventory -> reservations.save(
                            Reservation.pending(
                                    savedInventory.getId(),
                                    command.quantity())));
        });
    }

    public record ReserveCommand(long productId, int quantity) {
    }
}
```

Entity classes are not fully implemented here; the code focuses on the relationship between repositories, pipeline, and transaction boundary.

Key points to read accurately:

- `reservationWork` returns lazy work per subscription.
- `flatMap` chains each operation's publisher into the same processing flow.
- `.as(transactions::transactional)` encloses the upstream read, validation, and writes.
- The service does not call `subscribe()` or `block()`.
- Errors are not converted into success results inside the transactionally wrapped work.

`TransactionalOperator` is the programmatic API provided by Spring for reactive transactions; see [using the operator](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html#tx-prog-operator).

### 5.1. Atomicity Does Not Replace Concurrency Control

Two requests can still read the same stale stock if there is no concurrency control mechanism. For example, add optimistic locking via R2DBC-supported versioning, conditional updates, or a strategy fitting the database.

Assuming optimistic locking is used, an update conflict must fail the unit of work and roll back related changes. If retrying, re-read and re-check in a new execution; do not reuse a stock-decrement decision computed from stale data.

Context helps coordinate transaction scope; it does not automatically create locks or raise isolation for every query.

## 6. Using `@Transactional` in the Reactive Model

You can choose the annotation to express the boundary instead of wrapping with `TransactionalOperator` in the `reserve` method above:

```java
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Mono;

@Transactional(transactionManager = "reactiveTransactionManager")
public Mono<Reservation> reserve(ReserveCommand command) {
    return reservationWork(command);
}
```

This is an **alternative** for the public method of the same name in the example, reusing the `reservationWork` helper; do not add two methods with the same signature to the same class.

Important conditions:

- The call must be handled by Spring's transaction infrastructure, typically through a Spring AOP proxy.
- The selected transaction manager must support the pipeline's reactive model.
- The method returns a publisher containing all the work to coordinate.
- Data operations must use components capable of participating in that transaction.

In standard proxy mode, calling an annotated method via `this.reserve(...)` does not pass through the proxy. Manually instantiating the service with `new` also does not receive Spring's transaction handling.

Do not put the annotation on a `void` method, call subscribe internally, and expect the reactive manager to keep the transaction alive for the detached work.

When choosing between the annotation and the operator, favor whichever lets readers clearly see the boundary and uses the right manager. Do not wrap multiple layers of transactions merely thinking each layer makes the guarantee stronger.

## 7. Ways Work Accidentally Gets Detached from the Transaction

### 7.1. Calling `subscribe()` Inside the Service

```java
public Mono<Reservation> reserveIncorrectly(ReserveCommand command) {
    inventory.findById(command.productId())
            .flatMap(item -> inventory.save(item))
            .subscribe();

    return reservations.save(
            Reservation.pending(command.productId(), command.quantity()))
            .as(transactions::transactional);
}
```

This snippet only illustrates a structural bug, not a proper implementation of reservation rules. The manually subscribed branch is not by default part of the subscription enclosed by the transaction operator. It also introduces a race condition: the caller may receive the created reservation before the other branch completes.

The fix is chaining the steps with operators and returning a single pipeline as in the main example. Even manually passing a context to the manual subscription does not solve coordinating completion, rollback, and cancellation across two independent subscriptions.

### 7.2. Creating a Publisher in `doOnNext` and Ignoring It

```java
return inventory.findById(productId)
        .doOnNext(item -> inventory.save(item));
```

`save(item)` returns a publisher, yet the snippet above does not wire that publisher into the pipeline. With lazy operations, the write may never run. `doOnNext` is suited for observing short synchronous side effects such as logging; it does not replace `flatMap` for asynchronous operations that must be awaited and coordinated.

```java
return inventory.findById(productId)
        .flatMap(inventory::save);
```

Having an outer transaction cannot fix an operation that was never connected into the executed work.

### 7.3. Calling `block()` to Fetch Intermediate Results

```java
Inventory item = inventory.findById(productId).block();
```

`block()` introduces synchronous waiting and creates a subscription to obtain the result. In a reactive service, this can detach the read from the intended transaction chain, block a thread, and even be forbidden on certain non-blocking threads.

Express subsequent steps using `flatMap`, `then`, or an appropriate operator. Do not treat `block()` as a way to bring Reactor Context back into an imperative transaction.

### 7.4. Moving JPA to Another Scheduler and Expecting R2DBC Participation

```java
Mono.fromCallable(() -> jpaRepository.save(entity))
        .subscribeOn(Schedulers.boundedElastic());
```

This may be used as part of a strategy to isolate blocking calls, but it does not turn `jpaRepository` into an R2DBC repository and does not make the JPA call join an R2DBC transaction in Reactor Context.

If the application must coordinate two access models, define separate resource boundaries and consistency mechanisms. Changing schedulers only controls where part of the work executes; it does not create an atomic cross-resource transaction.

## 8. Operator Placement Determines Which Work Is Enclosed

Consider the following two pipelines. `writeA`, `writeB`, and `writeC` represent lazy data-writing publishers.

```java
writeA.then(writeB)
        .as(transactions::transactional)
        .then(writeC);
```

If there is no outer transaction, the boundary indicated here encloses A and B; do not treat C as also inside that boundary just because C is written in the same Java expression.

If all three operations must belong to the same unit of work:

```java
writeA.then(writeB)
        .then(writeC)
        .as(transactions::transactional);
```

Besides operator placement, also consider propagation and any transaction already present outside. The same syntax does not mean every call context creates a new physical transaction.

### 8.1. Chaining Sequentially When Business Dependencies Exist

If B depends on A succeeding, use `flatMap` to receive the value or `then` to wait for completion before proceeding.

Do not pick `zip` merely to write update calls concisely. Sources may be subscribed concurrently; an empty completion from one source can also complete the combination without producing the combined result the author expected. In particular, `Mono<Void>` emits no value for `zip` to assemble a normal tuple result.

A shared transaction context also does not guarantee the driver allows running multiple statements concurrently on the same connection. For a group of updates that must run sequentially, `concatMap` usually expresses intent more clearly than `flatMap` with concurrency.

## 9. Handling Errors and Cancellation Within the Right Scope

### 9.1. Do Not Convert Errors Into Completion Too Early

```java
writeA.then(writeB)
        .onErrorResume(error -> Mono.empty())
        .as(transactions::transactional);
```

Here, the inner work can mask the error before the transaction operator observes it. If the resource has not been marked rollback-only, normal completion may allow changes before the error to commit.

If the entire job must be canceled, let the error cross the transaction boundary per the corresponding rollback mechanism, and only then map the error into a response for the caller at an outer layer:

```java
writeA.then(writeB)
        .as(transactions::transactional)
        .onErrorResume(error -> mapToFailureResponse(error));
```

`mapToFailureResponse` in the example is a function returning a publisher of the matching type, expressing a failure outcome to the outer layer. It must not falsely report business success. With annotations, also examine the declared rollback rules for the exception type rather than assuming every error type follows the same rule.

### 9.2. Subscription Cancellation Is Not Equivalent to Commit

A subscriber can cancel when the client disconnects, on timeout, or when a downstream operator only takes part of the data. Spring notes that since version 5.3, cancellation within `TransactionalOperator` triggers rollback. Operators such as `take`, `next`, or `timeout` must therefore be evaluated together with transaction boundaries. See [cancel signals in reactive transactions](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html#tx-prog-operator-cancel).

For example:

```java
Flux<Reservation> transactionalResults = allWork
        .as(transactions::transactional);

Mono<Reservation> first = transactionalResults.next();
```

If `next()` receives the first element and cancels upstream before all work finishes, do not infer the transaction committed just because one element was observed.

With multi-element publishers, `onNext` of one result is not proof that the entire transaction has completed. You must observe completion of the transaction scope and errors that may appear in the final stage.

### 9.3. Retries Must Re-Run the Entire Appropriate Unit of Work

When retrying transient errors, consider where the retry sits relative to the transaction boundary. For an operation without an outer transaction, retrying a transaction-wrapped publisher can start a fresh execution after the previous one failed.

Do not mechanically place a retry in the middle of an already-failed transaction and continue using stale state. Bound the retry count, filter retryable errors, and reconstruct the read, validation, and write work using an appropriate lazy structure.

Retries also do not eliminate ambiguity when a client loses connection after the server may have committed. That also requires request identification, idempotency, and business state reconciliation.

## 10. Observing the Right Signals When Investigating Bugs

| Symptom | Hypothesis to check | Evidence to look for |
| --- | --- | --- |
| No data is written | Publisher was never subscribed or operation was bypassed | Returned pipeline, `doOnNext` usage, final subscription |
| Only part of the work rolls back | Separate branch, operator placed at wrong scope, or different resource | Pipeline structure, actual manager, and factory |
| Logs change thread names | Scheduler or driver callbacks | Context and subscription boundary; do not conclude from thread names alone |
| Service returns success yet write errors appear later | Manual subscribe or detached task | `subscribe` calls, callbacks, and asynchronous error logs |
| Taking only the first result triggers rollback | Downstream cancels transactional source | `next`, `take`, timeouts, and terminal signals |
| Returns `Mono` yet still blocks threads | Blocking API used underneath | Actual repository type and driver |
| Two requests still contend over stock | Missing appropriate concurrency mechanism | Versioning, conditional updates, isolation, and data constraints |

You can put a correlation ID in Context to link logs of a request across steps. However, having the same correlation ID only indicates an application-defined tracing relationship; it does not prove two operations share the same transaction or connection.

Derived queries, projections, pagination, sorting, and auditing must also be evaluated under the same principle: they are store access or metadata handling capabilities, not mechanisms that automatically propagate transactions across independent subscriptions.

## 11. Practice Scenarios for Reading Boundaries

Suppose the inventory repository and reservation repository share one R2DBC resource. Explain the expected outcome of the following changes on the main example:

1. Saving the reservation fails after saving inventory: both changes from that execution must roll back if in the same transaction and the error triggers rollback.
2. Adding `publishOn` to a standard Reactor pipeline: do not conclude the transaction is lost just because the thread changed; still inspect the entire scope.
3. Replacing `flatMap(reservations::save)` with `doOnNext` that creates a publisher without using it: the write operation is no longer coordinated as before.
4. Subscribing to a data-writing publisher twice: risks running the business operation twice and requires evaluating idempotency.
5. Moving one repository to another store: a shared context does not automatically create a distributed transaction.
6. Adding `next()` after a transactional `Flux`: consider upstream cancellation and rollback instead of only checking the received item.

The mental model to maintain when reading code is: **what work is returned, which subscription executes it, what transaction context is provided, and which resources actually participate**. Thread names are an observational clue; pipeline structure and transaction infrastructure are what define a reactive transaction's coordination scope.
