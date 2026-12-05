# `Neo4jBookmarksUpdatedEvent` and Capturing Bookmarks

In a Neo4j cluster, one transaction can write data on one member and commit successfully, while another transaction is routed to a different cluster member. If the second transaction needs to immediately read the just-written data, the application must ensure the previous change has propagated to the server executing the read. Neo4j uses **bookmarks** to represent the database state a transaction has reached and uses those bookmarks to coordinate causal consistency across independent transactions.

Spring Data Neo4j (SDN) manages bookmarks automatically for standard transactions. When the transaction manager commits successfully and receives new bookmarks from the cluster, SDN can publish a `Neo4jBookmarksUpdatedEvent`. An application listens for this event to capture the latest bookmarks, persist them per workflow, or provide initial bookmarks to a custom `Neo4jBookmarkManager`. This is an extension point for cases where bookmarks need to be observed or handed off outside the default mechanism; most applications do not need to configure a custom bookmark manager.

## 1. What Is a Bookmark?

A bookmark is a token representing the database state after a transaction. When a subsequent transaction uses that bookmark, Neo4j ensures it is not executed before the state represented by the bookmark is established on the server processing the query.

For example, an application creates an order and then moves to another request to read its details:

```mermaid
sequenceDiagram
    participant W as Write request
    participant L as Leader / write member
    participant B as Bookmark
    participant R as Read request
    participant F as Read member
    W->>L: CREATE Order
    L-->>W: Commit succeeded
    L-->>B: New bookmark
    W-->>R: Pass bookmark along workflow
    R->>F: Read Order with bookmark
    Note over F: Wait for bookmark state to be applied
    F-->>R: Return latest Order per bookmark
```

Bookmarks are useful when related operations run in **different transactions or sessions**. Within the same session, the Neo4j Java Driver automatically propagates bookmarks between transactions of that session. SDN also has built-in bookmark management for transactions it manages.

A bookmark is not a node ID, not a transaction ID for the application to inspect, and not an authentication token. Treat it as an opaque value issued by the driver/database and pass it back intact.

## 2. Causal Consistency and When Bookmarks Are Needed

Causal consistency ensures a later read operation can observe changes from an earlier write operation when they are connected by a causal relationship. This matters in read-your-own-writes scenarios:

- A user saves a profile and then navigates to the detail page.
- One service creates an `Order` node, and another service reads the order immediately afterward.
- Two independent processing branches create two nodes, and a third branch creates a relationship connecting them.
- An application writes to Neo4j and sends the bookmark to another worker or service so that the worker reads the newly written data.

For example, two independent transactions create two nodes:

```cypher
CREATE (:Person {personId: $personA, name: $nameA})
```

```cypher
CREATE (:Person {personId: $personB, name: $nameB})
```

A third transaction wanting to create a relationship between the two people must ensure both nodes are visible. If the two writes run in two different sessions, combine the bookmarks from both sessions and use that combined set when opening the third session.

There is no need to pass bookmarks manually on every query. Using the same session or letting SDN manage transactions by default is usually simpler and avoids unnecessary replication-wait overhead.

## 3. Default Bookmark Management in SDN

Since Spring Data Neo4j 6, SDN uses bookmarks automatically for the transactions it manages. You do not need to add `@EnableBookmarkManagement` or `@UseBookmark` as in the legacy SDN 5.x mechanism.

This means:

- Repositories and `Neo4jTemplate` using the SDN transaction manager receive automatic bookmark management.
- Subsequent transactions managed by the same bookmark manager receive updated bookmarks after commit.
- `Neo4jClient` integrates with Spring transactions when using the same `Driver` and transaction context.
- Unless the application has special requirements, let the default configuration manage bookmarks.

`Neo4jBookmarkManager.noop()` can disable bookmark management, though in a cluster this increases the risk of stale reads. Only use it when the application tolerates reading un-synchronized data and the consequences are understood.

## 4. When Is `Neo4jBookmarksUpdatedEvent` Published?

`Neo4jBookmarksUpdatedEvent` resides in package:

```java
org.springframework.data.neo4j.core.transaction.Neo4jBookmarksUpdatedEvent
```

It is a Spring `ApplicationEvent`. SDN publishes this event after the Neo4j transaction manager **has physically committed a transaction successfully** and received a new set of bookmarks from the cluster.

The event's primary method is:

```java
Set<Bookmark> getBookmarks()
```

`getBookmarks()` returns the set of bookmarks attached to the event. This set is unmodifiable; do not add or remove elements directly. If you need to keep it, make a copy with `Set.copyOf(...)`.

The event is not a domain event like `OrderCreatedEvent` or `DocumentUpdatedEvent`. It notifies about bookmarks of a committed transaction; it does not describe which business action occurred or which entities were modified.

Points to remember:

- Rolled-back transactions do not produce new bookmarks for uncommitted changes.
- The event only fires when the transaction manager receives new bookmarks after a successful commit.
- Do not assume the event contains business actor, request ID, or tenant ID metadata.
- If bookmarks need to be correlated with a workflow, the application must manage correlation and storage scope itself.

## 5. Listening to the Event with `ApplicationListener`

You can register a Spring bean implementing `ApplicationListener<Neo4jBookmarksUpdatedEvent>`:

```java
import java.util.Set;
import java.util.concurrent.atomic.AtomicReference;

import org.neo4j.driver.Bookmark;
import org.springframework.context.ApplicationListener;
import org.springframework.stereotype.Component;
import org.springframework.data.neo4j.core.transaction.Neo4jBookmarksUpdatedEvent;

@Component
public class BookmarkCapture
        implements ApplicationListener<Neo4jBookmarksUpdatedEvent> {

    private final AtomicReference<Set<Bookmark>> latest =
        new AtomicReference<>(Set.of());

    @Override
    public void onApplicationEvent(Neo4jBookmarksUpdatedEvent event) {
        latest.set(Set.copyOf(event.getBookmarks()));
    }

    public Set<Bookmark> getLatestBookmarks() {
        return latest.get();
    }
}
```

In this example, `AtomicReference` allows another thread to read an immutable snapshot of bookmarks without observing a partially modified collection. `Set.copyOf` also decouples the application's stored data from the event's unmodifiable view.

You can use `@EventListener` if you prefer a listener method over implementing the interface:

```java
import java.util.Set;

import org.neo4j.driver.Bookmark;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.data.neo4j.core.transaction.Neo4jBookmarksUpdatedEvent;

@Component
public class BookmarkEventListener {

    @EventListener
    public void onBookmarksUpdated(Neo4jBookmarksUpdatedEvent event) {
        Set<Bookmark> bookmarks = Set.copyOf(event.getBookmarks());
        // Pass snapshot to storage appropriate for the workflow.
    }
}
```

Choose one of the two approaches to handle the event. Do not register the same logic twice unless you want it to run repeatedly.

Because this event is already published after the transaction manager physically commits, a standard listener does not need to be wrapped with `@TransactionalEventListener(phase = AFTER_COMMIT)`. Spring application events are processed synchronously by default; if you annotate the listener with `@Async`, bookmarks might be written to the application store later than the next request arrives. Only use asynchronous handling when the workflow has appropriate waiting or synchronization mechanisms.

### Notes on Thread Safety and Concurrent Transactions

`AtomicReference` in the example is thread-safe, yet a **last-event-wins** replacement policy is only suitable when the application needs the latest bookmark of a linear chain of work. If multiple independent write branches run in parallel and a read branch needs to see results from all of them, you cannot arbitrarily keep only the last arriving event and discard the rest.

When multiple branches must be combined, collect bookmarks from each branch and merge the relevant bookmark sets before opening the next transaction. The Neo4j Driver accepts multiple bookmarks simultaneously and uses them to wait for the corresponding states. The retention/eviction policy must align with the workflow lifecycle; do not accumulate every bookmark indefinitely in a global variable.

If the application has multiple databases or tenants, partition bookmarks by database/tenant and do not pass bookmarks to a different database. The event does not automatically supply a business key from which the application can infer all these boundaries.

## 6. Using the Event to Seed `Neo4jBookmarkManager`

An official use case of the event is capturing the latest bookmarks and using them as initial bookmarks for a custom transaction manager. `Neo4jBookmarkManager.create(Supplier<Set<Bookmark>>)` accepts a supplier that provides bookmarks to seed when the transaction manager starts work.

Imperative configuration example:

```java
import org.neo4j.driver.Driver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.DatabaseSelectionProvider;
import org.springframework.data.neo4j.core.transaction.Neo4jBookmarkManager;
import org.springframework.data.neo4j.core.transaction.Neo4jTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration(proxyBeanMethods = false)
public class BookmarkSeedingConfiguration {

    @Bean
    Neo4jBookmarkManager neo4jBookmarkManager(BookmarkCapture capture) {
        return Neo4jBookmarkManager.create(capture::getLatestBookmarks);
    }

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
```

Workflow:

1. The transaction manager uses the custom `Neo4jBookmarkManager`.
2. After a transaction commits, the bookmark manager updates bookmarks and publishes `Neo4jBookmarksUpdatedEvent`.
3. `BookmarkCapture` receives the event and saves a snapshot of the bookmarks.
4. When a new transaction starts, the supplier `capture::getLatestBookmarks` supplies seed bookmarks to the bookmark manager.
5. Neo4j ensures the new transaction does not execute prior to the state required by the bookmarks.

This is an advanced configuration. When replacing the default transaction manager in Spring Boot, ensure repositories, `Neo4jClient`, and the transaction manager use the same `Driver`, database selection provider, and corresponding bookmark manager. Do not create a new manager isolated from the active SDN configuration.

If the application does not need to seed bookmarks from outside, keep SDN's default bookmark manager. Only configure custom beans when the source of initial bookmarks and their update lifecycle are clearly defined.

## 7. Passing Bookmarks Between Sessions Using the Neo4j Java Driver

When using the Driver directly, a session automatically manages causal chaining between transactions within the same session. When results must be passed to another session, retrieve bookmarks via `Session.lastBookmarks()`:

```java
import java.util.Set;

import org.neo4j.driver.Bookmark;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public class BookmarkAwareReader {

    private final Driver driver;

    public BookmarkAwareReader(Driver driver) {
        this.driver = driver;
    }

    public Set<Bookmark> createPerson(String personId, String name) {
        try (Session session = driver.session()) {
            session.executeWrite(tx -> {
                tx.run("""
                    CREATE (:Person {personId: $personId, name: $name})
                    """, java.util.Map.of(
                        "personId", personId,
                        "name", name
                    )).consume();
                return null;
            });

            return session.lastBookmarks();
        }
    }

    public String readPersonName(String personId, Set<Bookmark> bookmarks) {
        SessionConfig config = SessionConfig.builder()
            .withBookmarks(bookmarks)
            .build();

        try (Session session = driver.session(config)) {
            return session.executeRead(tx -> tx.run("""
                    MATCH (p:Person {personId: $personId})
                    RETURN p.name AS name
                    """, java.util.Map.of("personId", personId))
                .single()
                .get("name")
                .asString());
        }
    }
}
```

The second session is initialized with `withBookmarks(bookmarks)`. The first transaction in that session will wait until the database reaches the state represented by the bookmarks before running the query.

If two sessions write independently and a third session needs to see both results, combine the bookmarks from both sessions:

```java
Set<Bookmark> combined = new java.util.HashSet<>();
combined.addAll(sessionA.lastBookmarks());
combined.addAll(sessionB.lastBookmarks());

SessionConfig config = SessionConfig.builder()
    .withBookmarks(combined)
    .build();
```

There is no need to parse bookmark contents manually. The driver and cluster process the bookmark set to ensure causal consistency.

## 8. Storing Bookmarks as Strings

If a workflow spans multiple HTTP requests or resumes after an application restart, bookmark values can be persisted as strings:

```java
Set<String> serialized = bookmarks.stream()
    .map(Bookmark::value)
    .collect(java.util.stream.Collectors.toUnmodifiableSet());
```

When restoring is needed:

```java
Set<Bookmark> restored = serialized.stream()
    .map(Bookmark::from)
    .collect(java.util.stream.Collectors.toUnmodifiableSet());
```

`Bookmark.value()` obtains the string representation; `Bookmark.from(value)` reconstructs the bookmark. Treat this string as opaque and only store/forward it verbatim. Do not edit it, concatenate strings, or assume it contains human-readable user information.

Bookmarks can be stored in session state, a cache, or an appropriate workflow store. When storing long-term, manage expiration, the owning database/tenant, and cleanup policies when the workflow finishes. Do not use a bookmark as a security token or a replacement for authorization.

## 9. When Should Bookmarks Be Captured from Events?

| Scenario | Is a `Neo4jBookmarksUpdatedEvent` listener needed? | Recommended approach |
| --- | --- | --- |
| Repository save followed by repository read in a standard SDN app | No | Let SDN manage bookmarks automatically |
| Multiple transactions within the same Driver session | No | The driver chains bookmarks within the session |
| Need to observe the latest bookmarks received by SDN after commit | Possibly | Listen to the event and store an appropriate snapshot |
| Need to seed bookmarks from an external workflow into the SDN transaction manager | Yes | Use `Neo4jBookmarkManager.create(bookmarkSupplier)` and a custom transaction manager |
| Two independent services need to transfer causal state across requests | Possibly | Store bookmarks per workflow and pass them to the next session/manager |
| Need to read results of multiple parallel write branches | Possibly | Collect and combine bookmarks from all relevant branches |

Do not add a listener solely because the application runs on a Neo4j cluster. The default mechanism already manages bookmarks for SDN transactions. A listener is only necessary when the application must capture or hand off bookmarks outside the default flow.

## 10. Costs and Limitations to Understand

Bookmarks ensure causal consistency, but they can increase latency. Read transactions may need to wait for state to propagate to the cluster member handling them. Therefore:

- Prefer grouping related operations into the same transaction or same session.
- Only pass bookmarks when there is a genuine causal relationship between independent transactions.
- Do not use a global bookmark for all users if workflows are unrelated.
- Do not share bookmarks across different databases or tenants.
- Do not retain bookmarks indefinitely in memory or in the application database.
- If a workflow has multiple parallel branches, manage the bookmark set according to the workflow's lifecycle instead of using a single global latest variable.

Bookmarks do not create an immutable snapshot for all future queries. They only require the next transaction to wait for the state represented by the bookmark; newer transactions can continue mutating the graph afterward.

## 11. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Listener does not receive event after rollback | The event is only published after a successful physical commit | Check whether the transaction actually committed |
| Cannot modify the bookmark set retrieved from the event | `getBookmarks()` returns an unmodifiable set | Create a copy using `Set.copyOf(...)` |
| New session still misses newly written data | Bookmarks were not passed to the new session or wrong database used | Use `withBookmarks(...)` and the correct database |
| Only sees results of one parallel branch | Listener overwrites previous event's bookmarks with a later event | Collect and merge bookmarks from all branches to be observed |
| Application waits a long time on reads | Bookmarks force the member to wait for replication to reach the required state | Only use bookmarks when causal consistency is needed; group queries in the same session |
| Transaction manager does not use seeded bookmarks | Custom bookmark manager created but not wired into `Neo4jTransactionManager` | Pass the manager via constructor or properly configured builder |
| Reads from wrong database/tenant | Using bookmarks from another database | Partition bookmarks by database and tenant |
| Bookmarks lost after restart | Held only in an in-memory variable | Persist bookmark strings per workflow if resuming across restarts is needed |
| Using `@UseBookmark` from old docs | Confusing SDN 5 API with current SDN | SDN 6+ manages bookmarks automatically; only use custom events/managers when needed |

## 12. Implementation Checklist

1. Determine whether causal consistency between independent transactions is genuinely required.
2. Prefer SDN's default bookmark management.
3. Listen for `Neo4jBookmarksUpdatedEvent` only if bookmarks must be observed or exported externally.
4. Retrieve bookmarks via `event.getBookmarks()` and copy them if storing.
5. Use thread-safe structures and dedicated policies for parallel transactions.
6. When seeding bookmarks, use `Neo4jBookmarkManager.create(Supplier<Set<Bookmark>>)`.
7. Wire the same bookmark manager into the `Neo4jTransactionManager` used by SDN.
8. With the raw Driver, retrieve bookmarks via `Session.lastBookmarks()` and pass them via `SessionConfig.withBookmarks(...)`.
9. Partition bookmarks by database, tenant, and workflow; never use bookmarks as security tokens.
10. Measure latency and bound bookmark retention time according to business needs.

## Conclusion

`Neo4jBookmarksUpdatedEvent` is a Spring application event published by SDN after a Neo4j transaction physically commits successfully and receives new bookmarks. `getBookmarks()` returns an immutable set of bookmarks for the application to capture. Since SDN 6, bookmark management is performed automatically for standard transactions; there is no need to re-enable legacy mechanisms. When passing bookmarks between workflows or seeding a custom transaction manager, store them in a thread-safe manner, supply them via `Neo4jBookmarkManager.create(...)`, or pass them to the next session using `withBookmarks(...)`. Pay attention to parallel branches, database/tenant boundaries, and latency costs so causal consistency fits the business scope.

## References

- [Spring Data Neo4j 8.1.2 FAQ — Retrieve latest bookmarks and seed the transaction manager](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j 8.2.0 API — `Neo4jBookmarksUpdatedEvent`](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/Neo4jBookmarksUpdatedEvent.html)
- [Spring Data Neo4j 8.1.2 API — `Neo4jTransactionManager`](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/Neo4jTransactionManager.html)
- [Spring Data Neo4j 8.1.1 API — `Neo4jBookmarkManager`](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/Neo4jBookmarkManager.html)
- [Neo4j Java Driver Manual — Coordinate parallel transactions with bookmarks](https://neo4j.com/docs/java-manual/current/bookmarks/)
- [Neo4j Java Driver API — `Bookmark`](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/Bookmark.html)
- [Neo4j Java Driver API — `SessionConfig.Builder.withBookmarks`](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/SessionConfig.Builder.html)