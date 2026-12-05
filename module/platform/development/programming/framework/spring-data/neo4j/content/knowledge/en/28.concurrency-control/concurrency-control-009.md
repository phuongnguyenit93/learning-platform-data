# Idempotency and Side Effects When a Transaction Is Re-Executed

## Objectives

After this lesson, you can:

- Explain why a transaction callback may be executed multiple times.
- Distinguish Neo4j Java Driver retries from Spring-managed transactions.
- Identify idempotent and non-idempotent operations in Cypher.
- Design idempotency keys and uniqueness constraints to prevent duplicate processing.
- Keep external database side effects out of transactions that may be re-executed.
- Use a transactional outbox and consumer deduplication to reliably publish events.
- Test behavior when the same request is resent or executed concurrently.

## 1. Why Can a Transaction Be Re-Executed?

The Neo4j Java Driver provides managed transactions via `Session.executeRead()` and `Session.executeWrite()`. The application passes a callback containing Cypher statements and result-handling logic.

When encountering an error marked as transient, the driver can automatically roll back the current transaction attempt and invoke the callback again to retry. Therefore, a callback has no guarantee of being called only once.

This is the behavior of managed transactions via `executeRead`/`executeWrite`. With explicit transactions started via `Session.beginTransaction()`, the application controls commit/rollback directly and does not get the managed callback re-invocation mechanism above. If you add custom retries around explicit transactions or service methods, you must still assume the entire business operation may be re-executed.

For example, an order placement operation might go through these steps:

1. Look up product inventory.
2. Deduct inventory quantity.
3. Create the `Order`.
4. Record an `OrderCreated` event.
5. Commit the transaction.

If a transient error happens before commit completes, the driver can re-run the entire callback. Changes inside the rolled-back transaction no longer exist in the database, but effects that happened outside the transaction are not automatically undone.

This is why callbacks must be designed to produce the same business outcome when re-executed with the same request.

### Retrying Does Not Mean Committed Statements Re-Run

Each transaction attempt is an ACID unit. If an attempt fails and rolls back, database changes from that attempt are not retained. The callback may be invoked again to start a new attempt.

However, sending an email, calling an HTTP API, publishing to a message broker, or writing a file is not part of the Neo4j transaction. The database cannot roll back those actions.

Therefore, distinguish:

- **Database effect:** changes to nodes, relationships, and properties inside the transaction.
- **External side effect:** actions on other systems or state outside the transaction.
- **Retry:** re-executing the callback or business method after a transient error.

## 2. What Is Idempotency?

An idempotent operation is one where executing it multiple times with the same input produces a final state equivalent to executing it once.

It can be expressed as:

\[
f(f(state, command), command) = f(state, command)
\]

Examples:

| Operation | Property | Reason |
|---|---|---|
| Set status to `CONFIRMED` | Idempotent for the same value | Subsequent runs yield the same state |
| `MERGE` node by stable ID | Can be idempotent | Subsequent runs match the existing node |
| `CREATE` a new `Order` | Non-idempotent | Every run creates an additional node |
| Subtract 1 from stock | Non-idempotent | Every run subtracts further |
| Increment counter by 1 | Non-idempotent | Value increases with every execution |
| Send confirmation email | Non-idempotent | Recipient may receive multiple emails |

Idempotency does not mean a query must not mutate data. An update statement can change the database on the first run while producing no further business changes when re-run with the same command.

For example, setting a status:

~~~cypher
MATCH (o:Order {id: $orderId})
SET o.status = $status
RETURN o
~~~

If the same `orderId` and `status` are passed multiple times, the final state remains identical.

Conversely:

~~~cypher
MATCH (s:Stock {sku: $sku})
SET s.available = s.available - $quantity
RETURN s.available
~~~

Running twice deducts stock twice. This query is non-idempotent without duplicate-processing protection.

## 3. MERGE Is Helpful but Not Enough to Guarantee Uniqueness

`MERGE` finds an existing pattern; if none is found, it creates a new pattern. Hence `MERGE` suits repeatable operations better than `CREATE`.

Example:

~~~cypher
MERGE (p:Person {externalId: $externalId})
ON CREATE SET p.createdAt = datetime()
ON MATCH SET p.lastSeenAt = datetime()
RETURN p
~~~

The `Person` node is identified by `externalId`. However, `ON MATCH SET p.lastSeenAt = datetime()` still mutates data on every query run. Therefore, you cannot conclude an entire query is idempotent simply because it uses `MERGE`.

Separate identifying properties from mutable properties:

~~~cypher
MERGE (p:Person {externalId: $externalId})
ON CREATE SET p.createdAt = $createdAt
SET p.displayName = $displayName
RETURN p
~~~

If the same `externalId`, `createdAt`, and `displayName` are passed, subsequent runs maintain an equivalent state. Input values should stay stable across retries.

### Why Are Uniqueness Constraints Needed?

`MERGE` ensures a pattern is matched or created, yet `MERGE` by itself does not replace a uniqueness constraint when multiple transactions run concurrently.

Create a constraint for the identifying key:

~~~cypher
CREATE CONSTRAINT person_external_id_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.externalId IS UNIQUE
~~~

For a command's idempotency key:

~~~cypher
CREATE CONSTRAINT processed_command_key_unique IF NOT EXISTS
FOR (c:ProcessedCommand)
REQUIRE c.key IS UNIQUE
~~~

Constraints help the database protect key uniqueness when multiple requests arrive concurrently. Using `MERGE` alone on an unconstrained property allows concurrent transactions to create unintended duplicate data.

Also use a stable business key. Do not `MERGE` by display name if multiple people can share a name or names can change.

## 4. Idempotency Keys for a Business Request

An idempotency key is a stable identifier for a business request. The client generates or receives the key before sending a request, then reuses that exact key if it must resend the same request.

Example:

~~~text
POST /orders
Idempotency-Key: checkout-2026-000184
~~~

The application stores the key along with the processing outcome. If the request is resent with the same key, the system returns the previously produced result instead of running the business operation again.

A command can contain:

~~~java
public record PlaceOrderCommand(
    String idempotencyKey,
    String customerId,
    String sku,
    int quantity
) {
}
~~~

Rules to define:

- Same key and same payload: return the already processed result.
- Same key but different payload: return a conflict or validation error.
- New key: process as a new request.
- The key must be retained long enough to cover the window in which clients may retry.

Do not generate a new key on every client retry. If the key changes, the server cannot tell it is the same request.

You should also store key payload fields or a payload fingerprint to detect misuse of an existing key.

In multi-tenant or multi-command systems, define the key scope. You can use a globally unique key across the database or a composite constraint on `tenantId` and key, depending on the API contract. Do not let two different business operations accidentally share an idempotency key namespace.

## 5. Example: Preventing Duplicate Processing When Placing Orders

Suppose an order placement request must:

1. Create a `ProcessedCommand` by idempotency key.
2. Deduct stock exactly once.
3. Create an `Order`.
4. Mark the command completed.

Create constraints:

~~~cypher
CREATE CONSTRAINT processed_command_key_unique IF NOT EXISTS
FOR (c:ProcessedCommand)
REQUIRE c.key IS UNIQUE;

CREATE CONSTRAINT order_id_unique IF NOT EXISTS
FOR (o:Order)
REQUIRE o.id IS UNIQUE;

CREATE CONSTRAINT outbox_event_id_unique IF NOT EXISTS
FOR (e:OutboxEvent)
REQUIRE e.eventId IS UNIQUE;

CREATE CONSTRAINT stock_sku_unique IF NOT EXISTS
FOR (s:Stock)
REQUIRE s.sku IS UNIQUE;

CREATE CONSTRAINT customer_id_unique IF NOT EXISTS
FOR (c:Customer)
REQUIRE c.id IS UNIQUE;
~~~

Data model:

~~~text
(:ProcessedCommand {key, state, orderId, customerId, sku, quantity})
(:Stock {sku, available})
(:Order {id, idempotencyKey, customerId, sku, quantity})
(:OutboxEvent {eventId, type, status, payload})
~~~

Use a command node as a processing record:

~~~cypher
MERGE (c:ProcessedCommand {key: $key})
ON CREATE SET
    c.state = 'IN_PROGRESS',
    c.orderId = $proposedOrderId,
    c.customerId = $customerId,
    c.sku = $sku,
    c.quantity = $quantity
RETURN c.state AS state,
       c.orderId AS orderId,
       c.customerId AS customerId,
       c.sku AS sku,
       c.quantity AS quantity
~~~

If the command already exists with state `COMPLETED`, the application returns the stored `orderId`. If the command was newly created, state is `IN_PROGRESS` and the application continues processing within the same transaction.

Stock deduction and order creation:

~~~cypher
MATCH (c:ProcessedCommand {
    key: $key,
    state: 'IN_PROGRESS'
})
MATCH (customer:Customer {id: $customerId})
MATCH (s:Stock {sku: $sku})
WHERE s.available >= $quantity
SET s.available = s.available - $quantity

CREATE (o:Order {
    id: $orderId,
    idempotencyKey: $key,
    customerId: $customerId,
    sku: $sku,
    quantity: $quantity
})

CREATE (customer)-[:PLACED]->(o)
CREATE (c)-[:RESULTED_IN]->(o)
SET c.state = 'COMPLETED'

RETURN o.id AS orderId
~~~

Both query parts must run inside the same transaction. If Customer is missing, Stock is missing, or stock is insufficient, the second query returns no record; the application must fail the transaction so the newly created command node and all related changes roll back.

When the request is processed again:

- If the previous transaction rolled back, the command node does not exist and the new run can reprocess.
- If the previous transaction committed but the client missed the response, the command has state `COMPLETED`; the next run returns the old `orderId`.
- If two requests with the same key run concurrently, the uniqueness constraint prevents creating two command nodes with the same key. Depending on contention timing, one request may encounter a uniqueness conflict; end that failed transaction, open a new transaction to re-read the command, and return the stored result after verifying the payload.

### Checking Payload When Key Already Exists

After reading the command node, compare the stored `customerId`, `sku`, and `quantity` against the current command. If any value differs, reject the request. Do not reuse an old order's key for a different customer, product, or quantity.

A command node is created and transitioned to `COMPLETED` in the same transaction. If the transaction rolls back, the command node rolls back as well. If an application designs a multi-transaction workflow where `IN_PROGRESS` state is committed separately, it must add leases, timeouts, and a recovery process for abandoned commands.

## 6. Managed Transaction Callbacks Must Be Safe to Re-Run

The example below illustrates using a Java Driver managed transaction. This is a driver-level API; in an SDN application, you can use repositories or `Neo4jClient` for the corresponding queries.

This example uses the Driver directly with a managed transaction. If your service already uses Spring Data Neo4j's `@Transactional`, execute queries through repositories or `Neo4jClient` participating in the Spring transaction; do not open separate independent sessions/transactions for the same unit of work.

~~~java
import java.util.Map;
import java.util.UUID;

import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Session;

public class OrderWriter {

    private final Driver driver;

    public OrderWriter(Driver driver) {
        this.driver = driver;
    }

    public OrderResult placeOrder(PlaceOrderCommand command) {
        if (command.quantity() <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        // Generate once outside the callback to stay stable across retries.
        String proposedOrderId = UUID.randomUUID().toString();

        try (Session session = driver.session()) {
            return session.executeWrite(tx -> {

                Record claim = tx.run("""
                    MERGE (c:ProcessedCommand {key: $key})
                    ON CREATE SET
                        c.state = 'IN_PROGRESS',
                        c.orderId = $orderId,
                        c.customerId = $customerId,
                        c.sku = $sku,
                        c.quantity = $quantity
                    RETURN c.state AS state,
                           c.orderId AS orderId,
                           c.customerId AS customerId,
                           c.sku AS sku,
                           c.quantity AS quantity
                    """,
                    Map.of(
                        "key", command.idempotencyKey(),
                        "orderId", proposedOrderId,
                        "customerId", command.customerId(),
                        "sku", command.sku(),
                        "quantity", command.quantity()
                    )
                ).single();

                String storedSku = claim.get("sku").asString();
                String storedCustomerId = claim.get("customerId").asString();
                int storedQuantity = claim.get("quantity").asInt();
                String state = claim.get("state").asString();
                String orderId = claim.get("orderId").asString();

                if (!storedCustomerId.equals(command.customerId())
                        || !storedSku.equals(command.sku())
                        || storedQuantity != command.quantity()) {
                    throw new IllegalArgumentException(
                        "Idempotency key was reused with another payload"
                    );
                }

                if ("COMPLETED".equals(state)) {
                    return new OrderResult(orderId, false);
                }

                if (!"IN_PROGRESS".equals(state)) {
                    throw new IllegalStateException(
                        "Unsupported command state: " + state
                    );
                }

                tx.run("""
                    MATCH (c:ProcessedCommand {
                        key: $key,
                        state: 'IN_PROGRESS'
                    })
                    MATCH (customer:Customer {id: $customerId})
                    MATCH (s:Stock {sku: $sku})
                    WHERE s.available >= $quantity
                    SET s.available = s.available - $quantity

                    CREATE (o:Order {
                        id: $orderId,
                        idempotencyKey: $key,
                        customerId: $customerId,
                        sku: $sku,
                        quantity: $quantity
                    })

                    CREATE (customer)-[:PLACED]->(o)
                    CREATE (c)-[:RESULTED_IN]->(o)
                    SET c.state = 'COMPLETED'

                    CREATE (e:OutboxEvent {
                        eventId: $eventId,
                        type: 'OrderCreated',
                        orderId: $orderId,
                        status: 'PENDING',
                        createdAt: datetime()
                    })
                    CREATE (c)-[:EMITTED]->(e)
                    RETURN o.id AS orderId
                    """,
                    Map.of(
                        "key", command.idempotencyKey(),
                        "orderId", orderId,
                        "customerId", command.customerId(),
                        "sku", command.sku(),
                        "quantity", command.quantity(),
                        "eventId", command.idempotencyKey() + ":OrderCreated"
                    )
                ).single().get("orderId").asString();

                return new OrderResult(orderId, true);
            });
        }
    }
    public record OrderResult(String orderId, boolean created) {
    }
}
~~~

The example assumes `Customer` and `Stock` nodes already exist along with constraints on `ProcessedCommand.key`, `Order.id`, `OutboxEvent.eventId`, `Stock.sku`, and `Customer.id`. In a real implementation, verify the inventory update and order creation result within the same transaction; if stock is insufficient or `Customer`/`Stock` is missing, throw an error to roll back the entire attempt.

Key points:

- `proposedOrderId` is generated outside the callback, so the same value is used across retries within a single call.
- The idempotency key remains stable across client retries.
- A `COMPLETED` command does not deduct stock again.
- `Order` and `OutboxEvent` are created in the same transaction as the stock update.
- The callback does not invoke email, HTTP APIs, or message brokers.

If the transaction attempt rolls back, the command, `Order`, `OutboxEvent`, and stock change all roll back together. If the transaction committed but the response was lost, the retry finds the `COMPLETED` command and returns the existing `orderId`.

The example focuses on the happy path and omits the branch handling a uniqueness conflict between two concurrent transactions. In a production service, catch the conflict outside the failed transaction, then read `ProcessedCommand` by key in a new transaction; return the result only if the payload matches and state is `COMPLETED`. Do not continue running queries on a transaction already marked rollback-only.

## 7. Spring @Transactional and Driver Retries Are Two Different Mechanisms

In Spring Data Neo4j, `@Transactional` defines transaction boundaries and coordinates with `Neo4jTransactionManager`. It ensures repository, `Neo4jClient`, and template operations participating in the same transaction commit or roll back together.

However, `@Transactional` by itself does not mean Spring will automatically re-invoke the method on transient errors.

Distinguish:

| Mechanism | Role |
|---|---|
| Spring `@Transactional` | Opens a transaction boundary, commits or rolls back |
| Neo4j Java Driver `executeWrite`/`executeRead` | Managed transaction with built-in callback retry on eligible transient errors |
| Spring Retry or application-layer retry | Can re-invoke the method/service according to application-configured policy |

If the application adds retries at the service layer, the business method can still be invoked multiple times. Place transaction boundaries so each attempt gets an appropriate transaction and ensure the command is idempotent.

SDN service example:

~~~java
@Service
public class OrderService {

    private final OrderRepository orders;

    public OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public Order createOrder(PlaceOrderCommand command) {
        // Repository/Neo4jClient operations run inside this transaction.
        // Idempotency key must be checked and stored together with the result.
        return orders.createIdempotently(command);
    }
}
~~~

`createIdempotently` in the example illustrates a repository fragment or custom query implementation method. Keep the key check, stock change, order creation, and outbox write in the same transaction if they must succeed or fail together.

## 8. Why Should You Not Send Emails or Call APIs Inside a Transaction Callback?

Unsafe example:

~~~java
return session.executeWrite(tx -> {
    tx.run("""
        CREATE (:Order {id: $id})
        """,
        Map.of("id", orderId)
    ).consume();

    emailClient.sendOrderConfirmation(customerEmail, orderId);

    return orderId;
});
~~~

There are two problems:

1. The email may have been sent successfully even though the Neo4j transaction subsequently rolls back.
2. If the driver re-runs the callback, the email may be sent multiple times.

Similarly, do not call payment APIs, send broker messages, update shared caches, or write files directly inside a callback that may be retried.

Even if an external API is called after the transaction commits, the application can still encounter a crash right after database commit and before calling the API. Therefore, simply moving the call after commit does not solve the full delivery problem.

## 9. Transactional Outbox for Post-Commit Event Publishing

A transactional outbox stores the intent to emit an event in the same transaction as the business data.

In the order placement example, the transaction creates:

- `Order`.
- Inventory update.
- `ProcessedCommand` in `COMPLETED` state.
- `OutboxEvent` in `PENDING` state.

All of them commit or roll back together.

A separate worker reads unpublished events:

~~~cypher
MATCH (e:OutboxEvent {status: 'PENDING'})
RETURN e.eventId AS eventId,
       e.type AS type,
       e.orderId AS orderId
ORDER BY e.createdAt
LIMIT $batchSize
~~~

The worker sends the message to the broker with a stable `eventId`. Once the broker acknowledges receipt, the worker updates the status:

~~~cypher
MATCH (e:OutboxEvent {eventId: $eventId})
SET e.status = 'PUBLISHED',
    e.publishedAt = datetime()
RETURN e.eventId
~~~

If the worker successfully sends the message but fails before updating `PUBLISHED`, the worker may resend the same event. This is at-least-once delivery, not an exactly-once guarantee.

If multiple publisher workers run concurrently, two workers can read the same `PENDING` event. Design a claim/lease mechanism or work partitioning to reduce duplicate sends. Even with a claim mechanism, still tolerate redelivery after timeouts or process crashes and keep consumers idempotent.

Consumers must deduplicate by `eventId`. For example, record processed events in the same transaction as the consumer's business change:

~~~cypher
MERGE (d:ConsumedEvent {eventId: $eventId})
ON CREATE SET d.status = 'PROCESSING',
              d.receivedAt = datetime()
RETURN d.status AS status
~~~

Create a uniqueness constraint for `ConsumedEvent.eventId`. The consumer performs the business change only if the event has not been processed; recording receipt and mutating domain state must happen inside the same consumer transaction.

~~~cypher
CREATE CONSTRAINT consumed_event_id_unique IF NOT EXISTS
FOR (e:ConsumedEvent)
REQUIRE e.eventId IS UNIQUE
~~~

The consumer flow can be structured as follows:

1. `MERGE` `ConsumedEvent` by `eventId` and read status.
2. If status is already `PROCESSED`, finish without reapplying changes.
3. If the event is new, update domain data in the transaction.
4. Set the event status to `PROCESSED` in that same transaction.

If the consumer transaction rolls back, both the processing marker and the domain change roll back. If the transaction committed but the broker acknowledgement was lost, redelivery finds `PROCESSED` and skips re-running the business logic.

If event processing involves multiple steps or calls another external system, the consumer also needs an idempotency key on the target system or a subsequent outbox.

### Why Not Only Use an AFTER_COMMIT Event Listener?

Spring provides `TransactionalEventListener` with phase `AFTER_COMMIT` to run a listener after the transaction commits. This prevents the listener from sending emails or messages before data is committed.

However, the process can crash after commit and before the listener finishes. If the event only existed in memory, there is no durable record for a worker to recover. An outbox persists the event in the database so it can be read and sent after the process restarts.

## 10. Which Side Effects Are Allowed Inside a Callback?

A practical rule is that a callback should contain only operations belonging inside the database transaction and pure computation logic.

| Activity | Safe Inside a Retryable Callback? | Reason |
|---|---|---|
| Running Cypher in the transaction | Yes | Committed/rolled back with the transaction |
| Computing values from read data | Yes | Safe as long as no external state is mutated |
| Generating a random UUID | Should be generated before callback if stability is needed | Retries could generate different IDs |
| Reading system clock | Should capture a stable timestamp before callback if a single instant matters | Retries could produce different timestamps |
| Sending emails | No | Cannot roll back; may send duplicates |
| Calling HTTP APIs | No | External systems do not join Neo4j transactions |
| Sending to a message broker | No | May publish before rollback or publish duplicates |
| Incrementing static or global variables | No | Values increment again on callback re-execution |
| Writing files | No | Files are not managed by Neo4j transactions |
| Writing an outbox node in the same transaction | Yes | Event publishing intent commits alongside business data |

Do not use mutable variables outside the callback as a source of truth. If the callback needs data like `orderId`, `timestamp`, or `idempotencyKey`, generate or receive them before the callback and pass them in as stable values.

## 11. Scenarios to Handle

| Scenario | Risk | How to Handle |
|---|---|---|
| Driver retries transaction | Callback runs multiple times | Design idempotent callbacks |
| Client resends the same request | Creates order or deducts stock twice | Use an idempotency key |
| Two requests with the same key arrive concurrently | Creates duplicate commands | Unique constraint and transaction |
| Same key but different payload | Wrongly returns result of old request | Compare payload/fingerprint and return conflict |
| Commit succeeded but response lost | Client assumes failure and resends | Return old result by key |
| Email sent before rollback | Recipient receives email for non-existent order | Use an outbox |
| Worker sends message then crashes | Message may be resent | Consumer deduplicates `eventId` |
| Worker crashes before sending message | Event is lost without outbox | Persist outbox inside the transaction |
| Retry after a long time | Key was purged, request re-processed | Retain keys per an appropriate retention policy |

## 12. Testing Idempotency and Side Effects

Do not test only that a single call succeeds. Test repeated calls and concurrent calls.

### Calling the Same Command Twice

Suppose initial stock is 10 and the command orders 2 items.

After calling with the same idempotency key twice, expected state:

| Data | Result |
|---|---:|
| Number of `Order` nodes for that key | 1 |
| Number of `ProcessedCommand` nodes for that key | 1 |
| Number of `OutboxEvent` `OrderCreated` nodes | 1 |
| Remaining stock | 8 |
| Returned Order ID on both calls | Identical |

### Calling Concurrently with the Same Key

Create two threads or two requests sending the same idempotency key and payload concurrently. After both finish:

- Only one command is recorded.
- Only one order is created.
- Stock is deducted only once.
- Both requests receive the same `orderId` or the same business outcome.

A unique constraint is the database-level safeguard; checking in code before writing is insufficient against race conditions because two requests can both pass the check. If one request hits a uniqueness conflict, the service should re-read the command in a new transaction to return the completed result instead of creating another command.

### Sending the Same Key with a Different Payload

Send the first request with quantity 2, then send another using the same key with quantity 3. The second request must be rejected. Never return the old payload's order as if the new request succeeded.

### Testing Outbox and Consumer

- Create `Order` and `OutboxEvent` in the same transaction.
- Force the transaction to roll back and verify neither exists.
- Commit successfully and verify the `PENDING` event exists.
- Simulate a worker sending the message successfully and then failing before marking `PUBLISHED`.
- Re-run the worker and verify the consumer applies the business change only once.

Where possible, add fault injection to simulate transient errors and observe callback re-execution. Tests should verify the final state of the database, not merely the number of times the callback ran.

## 13. Checklist Before Adding Retries

Before enabling retries for an SDN or Neo4j Driver operation, answer:

1. Does the command have a stable idempotency key?
2. Does the database have a uniqueness constraint protecting the key?
3. Is reusing the same key with a different payload rejected?
4. Are counter increment/decrement updates protected against duplicate execution?
5. Are all graph changes that belong together inside the same transaction?
6. Does the callback call email, HTTP APIs, brokers, or file writes?
7. Are timestamps and IDs requiring stability generated outside the callback?
8. Is the outbox event written inside the business transaction?
9. Does the consumer deduplicate by `eventId`?
10. Do tests cover repeated requests, concurrent requests, and lost response scenarios?

## Conclusion

A Neo4j Java Driver transaction callback may be re-executed when the driver retries transient errors. Therefore, the callback must produce the same business effect when run multiple times for the same command. `MERGE` helps repeatable operations, but requires stable keys and uniqueness constraints to protect against concurrent requests.

Use an idempotency key to identify a request, store the processed result, and reject key reuse with a different payload. Keep emails, HTTP APIs, and message brokers outside transaction callbacks. When durable post-commit event publishing is required, write an outbox event in the same business transaction and have consumers deduplicate by `eventId`.

In Spring Data Neo4j, `@Transactional` manages transaction boundaries; the annotation itself does not automatically retry methods. Clarify whether retries come from Neo4j Driver managed transactions or an application-layer policy, then test both re-execution paths and external side effects.

## References

- [Neo4j Java Driver Manual: Managed transactions and retry behavior](https://neo4j.com/docs/java-manual/current/transactions/)
- [Neo4j Java Driver API: Session.executeWrite and executeRead](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/Session.html)
- [Neo4j Cypher Manual: MERGE and constraints](https://neo4j.com/docs/cypher-manual/current/clauses/merge/)
- [Neo4j Cypher Manual: CREATE versus MERGE](https://neo4j.com/docs/cypher-manual/current/clauses/create/)
- [Spring Data Neo4j API: Neo4jTransactionManager](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/Neo4jTransactionManager.html)
