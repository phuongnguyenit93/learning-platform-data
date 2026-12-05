# Distinguishing Retryable Transient Errors from Business Errors

In a Spring Data Neo4j (SDN) application, two requests can concurrently update the same node or relationship. One transaction may fail due to lock contention, deadlocks, or a brief connection glitch. Another transaction may fail due to invalid data, constraint violations, or a business rule disallowing the operation. These two error categories require different handling.

Retries are only appropriate when the underlying cause is likely to clear after a brief wait and the operation can be executed again safely. Business errors should be returned or handled according to domain rules; repeating the same request usually adds load without making the outcome valid.

This lesson covers how to classify errors, bound retry attempts, place retries outside transaction boundaries, protect writes with idempotency, and distinguish transient failures from optimistic locking conflicts in a Spring Data Neo4j application.

## 1. Two Error Categories with Different Meanings

Start by asking: if the exact same operation is re-executed after a short wait, could the condition that caused it to fail disappear on its own?

| Error Category | Examples | Typically Suitable Handling |
| --- | --- | --- |
| Transient infrastructure errors | Neo4j temporarily unavailable, brief connection drop, leader/routing change | Bounded retry if the operation is safe |
| Transient resource contention | Deadlock or lock contention across concurrent transactions | Roll back the current transaction and retry the whole business operation |
| Optimistic locking conflict | Entity being saved has an older version than the version in the graph | Reload, merge, or reject per business rules; do not blindly retry |
| Data errors | Uniqueness constraint violation, wrong data type, or missing required property | Return data error or handle conflict |
| Business errors | Insufficient stock, locked account, closed course | Return business result; do not retry under identical conditions |
| Programming or query errors | Invalid Cypher syntax, missing parameter, conversion error | Fix code or input data; do not retry |

A deadlock can disappear once another transaction finishes. Conversely, if inventory stock is zero, immediately resending the exact same order command does not make inventory appear. Accurate classification keeps the system from retrying errors that belong to the business layer.

## 2. Identifying Transient Failures in Neo4j and Spring

Neo4j classifies errors by error code. Codes prefixed with `Neo.TransientError` denote temporary errors according to the server's classification. For example, a transaction deadlock is a situation that may be reported with a code in the transient transaction error group.

When using the Neo4j Java Driver directly, server errors are represented by Driver exceptions, including the `TransientException` group. Through SDN, Spring can translate Driver exceptions into the `DataAccessException` hierarchy. Exceptions under `TransientDataAccessException` represent failures that the persistence layer considers temporary.

Do not treat every `DataAccessException` as retryable. It is a broad superclass that includes data errors and non-retryable failures. Classify by actual subtype or error code and inspect the cause chain when Spring wraps a Driver exception.

Conceptual classification example:

~~~java
import org.neo4j.driver.exceptions.Neo4jException;
import org.neo4j.driver.exceptions.TransientException;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.dao.TransientDataAccessException;

public boolean isTransientFailure(Throwable failure) {
    boolean transientFound = false;

    for (Throwable cause = failure;
         cause != null;
         cause = cause.getCause()) {

        if (cause instanceof OptimisticLockingFailureException) {
            return false;
        }

        if (cause instanceof TransientDataAccessException
                || cause instanceof TransientException) {
            transientFound = true;
        }

        if (cause instanceof Neo4jException neo4jException) {
            String code = neo4jException.code();
            if (code != null && code.startsWith("Neo.TransientError.")) {
                transientFound = true;
            }
        }
    }

    return transientFound;
}
~~~

This classifier example illustrates checking subtypes and error codes. In a real application, cross-check the exceptions translated by your specific SDN/Driver version and avoid retrying based solely on text error messages, as message wording can change across versions or locales.

Some connection failures can occur before the server confirms whether a transaction committed. When the client loses connection while receiving the commit response, the outcome status may be ambiguous. In this scenario, idempotency is an essential prerequisite before resending the write command.

## 3. Distinguishing Business Errors and Data Errors

Business errors represent operations invalid under domain state. For example:

~~~java
public class InsufficientStockException extends RuntimeException {
    public InsufficientStockException(String message) {
        super(message);
    }
}

public void validateOrder(OrderCommand command, Inventory inventory) {
    if (inventory.availableQuantity() < command.quantity()) {
        throw new InsufficientStockException("Insufficient stock in inventory");
    }
}
~~~

If inventory stock is insufficient, retrying the same command with the same quantity will not resolve the root cause. The API should return an appropriate business error, such as conflict or unprocessable request depending on the application's contract.

Data errors typically include uniqueness constraint violations, properties failing constraints, or unconvertible input values. For example, a `Person` node already exists with the same unique email. Retrying with the same email will continue violating the constraint.

| Error | Auto-Retry? | Reason |
| --- | --- | --- |
| Transient deadlock | Possible, bounded | Competing transaction may have finished |
| Server temporarily unavailable | Possible, bounded and idempotent | Infrastructure may recover; commit outcome may be ambiguous |
| Insufficient stock | No | Business condition has not changed |
| Email already in use | No | Constraint remains in effect |
| Cypher syntax error | No | Query error does not resolve itself |
| Missing required parameter | No | Requires fixing the request or code |
| Optimistic locking failure | Do not blindly retry | Input entity is stale; must reload and re-evaluate change |

Do not retry validation exceptions, authorization failures, or business errors merely because they extend `RuntimeException`. Default rollback and retry are two separate decisions: an error may require rolling back a transaction without ever being retried.

## 4. Optimistic Locking Is a Conflict to Resolve

SDN supports optimistic locking via a `Version` property. When two requests both read an entity at version 4, the first request can save successfully and increment the version to 5. The second request still carries version 4, so its save is rejected.

~~~java
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Account")
public class Account {

    @Id
    private String id;

    private String displayName;

    @Version
    private Long version;

    public void rename(String newName) {
        this.displayName = newName;
    }
}
~~~

An optimistic locking error is not like a deadlock. It tells you that the entity held by the request is stale relative to the current graph. Automatically retrying with the exact same stale object will keep using the old version and continue failing.

Proper handling depends on business rules:

1. Reload the latest entity.
2. Check whether the request's change is still valid on the new state.
3. Merge the change if it does not semantically conflict.
4. If the two changes conflict, return a conflict for the caller to decide.
5. Only re-run the save command after constructing a valid new domain state.

Because `OptimisticLockingFailureException` is a concurrency failure in Spring's exception hierarchy, it can sit beneath `TransientDataAccessException`. If a retry policy targets that superclass, exclude optimistic locking from automatic retries or handle it via a separate policy with reload/merge steps.

## 5. Retry the Whole Transaction, Not a Failed Transaction

When a deadlock or transient error causes a transaction to fail, that transaction may already be rolled back or unusable. Do not catch the error and re-run only the final statement inside the same transaction.

A safe retry flow generally looks like:

~~~mermaid
flowchart TD
    A["Receive command"] --> B["Start a new transaction"]
    B --> C["Read and validate graph state"]
    C --> D["Apply node/relationship changes"]
    D --> E{"Transaction succeeded?"}
    E -->|Yes| F["Commit and return result"]
    E -->|No| G{"Transient error and attempts left?"}
    G -->|Yes| H["Wait for backoff"]
    H --> B
    G -->|No| I["Return error or recover"]
~~~

Each attempt must start from the beginning in a new transaction. That way, data is re-read against the current graph state and persistence operations do not keep using a transaction already marked rollback-only.

## 6. Placing Retries Outside Transactional Boundaries

With Spring Retry, a clean pattern is separating the retry facade and the transactional service into two beans. The facade does not open a transaction; each call to the transactional service passes through the proxy and creates a separate transaction.

Configuration enabling Spring Retry:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.retry.annotation.EnableRetry;

@Configuration
@EnableRetry
public class RetryConfiguration {
}
~~~

Facade responsible for retrying:

~~~java
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.retry.annotation.Backoff;
import org.springframework.retry.annotation.Recover;
import org.springframework.retry.annotation.Retryable;
import org.springframework.stereotype.Service;

@Service
public class OrderRetryFacade {

    private final OrderTransactionService transactionService;

    public OrderRetryFacade(OrderTransactionService transactionService) {
        this.transactionService = transactionService;
    }

    @Retryable(
        retryFor = TransientDataAccessException.class,
        noRetryFor = OptimisticLockingFailureException.class,
        maxAttempts = 3,
        backoff = @Backoff(
            delay = 200,
            multiplier = 2.0,
            maxDelay = 2000,
            random = true
        )
    )
    public OrderResult place(PlaceOrderCommand command) {
        return transactionService.place(command);
    }

    @Recover
    public OrderResult recover(
            TransientDataAccessException exception,
            PlaceOrderCommand command) {
        throw new OrderTemporarilyUnavailableException(
            "Neo4j is temporarily unable to process the request",
            exception
        );
    }
}
~~~

Transactional service executing a single attempt:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderTransactionService {

    private final OrderRepository orderRepository;

    public OrderTransactionService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @Transactional
    public OrderResult place(PlaceOrderCommand command) {
        // Read current state, validate business rules,
        // create/update nodes and relationships.
        Order order = orderRepository.createFor(command);
        return OrderResult.from(order);
    }
}
~~~

In this example, `maxAttempts = 3` means at most three executions total, including the initial attempt. Backoff increases the wait between attempts, and `random = true` adds jitter so multiple instances do not retry at the exact same moment.

`noRetryFor` excludes optimistic locking failures from the general transient group. If the project uses an older Spring Retry version lacking this attribute, configure an equivalent classifier using the retry policy API appropriate for your version.

Separating beans ensures every call to `transactionService.place(...)` crosses the transaction proxy. Avoid placing `Retryable` and `Transactional` on the same method and relying on default interceptor ordering; if the transaction wraps the entire retry loop, attempts may still share a single transaction.

The retry facade must also be called from outside an already-open transaction. If the caller already opened a transaction with propagation `REQUIRED`, `OrderTransactionService`'s transaction can join the outer transaction and attempts are no longer independent. Place the retry facade at a use-case boundary without an enclosing transaction, or design explicit propagation after carefully evaluating commit/rollback effects.

Spring Retry is a library that must be added to the project if the application does not already use it. It is not automatically enabled just by adding Spring Data Neo4j.

## 7. Ensuring Idempotency Before Retrying Writes

Retries can invoke the same business operation multiple times. If every execution creates a new node or relationship, the system can generate duplicate data.

For example, an order creation request should have a stable request ID generated by the caller or service before the first attempt. Neo4j can protect the request ID with a uniqueness constraint:

~~~cypher
CREATE CONSTRAINT order_request_id_unique IF NOT EXISTS
FOR (order:Order)
REQUIRE order.requestId IS UNIQUE
~~~

The write command uses the same request ID across all attempts:

~~~cypher
MERGE (order:Order {requestId: $requestId})
ON CREATE SET
    order.customerId = $customerId,
    order.status = "CREATED",
    order.createdAt = datetime()
RETURN order
~~~

Verify that the request ID is bound to the same business payload. If a request ID already exists but the new payload differs from the original payload, the service must detect the conflict rather than silently treating it as the same request.

For relationships, clarify whether a relationship is unique per node pair or whether each occurrence is a separate event. If business rules allow only one membership per team/person pair, you can use a `MERGE` pattern and appropriate constraints on the identifying nodes. If each join requires its own history, use an event node or relationship with its own business key instead of collapsing everything onto a single edge.

Idempotency is not just using `MERGE`. It is a contract guaranteeing that re-executing the same command produces no unintended extra effects.

## 8. Do Not Repeat External Side Effects Outside the Transaction

A retry can re-run an entire method. If the method directly sends an email, calls a payment service, or publishes a message inside, those side effects may also repeat even if the Neo4j transaction rolled back.

~~~java
@Retryable(retryFor = TransientDataAccessException.class, maxAttempts = 3)
public void createOrderAndNotify(PlaceOrderCommand command) {
    transactionService.createOrder(command);
    emailGateway.sendConfirmation(command.customerEmail());
}
~~~

The example above is unsafe if the retry facade repeats the entire method after the email was sent and another step failed. Keep the transactional service focused solely on Neo4j work and write an outbox event in the same transaction. A separate worker reads the outbox after commit, sends the notification with an idempotency key, and marks the event processed.

If an external system must be called in the same workflow, design idempotency or compensation mechanisms for that system. A Neo4j rollback cannot undo an email or payment that has already been accepted.

## 9. Neo4j Driver Managed Retries and Spring Transactions

The Neo4j Java Driver provides managed transaction functions such as `executeRead` and `executeWrite`. The Driver can automatically retry a transaction function upon receiving an appropriate transient error within the configured retry time. The callback may execute multiple times, so it must be safe to re-run.

This is a Driver mechanism when the application directly uses managed transaction functions. Regular imperative SDN integrates transactions via Spring's `Neo4jTransactionManager` and `Transactional`; do not assume every annotated repository method automatically receives `executeWrite` retry behavior.

Do not nest Driver managed transaction functions inside a Spring-managed transaction for the same business operation. Choose one clear transaction boundary:

| Approach | Who Manages the Transaction? | Retry |
| --- | --- | --- |
| SDN repository/`Neo4jTemplate` with `Transactional` | Spring `Neo4jTransactionManager` | Configure retries at the service layer outside the transaction |
| `Neo4jClient` inside a Spring transaction | Spring transaction manager sharing the Driver | Follow application-layer retry policy |
| Direct Driver `executeWrite`/`executeRead` | Neo4j Driver managed transaction | Driver automatically retries transient errors per configuration |
| Reactive SDN | Reactive transaction infrastructure | Use appropriate reactive retry mechanisms; do not apply this imperative example verbatim |

When using Driver managed transactions, do not send emails or perform external side effects inside the callback because the callback may be re-invoked.

## 10. Designing Bounded Retries

Retries should not run indefinitely. A practical policy must specify:

- **Exception group:** retry only recognized transient errors.
- **Attempt count:** set a maximum count aligned with API latency.
- **Backoff:** increase wait time between attempts.
- **Jitter:** add randomness to reduce multiple instances retrying simultaneously.
- **Total deadline:** do not exceed the request or business timeout.
- **Idempotency:** protect write operations before allowing re-execution.
- **Fallback:** when attempts are exhausted, return a temporary error and log the cause.

For instance, with three attempts, wait times might increase around 200 ms, 400 ms, up to 2 seconds depending on backoff and jitter. This is only an illustrative configuration; measure actual latency and limits acceptable to callers.

Do not stack retries across multiple layers without calculating the total number of attempts. For example, 3 retries in the service, 3 in the HTTP client, and 3 in the gateway can cause a single command to execute up to 27 times. Assign one layer as the primary retry owner or budget total retries across the system.

## 11. Logging and Observing Retries

Each retry should capture enough information for analysis without leaking sensitive data:

| Log/Metric Field | Purpose |
| --- | --- |
| Use case name | Identify which business operation is retrying |
| Attempt number | Know which attempt is executing |
| Exception class and Neo4j error code | Classify the root cause |
| Wait duration | Verify backoff is working |
| Total transaction time | Measure impact on latency |
| Final outcome | Succeeded, exhausted attempts, or non-retryable error |

Monitor retry rate, retry success rate, retry budget exhaustion counts, and average wait time. A sudden spike in retries can indicate deadlocks, lock contention, database overload, or network failures. Do not simply raise `maxAttempts` to mask the underlying issue.

Do not log entire parameter maps, tokens, or personal data. You can use a sanitized request ID or correlation ID to link attempts of the same command.

## 12. Testing Classification and Retries

Test both the retry decision and the graph state after attempts:

1. **Transient failure then success:** throw a transient exception on the first call, succeed on the next; verify the transactional service is invoked again.
2. **Attempts exhausted:** throw transient exceptions on every attempt; verify invocation count does not exceed `maxAttempts` and fallback is invoked.
3. **Business error:** throw `InsufficientStockException`; verify it executes only once.
4. **Constraint violation:** verify the error is not retried as transient.
5. **Optimistic locking:** verify the policy does not replay the stale entity; reload/merge use cases must be tested separately.
6. **Idempotency:** submit the same request ID multiple times; verify no duplicate orders are created.
7. **Transaction boundary:** verify each attempt opens a new transaction and failed transactions leave no partial changes.
8. **Side effects:** verify emails or messages are not sent multiple times during database retries.

A unit test can use mocks to verify invocation counts, but integration tests against Neo4j are required to verify real transaction rollbacks and constraints. Do not rely on mocks alone to conclude the database rolled back.

## 13. Decision Workflow for Whether to Retry

When receiving an exception from a Neo4j operation, follow this sequence:

1. Inspect the exception type and cause chain.
2. If a Neo4j error code is present, determine whether it belongs to the transient group.
3. If it is a business or data error, return an appropriate error and stop retrying.
4. If it is optimistic locking, reload the state and evaluate the conflict per domain rules.
5. If it is transient, verify the current transaction has ended or rolled back.
6. Verify the command is idempotent and external side effects are protected.
7. If retry budget remains, wait for backoff and run a brand new transaction.
8. If attempts are exhausted, return a temporary error and record metrics/logs.

Do not retry an exception merely because it happened under high load. Identify the cause and ensure repeating the command creates no unintended effects.

## 14. Self-Check Exercises

1. What is the core difference between a transient deadlock and an insufficient stock error?
2. Why should you not retry every `DataAccessException`?
3. How does an optimistic locking failure differ from a deadlock, and why shouldn't you retry the same stale entity?
4. Why does each retry attempt need a new transaction?
5. Does `maxAttempts = 3` in Spring Retry mean three retries or three total executions?
6. Why does retrying a node-creation operation require a request ID or idempotency key?
7. Why should you not send an email inside a method that Spring Retry may re-invoke?
8. How does Neo4j Driver `executeWrite` differ from Spring `Transactional` in SDN regarding retry boundaries?
9. Which metrics help detect that retries are masking contention or infrastructure issues?

Upon completing this lesson, you should be able to distinguish transient errors, optimistic locking conflicts, data errors, and business errors; place bounded retries outside transactions; and ensure commands can be safely re-executed. This is the foundation for handling concurrency contention in Spring Data Neo4j without creating duplicate data or repeating side effects.

## References

- [Spring Framework – Data Access Exception Hierarchy](https://docs.spring.io/spring-framework/reference/data-access/dao.html)
- [Spring Retry – Reference Documentation](https://github.com/spring-projects/spring-retry)
- [Neo4j Java Driver – Transactions](https://neo4j.com/docs/java-manual/current/transactions/)
- [Neo4j – Status Codes](https://neo4j.com/docs/status-codes/current/)
- [Spring Data Neo4j – Transactions](https://docs.spring.io/spring-data/neo4j/reference/transactions.html)
