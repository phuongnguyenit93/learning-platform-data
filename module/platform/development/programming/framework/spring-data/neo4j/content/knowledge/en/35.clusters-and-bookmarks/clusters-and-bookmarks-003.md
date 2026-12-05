# Causal Consistency and the Read-Your-Writes Problem

In an application using Spring Data Neo4j (SDN), a write operation may be processed on the primary of a Neo4j cluster, while the subsequent read query may be routed to a secondary/read replica. If the replica has not finished applying the just-committed transaction, an independent read query may not yet see that change.

This is the **read-your-writes** problem: after a user successfully updates data, the next read in that same business flow needs to see the newly written change. Neo4j resolves causal ordering between transactions using **bookmarks**. A bookmark is a token representing a committed state of the database; when a subsequent transaction carries this bookmark, the cluster only executes it after the state guaranteed by the bookmark has been applied.

SDN manages bookmarks automatically for sequential transactions on the same thread or within the same reactive stream. Therefore, most applications do not need to retrieve or pass bookmarks manually. Explicit management is only necessary when a causal flow crosses multiple independent sessions, multiple processes, or multiple application instances.

## 1. The Read-Your-Writes Problem

Suppose a user changes a movie's status from DRAFT to PUBLISHED. The application writes the change successfully and then navigates to the detail screen, which executes a new read transaction.

In a cluster with a primary and read replicas:

1. The write transaction is executed and committed on the primary.
2. Changes are propagated to secondaries.
3. The subsequent read request may be routed to a secondary.
4. If the secondary has not applied the write transaction yet, the data seen by the read request may not reflect that change.

This is replication lag. The fact that a write transaction has committed on the primary does not mean every replica updates at the exact same instant.

```mermaid
sequenceDiagram
    participant App as Application
    participant P as Primary
    participant R as Read replica
    App->>P: Write status = PUBLISHED
    P-->>App: Commit succeeded + bookmark B1
    P-->>R: Propagate transaction
    Note over R: Replica is applying changes
    App->>R: Read movie without bookmark
    R-->>App: May return stale state
```

The problem is not that the write transaction failed. The problem is that the subsequent read lacks a causal constraint linking it to the prior write transaction.

In a simple application or a read query running inside the same transaction, this phenomenon may not appear. It tends to surface when an application splits writes and reads into two transactions, routes reads to replicas, or sends requests to a different application instance.

## 2. What Is Causal Consistency?

**Causal consistency** guarantees that causally related operations are observed in the proper order. If operation B depends on the outcome of operation A, a read executing B must not run against a database state older than A.

Example:

- A: create a `Movie` node with ID `movie-42`.
- B: create a `TAGGED_WITH` relationship from that movie to a `Genre`.
- C: read the movie and its list of genres to return the response.

If B needs the node created by A, B must execute after a state that includes A. If C needs to see both A and B, C must execute after a state that includes both.

A database with causal consistency preserves that causal ordering across cluster members. This is stronger than eventual consistency, which only promises that replicas will eventually converge without necessarily guaranteeing that a specific read sees preceding changes.

### What Does Causal Consistency Not Mean?

- It does not mean every replica updates instantaneously when a transaction commits.
- It does not mean every independent query must wait for every other transaction in the cluster.
- It does not automatically serialize all concurrent operations into a single global order.
- It does not replace ACID transactions, uniqueness constraints, or business validation.
- It does not guarantee the latest data from all users if the read flow does not carry the corresponding causal relationship.

The goal is to ensure ordering between related operations. Unrelated operations can still run concurrently.

## 3. Bookmarks Represent Database State

After a transaction commits, a Neo4j cluster can return a **bookmark**. You can think of a bookmark as a state checkpoint:

```text
Transaction A commits
        |
        v
   Bookmark B1
        |
        v
Transaction B starts with B1
        |
        v
Cluster ensures state B1 has been applied
        |
        v
Transaction B reads changes from A
```

A bookmark is an opaque token managed by the database and the driver. Applications should not parse its contents, construct, modify, or compare bookmarks by guessing internal meaning. Keep the token intact and pass it through the APIs provided by the driver.

When a new transaction starts with a bookmark, the selected server must wait until its database state reaches at least the checkpoint represented by the bookmark. If the server has not caught up yet, the transaction may have to wait; if it cannot reach the checkpoint within the allowed time, the operation may time out or fail.

A bookmark does not contain a copy of the data, nor is it the ID of a node. It only describes the transaction state that the subsequent read must respect.

## 4. Reading Newly Written Changes Within the Same Transaction

Within the same transaction, an application can read back what that very transaction has just written. This is intra-transaction read-your-writes, requiring no manual bookmark passing:

```java
@Transactional
public Movie publishAndRead(String movieId) {
    Movie movie = movieRepository.findById(movieId)
            .orElseThrow();

    movie.setStatus("PUBLISHED");
    movieRepository.save(movie);

    return movieRepository.findById(movieId)
            .orElseThrow();
}
```

Both repository operations participate in the same Spring transaction. The second read sees the change without waiting for replication to another server.

In practice, do not split a business operation into multiple transactions if its steps require atomicity. Keep operations that must commit or roll back together in a single `@Transactional` service method.

Bookmarks become important when the subsequent operation runs in a **different transaction**. For example, the write request completes, and then a read request opens a new transaction.

## 5. Causal Chaining Within a Neo4j Driver Session

The Neo4j Java Driver automatically manages bookmarks between transactions within the same session. Transactions inside a session are causally chained in order:

```java
try (var session = driver.session(
        SessionConfig.builder()
                .withDatabase("neo4j")
                .build())) {

    session.executeWriteWithoutResult(tx -> {
        tx.run("""
                CREATE (:Movie {
                    id: $id,
                    title: $title
                })
                """,
                Map.of("id", "movie-42", "title", "Graph Journey"))
                .consume();
    });

    session.executeRead(tx -> {
        var result = tx.run("""
                MATCH (m:Movie {id: $id})
                RETURN m.title AS title
                """,
                Map.of("id", "movie-42"));

        return result.single().get("title").asString();
    });
}
```

The read transaction runs after the write transaction in the same session, so the driver passes the bookmark internally. The application does not need to call `lastBookmarks()` and pass it back to the next transaction in the same session.

The `executeWrite`/`executeRead` calls are separate transactions yet remain causally chained by the session. When closing or finishing with the session, the final bookmarks can be retrieved via `Session.lastBookmarks()` to pass to another session.

## 6. When Multiple Sessions Run Independently

Another session does not automatically know the bookmarks received by a previous session. If session A writes data and session B is opened independently to read, bookmarks must be passed from A to B when read-your-writes is required.

Example:

```java
Set<Bookmark> bookmarks;

try (var writer = driver.session(
        SessionConfig.builder()
                .withDatabase("neo4j")
                .build())) {

    writer.executeWriteWithoutResult(tx -> {
        tx.run("""
                MERGE (:Movie {
                    id: $id,
                    title: $title
                })
                """,
                Map.of("id", "movie-42", "title", "Graph Journey"))
                .consume();
    });

    bookmarks = writer.lastBookmarks();
}

try (var reader = driver.session(
        SessionConfig.builder()
                .withDatabase("neo4j")
                .withBookmarks(bookmarks)
                .build())) {

    String title = reader.executeRead(tx ->
            tx.run("""
                    MATCH (m:Movie {id: $id})
                    RETURN m.title AS title
                    """,
                    Map.of("id", "movie-42"))
                    .single()
                    .get("title")
                    .asString());
}
```

The read session starts with the bookmarks provided by the write session. The cluster ensures the read transaction does not run before the state represented by the bookmark.

Specific APIs may vary slightly across Neo4j Java Driver versions, but the concept stays the same:

1. Write and commit the transaction.
2. Retrieve the last bookmarks from the write session.
3. Initialize the read session with those bookmarks.
4. Let the driver and cluster handle waiting for the replica to catch up.

Do not pass bookmarks before the write transaction commits successfully. If the transaction rolls back, there is no new committed state for the subsequent read to rely on.

## 7. Combining Bookmarks from Multiple Parallel Write Flows

Suppose an application creates two independent nodes in two sessions:

- Session A creates `Person` Alice.
- Session B creates `Person` Bob.
- Session C creates a `KNOWS` relationship between Alice and Bob.

Session C depends on both transactions A and B. Passing only A's bookmark is not enough, because B might not yet be applied on the server handling C.

You can combine bookmarks from both sessions:

```java
Set<Bookmark> causalDependencies = new HashSet<>();

try (var sessionA = driver.session()) {
    sessionA.executeWriteWithoutResult(tx -> {
        tx.run("CREATE (:Person {name: $name})",
                Map.of("name", "Alice"))
                .consume();
    });
    causalDependencies.addAll(sessionA.lastBookmarks());
}

try (var sessionB = driver.session()) {
    sessionB.executeWriteWithoutResult(tx -> {
        tx.run("CREATE (:Person {name: $name})",
                Map.of("name", "Bob"))
                .consume();
    });
    causalDependencies.addAll(sessionB.lastBookmarks());
}

try (var sessionC = driver.session(
        SessionConfig.builder()
                .withBookmarks(causalDependencies)
                .build())) {
    sessionC.executeWriteWithoutResult(tx -> {
        tx.run("""
                MATCH (a:Person {name: $a})
                MATCH (b:Person {name: $b})
                MERGE (a)-[:KNOWS]->(b)
                """,
                Map.of("a", "Alice", "b", "Bob"))
                .consume();
    });
}
```

The bookmark manager/driver combines the state checkpoints to ensure transaction C runs after all passed dependencies. The application does not need to decode bookmarks to find out which one is newer.

If transactions A and B actually depend on each other, chain them sequentially in the same session or pass A's bookmark to B first. Aggregating bookmarks is appropriate when multiple independent branches are joint dependencies of a later step.

## 8. SDN Automatically Manages Bookmarks in Common Flows

In Spring Data Neo4j, bookmark management is already integrated with the transaction manager:

- Repository/template calls participating in the same Spring transaction see each other's changes.
- Sequential SDN transactions on the same thread are causally chained.
- Sequential SDN transactions within the same reactive stream are also causally chained.
- `Neo4jClient` and `ReactiveNeo4jClient` integrate with SDN's transaction management.

Therefore, if a service writes data and a subsequent step on the same thread or reactive stream reads that data back, manual bookmark configuration is usually unnecessary:

```java
@Service
public class MovieService {

    private final MovieRepository movieRepository;

    public MovieService(MovieRepository movieRepository) {
        this.movieRepository = movieRepository;
    }

    @Transactional
    public Movie publish(String id) {
        Movie movie = movieRepository.findById(id)
                .orElseThrow();

        movie.setStatus("PUBLISHED");
        return movieRepository.save(movie);
    }

    @Transactional(readOnly = true)
    public Optional<Movie> findPublished(String id) {
        return movieRepository.findById(id)
                .filter(movie -> "PUBLISHED".equals(movie.getStatus()));
    }
}
```

When these two transactions are executed sequentially within the same application/thread under the SDN transaction manager, internal bookmarks preserve the causal relationship. If the read step runs on another instance, another process, or a flow without shared bookmarks, a separate bookmark propagation mechanism is needed.

Do not add custom bookmark configuration simply because the application runs on a cluster. SDN's default configuration already handles standard transactions.

## 9. Bookmarks When an Application Has Multiple Instances

In a multi-instance environment, one request might write on instance A while the subsequent read request is routed by a load balancer to instance B:

```mermaid
flowchart TD
    U["Client"] --> A["Application instance A"]
    A --> W["Write transaction"]
    W --> B1["Bookmark B1"]
    B1 --> S["Shared bookmark store"]
    U --> B["Application instance B"]
    S --> B
    B --> R["Read transaction carrying B1"]
    R --> C["Cluster waits for replica to reach B1"]
    C --> O["Reads newly written changes"]
```

SDN's default bookmark manager manages state within the scope of the running application's transaction manager. It does not automatically share bookmarks with another JVM or another service.

If business requirements demand cross-instance read-your-writes, the application needs to:

1. Capture bookmarks after transaction commit.
2. Store bookmarks in a place accessible to the subsequent instance.
3. Associate bookmarks with the appropriate causal flow, such as a user session, request chain, or workflow ID.
4. Provide those bookmarks as a seed to the transaction manager on the instance handling the next read.
5. Clean up bookmark state based on expiration and business lifecycle.

It is not necessary to share bookmarks across all users. If only the user who just made an update needs to see their own results, scope bookmarks to that causal flow. Using a single global bookmark for every request can force unrelated queries to wait on each other and reduce concurrency.

## 10. Capturing Bookmarks from SDN with Neo4jBookmarksUpdatedEvent

SDN publishes `Neo4jBookmarksUpdatedEvent` after the transaction manager commits successfully and receives new bookmarks from the cluster. The event exposes the set of bookmarks via `getBookmarks()`.

You can listen for the event:

```java
import java.util.Set;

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
        Set<Bookmark> bookmarks = event.getBookmarks();
        bookmarkStore.capture(bookmarks);
    }
}
```

`BookmarkStore` in the example is an application-built component. It is responsible for storing tokens in an appropriate store and applying the policy for associating them with a causal flow.

The event only provides bookmarks of the committed transaction; it does not automatically know which user session, HTTP request, or workflow should hold the bookmark. If bookmarks need to be stored per user or per request, the application must design its own correlation mechanism. Do not use a global variable assuming it always belongs to the request that just fired the event.

The returned bookmark set should not be mutated. Store a copy or forward it as-is according to the Driver API.

## 11. Seeding Bookmarks into the SDN Transaction Manager

When an application needs to feed external bookmarks into the transaction manager, SDN provides `Neo4jBookmarkManager.create(Supplier<Set<Bookmark>>)` to initialize a manager with seed bookmarks.

`Neo4jBookmarkManager` has existed since SDN 6.0 and its API has been marked stable since 6.1.1. `Neo4jBookmarksUpdatedEvent` has also been marked stable since 6.1.1. If a project uses an older SDN version, check the API for that release train before applying the example.

Imperative configuration example:

```java
@Configuration
public class BookmarkSeedingConfiguration {

    @Bean
    PlatformTransactionManager transactionManager(
            Driver driver,
            DatabaseSelectionProvider databaseSelectionProvider,
            BookmarkStore bookmarkStore) {

        Supplier<Set<Bookmark>> seedBookmarks =
                bookmarkStore::getBookmarksForCurrentFlow;

        Neo4jBookmarkManager bookmarkManager =
                Neo4jBookmarkManager.create(seedBookmarks);

        return new Neo4jTransactionManager(
                driver,
                databaseSelectionProvider,
                bookmarkManager);
    }
}
```

`BookmarkStore` and `getBookmarksForCurrentFlow()` are illustrative application APIs, not built-in SDN classes. The `Supplier` must return the stored bookmarks for the causal flow currently being processed. It must be safe for concurrent invocation and must not mutate the set while a caller is reading it.

Declaring a custom transaction manager replaces the corresponding default configuration. Only do this when there is a real requirement to seed or capture bookmarks; otherwise, keep SDN's default configuration.

For reactive applications, SDN provides `Neo4jBookmarkManager.createReactive(...)` and `ReactiveNeo4jTransactionManager`. Retrieving seed bookmarks must be compatible with Reactor Context or the application's context propagation mechanism. Do not use `ThreadLocal` to store per-request bookmarks in a reactive pipeline because pipelines can switch threads.

## 12. Read-Only Transactions and Routing Reads to Secondaries

A Neo4j cluster has primaries and secondaries/read replicas. Primaries handle both reads and writes; secondaries serve reads and do not accept write operations. Marking read transactions as read-only helps the driver/cluster route operations appropriately to utilize read replicas.

With SDN:

- Basic methods such as `findById`, `findAllById`, `findAll`, and certain existence-check methods are marked read-only by default.
- A repository can be annotated with `@Transactional(readOnly = true)` at the interface level.
- Custom queries should be marked read-only if they are genuinely read-only.

Example:

```java
@Transactional(readOnly = true)
public interface MovieRepository
        extends Neo4jRepository<Movie, String> {

    @Query("""
        MATCH (m:Movie)
        WHERE m.status = $status
        RETURN m
        ORDER BY m.title
        """)
    List<Movie> findByStatus(String status);
}
```

Do not mark a custom query as read-only if it contains `CREATE`, `MERGE`, `SET`, `DELETE`, or calls a procedure with side effects. SDN and the Driver do not inspect every Cypher statement/procedure to reliably determine on their own whether a query is read-only or writes.

Bookmarks and read-only transactions solve two complementary concerns:

- Read-only transactions help choose an appropriate read path in the cluster.
- Bookmarks force the read to wait until the prior causal state has been applied.

A read query can be sent to a secondary and still wait for that secondary to catch up to the bookmark before executing.

## 13. Bookmarks and Reactive Streams

With reactive SDN, the transaction manager uses internal bookmarks similarly to the imperative model. If operations are chained in the same reactive stream, SDN preserves the causal relationship:

```java
@Service
public class ReactiveMovieWriter {

    private final ReactiveMovieRepository movieRepository;

    public ReactiveMovieWriter(
            ReactiveMovieRepository movieRepository) {
        this.movieRepository = movieRepository;
    }

    @Transactional
    public Mono<Movie> publish(String id) {
        return movieRepository.findById(id)
                .switchIfEmpty(Mono.error(
                        new IllegalArgumentException("Movie not found")))
                .flatMap(movie -> {
                    movie.setStatus("PUBLISHED");
                    return movieRepository.save(movie);
                });
    }
}

@Service
public class ReactiveMovieReader {

    private final ReactiveMovieRepository movieRepository;

    public ReactiveMovieReader(
            ReactiveMovieRepository movieRepository) {
        this.movieRepository = movieRepository;
    }

    @Transactional(readOnly = true)
    public Mono<Movie> find(String id) {
        return movieRepository.findById(id);
    }
}
```

A workflow calling both services through Spring proxies can chain two independent transactions within the same reactive stream:

```java
public Mono<Movie> publishAndRead(String id) {
    return movieWriter.publish(id)
            .then(movieReader.find(id));
}
```

When the write publisher completes, the first transaction commits and the bookmark is updated. The subsequent read publisher opens a new transaction in the same stream and SDN uses internal bookmarks to maintain causal ordering. The steps are chained via publishers without splitting subscriptions. Do not manually call `subscribe()` mid-service and expect the transaction manager to keep propagating bookmarks to another publisher.

If a reactive workflow is split across multiple requests or multiple instances, bookmarks still need to be propagated through an appropriate storage/context mechanism. Reactive does not automatically share causal state across process boundaries.

## 14. Costs and Limitations of Using Bookmarks

Bookmarks ensure reads wait for the right state, but they carry costs:

- Replicas may have to wait for replication before executing queries.
- Requests may experience increased latency when the cluster has lag.
- Bookmarks are unnecessary for independent operations that do not require read-your-writes.
- Passing a global bookmark can make unrelated flows wait on one another.
- Seeding bookmarks for the wrong database or wrong causal flow can cause unnecessary query waits or failures.

If a business operation has multiple consecutive actions, prefer grouping them into the same transaction or same session when appropriate. Use bookmarks across sessions when you genuinely need to bridge causality across session boundaries.

Do not disable bookmark management to improve performance unless the application tolerates stale reads and the risk of overwriting stale data. SDN provides `Neo4jBookmarkManager.noop()`, but it is a deliberate choice: bookmarks are discarded and the cluster may return stale data to an independent read.

## 15. Handling Timeouts and Errors When Waiting for Causal State

If a secondary does not reach the bookmark within the wait time, the transaction may time out. When encountering this situation:

1. Determine whether the read transaction truly needs to see the prior write's result.
2. Verify that the bookmark belongs to the right database and the right causal flow.
3. Check replication lag and cluster health.
4. Check the configured timeout for transactions/sessions.
5. Consider reading again from the primary if business requirements allow and the system has an appropriate routing strategy.

Do not strip the bookmark and retry unconditionally. Doing so can turn a replica wait timeout into a silent stale read that the application does not notice.

If the write operation did not commit successfully, there is no valid commit bookmark for a subsequent read to rely on. Before retrying, distinguish between commit failures, post-commit connection errors, and read timeouts.

## 16. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Assuming every replica updates immediately after commit | Independent reads may see stale data | Use causal chains/bookmarks for read-your-writes |
| Managing bookmarks manually in standard SDN flows | Adds unnecessary configuration and complexity | Use SDN's default bookmark management |
| Opening a new read session without passing bookmarks | Loses causal link with the write session | Pass `lastBookmarks()` via `withBookmarks()` |
| Passing only one branch's bookmark when the next step depends on multiple branches | The next step may execute before another dependency | Combine bookmarks from all required branches |
| Sharing bookmarks across instances without a shared store | Other instances do not know the written state | Capture and seed through a shared storage mechanism |
| Using a single global bookmark for all requests | Increases wait times for independent flows | Scope bookmarks to a causal flow whenever possible |
| Parsing or editing bookmark contents | Breaks opaqueness and can produce invalid tokens | Pass tokens untouched |
| Using bookmarks from a different database | Does not guarantee causal state on the target database | Bind bookmarks to the correct database |
| Marking a custom write query as read-only | May route writes to a secondary and fail | Only use read-only for genuinely read-only queries |
| Calling `subscribe()` and splitting the reactive flow | Loses association with the active transaction/reactive context | Return and chain publishers within the same stream |
| Disabling bookmark management solely to cut latency | Can introduce stale reads or stale-data overwrites | Evaluate consistency requirements before changing |

## 17. Read-Your-Writes Design Checklist

1. Does the read need to see a specific just-committed write transaction?
2. Can the write and read live inside the same transaction?
3. If transactions are split, do they run sequentially on the same thread, reactive stream, or Driver session?
4. If multiple sessions are used, have bookmarks from the write session been passed to the read session?
5. If parallel write branches are used, have all dependency bookmarks been combined?
6. If the application runs multiple instances, are bookmarks shared through an appropriate store?
7. Are bookmarks scoped per user/session/workflow and to the correct database?
8. Are read-only custom queries marked read-only to utilize secondaries?
9. Are timeouts and replication lag being monitored?
10. Has the application been tested for immediate read-after-write across two sessions or two instances?

## 18. Self-Check

1. What is the read-your-writes problem when an application uses a Neo4j cluster?
2. How does causal consistency differ from eventual consistency?
3. What information does a bookmark represent and why should applications not decode it?
4. Why might a read transaction on a secondary have to wait after a write transaction?
5. When does the Neo4j Java Driver automatically chain bookmarks without extra code?
6. How do you pass bookmarks between two independent sessions?
7. Why do bookmarks need to be combined when a subsequent transaction depends on multiple parallel transactions?
8. In what standard cases does SDN manage bookmarks automatically?
9. When does a multi-instance application need to capture and seed bookmarks?
10. What data does `Neo4jBookmarksUpdatedEvent` provide?
11. Why are read-only transactions useful for clusters with read replicas?
12. What risks appear when disabling bookmark management?

By understanding causal consistency and how bookmarks chain transactions, learners can design consistent write/read flows in a Neo4j cluster, leverage read replicas while ensuring users see just-committed changes, and implement explicit bookmark management only at session or instance boundaries where it is genuinely needed.

## References

- [Neo4j Java Driver Manual — Coordinate parallel transactions and bookmarks](https://neo4j.com/docs/java-manual/current/bookmarks/)
- [Neo4j Operations Manual — Clustering glossary and causal consistency](https://neo4j.com/docs/operations-manual/current/clustering/glossary/)
- [Spring Data Neo4j — FAQ: Using a Neo4j cluster and bookmark management](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j API — Neo4jBookmarkManager](https://docs.spring.io/spring-data/neo4j/docs/current/api/org/springframework/data/neo4j/core/transaction/Neo4jBookmarkManager.html)
- [Spring Data Neo4j API — Neo4jBookmarksUpdatedEvent](https://docs.spring.io/spring-data/neo4j/docs/6.3.15/api/org/springframework/data/neo4j/core/transaction/Neo4jBookmarksUpdatedEvent.html)
- [Spring Data Neo4j API — Neo4jTransactionManager](https://docs.spring.io/spring-data/data-neo4j/docs/current/api/org/springframework/data/neo4j/core/transaction/Neo4jTransactionManager.html)