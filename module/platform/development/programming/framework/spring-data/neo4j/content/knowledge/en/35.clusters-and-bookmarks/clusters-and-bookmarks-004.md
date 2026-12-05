# Bookmarks and the Role of Neo4jBookmarkManager

## Objectives

After this lesson, you will be able to:

- Explain which Neo4j state a bookmark represents and why it supports causal consistency.
- Distinguish bookmarks from transactions, sessions, locks, and business data.
- Describe how the Neo4j Java Driver manages bookmarks within a single session and across multiple sessions.
- Understand why Spring Data Neo4j (SDN) typically manages bookmarks automatically without extra configuration.
- Use `Neo4jBookmarkManager` to create a manager, seed initial bookmarks, and disable bookmark management when justified.
- Capture bookmarks after commit and seed bookmarks when an application starts or hands off work.
- Apply bookmarks in both imperative and reactive applications.
- Recognize costs, limitations, and common configuration mistakes.

## 1. What Problem Do Bookmarks Solve?

Neo4j can run as a single instance or as a cluster. In a cluster, write transactions are executed on the primary and changes are then propagated to other members. A read query routed to a member that has not yet received the latest changes may see stale state if that query does not carry dependency information about the prior write.

A bookmark is a token representing a committed state of the database. When the next transaction uses that bookmark, Neo4j guarantees the query runs only after the state represented by the bookmark has been applied where the query executes.

Example:

1. Service A creates an Order and the transaction commits.
2. Neo4j returns a bookmark for the post-commit state.
3. Service B receives a request to read the newly created Order.
4. Service B opens a session with the bookmark from step 2.
5. Neo4j waits until the member handling the query reaches at least that state before executing the read query.

As a result, Service B can read the just-committed changes without relying on the query happening by chance to be routed to the same server that performed the write.

### Causal Flow

~~~mermaid
sequenceDiagram
    participant A as Write transaction
    participant P as Neo4j primary
    participant BM as Bookmark manager
    participant R as Read transaction
    participant F as Neo4j read member

    A->>P: Write Order
    P-->>A: Commit succeeded
    P-->>BM: New bookmark
    BM->>BM: Store new causal state
    R->>BM: Fetch known bookmarks
    BM-->>R: Bookmark
    R->>F: Open transaction with bookmark
    F->>F: Wait for required state to be applied
    F-->>R: Consistent read result
~~~

Bookmarks are especially important when independent transactions need to observe each other's changes. Within the same session, the driver already chains transactions causally.

## 2. What Is a Bookmark Not?

Bookmarks are easily confused with several other concepts:

| Concept | Role | How it differs from a bookmark |
|---|---|---|
| Transaction | Group of operations that commit or roll back together | A bookmark is only produced after commit to describe committed state |
| Session | Execution context for queries and transactions | A session manages bookmarks internally across its transactions |
| Lock | Protects data during concurrent access | A bookmark does not lock nodes, relationships, or properties |
| Version | Detects competing updates on an entity | A bookmark does not detect lost updates |
| Timestamp | Point in time when an event occurs | A bookmark is an opaque token, not a clock or business ordering |
| Snapshot | A point-in-time capture of data | A bookmark does not freeze the database into a long-lived snapshot |

Bookmarks also do not replace transactions. If you need to create an Order and deduct Stock as an atomic unit, put them in the same transaction. If you need to prevent two people from concurrently updating the same entity, use optimistic locking or an appropriate concurrency control mechanism.

## 3. Causal Consistency Within a Single Session

The Neo4j Java Driver automatically manages bookmarks between transactions in the same session. After the first transaction commits, subsequent transactions in the session can read its results.

Example:

~~~java
try (var session = driver.session()) {

    session.executeWrite(tx -> {
        tx.run("""
            CREATE (:Person {id: $id, name: $name})
            """,
            Map.of("id", "p-101", "name", "An")
        ).consume();

        return null;
    });

    // The second transaction in the same session can read the just-written changes.
    String name = session.executeRead(tx ->
        tx.run("""
            MATCH (p:Person {id: $id})
            RETURN p.name AS name
            """,
            Map.of("id", "p-101")
        ).single().get("name").asString()
    );
}
~~~

There is no need to retrieve and pass bookmarks back between transactions in the same session. The driver handles this.

If operations belong to the same business unit and can share a transaction, prefer a single transaction. If they require separate transactions yet stay within the same session, the driver already supports causal chaining.

## 4. When Do You Need to Pass Bookmarks Between Sessions?

An independent session may not know about transactions committed in another session. If session B must see results just created by session A, pass the bookmarks from A to B.

Example with the Java Driver:

~~~java
import java.util.Map;
import java.util.Set;

import org.neo4j.driver.Bookmark;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

Set<Bookmark> bookmarks;

try (Session writer = driver.session(
        SessionConfig.builder()
            .withDatabase("neo4j")
            .build()
)) {
    writer.executeWrite(tx -> {
        tx.run("""
            CREATE (:Invoice {id: $id, amount: $amount})
            """,
            Map.of("id", "inv-501", "amount", 250)
        ).consume();

        return null;
    });

    bookmarks = writer.lastBookmarks();
}

try (Session reader = driver.session(
        SessionConfig.builder()
            .withDatabase("neo4j")
            .withBookmarks(bookmarks)
            .build()
)) {
    Integer amount = reader.executeRead(tx ->
        tx.run("""
            MATCH (i:Invoice {id: $id})
            RETURN i.amount AS amount
            """,
            Map.of("id", "inv-501")
        ).single().get("amount").asInt()
    );
}
~~~

Key points:

- The write session retrieves bookmarks after the transaction commits.
- The read session receives bookmarks via `SessionConfig.Builder.withBookmarks(...)`.
- The first transaction of the read session waits for the required state to be applied.
- Only use bookmarks belonging to the database corresponding to the read work.
- You can combine multiple bookmarks from independent sessions into a single set.

Without a bookmark, the read session still runs normally, though in a cluster it may lack the guarantee of immediately seeing changes from a transaction in another session.

## 5. Bookmarks in Spring Data Neo4j

SDN integrates bookmark management with the transaction infrastructure. Under normal configuration, you do not need to create, read, or pass bookmarks manually between repository calls.

SDN uses internal bookmarks to support causal consistency. Subsequent transactions on the same thread or within the same reactive stream can read changes committed by the prior transaction.

Example:

~~~java
@Service
public class InvoiceService {

    private final InvoiceRepository invoices;
    private final InvoiceSummaryRepository summaries;

    public InvoiceService(
            InvoiceRepository invoices,
            InvoiceSummaryRepository summaries
    ) {
        this.invoices = invoices;
        this.summaries = summaries;
    }

    @Transactional
    public InvoiceSummary createAndReadSummary(Invoice invoice) {
        invoices.save(invoice);

        // The same transaction can read the newly written data.
        return summaries.findSummaryByInvoiceId(invoice.getId())
            .orElseThrow();
    }
}
~~~

In the example above, both repositories participate in the same Spring transaction. No separate bookmark is needed between them.

If two service methods run in two independent transactions or two independent sessions, determine whether they need a causal relationship. If they do, the bookmark manager is the mechanism by which SDN and the driver coordinate that state.

### What Does Neo4jBookmarkManager Do?

The interface resides in package:

~~~java
import org.springframework.data.neo4j.core.transaction.Neo4jBookmarkManager;
~~~

`Neo4jBookmarkManager` is responsible for storing, updating, and providing bookmarks for Neo4j transactions. Main factory methods:

| Factory method | Purpose |
|---|---|
| `create()` | Creates the default imperative bookmark manager |
| `create(Supplier<Set<Bookmark>>)` | Creates a manager with initial bookmarks provided by a supplier |
| `createReactive()` | Creates a bookmark manager for reactive configurations |
| `createReactive(Supplier<Set<Bookmark>>)` | Creates a reactive manager with initial bookmarks |
| `noop()` | Creates a manager that ignores all bookmarks |

The manager receives new bookmarks after commit and provides known bookmarks for the next transaction. Normally, the transaction manager performs this update; there is no need to call `updateBookmarks` directly in business code.

Distinguish the three API types:

| API | Role |
|---|---|
| `org.neo4j.driver.Bookmark` | Opaque token representing committed state |
| `org.neo4j.driver.BookmarkManager` | Java Driver's bookmark manager contract, attachable to `SessionConfig` or `QueryConfig` |
| `org.springframework.data.neo4j.core.transaction.Neo4jBookmarkManager` | SDN's manager contract, used by `Neo4jTransactionManager` and `ReactiveNeo4jTransactionManager` |

These types belong to two different integration layers. When using SDN repositories or templates, configure `Neo4jBookmarkManager`. When using Java Driver sessions directly, you can pass bookmarks via `SessionConfig.Builder.withBookmarks(...)` or configure a driver `BookmarkManager` on the session. Do not mistakenly pass an SDN manager into an API that only accepts the driver's manager.

## 6. Using the Default Bookmark Manager

If the application does not need to receive bookmarks from external systems or persist bookmarks across restarts, let SDN use the default configuration.

There is no need to define a `Neo4jBookmarkManager` bean just to enable bookmarks. This is the right choice for most applications using repositories, `Neo4jTemplate`, or `Neo4jClient` with the transaction manager configured by SDN/Spring Boot.

Situations where custom configuration is needed:

- The application receives bookmarks from another process or service.
- The application needs to persist bookmarks after commit to hand off to another instance.
- A workflow needs to start from a database state confirmed by an earlier job.
- The application wants to proactively capture bookmarks to serve a special coordination flow.

## 7. Seeding Bookmarks When Initializing the Transaction Manager

Some systems save post-commit bookmarks into a persistent store. When the application starts up or when a new workflow begins, saved bookmarks can be loaded into the manager so new transactions start from the appropriate causal state.

Suppose the application has an abstraction:

~~~java
import java.util.Set;

public interface BookmarkStore {

    Set<String> load();

    void save(Set<String> bookmarks);
}
~~~

Configure the manager with a supplier:

~~~java
import java.util.Set;
import java.util.stream.Collectors;

import org.neo4j.driver.Bookmark;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.transaction.Neo4jBookmarkManager;

@Configuration
public class BookmarkConfiguration {

    @Bean
    Neo4jBookmarkManager neo4jBookmarkManager(BookmarkStore store) {
        return Neo4jBookmarkManager.create(() ->
            store.load().stream()
                .map(Bookmark::from)
                .collect(Collectors.toSet())
        );
    }
}
~~~

The supplier returns the initial set of bookmarks. If there are no bookmarks yet, return an empty set. `Neo4jBookmarkManager` ensures supplier calls are managed safely inside the manager; however, the `BookmarkStore` implementation must still be thread-safe for concurrent access.

If configuring the transaction manager manually, pass the same `Neo4jBookmarkManager` instance into the transaction manager:

~~~java
import org.neo4j.driver.Driver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.DatabaseSelectionProvider;
import org.springframework.data.neo4j.core.transaction.Neo4jBookmarkManager;
import org.springframework.data.neo4j.core.transaction.Neo4jTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class Neo4jTransactionConfiguration {

    @Bean
    PlatformTransactionManager transactionManager(
            Driver driver,
            DatabaseSelectionProvider databaseSelectionProvider,
            Neo4jBookmarkManager bookmarkManager
    ) {
        return new Neo4jTransactionManager(
            driver,
            databaseSelectionProvider,
            bookmarkManager
        );
    }
}
~~~

If constructing `Neo4jClient` manually via its builder, configure the same manager instance with `withNeo4jBookmarkManager(...)`. The transaction manager and client must share the same manager so bookmark state is coordinated consistently.

If the application uses Spring Boot auto-configuration, inspect the existing configuration before declaring a custom transaction manager. Do not replace the default configuration just to use normal bookmarking.

## 8. Capturing Bookmarks After Transaction Commit

SDN publishes `Neo4jBookmarksUpdatedEvent` after the transaction manager physically commits successfully and receives new bookmarks from the cluster. `event.getBookmarks()` returns the set of new bookmarks attached to the event, not a chronologically ordered list for the application to compare tokens.

The application can listen for the event to save bookmarks to its own store:

~~~java
import java.util.Set;
import java.util.stream.Collectors;

import org.neo4j.driver.Bookmark;
import org.springframework.context.ApplicationListener;
import org.springframework.stereotype.Component;
import org.springframework.data.neo4j.core.transaction.Neo4jBookmarksUpdatedEvent;

@Component
public class BookmarkCapture
        implements ApplicationListener<Neo4jBookmarksUpdatedEvent> {

    private final BookmarkStore bookmarkStore;

    public BookmarkCapture(BookmarkStore bookmarkStore) {
        this.bookmarkStore = bookmarkStore;
    }

    @Override
    public void onApplicationEvent(Neo4jBookmarksUpdatedEvent event) {
        Set<String> values = event.getBookmarks().stream()
            .map(Bookmark::value)
            .collect(Collectors.toSet());

        bookmarkStore.save(values);
    }
}
~~~

The event is published after the transaction has committed. Bookmarks in the event can be used to seed a transaction manager or passed to another component that needs to continue work from the committed state. The example above assumes updates within the same workflow are serialized. If multiple transactions of the same workflow can commit concurrently, serialize bookmark writes or store a workflow sequence/version alongside them; do not sort bookmarks by comparing token strings because bookmarks are opaque.

Persist bookmarks in a thread-safe manner. If bookmarks must survive restarts or transfer across multiple application instances, the store must be durable and have appropriate atomic update rules.

Do not overwrite newer bookmarks with a late-arriving older event. If multiple transactions complete concurrently, the bookmark store must handle updates according to workflow ordering or proper version management; do not assume events always arrive in business order.

## 9. Bookmark Manager and Multi-Instance Applications

An in-memory `Neo4jBookmarkManager` only manages state known to that application instance. If an application has multiple pods or multiple independent processes, the manager in pod A does not automatically share state with the manager in pod B.

If a workflow writes in pod A and then reads in pod B, you can use one of these approaches:

- Pass the bookmark along with workflow metadata to pod B.
- Save the bookmark in a shared store and seed the next manager or session.
- Have a workflow orchestrator hold the bookmark and pass it to the read step.

Flow example:

~~~text
Pod A
  |
  | writes data and commits
  v
Neo4j returns bookmark
  |
  | stores bookmark with workflow ID
  v
Shared bookmark store
  |
  | next step fetches bookmark
  v
Pod B
  |
  | opens transaction with seeded bookmark
  v
Reads state after Pod A's write
~~~

There is no need to share bookmarks across all requests. Only forward bookmarks when the next step genuinely depends on the previous commit result.

When persisting bookmarks durably, bind them to the appropriate database and workflow. Do not use a single bookmark as a global token across all tenants, all databases, or all business flows without defining scope.

## 10. Reactive Bookmark Management

SDN provides a bookmark manager for reactive transactions:

~~~java
@Bean
Neo4jBookmarkManager reactiveBookmarkManager() {
    return Neo4jBookmarkManager.createReactive();
}
~~~

The reactive transaction manager receives the same manager:

~~~java
import org.neo4j.driver.Driver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.ReactiveDatabaseSelectionProvider;
import org.springframework.data.neo4j.core.transaction.Neo4jBookmarkManager;
import org.springframework.data.neo4j.core.transaction.ReactiveNeo4jTransactionManager;
import org.springframework.transaction.ReactiveTransactionManager;

@Bean
ReactiveTransactionManager reactiveTransactionManager(
        Driver driver,
        ReactiveDatabaseSelectionProvider databaseSelectionProvider,
        Neo4jBookmarkManager reactiveBookmarkManager
) {
    return new ReactiveNeo4jTransactionManager(
        driver,
        databaseSelectionProvider,
        reactiveBookmarkManager
    );
}
~~~

If configuring `ReactiveNeo4jClient` manually, pass the same manager instance via `withNeo4jBookmarkManager(...)`.

In reactive flows, bookmark management integrates with the publisher's transaction context. Keep dependent operations in the same pipeline when possible:

~~~java
return reactiveInvoices.save(invoice)
    .then(reactiveSummaries.findSummaryByInvoiceId(invoice.getId()))
    .switchIfEmpty(Mono.error(
        new IllegalStateException("Invoice summary not found")
    ));
~~~

Do not call `block()` to retrieve bookmarks or wait for transactions in a reactive pipeline. Let SDN and the reactive transaction manager manage the transaction lifecycle.

## 11. When Should Bookmark Management Be Disabled?

SDN provides:

~~~java
@Bean
Neo4jBookmarkManager neo4jBookmarkManager() {
    return Neo4jBookmarkManager.noop();
}
~~~

`noop()` ignores bookmarks: the manager neither supplies previous bookmarks nor retains new ones.

In a cluster, disabling bookmarks can cause the application to read stale data after a write transaction in another session. This can lead to business decisions based on outdated data or overwriting newer state.

Only consider `noop()` when:

- The application tolerates eventual consistency and stale reads.
- Flows do not need to immediately read data just written by another transaction.
- The application already has synchronization or retry mechanisms aligned with business rules.
- Reducing the cost of waiting for causal consistency yields a measurable benefit.

On a single Neo4j instance, bookmarks may not make a noticeable difference. Still, do not disable bookmarks simply as a premature optimization before measuring performance and defining consistency requirements.

## 12. Costs and Limitations of Bookmarks

Bookmarks may require a transaction to wait until a cluster member applies the necessary state. This supports causal consistency, though it can increase latency.

| Scenario | Approach |
|---|---|
| Multiple operations belonging to the same business unit | Group within a single transaction |
| Sequential transactions within the same session | Let the driver manage bookmarks automatically |
| Independent transactions needing to read each other's results | Pass bookmarks between sessions or use a shared manager |
| Two unrelated transactions | No need to enforce a causal chain |
| Multiple pods needing to continue the same workflow | Capture and persist bookmarks to pass forward |
| System tolerates stale reads | May consider `noop()` after evaluating risks |

Bookmarks do not solve every concurrency problem. They do not:

- Lock data.
- Prevent two transactions from editing the same node concurrently.
- Replace `@Version`.
- Make distributed transactions across multiple databases atomic.
- Replace retries, idempotency, or conflict handling.
- Keep data immutable like a historical snapshot.

If you need to detect two users editing the same Document simultaneously, use optimistic locking. If you need multiple write steps to succeed or fail together, use a transaction. Bookmarks only coordinate causal state between transactions.

## 13. Common Mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| Read session does not see data just written in another session | Bookmarks not passed or managers do not share state | Pass bookmarks from write session to read session |
| Assuming a bookmark is a timestamp | Treating the token as time | Treat bookmarks as opaque tokens; do not parse their values |
| Manually managing bookmarks within the same session | Unaware the driver already causal-chains within a session | Let the driver manage transactions inside the same session |
| Manager does not receive new bookmarks | Client and transaction manager use two different instances | Use the same `Neo4jBookmarkManager` instance |
| Stale reads across multiple pods | Bookmark manager exists only in each pod's memory | Capture and seed bookmarks via a shared store |
| Old bookmark overwrites newer bookmark | Store updates in event arrival order | Merge bookmark sets or enforce version control |
| Stale reads after disabling bookmarks | Using `noop()` in a cluster requiring causal consistency | Re-enable bookmarks or revise consistency requirements |
| Passing bookmarks to the wrong database | Not scoping bookmarks properly | Bind bookmarks to the appropriate database/workflow |
| Increased latency after enabling bookmarks | Transactions must wait for state replication | Batch operations in transactions and chain only dependent operations |
| Using bookmarks to prevent lost updates | Confusing causal consistency with optimistic locking | Use `@Version` or a dedicated concurrency mechanism |

## 14. Practice Exercises

Suppose an application has two services:

- `InvoiceWriter` creates an `Invoice` in a transaction.
- `InvoiceReader` reads the `Invoice` in another session right after the writer finishes.

Exercises:

1. Write a query to create an `Invoice` using the Java Driver.
2. After commit, retrieve the bookmarks from the write session.
3. Open a read session with `withBookmarks(...)`.
4. Read the `Invoice` and verify the newly created data appears.
5. Remove `withBookmarks(...)` to observe behavior on a cluster.
6. Run two independent, unrelated transactions and determine when bookmarks are unnecessary.
7. Configure the default `Neo4jBookmarkManager` in SDN.
8. Write an `ApplicationListener` that receives `Neo4jBookmarksUpdatedEvent`.
9. Save bookmarks to a `BookmarkStore` and seed the manager via a supplier.
10. If using reactive repositories, configure `createReactive()` and verify operations within the same reactive stream.

Self-check questions:

- What does a bookmark represent after a transaction commits?
- Why can a transaction within the same session read prior changes without manually passing bookmarks?
- When is `withBookmarks(...)` necessary?
- How does `Neo4jBookmarkManager` differ from the Neo4j Java Driver's `Bookmark`?
- Why does SDN usually not require custom bookmark configuration for clusters?
- At what moment is `Neo4jBookmarksUpdatedEvent` published?
- What is the responsibility of the `Supplier` passed to `Neo4jBookmarkManager.create(...)`?
- Why can `noop()` cause stale reads in a cluster?
- Do bookmarks prevent lost updates or lock nodes?
- What needs to be done so a workflow running on another pod can still read committed changes?

## Conclusion

A bookmark is a token representing a committed state of Neo4j. It enables a subsequent transaction to wait until the required state is applied before reading, thereby supporting causal consistency across independent sessions or transactions.

Spring Data Neo4j manages bookmarks automatically in standard configurations. `Neo4jBookmarkManager` provides factory methods to use the default manager, seed initial bookmarks, create a reactive variant, or disable bookmark management. When coordinating work across multiple instances, an application can capture `Neo4jBookmarksUpdatedEvent`, persist the bookmarks, and seed the manager for subsequent steps.

Use bookmarks only for operations that genuinely depend on previously committed state. Bookmarks do not replace transactions, optimistic locking, or conflict resolution mechanisms; unnecessary chaining can increase cluster latency.

## References

- [Spring Data Neo4j FAQ: Using a Neo4j cluster instance and bookmark management](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j API: Neo4jBookmarkManager](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/Neo4jBookmarkManager.html)
- [Spring Data Neo4j API: Neo4jTransactionManager](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/Neo4jTransactionManager.html)
- [Spring Data Neo4j API: ReactiveNeo4jTransactionManager](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/ReactiveNeo4jTransactionManager.html)
- [Neo4j Java Driver Manual: Coordinate parallel transactions with bookmarks](https://neo4j.com/docs/java-manual/current/bookmarks/)
- [Neo4j Java Driver API: Bookmark](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/Bookmark.html)
- [Neo4j Java Driver API: SessionConfig.Builder.withBookmarks](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/SessionConfig.Builder.html)