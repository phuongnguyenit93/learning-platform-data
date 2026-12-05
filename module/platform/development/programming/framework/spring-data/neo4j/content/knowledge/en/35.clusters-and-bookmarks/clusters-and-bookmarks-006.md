# Sharing Bookmarks Between Requests or Application Instances When Needed

A Neo4j bookmark is a token representing a committed state of the database. When a subsequent transaction receives a bookmark from a previous transaction, Neo4j ensures the subsequent transaction runs only after the referenced state has been applied on the server serving it. This mechanism provides causal consistency, typically used when one workflow writes data and another flow reads or continues processing that data.

Spring Data Neo4j (SDN) already manages bookmarks automatically for SDN-managed transactions. Within a single application context, imperative or reactive operations under the same transaction manager can continue reading previously committed changes without manually passing tokens across individual repository calls. Manual sharing is only needed when a causal chain crosses a boundary that the default bookmark manager cannot share across, such as multiple JVMs, multiple services, or application instances running in parallel.

## 1. What Problem Do Bookmarks Solve?

In a Neo4j cluster, a write may be executed on the primary and then propagated to secondaries/readers. A read transaction starting immediately afterward on another server needs to know about the state created by the prior write.

Example:

1. Service A creates an Order node and commits the transaction.
2. Service B receives a notification containing the newly created `orderId`.
3. Service B reads the Order to perform the next processing step.
4. If the read transaction lacks a causal relationship with the prior write, it might hit a reader that has not yet applied that change.

Bookmarks tell the read transaction to wait until the state of the write transaction has been applied before executing the dependent query.

~~~mermaid
sequenceDiagram
    participant A as Service A
    participant P as Neo4j primary
    participant R as Neo4j reader
    participant B as Service B
    A->>P: CREATE Order
    P-->>A: Commit + bookmark
    A->>B: orderId + bookmark
    B->>R: Read Order with bookmark
    R->>R: Wait for state to be applied
    R-->>B: Return committed Order
~~~

A bookmark does not contain node or relationship data. It is a reference to a committed database state used by the driver and Neo4j to coordinate causal ordering.

## 2. When Is Manual Bookmark Sharing Unnecessary?

With modern SDN, bookmark management is enabled automatically. In most applications, there is no need to add bookmark management annotations, create a `BookmarkManager` manually, or attach tokens to every request.

Common scenarios:

- Multiple repository methods within the same Spring transaction: they share the same transaction.
- Multiple sequential SDN transactions within the same imperative or reactive processing flow: SDN manages bookmarks so later transactions see prior changes.
- Queries running within the same Neo4j Driver session: the driver maintains causal chaining between transactions in that session.
- Requests handled by the same application instance and the same SDN transaction manager: SDN's bookmark manager maintains the state it has received.

Example of a standard SDN use case:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final ShipmentRepository shipments;

    public OrderService(
            OrderRepository orders,
            ShipmentRepository shipments) {
        this.orders = orders;
        this.shipments = shipments;
    }

    @Transactional
    public Shipment createOrderAndShipment(Order order) {
        Order savedOrder = orders.save(order);
        return shipments.save(new Shipment(savedOrder.getOrderId()));
    }
}
~~~

Both repository operations participate in the same transaction. There is no need to retrieve bookmarks between the two `save` calls.

If two transactions are independent yet still managed by the same SDN transaction manager, let SDN handle them first. Only add manual sharing when there is a real boundary between independent processes or transaction managers.

## 3. The Default Bookmark Manager Does Not Auto-Share Across JVMs

Each application instance has its own Spring context and transaction manager. The default bookmark manager keeps state in memory within that instance. Therefore:

- Instance A knows bookmarks from transactions committed through transaction manager A.
- Instance B has its own bookmark manager and does not automatically know bookmarks A just received.
- Restarting an instance loses in-memory bookmark manager state.
- Rolling deployments may run old and new versions simultaneously, each with its own manager.

If one request writes on instance A and a dependent request is processed on instance B, the causal dependency must be passed through a shared channel. That channel may be an internal message, a shared store, or a workflow orchestration mechanism.

Do not equate multiple instances connecting to the same Neo4j cluster with them automatically sharing bookmarks. The driver may route to the same cluster, yet the in-memory bookmark managers in each process remain independent objects.

## 4. Two Ways to Transfer Bookmarks Across Application Boundaries

| Pattern | How it works | When appropriate |
|---|---|---|
| Explicit workflow propagation | Producer sends bookmarks with a message/command; consumer uses them for the dependent transaction | A specific request or event has a causal link to a particular write |
| Shared bookmark store | Instances write committed bookmarks to a shared store; another instance's transaction manager fetches them to seed transactions | Multiple instances or multiple services need to share causal state |

Not every query needs a bookmark. Only pass bookmarks for operations that genuinely depend on state created by a previous transaction. Independent queries do not need to wait on each other.

## 5. Passing Bookmarks Explicitly with the Neo4j Java Driver

When using the Java Driver directly, a session can receive one or more initial bookmarks via `SessionConfig.Builder.withBookmarks(...)`.

Example of a producer retrieving bookmarks after writing:

~~~java
import java.util.Set;

import org.neo4j.driver.Bookmark;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

public Set<String> createOrderAndGetBookmarks(Driver driver) {
    try (var session = driver.session(
            SessionConfig.builder().withDatabase("neo4j").build())) {

        session.executeWrite(tx -> {
            tx.run("""
                    CREATE (:Order {orderId: $orderId})
                    """,
                    java.util.Map.of("orderId", "order-42"))
                .consume();
            return null;
        });

        return session.lastBookmarks().stream()
            .map(Bookmark::value)
            .collect(java.util.stream.Collectors.toUnmodifiableSet());
    }
}
~~~

The producer can attach the set of bookmark values to an internal message alongside `orderId`. The consumer converts those strings back into `Bookmark` objects and configures its session:

~~~java
import java.util.Set;
import java.util.stream.Collectors;

import org.neo4j.driver.Bookmark;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

public void readOrderAfterWrite(
        Driver driver, String orderId, Set<String> bookmarkValues) {

    Set<Bookmark> bookmarks = bookmarkValues.stream()
        .map(Bookmark::from)
        .collect(Collectors.toUnmodifiableSet());

    try (var session = driver.session(
            SessionConfig.builder()
                .withDatabase("neo4j")
                .withBookmarks(bookmarks)
                .build())) {

        session.executeRead(tx -> tx.run("""
                MATCH (o:Order {orderId: $orderId})
                RETURN o
                """,
                java.util.Map.of("orderId", orderId))
            .single());
    }
}
~~~

`Session.lastBookmarks()` returns the session's bookmarks. Use `Bookmark.value()` to store or transmit tokens as strings and `Bookmark.from(value)` to reconstruct bookmarks in the consumer. The example above illustrates an imperative Driver session; if all operations use SDN repositories, there is no need to open an extra standalone Driver session solely to pass bookmarks.

## 6. Capturing Bookmark Events Published by SDN

SDN provides `Neo4jBookmarksUpdatedEvent`. This event is published after the transaction manager physically commits a transaction successfully and receives new bookmarks from the cluster. Applications can listen to this event to forward bookmarks into a shared store or messaging system.

~~~java
import java.util.Set;
import java.util.stream.Collectors;

import org.springframework.context.ApplicationListener;
import org.springframework.stereotype.Component;
import org.springframework.data.neo4j.core.transaction.Neo4jBookmarksUpdatedEvent;

@Component
public class BookmarkCapture
        implements ApplicationListener<Neo4jBookmarksUpdatedEvent> {

    private final SharedBookmarkStore bookmarkStore;

    public BookmarkCapture(SharedBookmarkStore bookmarkStore) {
        this.bookmarkStore = bookmarkStore;
    }

    @Override
    public void onApplicationEvent(Neo4jBookmarksUpdatedEvent event) {
        Set<String> values = event.getBookmarks().stream()
            .map(bookmark -> bookmark.value())
            .collect(Collectors.toUnmodifiableSet());

        if (!values.isEmpty()) {
            bookmarkStore.merge("neo4j", values);
        }
    }
}
~~~

`SharedBookmarkStore` is an application-defined abstraction that can be implemented with Redis, a shared database, or a state storage service. Example contract:

~~~java
import java.util.Set;

public interface SharedBookmarkStore {

    Set<String> load(String databaseKey);

    void merge(String databaseKey, Set<String> bookmarkValues);
}
~~~

The `merge` method needs an atomic update operation so multiple instances can write bookmarks concurrently without overwriting each other's data. Do not use a `static` variable or an in-JVM-memory collection when the goal is sharing across processes.

The event is only published after a successful commit. Therefore, if the listener fails while saving bookmarks to an external system, the committed Neo4j transaction cannot roll back. In production, define reliable retry or event-forwarding mechanisms and monitor bookmark synchronization failures.

## 7. Seeding Bookmarks into the SDN Transaction Manager

To let a new or different instance use saved bookmarks, create a `Neo4jBookmarkManager` with a `Supplier<Set<Bookmark>>`. The supplier provides initial bookmarks to the transaction manager. Then pass this manager into `Neo4jTransactionManager`.

Example for an imperative application:

~~~java
import java.util.Set;
import java.util.function.Supplier;
import java.util.stream.Collectors;

import org.neo4j.driver.Bookmark;
import org.neo4j.driver.Driver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.DatabaseSelectionProvider;
import org.springframework.data.neo4j.core.transaction.Neo4jBookmarkManager;
import org.springframework.data.neo4j.core.transaction.Neo4jTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class BookmarkSeedingConfiguration {

    @Bean
    PlatformTransactionManager transactionManager(
            Driver driver,
            DatabaseSelectionProvider databaseSelectionProvider,
            SharedBookmarkStore bookmarkStore) {

        Supplier<Set<Bookmark>> bookmarkSupplier = () ->
            bookmarkStore.load("neo4j").stream()
                .map(Bookmark::from)
                .collect(Collectors.toUnmodifiableSet());

        Neo4jBookmarkManager bookmarkManager =
            Neo4jBookmarkManager.create(bookmarkSupplier);

        return new Neo4jTransactionManager(
            driver, databaseSelectionProvider, bookmarkManager);
    }
}
~~~

This is a custom configuration replacing the default imperative transaction manager. If Spring Boot already auto-configures a transaction manager, only add this configuration when seeding is genuinely needed; do not register two beans for the same role and let the application pick one arbitrarily.

For reactive applications, use the reactive transaction manager and corresponding factory:

~~~java
import java.util.Set;
import java.util.function.Supplier;
import java.util.stream.Collectors;

import org.neo4j.driver.Bookmark;
import org.neo4j.driver.Driver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.ReactiveDatabaseSelectionProvider;
import org.springframework.data.neo4j.core.transaction.Neo4jBookmarkManager;
import org.springframework.data.neo4j.core.transaction.ReactiveNeo4jTransactionManager;
import org.springframework.transaction.ReactiveTransactionManager;

@Configuration
public class ReactiveBookmarkSeedingConfiguration {

    @Bean
    ReactiveTransactionManager reactiveTransactionManager(
            Driver driver,
            ReactiveDatabaseSelectionProvider databaseSelectionProvider,
            SharedBookmarkStore bookmarkStore) {

        Supplier<Set<Bookmark>> bookmarkSupplier = () ->
            bookmarkStore.load("neo4j").stream()
                .map(Bookmark::from)
                .collect(Collectors.toUnmodifiableSet());

        Neo4jBookmarkManager bookmarkManager =
            Neo4jBookmarkManager.createReactive(bookmarkSupplier);

        return new ReactiveNeo4jTransactionManager(
            driver, databaseSelectionProvider, bookmarkManager);
    }
}
~~~

These two examples are configuration options for two application models. Do not declare both transaction managers if the application only uses one persistence model. If the application has multiple databases, create separate keys for each database selection and do not mix bookmarks across databases.

The `Supplier` is a synchronous API and must return quickly and safely under concurrent calls from multiple threads. If the shared store is a remote service with latency, pre-load data into a thread-safe cache before the transaction manager requests it and update the cache atomically. Do not perform a slow network call inside the supplier while a transaction is starting.

## 8. Storing and Merging Bookmarks Properly

A bookmark is an opaque token. Applications should not decode, string-compare, sort lexicographically, or infer on their own which bookmark is newer. The driver and Neo4j understand token semantics and can accept a set of bookmarks.

When designing a shared store:

- Use clearly scoped keys, at minimum by cluster/environment and database.
- Retain all bookmarks required for causal dependencies; do not pick a token by string comparison.
- Use atomic merge/update operations when multiple instances can commit simultaneously.
- Deduplicate by token value.
- Establish a cleanup policy based on consumer lifecycle and causal dependencies; do not delete a bookmark merely because the token looks old.
- Do not mix bookmarks from different databases or environments.

If a shared store keeps only a single value in a last-write-wins fashion, two independent transactions from two instances can update concurrently and overwrite each other's causal dependencies. Choose a storage structure and synchronization mechanism suited to the number of active producers, consumers, and workflows.

## 9. Sharing Bookmarks Across Application Versions During Rolling Deployments

Suppose versions V1 and V2 run side by side during a deployment:

1. V1 writes data and commits.
2. V2 receives a message requiring it to read data created by V1.
3. V2's default bookmark manager does not automatically know about the token held in V1's memory.
4. If V1 has published the bookmark to a shared store, V2 can seed its transaction manager from that store.
5. V2's read transaction waits for the required state to be applied before querying.

For this flow to work, every version capable of producing dependent data must be configured to capture bookmarks before relying on consumers using shared bookmarks. If an older version does not emit bookmarks, the shared store cannot infer the transactions that version committed.

A safe rollout can follow this sequence:

- Deploy bookmark capture/publishing to producers first.
- Verify running instances are updating the shared store after commits.
- Start the new version with its transaction manager seeded from the shared store.
- Gradually shift traffic and message consumers to the new version.
- Only remove the sharing mechanism once there are no longer dependent workflows across processes or versions.

Do not assume that having both versions connected to the same Neo4j cluster is enough to guarantee they observe the same bookmark state.

## 10. Bookmarks Do Not Replace Transactions or Concurrency Control

Bookmarks only ensure causal ordering between committed states. They do not:

- Create distributed transactions across multiple services.
- Lock nodes or relationships to prevent two requests from updating concurrently.
- Resolve optimistic locking conflicts.
- Force all independent queries to run sequentially.
- Replace unique constraints or business validation.
- Automatically retry a failed workflow.

If two transactions update the same entity concurrently, use `@Version`, constraints, and an appropriate conflict resolution policy. Bookmarks only help a dependent transaction wait for a prior state to be applied.

## 11. Performance Cost and Scope of Applicability

When a transaction uses bookmarks, Neo4j may have to wait for a committed state to propagate before the query begins. Therefore, sharing bookmarks too broadly can increase latency:

- Unrelated requests are forced to wait on the same causal chain.
- Many independent bookmarks can make a subsequent transaction wait for multiple states.
- A shared store introduces an extra read/write step and another potential failure point.
- Synchronizing bookmarks across instances can add load to the system.

Prefer grouping dependent operations into the same transaction or the same Driver session. Only use bookmarks across process boundaries when business logic requires read-after-write or causal dependencies between instances. Independent queries should not wait on bookmarks from another workflow.

## 12. Testing Causal Consistency via Bookmarks

An integration test can simulate a producer and consumer using two separate sessions:

1. Open session A and create a node.
2. Commit the transaction and retrieve `sessionA.lastBookmarks()`.
3. Close session A.
4. Open session B with `SessionConfig.withBookmarks(...)`.
5. Read the newly created node in session B.
6. Verify the data is read successfully.

With SDN, consider adding tests for:

- One write transaction completes and the next transaction in the same application context reads the data.
- `Neo4jBookmarksUpdatedEvent` is published after commit and carries bookmarks.
- Bookmarks are saved to the shared store under the correct database key.
- A new application context is seeded from the store and can read dependent data.
- Multiple producers updating the store concurrently do not lose bookmarks.
- When the shared store is unavailable, the application reports an error or falls back according to the defined policy.
- Bookmarks from database A are not leaked to database B.

Do not only verify that the final query returns data in a single-instance test. Create two independent sessions or two independent application contexts to accurately simulate the boundary across which sharing is required.

## 13. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Manually passing bookmarks between every repository method | Increases complexity even though SDN manages them automatically | Use the default transaction manager for flows within the same application context |
| Assuming the default bookmark manager shares across JVMs | New instances may not know about states committed by other instances | Use event capture and a shared store when causal handoff is needed |
| Storing a single bookmark via last-write-wins | Can lose dependencies from other concurrent transactions | Merge atomically and retain the required bookmark set |
| Comparing bookmark strings to pick the latest token | Misunderstands opaque tokens | Pass the full bookmark set to the driver/SDN |
| Mixing bookmarks across databases | Transactions wait on the wrong state or fail | Scope by cluster, environment, and database |
| Using bookmarks to stop two writers from editing the same node | Race conditions or optimistic locking conflicts still occur | Use `@Version`, constraints, and proper transactions |
| Saving bookmarks before transaction commit | Consumers may wait on uncommitted or nonexistent states | Capture from `Neo4jBookmarksUpdatedEvent` after commit |
| Assuming a listener saving to a shared store rolls back with Neo4j | Neo4j has committed even if the shared store fails | Implement retries, durable handoff, and monitoring |
| Using bookmarks for unrelated queries | Increases latency and reduces concurrency | Only pass causal dependencies when business logic requires them |
| Supplier reads a slow remote store when a transaction starts | Increases transaction startup time and blocks caller threads | Use a thread-safe cache with controlled updates |

## 14. Bookmark Sharing Implementation Workflow

1. Determine whether the workflow genuinely crosses multiple JVMs or application versions.
2. If using only a single SDN application context, keep default bookmark management.
3. If sharing is needed, choose between passing tokens per workflow or using a shared bookmark store.
4. Capture bookmarks after commit via `Neo4jBookmarksUpdatedEvent`.
5. Store tokens using `Bookmark.value()` and reconstruct them with `Bookmark.from(...)`.
6. Seed imperative transaction managers with `Neo4jBookmarkManager.create(supplier)` or reactive ones with `createReactive(supplier)`.
7. Ensure the supplier is thread-safe, fast, and returns bookmarks only for the right database.
8. Design the shared store with atomic merges and post-commit failure handling.
9. Configure all active producers to publish bookmarks before enabling dependent consumers.
10. Test across two sessions or two application instances, then measure latency to confirm only necessary workflows are causally constrained.

## 15. Self-Check

1. What does a bookmark represent in Neo4j?
2. Why does SDN normally not require manual bookmark configuration?
3. Why doesn't one JVM's default bookmark manager automatically share with another instance?
4. When is `Neo4jBookmarksUpdatedEvent` published?
5. What are `Bookmark.value()` and `Bookmark.from(...)` used for?
6. What is the difference between `Neo4jBookmarkManager.create(...)` and `createReactive(...)`?
7. Why does a shared bookmark store need atomic merges when there are multiple producers?
8. Why must bookmark tokens not be compared like normal version strings?
9. Do bookmarks solve optimistic locking or distributed transactions?
10. When should bookmark sharing be avoided due to latency cost?

SDN already manages bookmarks automatically for most transactions within the same application context. When causal dependencies must cross JVM or application version boundaries, capture bookmarks after commit, pass tokens via messages or a shared store, and seed the consumer's transaction manager. Keep tokens opaque, scope by database, handle concurrent updates, and apply sharing only to workflows that truly require read-after-write.

References:

- [Spring Data Neo4j FAQ – bookmark management and seeding](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j – Neo4jBookmarkManager API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/Neo4jBookmarkManager.html)
- [Spring Data Neo4j – Neo4jBookmarksUpdatedEvent API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/Neo4jBookmarksUpdatedEvent.html)
- [Neo4j Java Driver Manual – Coordinate parallel transactions](https://neo4j.com/docs/java-manual/current/bookmarks/)
- [Neo4j Java Driver API – Bookmark](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/Bookmark.html)