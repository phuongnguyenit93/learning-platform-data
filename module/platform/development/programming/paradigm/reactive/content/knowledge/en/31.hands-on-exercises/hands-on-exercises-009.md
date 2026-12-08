# Executing Reactive Data Transactions and Testing Error Paths

In Reactive Programming, a data operation is typically represented by a publisher rather than returning a synchronous result. `Mono` describes an asynchronous outcome that may complete, emit an error, or complete empty; `Flux` describes a sequence of multiple elements. A subscriber subscribes to receive signals from a `Publisher`, while backpressure throttles the number of requested elements when processing large data streams.

This exercise applies those concepts to a money transfer between two accounts. We use Spring Data R2DBC for non-blocking database access, `TransactionalOperator` to define reactive transaction boundaries, and Reactor Test with `StepVerifier` to verify both success and failure paths. The focus is ensuring both updates either succeed together or roll back together.

## Expected Outcomes

After completing this exercise, you will be able to:

- Model a data write operation as a `Mono` chain that executes only when the publisher is subscribed.
- Sequence write statements in order using `then`, so the second write runs only after the first completes.
- Use `TransactionalOperator` with a reactive transaction manager to commit on completion and roll back on error.
- Distinguish business errors such as missing accounts or insufficient funds from infrastructure errors.
- Write `StepVerifier` tests to verify both the outcome and database state after a failed transaction.
- Recognize how error-handling operator placement can change commit or rollback outcomes.

## Context and Business Rules

A money transfer consists of two updates:

1. Deduct the transfer amount from the source account.
2. Add that same amount to the destination account.

A transfer is valid only when both accounts exist, the two accounts are distinct, the amount is greater than 0, and the source account has sufficient balance. If the credit step fails after the debit step succeeds, the source account's balance must be restored. Data must never end up in a state where money was deducted but not credited.

We use the following PostgreSQL table:

```sql
CREATE TABLE account (
    id UUID PRIMARY KEY,
    owner_name VARCHAR(120) NOT NULL,
    balance NUMERIC(19, 2) NOT NULL CHECK (balance >= 0)
);
```

The `CHECK` constraint enforces the non-negative balance rule directly in the database. The debit statement also checks the balance in its `WHERE` clause; this performs the balance check and update atomically in a single SQL statement, avoiding reading a balance and overwriting it with a value computed from stale data.

The exercise assumes the application uses Java 17 or later, Spring Boot WebFlux, Spring Data R2DBC, the R2DBC PostgreSQL driver, and Reactor. Testing requires `reactor-test` and a dedicated PostgreSQL instance for tests, such as PostgreSQL running via Testcontainers. Library versions should follow your project's Spring Boot dependency management.

## Setting Up the Reactive Transaction Boundary

Spring Boot can auto-configure `ConnectionFactory` and the reactive transaction manager once the R2DBC driver is declared. We create `TransactionalOperator` from that manager:

```java
@Configuration
class ReactiveTransactionConfig {

    @Bean
    TransactionalOperator transactionalOperator(
            ReactiveTransactionManager transactionManager) {
        return TransactionalOperator.create(transactionManager);
    }
}
```

Ensure the bean is created from the `ReactiveTransactionManager` meant for R2DBC. A synchronous JDBC transaction manager cannot manage R2DBC operations within the same reactive transaction.

A reactive transaction is attached to the Reactor Context during subscription. Consequently, R2DBC operations in the same publisher chain can participate in the same transaction even though they do not necessarily execute on the same thread. Do not call `block()` inside a service to wait for results: doing so breaks the non-blocking flow and can cause deadlocks or starve request-handling threads.

## Implementing the Transfer Service

The code below uses `DatabaseClient` to show each SQL statement and updated row count explicitly. The business exceptions used in the example are `AccountNotFoundException` and `InsufficientFundsException`; define them as subclasses of `RuntimeException` in your project.

```java
@Service
class TransferService {

    private final DatabaseClient databaseClient;
    private final TransactionalOperator transactionalOperator;

    TransferService(
            DatabaseClient databaseClient,
            TransactionalOperator transactionalOperator) {
        this.databaseClient = databaseClient;
        this.transactionalOperator = transactionalOperator;
    }

    public Mono<Void> transfer(
            UUID sourceId,
            UUID destinationId,
            BigDecimal amount) {

        return Mono.defer(() -> {
            if (sourceId == null
                    || destinationId == null
                    || amount == null
                    || amount.signum() <= 0
                    || sourceId.equals(destinationId)) {
                return Mono.<Void>error(
                        new IllegalArgumentException(
                                "Invalid transfer request"));
            }

            return debit(sourceId, amount)
                    .then(credit(destinationId, amount));
        }).as(transactionalOperator::transactional);
    }

    private Mono<Void> debit(UUID accountId, BigDecimal amount) {
        return databaseClient.sql("""
                UPDATE account
                SET balance = balance - :amount
                WHERE id = :id AND balance >= :amount
                """)
                .bind("amount", amount)
                .bind("id", accountId)
                .fetch()
                .rowsUpdated()
                .flatMap(updated -> {
                    if (updated == 1L) {
                        return Mono.<Void>empty();
                    }

                    return accountExists(accountId)
                            .flatMap(exists -> exists
                                    ? Mono.<Void>error(
                                            new InsufficientFundsException(
                                                    accountId))
                                    : Mono.<Void>error(
                                            new AccountNotFoundException(
                                                    accountId)));
                });
    }

    private Mono<Void> credit(UUID accountId, BigDecimal amount) {
        return databaseClient.sql("""
                UPDATE account
                SET balance = balance + :amount
                WHERE id = :id
                """)
                .bind("amount", amount)
                .bind("id", accountId)
                .fetch()
                .rowsUpdated()
                .flatMap(updated -> updated == 1L
                        ? Mono.<Void>empty()
                        : Mono.<Void>error(
                                new AccountNotFoundException(accountId)));
    }

    private Mono<Boolean> accountExists(UUID accountId) {
        return databaseClient.sql("""
                SELECT EXISTS (
                    SELECT 1 FROM account WHERE id = :id
                ) AS present
                """)
                .bind("id", accountId)
                .map((row, metadata) ->
                        Boolean.TRUE.equals(
                                row.get("present", Boolean.class)))
                .one();
    }
}
```

Several points in this implementation are worth noting:

- `Mono.defer` defers input validation and operation chain assembly until subscription. Data operations therefore do not execute at method invocation time.
- `debit(...).then(credit(...))` preserves ordering. If `debit` emits an error, `credit` is never subscribed.
- `rowsUpdated()` reports how many rows the statement modified. If the debit statement updates 0 rows, querying `accountExists` distinguishes a missing account from insufficient balance.
- `credit` also checks the updated row count. If the destination account does not exist, it emits `AccountNotFoundException`.
- `as(transactionalOperator::transactional)` places the entire write chain inside one transaction. When the chain completes normally, the transaction commits. When an inner publisher emits an error, the transaction rolls back and the error propagates to the subscriber.

Using `Mono<Void>` fits because the transfer only needs to report completion or error; it does not emit an intermediate result object. If the API must return a receipt, you can build a result publisher after the writes complete, while keeping that publisher inside the appropriate transaction boundary.

## Testing Both Outcomes and Database State

A test that only asserts the publisher emits an error is insufficient. We must inspect the data after the failure to prove rollback actually happened. Run integration tests against a real PostgreSQL instance or PostgreSQL Testcontainers; mocking `DatabaseClient` cannot prove database transaction behavior.

The example below assumes the test context provides `TransferService` and `DatabaseClient`, and that the schema above has already been created. Each test seeds the source account with 100.00 and the destination account with 50.00.

```java
@SpringBootTest
class TransferServiceIntegrationTest {

    private static final UUID SOURCE =
            UUID.fromString("00000000-0000-0000-0000-000000000001");
    private static final UUID DESTINATION =
            UUID.fromString("00000000-0000-0000-0000-000000000002");
    private static final UUID MISSING =
            UUID.fromString("00000000-0000-0000-0000-000000000099");

    @Autowired
    TransferService transferService;

    @Autowired
    DatabaseClient databaseClient;

    @BeforeEach
    void seedAccounts() {
        databaseClient.sql("DELETE FROM account")
                .fetch()
                .rowsUpdated()
                .then(insertAccount(SOURCE, "Source", "100.00"))
                .then(insertAccount(DESTINATION, "Destination", "50.00"))
                .block();
    }

    private Mono<Long> insertAccount(
            UUID id, String owner, String balance) {
        return databaseClient.sql("""
                INSERT INTO account (id, owner_name, balance)
                VALUES (:id, :owner, :balance)
                """)
                .bind("id", id)
                .bind("owner", owner)
                .bind("balance", new BigDecimal(balance))
                .fetch()
                .rowsUpdated();
    }

    private Mono<BigDecimal> balance(UUID accountId) {
        return databaseClient.sql("""
                SELECT balance FROM account WHERE id = :id
                """)
                .bind("id", accountId)
                .map((row, metadata) ->
                        row.get("balance", BigDecimal.class))
                .one();
    }

    @Test
    void commitsBothAccountUpdates() {
        StepVerifier.create(
                        transferService.transfer(
                                SOURCE,
                                DESTINATION,
                                new BigDecimal("30.00")))
                .verifyComplete();

        StepVerifier.create(balance(SOURCE))
                .assertNext(value ->
                        assertThat(value)
                                .isEqualByComparingTo("70.00"))
                .verifyComplete();

        StepVerifier.create(balance(DESTINATION))
                .assertNext(value ->
                        assertThat(value)
                                .isEqualByComparingTo("80.00"))
                .verifyComplete();
    }

    @Test
    void rollsBackDebitWhenDestinationDoesNotExist() {
        StepVerifier.create(
                        transferService.transfer(
                                SOURCE,
                                MISSING,
                                new BigDecimal("30.00")))
                .expectError(AccountNotFoundException.class)
                .verify();

        StepVerifier.create(balance(SOURCE))
                .assertNext(value ->
                        assertThat(value)
                                .isEqualByComparingTo("100.00"))
                .verifyComplete();
    }

    @Test
    void keepsBothBalancesWhenSourceHasInsufficientFunds() {
        StepVerifier.create(
                        transferService.transfer(
                                SOURCE,
                                DESTINATION,
                                new BigDecimal("150.00")))
                .expectError(InsufficientFundsException.class)
                .verify();

        StepVerifier.create(balance(SOURCE))
                .assertNext(value ->
                        assertThat(value)
                                .isEqualByComparingTo("100.00"))
                .verifyComplete();

        StepVerifier.create(balance(DESTINATION))
                .assertNext(value ->
                        assertThat(value)
                                .isEqualByComparingTo("50.00"))
                .verifyComplete();
    }
}
```

In this example, `block()` appears only in the test's data-seeding step, at the boundary between synchronous test setup and the publisher. Do not introduce that call into `TransferService` or controllers. If you want the entire setup to be reactive as well, return `Mono<Void>` from the fixture and trigger it with `StepVerifier`.

The three tests verify three distinct outcomes:

| Scenario | Publisher outcome | Source balance | Destination balance |
|---|---|---|---|
| Successful transfer of 30.00 | Completes | 70.00 | 80.00 |
| Destination account does not exist | `AccountNotFoundException` | 100.00 after rollback | No account |
| Source has 100.00 but transfers 150.00 | `InsufficientFundsException` | 100.00 | 50.00 |

The missing-destination-account test is especially important: the debit statement had a chance to execute successfully before the credit statement emitted an error. The source balance remaining 100.00 proves both updates belonged to the same transaction and rollback reverted the first step.

## Testing Error Paths and Error-Handling Placement

Reactive Streams propagates errors as terminal signals. When a publisher emits `onError`, downstream operators can observe the error, transform it into another outcome, or resume with an alternative publisher. That directly affects the transaction.

The following example carries a risk:

```java
return debit(sourceId, amount)
        .then(credit(destinationId, amount))
        .onErrorResume(error -> Mono.empty())
        .as(transactionalOperator::transactional);
```

If `credit` fails, `onErrorResume` converts the error into normal completion before the publisher reaches `TransactionalOperator`. The transaction operator sees a chain completing normally and can commit the debit portion. That is a severe logic bug even though the subscriber receives no exception.

If you need to map errors into a response at the calling layer, place recovery outside the transaction boundary:

```java
return transferService.transfer(sourceId, destinationId, amount)
        .thenReturn(TransferResult.success())
        .onErrorResume(
                InsufficientFundsException.class,
                error -> Mono.just(TransferResult.rejected(
                        "Insufficient funds")));
```

In this case, the transactional publisher emits an error and rolls back first; only then does the calling layer map the business error to a response result. Do not use `onErrorResume` to swallow errors inside a write chain if normal completion could cause the transaction to commit partial data.

Common operators have distinct roles:

| Operator | Role in this exercise |
|---|---|
| `then(next)` | Runs the next publisher after the previous one completes normally; errors halt the chain. |
| `onErrorResume` | Replaces a failing publisher with another publisher; its placement determines whether the transaction still sees the error. |
| `doOnError` | Observes or logs errors; does not recover and does not turn an error into completion. |
| `timeout` | Emits an error if an operation exceeds its time limit; determine whether timeouts should roll back the transaction. |
| `retryWhen` | Resubscribes on matching errors; retry only transient failures and consider operation idempotency. |

Do not blindly retry business errors such as insufficient funds. Connection errors or deadlocks can be retried, provided the transfer command supports idempotency in case the client or caller retries the same request. Storing a unique request ID alongside the transaction is a common way to prevent duplicate recording of a request.

## Extending with Flux and Backpressure

A single transfer is a single operation, so `Mono` expresses it naturally. When receiving a stream of many transfer requests, the data source can be a `Flux`. For example, processing each request sequentially:

```java
Flux.fromIterable(transferRequests)
        .concatMap(request ->
                transferService.transfer(
                        request.sourceId(),
                        request.destinationId(),
                        request.amount()));
```

`concatMap` advances to the next request only after the current request's publisher completes. This preserves ordering and limits concurrent active transactions to one within that chain. With `flatMap`, multiple requests can run concurrently; set an explicit concurrency bound and evaluate database load, update contention, and business ordering.

Backpressure throttles how many elements a subscriber requests from a publisher. It does not replace transactions, does not automatically limit database lock duration, and does not make a batch atomic. If an entire batch must commit or roll back together, design a transaction boundary around the batch and weigh transaction duration, record count, and resource locking. For large batches, multiple smaller transactions can be safer and easier to recover than one long-running transaction.

## Common Pitfalls for Self-Check

- **Using JDBC or `block()` inside an R2DBC chain:** synchronous operations can block the event loop and do not join an open reactive transaction.
- **Using the wrong transaction manager:** `TransactionalOperator` must receive the reactive transaction manager matching the `ConnectionFactory`.
- **Placing `onErrorResume` too early:** the error is converted into completion before the transaction boundary, allowing partial writes to commit.
- **Not checking updated row counts:** an `UPDATE` statement affecting 0 rows can indicate a missing account or an unmet business condition.
- **Checking only the exception:** tests must re-read data to verify rollback, especially when an error happens after an earlier write succeeded.
- **Using unbounded `flatMap` for batches:** excessive concurrent operations can pressure connection pools and increase data contention.
- **Retrying every error type:** retrying business errors does not make an invalid request valid and can repeat side effects if operations are not idempotent.

When two accounts are processed in concurrent transactions in opposite directions, the database can also detect deadlocks caused by differing lock acquisition orders. If the domain requires high concurrency, establish a consistent locking order for accounts and retry only deadlocks or transient errors under a bounded policy.

## Practice Tasks

Complete the service and test suite in your project in the following order:

1. Create the `account` table and insert two sample accounts with balances of 100.00 and 50.00.
2. Configure the reactive transaction manager together with `TransactionalOperator`.
3. Implement `transfer`, `debit`, `credit`, and the account-existence check as shown in the example.
4. Run the successful transfer test; verify both balances update properly.
5. Run the insufficient-funds test; verify the publisher emits the expected exception and both balances remain unchanged.
6. Run the missing-destination-account test; verify the debit was rolled back.
7. Try placing `onErrorResume` inside the transaction boundary, observe the rollback test fail, then move error handling to the calling layer and re-run the test.
8. Add tests for zero amount, negative amount, null IDs, and matching source and destination accounts.
9. If extending to `Flux`, try `concatMap` and bounded `flatMap`; observe active concurrency and verify database state after an element emits an error.

## Completion Criteria

The exercise meets requirements when:

- All data access operations use R2DBC APIs and do not block inside the service.
- Both updates of a transfer belong to the same reactive transaction.
- An error in the second write step rolls back the first write step.
- Business errors propagate clearly to subscribers and can be mapped to responses at the calling layer.
- Tests use `StepVerifier` to trigger publishers, assert signals, and re-read balances from the database.
- Invalid input cases leave data unchanged.

Keep the rollback test as a regression test. It verifies the most important contract of reactive data transactions: all writes belonging to a single business operation must commit together or roll back together, even when an error occurs after part of the work has already completed.
