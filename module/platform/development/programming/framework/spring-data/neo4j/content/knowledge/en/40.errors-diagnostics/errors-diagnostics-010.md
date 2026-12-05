# Transactions Not Taking Effect, Pool Exhaustion, or Query Timeouts

When a Spring Data Neo4j (SDN) operation returns without changing data, a request hangs, or the application fails to acquire a connection, three distinct failure groups are frequently confused: a transaction did not commit or rolled back; the connection pool has no available connections; or a timeout layer expired. Each group has different root causes and fixes.

First verify whether the query actually produced changes, whether the transaction ran through the proper transaction manager, and whether it committed. Next inspect session/connection lifecycle, concurrency levels, and pool wait times. Finally, distinguish connection timeouts, connection acquisition timeouts, transaction timeouts, lock acquisition timeouts, and HTTP/request timeouts. Immediately bumping every timeout or pool size can simply prolong the incident.

## 1. Identifying the Right Symptom

| Symptom | First layer to inspect | Common indicators |
|---|---|---|
| Repository returns normally yet data is unchanged | Cypher result, transaction boundary, commit/rollback | Query matched no nodes, transaction never committed, exception swallowed, `@Transactional` called via self-invocation |
| Partial writes succeed while others do not take effect | Transaction boundary and rollback rules | Multiple repository calls not sharing the same transaction, swallowed exceptions, or checked exception not triggering rollback |
| Request waits then fails to acquire a connection | Driver connection pool | Pool reached max size, connections held by unclosed sessions/transactions, or concurrency spiked |
| Slow query followed by transaction cancellation | Query plan, lock wait, transaction timeout | `db.transaction.timeout`, `db.lock.acquisition.timeout`, query plan with high DB hits |
| New connection to server fails | Socket connection timeout or network | Unreachable host/port, TLS handshake, or overloaded server |
| Request times out while query continues in another layer | Unaligned deadlines across layers | HTTP timeout shorter than transaction timeout or caller canceled reactive publisher |

Do not conclude "the transaction did not run" just because results are empty. A `MATCH` query finding no nodes can finish successfully while updating zero rows. Check matched record counts, query counters, and transaction state before tweaking configuration.

## 2. Distinguishing Queries That Change Nothing from Uncommitted Transactions

A Cypher statement can execute successfully without modifying data:

~~~cypher
MATCH (p:Person {personKey: $personKey})
SET p.status = 'ACTIVE'
RETURN p.personKey;
~~~

If no `Person` matches the supplied `personKey`, the query returns zero records and updates no properties. The transaction can still commit normally. Therefore, verify parameters, labels, properties, `WHERE` conditions, and actual record counts.

With the Java Driver, you can inspect the summary after consuming the result:

~~~java
var result = tx.run("""
    MATCH (p:Person {personKey: $personKey})
    SET p.status = $status
    RETURN p.personKey AS personKey
    """, Map.of(
        "personKey", personKey,
        "status", "ACTIVE"
    ));

var records = result.list();
var summary = result.consume();
var counters = summary.counters();

System.out.println("records = " + records.size());
System.out.println("containsUpdates = " + counters.containsUpdates());
System.out.println("propertiesSet = " + counters.propertiesSet());
~~~

`containsUpdates()` reports whether the query made updates; `propertiesSet()` reports how many properties were set. Retrieve the summary only after records are consumed, because `consume()` exhausts the result stream. Do not return an unconsumed `Result` outside the transaction callback.

## 3. Verifying Spring Transactions Are Actually Active

`@Transactional` is metadata processed by Spring's transaction infrastructure. Placing the annotation on a method is insufficient if annotation-driven transaction management is not enabled or the bean is not invoked through its proxy.

In Spring Boot, auto-configuration usually sets up transaction management for SDN applications. With manual configuration, you need an SDN transaction manager and annotation-driven transaction management enabled. If the application has multiple transaction managers, specify the right manager explicitly.

Service boundary example:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final InventoryRepository inventory;

    public OrderService(
            OrderRepository orders,
            InventoryRepository inventory) {
        this.orders = orders;
        this.inventory = inventory;
    }

    @Transactional
    public void confirmOrder(String orderId) {
        Order order = orders.findById(orderId)
            .orElseThrow(() -> new IllegalArgumentException("Order not found"));

        order.setStatus("CONFIRMED");
        orders.save(order);
        inventory.reserve(order.getProductId(), order.getQuantity());
    }
}
~~~

Both repository calls participate in the same SDN-configured Neo4j transaction. If one operation fails and the exception triggers a rollback, all changes in that transaction are rolled back. If the application defines multiple transaction managers, specify the actual qualifier or bean name of the Neo4j manager instead of relying on defaults.

## 4. Mistakes That Prevent Transaction Annotations from Taking Effect

### Calling an Internal Method Within the Same Class

In default proxy mode, Spring intercepts calls entering the bean from outside through the proxy. One method directly calling another method on the same object bypasses the proxy:

~~~java
@Service
public class OrderService {

    public void process(String orderId) {
        confirm(orderId); // self-invocation: bypasses the transaction proxy
    }

    @Transactional
    public void confirm(String orderId) {
        // Neo4j operations
    }
}
~~~

Move the transaction boundary onto the externally invoked method, or extract the transactional logic into a separate bean.

### Selecting the Wrong Transaction Manager

An application may use both Neo4j and a relational database. If the transaction annotation selects the JDBC transaction manager, SDN operations may not run inside the intended Neo4j transaction. Specify the right qualifier, such as `@Transactional(transactionManager = "neo4jTransactionManager")`, on services operating on the graph.

### Annotation Placed on a Non-Proxied Method

Place the annotation on Spring bean methods invoked through the proxy. Private methods are not intercepted by standard proxies; final methods or how beans are instantiated can also affect proxying depending on proxy mode. Check method visibility, interface/class proxying, and bean construction.

### Transaction Ends Before Asynchronous Work Runs

If a transactional method spawns a thread, callback, or `@Async` task and returns immediately, the method's transaction may already have finished before that task touches Neo4j. Transactions do not automatically propagate across threads. Define the transaction boundary inside the bean executing the asynchronous work itself.

## 5. Checking Rollback Rules and Caught Exceptions

By default in Spring, `RuntimeException` and `Error` trigger rollback; checked exceptions do not trigger rollback automatically. If a method catches an exception and returns normally, the transaction can commit unless it was already marked rollback-only.

Example checked exception requiring rollback:

~~~java
@Transactional(
    rollbackFor = InventoryException.class
)
public void confirmOrder(String orderId) throws InventoryException {
    orders.markConfirmed(orderId);
    inventory.reserve(orderId); // may throw a checked exception
}
~~~

If you catch an exception to log or translate it into a business result, decide explicitly whether the transaction must roll back. Either let an appropriate exception propagate or declare `rollbackFor`. Never swallow an exception and assume Spring will roll back automatically.

A transaction marked rollback-only may fail with `UnexpectedRollbackException` when outer code expects it to commit. When this happens, trace the original exception and where a participating transaction marked rollback-only.

## 6. Reactive Transactions Must Preserve the Publisher Chain

With reactive SDN, transactions attach to the reactive context and subscription lifecycle. A transactional method must return the `Mono` or `Flux` representing the database work:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Mono;

@Service
public class ReactiveOrderService {

    private final ReactiveOrderRepository orders;
    private final ReactiveInventoryRepository inventory;

    public ReactiveOrderService(
            ReactiveOrderRepository orders,
            ReactiveInventoryRepository inventory) {
        this.orders = orders;
        this.inventory = inventory;
    }

    @Transactional(transactionManager = "reactiveTransactionManager")
    public Mono<Void> confirmOrder(String orderId) {
        return orders.findById(orderId)
            .switchIfEmpty(Mono.error(
                new IllegalArgumentException("Order not found")))
            .flatMap(order -> {
                order.setStatus("CONFIRMED");
                return orders.save(order)
                    .then(inventory.reserve(
                        order.getProductId(), order.getQuantity()));
            })
            .then();
    }
}
~~~

In this example, the publisher is returned so Spring manages the transaction until the publisher completes. With Spring Boot, the reactive transaction manager is not auto-configured for Neo4j reactive repositories; declare a `ReactiveNeo4jTransactionManager` bean, commonly named `reactiveTransactionManager`:

~~~java
import org.neo4j.driver.Driver;
import org.springframework.data.neo4j.core.ReactiveDatabaseSelectionProvider;
import org.springframework.data.neo4j.core.transaction.ReactiveNeo4jTransactionManager;

@Bean
ReactiveNeo4jTransactionManager reactiveTransactionManager(
        Driver driver,
        ReactiveDatabaseSelectionProvider databaseSelectionProvider) {
    return new ReactiveNeo4jTransactionManager(
        driver, databaseSelectionProvider);
}
~~~

If using `@EnableReactiveNeo4jRepositories`, its `transactionManagerRef` attribute must point to the exact bean name. When using `@Transactional(transactionManager = "...")`, use the same name as well.

Common mistakes:

- Calling `subscribe()` inside the method and returning `Mono.empty()`: detaches execution from the Spring-managed publisher.
- Calling `block()` inside a reactive flow: blocks the event loop and defeats non-blocking behavior.
- Creating a publisher without returning or composing it into the final publisher: the operation never runs inside the intended transaction.
- Using an imperative transaction manager for reactive repositories: transaction context is not managed per the reactive model.
- Canceling subscriptions: the transaction may roll back if the publisher is canceled before completion.

Compose using `map`, `flatMap`, `then`, and `onErrorResume` with proper semantics, and return the final publisher from the transactional method. Never manually subscribe inside the service.

## 7. Java Driver Transactions Do Not Commit If You Forget to Call commit

When using an explicit Java Driver transaction, `close()` does not mean commit. If a transaction is closed without calling `commit()`, the Driver rolls it back:

~~~java
try (var session = driver.session()) {
    try (var tx = session.beginTransaction()) {
        tx.run("""
            CREATE (:AuditEvent {eventId: $eventId})
            """, Map.of("eventId", eventId));

        tx.commit();
    }
}
~~~

If `tx.commit()` is omitted, changes roll back when the transaction closes.

With managed transactions, `executeWrite()` commits when the callback returns normally and rolls back when the callback throws an exception:

~~~java
try (var session = driver.session()) {
    session.executeWrite(tx -> {
        tx.run("""
            CREATE (:AuditEvent {eventId: $eventId})
            """, Map.of("eventId", eventId)).consume();
        return null; // callback finishes normally: managed transaction commits
    });
}
~~~

Do not return a `Result` object from a transaction callback. Consume records or the summary inside the callback. Managed transactions may be retried by the Driver on transient errors; callbacks must be safe to re-run.

## 8. Why Does the Connection Pool Get Exhausted?

The Driver manages a connection pool and leases connections when sessions execute queries. Pools are bounded; when all eligible connections are busy and no more can be opened, new requests wait. If no connection is acquired within the acquisition timeout, the Driver throws an error.

Common causes:

- Sessions are created and never closed.
- Transactions stay open too long or wait on non-database logic before completing.
- Result streams are read slowly or not properly consumed/closed.
- Code constructs multiple `Driver` instances, each with its own pool, multiplying total connections.
- Concurrent requests exceed pool/server capacity.
- Slow queries or lock contention hold connections longer.
- Aggressive retries amplify connection acquisition attempts while the system is already overloaded.

A session is a resource that must be closed. The `Driver` is thread-safe and should be shared application-wide; sessions are not thread-safe and each worker thread needs its own session. Never share a single session across threads.

## 9. Closing Sessions and Transactions According to Lifecycle

When using the Driver directly, prefer `try-with-resources`:

~~~java
try (var session = driver.session()) {
    var records = session.executeRead(tx ->
        tx.run("""
            MATCH (p:Person)
            RETURN p.personKey AS personKey
            LIMIT 100
            """)
          .list()
    );
}
~~~

Closing the session returns the resource to the pool for reuse. If not using `try-with-resources`, call `session.close()` in a `finally` block.

With Spring-managed SDN repositories and `Neo4jClient`, let the transaction manager manage sessions/transactions. Avoid opening extra Driver sessions manually for the same operation without clear justification.

Driver results are fetched lazily. Holding onto a `Result` while waiting on HTTP calls or slow business logic can keep a session/connection occupied. Materialize records inside the transaction and pass DTOs/plain data to steps outside the database.

## 10. Measuring and Tuning the Connection Pool

The Java Driver lets you configure:

- `withMaxConnectionPoolSize`: maximum connections in the pool. For a direct driver, the limit applies to the pool to that database; for a routing driver, it applies per cluster member.
- `withConnectionAcquisitionTimeout`: maximum time waiting to acquire a connection from the pool.
- `withConnectionTimeout`: maximum time to establish a new socket connection.
- `withMaxTransactionRetryTime`: total duration a managed transaction is permitted to retry.

Standalone Driver configuration example:

~~~java
import java.util.concurrent.TimeUnit;

import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Config;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

Config config = Config.builder()
    .withMaxConnectionPoolSize(100)
    .withConnectionAcquisitionTimeout(10, TimeUnit.SECONDS)
    .withConnectionTimeout(5, TimeUnit.SECONDS)
    .build();

Driver driver = GraphDatabase.driver(
    "neo4j+s://graph.example.com:7687",
    AuthTokens.basic(username, password),
    config
);
~~~

These values only illustrate the configuration API, not a blanket recommendation for all workloads. In Spring Boot, do not create a second `Driver` just to change pool size; customize the application's Driver bean via your Spring Boot/Neo4j Driver version's configuration mechanism.

Do not raise `maxConnectionPoolSize` before understanding why connections are being held. A larger pool increases pressure on Neo4j, especially across multiple application replicas. Calculate total potential connections across all pods/instances and compare against server capacity.

## 11. Distinguishing Timeout Types

| Timeout | Applied layer | What expires? | How to address |
|---|---|---|---|
| Connection timeout | Driver/network | Opening socket to server | Check network, DNS, Bolt endpoint, and server |
| Connection acquisition timeout | Driver pool | Waiting for an idle connection or creating a new one | Check session leaks, long-running queries holding connections, concurrency, and pool capacity |
| Transaction timeout | Neo4j transaction | Transaction execution duration exceeds limit | Optimize queries, shrink transaction scope, or set appropriate timeout |
| Lock acquisition timeout | Neo4j locking | Waiting for a lock exceeds limit | Investigate competing transactions and update order |
| Managed transaction retry time | Driver retry | Retry window for transient errors expired | Check cluster/network/server and callback idempotency |
| HTTP/request timeout | Web server or caller | Caller stops waiting for response | Align deadlines with transactions and cancellation policies |

Do not use connection timeout to address slow Cypher. Do not increase transaction timeout to cure pool exhaustion. Likewise, do not raise HTTP timeout when a database query is blocked on locks or scanning too much data.

## 12. Setting Transaction Timeouts at the Right Layer

With Spring's transaction manager, you can set a timeout at the service boundary if the transaction manager supports timeouts:

~~~java
@Transactional(
    timeout = 5
)
public Order loadOrderGraph(String orderId) {
    return orders.findDetailedOrder(orderId)
        .orElseThrow();
}
~~~

Spring's `timeout` value is specified in seconds. Confirm your SDN transaction manager and version enforce that timeout as expected. A Spring transaction timeout is not the same as a socket connection timeout or an HTTP timeout.

When using the Java Driver directly, you can configure per-transaction timeouts:

~~~java
import java.time.Duration;
import java.util.Map;

import org.neo4j.driver.TransactionConfig;

try (var session = driver.session()) {
    var result = session.executeRead(
        tx -> tx.run("""
                MATCH (o:Order {orderId: $orderId})
                RETURN o
                """, Map.of("orderId", orderId))
            .single(),
        TransactionConfig.builder()
            .withTimeout(Duration.ofSeconds(5))
            .withMetadata(Map.of("operation", "load-order"))
            .build()
    );
}
~~~

A Driver transaction timeout instructs the server to terminate transactions exceeding the configured duration. Metadata helps identify the transaction in `SHOW TRANSACTIONS` and query logs; never put passwords, tokens, or personal data in metadata.

Neo4j also provides server-side defaults:

~~~properties
db.transaction.timeout=30s
db.lock.acquisition.timeout=5s
~~~

`db.transaction.timeout` sets the default transaction timeout if a client specifies none; `0` disables the default limit. A custom timeout sent by the Driver can override the server default. `db.lock.acquisition.timeout` caps wait time for a lock. Adjust these settings per DBMS operational policy and evaluate impacts on every application sharing the database.

## 13. Do Not Confuse Transaction Timeout with Retry Duration

A Driver managed transaction can automatically re-run its callback on transient errors, such as temporary server unavailability. `withMaxTransactionRetryTime` bounds the total time the Driver spends retrying. It is not a cap on how long a single Cypher query may run on the server.

Because the callback may execute multiple times:

- Put only safely re-executable database operations inside the callback.
- Do not send emails, call payment gateways, or publish messages directly inside the callback if those operations are not idempotent.
- Do not mutate global variables or accumulate external side effects outside the transaction.
- Use idempotency keys or the outbox pattern when transactions must coordinate with external systems.

If the callback fails due to a non-retryable business error, let an appropriate exception propagate and handle it via rollback rules. Never infinitely retry a data or configuration error.

## 14. Investigating Active Transactions and Lock Waits

When suspecting a transaction is holding connections or waiting too long for locks, inspect with an operator account:

~~~cypher
SHOW TRANSACTIONS YIELD *;
~~~

Look for transactions with long elapsed times, current queries, wait states, metadata, or client details. If multiple transactions are waiting on locks, inspect queries modifying shared nodes/relationships, write ordering, and transaction duration.

Neo4j limits concurrent transactions. Hitting the limit can yield status code:

~~~text
Neo.TransientError.Transaction.MaximumTransactionLimitReached
~~~

Lock acquisition timeouts can appear as:

~~~text
Neo.TransientError.Transaction.LockAcquisitionTimeout
~~~

These indicate server-side transaction capacity or lock contention, not proof of client-side pool exhaustion. Check both layers with metrics and logs. Do not raise concurrent transaction limits or disable lock timeouts before identifying the offending queries and workloads.

## 15. Diagnosing Timeouts by Symptom

| Symptom/log | Possible cause | What to check |
|---|---|---|
| Error waiting on connection acquisition | Pool failed to lease a connection in time | Session leaks, long-open transactions, pool size, concurrency |
| Connection timeout opening socket | Unable to establish new connection | Network, Bolt port, DNS, server load |
| Query terminated by server due to transaction timeout | Transaction exceeded limit | `db.transaction.timeout`, custom transaction timeout, query plan |
| Lock acquisition timeout | Transaction waited on lock | `SHOW TRANSACTIONS`, writer contention, transaction scope |
| `MaximumTransactionLimitReached` | DBMS hit concurrent transaction limit | Total concurrency, long-running transactions, server capacity |
| `ConnectionReadTimeoutException` | Client received no data within server's connection read timeout | Slow query/stream, server/network, connection state |
| HTTP 504 yet query may still be running | HTTP deadline shorter than database work or cancellation did not propagate as expected | Web timeout, reactive cancellation, transaction timeout |
| `UnexpectedRollbackException` | Transaction was marked rollback-only | Prior exception, nested/participating transactions, rollback rules |

Read the root cause and Neo4j error code instead of relying solely on HTTP status. If a request timeout occurs after commit finished but the response was lost, the client may not know whether the write succeeded. For retryable write operations, design idempotency to avoid creating duplicate data.

## 16. Common Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming zero returned records means transaction rolled back | Query may match zero rows yet still commit | Check parameters, match count, and query counters |
| Placing `@Transactional` on a method and calling it internally within the same class | Call bypasses proxy | Extract bean or put boundary on externally called method |
| Using JDBC transaction manager for SDN operations | Neo4j transactions are not managed as expected | Specify the Neo4j transaction manager |
| Catching and swallowing exceptions inside a transaction | Transaction may commit partially executed logic | Rethrow exception or configure rollback rules |
| Throwing a checked exception expecting default rollback | Spring does not roll back checked exceptions by default | Configure `rollbackFor` appropriately |
| Calling `subscribe()` inside a reactive service | Work detaches from the transaction publisher | Compose publishers and return `Mono`/`Flux` |
| Forgetting `tx.commit()` with explicit Driver transactions | Transaction rolls back on close | Call commit explicitly or use managed transactions |
| Failing to close Driver sessions | Connections/sockets leak, pool exhausts | Use `try-with-resources` or `finally` |
| Sharing one session across multiple threads | Race conditions and session/transaction errors | Create a session per thread; share the `Driver` |
| Creating a Driver per request | Excessive pools and connections | Use a singleton `Driver` |
| Increasing pool size to fix slow queries | Server takes heavier load while queries remain slow | Measure connection hold time, optimize queries and transactions |
| Adjusting connection timeout to fix query timeouts | Tuning the wrong layer | Pick the right timeout per the comparison table |
| Raising transaction timeout without checking lock waits | Transactions hold locks even longer | Investigate contention and waiting queries |
| Retrying callbacks with external side effects | Emails/payments/messages sent multiple times | Make callbacks idempotent and use outbox when needed |

## 17. Troubleshooting Process from Symptom to Root Cause

1. Confirm whether the operation actually matched data and produced updates by checking parameters, record counts, and query counters.
2. Verify the transaction boundary: is the method called through a Spring proxy, using the right Neo4j transaction manager, and completing normally?
3. Inspect exceptions/rollback rules, especially checked exceptions, swallowed exceptions, and rollback-only transactions.
4. When using the Driver directly, confirm explicit transactions call `commit()` and all sessions/transactions are closed.
5. In reactive flows, verify publishers are returned without manual `subscribe()` or `block()`, and cancellation is handled.
6. If the pool exhausts, check for session leaks, unconsumed result streams, long transactions, and multiple `Driver` instances.
7. Measure connection acquisition wait, query latency, concurrency, and pool utilization before changing pool size.
8. Distinguish connection timeout, acquisition timeout, transaction timeout, lock timeout, retry time, and HTTP deadlines.
9. Use `SHOW TRANSACTIONS YIELD *`, query logs, and status codes to pinpoint resource-holding queries/transactions.
10. Tune only the right timeout or pool layer after gathering measurements; re-run representative workloads and monitor errors, latency, lock waits, and connection counts.

## 18. Self-Check

1. Why can a `MATCH ... SET` query succeed without updating any properties?
2. Why does `@Transactional` have no effect when one method calls another transactional method in the same class?
3. How does Spring's default rollback behavior differ between runtime exceptions and checked exceptions?
4. Why must a reactive service return a publisher instead of calling `subscribe()` itself?
5. What happens when closing an explicit Driver transaction without calling `commit()`?
6. Why should `Driver` be shared while sessions must be closed and never shared across threads?
7. How does connection acquisition timeout differ from transaction timeout?
8. When should you inspect `db.lock.acquisition.timeout` instead of increasing the connection pool?
9. Why must managed transaction callbacks be idempotent?
10. When an HTTP request times out, why might the client not know whether the write committed?

When SDN exhibits ineffective transactions, pool exhaustion, or query timeouts, determine first whether the transaction actually ran and committed, whether connections are returned to the pool, or whether a specific deadline expired. Fix transaction boundaries and rollback rules properly; close sessions/transactions according to their lifecycle; and only then tune pools or timeouts based on measurements. A layered approach avoids overloading Neo4j and making incidents harder to diagnose.

References:

- [Spring Framework – Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html)
- [Spring Framework – Rolling Back a Declarative Transaction](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html)
- [Spring Boot – Working with Neo4j repositories and reactive transaction management](https://docs.spring.io/spring-boot/reference/data/nosql.html)
- [Spring Data Neo4j – Neo4jTransactionManager API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/Neo4jTransactionManager.html)
- [Neo4j Java Driver – Run your own transactions](https://neo4j.com/docs/java-manual/current/transactions/)
- [Neo4j Java Driver – Config.ConfigBuilder API](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/Config.ConfigBuilder.html)
- [Neo4j Operations Manual – Database transactions](https://neo4j.com/docs/operations-manual/current/database-internals/transaction-management/)
- [Neo4j Operations Manual – Concurrent data access and lock timeout](https://neo4j.com/docs/operations-manual/current/database-internals/concurrent-data-access/)
- [Neo4j Status Codes – Errors](https://neo4j.com/docs/status-codes/current/errors/all-errors/)
