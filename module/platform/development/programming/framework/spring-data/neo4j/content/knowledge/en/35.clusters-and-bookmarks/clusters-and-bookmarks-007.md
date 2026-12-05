# Impact of Disabling Bookmark Management and Stale Read Scenarios

A bookmark is a database state marker returned by Neo4j after a transaction. When a client sends a bookmark in a subsequent transaction, the cluster guarantees the read transaction runs only after the bookmarked state exists on the server processing the query. This mechanism provides *causal consistency* and helps the application read data just written by its own prior operation.

Spring Data Neo4j (SDN) automatically manages bookmarks for transactions; standard applications need no extra configuration. If the default bookmark manager is replaced with `Neo4jBookmarkManager.noop()`, SDN discards received bookmarks and supplies no bookmarks to subsequent transactions. On a cluster with primaries and secondaries, a read operation routed to a secondary that has not yet received the new write may return stale data. Therefore, only disable bookmark management when business logic tolerates eventual consistency and does not use those read results to overwrite newer data.

## 1. Clusters, Replication, and Causal Consistency

In a Neo4j cluster, a database can be served by primaries and secondaries. Primaries handle write operations; changes are replicated to secondaries to scale reads and increase availability. Replication does not necessarily finish at the exact instant the write transaction commits.

Suppose an application has just created an order:

1. The write transaction creates an `Order` node on the primary and commits successfully.
2. The client receives a bookmark representing the database state after that transaction.
3. The application sends a query to read the order details to a secondary.
4. If the secondary has not yet applied the order-creation transaction, it cannot respond according to the newly written state.

Bookmarks let the client ask the cluster to execute the next transaction only after the marked state has been applied. If the selected server has not caught up, it may wait for replication or the transaction may time out per configuration. The application trades potentially increased wait time for causal consistency.

```mermaid
sequenceDiagram
    participant App as Spring Data Neo4j
    participant P as Primary
    participant S as Secondary
    App->>P: Write Order and commit
    P-->>App: Bookmark B1
    Note over P,S: Replication to Secondary in progress
    App->>S: Read Order, send bookmark B1
    S->>S: Check if state B1 has been applied
    alt Secondary has caught up
        S-->>App: Return new Order
    else Secondary has not caught up
        S->>S: Wait until B1 is applied
        S-->>App: Return new Order after catching up
    end
```

*Causal consistency* means causally related operations are observed in the proper order. It does not mean every independent client always sees every latest write across the entire cluster if the client does not pass the relevant bookmarks.

## 2. What Is a Bookmark and What Is It Not?

A bookmark is a token received by the Neo4j Driver from the server after a transaction. The client uses that token to indicate the minimum state the next transaction must observe.

| Bookmark | Meaning |
|---|---|
| Represents database state | Indicates the next transaction must run after a committed state |
| Can be passed between transactions/sessions | Forms a read-after-write chain across distinct executions |
| Can consist of multiple tokens | A client can carry multiple bookmarks from related work branches |
| Updated after commit | The driver/manager replaces old bookmarks with new ones along the causal chain |

A bookmark is not:

- A copy of data or a snapshot of nodes/relationships.
- A write lock or a mechanism preventing other transactions from updating the same node.
- An optimistic locking mechanism replacing `@Version`.
- Proof that a business operation succeeded at the application tier if a transaction rolled back or a request failed.
- A promise that all unrelated clients automatically observe the exact same state.

Bookmarks carry synchronization metadata only. Data remains stored in Neo4j; the token does not contain order details, users, or graph properties.

## 3. How Does SDN Manage Bookmarks Automatically?

With modern Spring Data Neo4j, bookmark management is integrated into the transaction infrastructure. SDN uses bookmarks for transactions without requiring a separate enabling annotation. Sequential transactions on the same thread or within the same reactive stream can read changes from the preceding transaction in order.

Example of a service performing a write then a read within the same business flow:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orders;

    public OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public Order createAndLoad(CreateOrderCommand command) {
        Order saved = orders.save(Order.from(command));
        return orders.findById(saved.getId())
            .orElseThrow(() -> new OrderNotFoundException(saved.getId()));
    }
}
```

In the example, both repository operations are in the same transaction. A transaction sees changes it made itself without needing bookmarks to synchronize between two independent transactions. After the transaction commits, SDN/the driver manages bookmarks for subsequent transactions using the default mechanism.

If a service executes two separate transactions sequentially on the same thread or within the same reactive stream, SDN's bookmark manager enables the later transaction to continue from the state of the earlier one. This is why manually fetching or passing tokens between methods in an SDN application is normally unnecessary.

### Bookmarks Within a Single Session and Across Multiple Sessions

The Neo4j Java Driver also manages bookmarks within the scope of a single session. Sequential transactions within the same session are automatically linked into a causal chain. When using multiple independent sessions, a shared bookmark manager or passing bookmarks from the previous session to the next session is required if the tasks are causally related.

| Scope | How ordering is ensured |
|---|---|
| Multiple queries in the same transaction | The transaction sees its own uncommitted changes |
| Multiple sequential transactions in the same Driver session | The driver propagates bookmarks automatically within the session |
| Sequential SDN transactions in the same managed flow | SDN manages bookmarks by default |
| Independent sessions/applications with a causal relationship | Explicitly pass or seed bookmarks if read-after-write is required |
| Completely independent tasks | No need to chain bookmarks just to impose an order with no business meaning |

Do not equate "the same JVM" with "every application in the system". One application context's default bookmark manager does not automatically share state with another Spring instance, another process, or another service. If a request writes in instance A and the subsequent read request runs in instance B, instance B only has causal consistency guarantees if it receives the necessary bookmarks or uses an appropriate bookmark-sharing mechanism.

## 4. What Happens When Bookmark Management Is Disabled?

SDN provides `Neo4jBookmarkManager.noop()` to create a bookmark manager that stores no bookmarks. This manager discards new bookmarks and supplies no bookmarks to subsequent transactions.

You can register the following bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.transaction.Neo4jBookmarkManager;

@Configuration(proxyBeanMethods = false)
public class BookmarksDisabledConfiguration {

    @Bean
    Neo4jBookmarkManager neo4jBookmarkManager() {
        return Neo4jBookmarkManager.noop();
    }
}
```

When this bean is used by SDN, transactions are no longer chained to prior bookmarks via the manager. Consequences to understand clearly:

1. Write transactions are still sent to the primary and commit via normal transaction mechanics.
2. Replication in the cluster still occurs; using `noop()` does not disable replication.
3. Subsequent read transactions do not carry the previous write transaction's bookmark to require the server to catch up.
4. If a read query is routed to a lagging secondary, it may return stale data or fail to see newly created nodes/relationships.
5. Once replication completes, later queries see the new data; however, there is no read-after-write guarantee at the moment the application needs it.

Disabling bookmarks does not lose committed transactions and does not roll back data. The primary risk is that the application reads stale state and then makes decisions based on that stale state. In a single-instance database with no replicating secondaries, dropping bookmarks typically produces no noticeable difference in stale reads; that is not a reason to disable bookmarks by default when you might later move to a cluster.

## 5. Scenarios Where Stale Data Can Be Read

### Scenario 1: Write on Primary, Read Immediately on Secondary

The application creates a customer on the primary. The next transaction is routed to a secondary before the secondary receives the change. Without a bookmark, the query may fail to find the newly created customer.

```cypher
// Write transaction
CREATE (:Customer {customerNumber: $number, name: $name});

// Read transaction running afterward without a bookmark
MATCH (c:Customer {customerNumber: $number})
RETURN c;
```

The read result may be empty for a period even though the write transaction committed successfully.

### Scenario 2: Reading Old State After Updating a Property

The application updates `status` from `PENDING` to `PAID`. A read query immediately afterward is handled by a secondary that has not applied the new transaction and still returns `PENDING`.

```cypher
// Write
MATCH (o:Order {id: $id})
SET o.status = 'PAID';

// Read in another transaction
MATCH (o:Order {id: $id})
RETURN o.status;
```

If subsequent logic relies on `PENDING`, the application may display the wrong status or perform a processing step that is no longer valid.

### Scenario 3: Newly Created Relationship Does Not Appear Yet

A write operation creates a `PLACED_BY` relationship between `Order` and `Customer`. A subsequent query reading the graph through a lagging secondary might see the order node without the new relationship, or miss even the node depending on replication timing.

```cypher
MATCH (o:Order {id: $orderId})-[:PLACED_BY]->(c:Customer)
RETURN o, c;
```

This can cause projections or detail screens to temporarily lack linked data.

### Scenario 4: Write and Read Requests Hit Two Application Instances

A load balancer sends the write command to instance A. After receiving the response, the client sends a read request and the load balancer routes it to instance B. The bookmark manager in instance B does not automatically know about the bookmark just received on A unless both instances share bookmarks. If B reads from a lagging secondary, the result may be stale.

### Scenario 5: Integrating with External Services or Drivers

Another service, a batch job, or an application using the Neo4j Java Driver directly writes to the graph. SDN does not automatically know about transactions from external clients without shared bookmarks. Likewise, external services do not automatically know about bookmarks SDN just received. Bookmarks must be passed across integration boundaries when the use case requires causally consistent read-after-write.

### Scenario 6: Independent Transactions Running in Parallel

Two transactions running in parallel do not automatically have a causal order. If transaction B must see the outcome of A, B needs to receive A's bookmark after A commits. Simply starting B after request A was sent does not mean A has committed or that its bookmark is ready.

## 6. Business Impact of Reading Stale Data

Stale reads are not merely a UI glitch. If an application uses stale data to decide subsequent writes, the system can produce unintended business behavior.

| Domain | What stale data can cause | Appropriate measure |
|---|---|---|
| Account registration | Fails to see newly created node, displays "does not exist" | Use bookmarks for create-then-read flows; constraints still guard uniqueness |
| Orders | Reads old status after payment | Maintain causal chain for payment operations and confirmation queries |
| Inventory | Reads stock count from before a just-committed deduction | Use bookmarks when the next step depends on the write; use atomic updates/locking for write contention |
| User profiles | Displays old name or info after update | Use bookmarks for consistent read-after-write |
| Graph traversal | Fails to see newly created relationships | Pass bookmarks before reading paths depending on those relationships |
| Analytics reports | Metrics lag behind the latest state | Eventual consistency may be acceptable if reports do not drive business writes |

Bookmarks do not replace concurrency protection mechanisms. If two transactions edit the same entity concurrently, bookmarks do not prevent lost updates; use atomic Cypher, write locks, or optimistic locking with `@Version` depending on business needs. Bookmarks guarantee causal observation order; they do not serialize every operation into a global sequential transaction.

## 7. When Is Disabling Bookmarks Acceptable?

Disabling bookmarks is only reasonable when the application tolerates delayed reads and read data is not used to overwrite newer state.

Cases where it may be considered:

- Dashboards or analytics reports that can tolerate some lag.
- Independent read tasks that do not depend on a recently completed write transaction.
- Workloads running exclusively on a single Neo4j instance with no replication lag between members.
- Benchmarks or experiments isolating causal consistency wait costs in an environment that does not affect business data.

Do not disable bookmarks for:

- Flows that create and immediately read back the same entity.
- Payments, order confirmations, or state transitions requiring read-after-write.
- Write operations based on recently updated balances, inventory, or statuses.
- Multi-service workflows that need to pass results from one step to the next.
- Applications with read replicas that require the latest results immediately after commit.

If the goal is simply to reduce latency, measure the wait time caused by bookmarks first. You can group related operations into one transaction or one session instead of needlessly chaining independent transactions. Avoid disabling bookmarks application-wide just to optimize a single reporting endpoint.

## 8. Preserving Read-After-Write Across Multiple Transactions or Services

### Prefer Grouping Related Operations into a Single Transaction

If a use case can execute within a single SDN transaction, use `@Transactional` on the service. This both reduces transaction openings and ensures queries inside the transaction see its own changes.

```java
@Transactional
public OrderDetails createOrderAndReadDetails(CreateOrderCommand command) {
    Order order = orderRepository.save(Order.from(command));
    Customer customer = customerRepository.findById(command.customerId())
        .orElseThrow(() -> new CustomerNotFoundException(command.customerId()));

    return new OrderDetails(order, customer);
}
```

Bookmarks are not needed to read uncommitted changes within the same transaction. Bookmarks are useful when committed state needs to be visible in another transaction.

### Keep Sequential Transactions in the Same Flow

With imperative SDN, sequential transactions on the same thread are managed via the bookmark chain. With reactive SDN, compose operations within the same reactive stream. Avoid creating a separate subscription or another processing flow if a later step depends on data from an earlier step.

### Share Bookmarks Across Service Boundaries

If service A commits and service B needs to read that result immediately, A can capture bookmarks from `Neo4jBookmarksUpdatedEvent`. The event is published after the transaction manager physically commits successfully and receives new bookmarks from the cluster.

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
        bookmarkStore.saveLatest(bookmarks);
    }
}
```

`BookmarkStore` is an application-defined component. It must persist bookmarks under the proper workflow, tenant, or message scope to continue, using thread-safe operations without mixing bookmarks from different databases. Do not just store a single global variable and pass it to every user if the business flows have no causal relationship.

When multiple transactions commit concurrently, the store must update the bookmark set in a thread-safe manner and prevent an older event from overwriting newer causal state. With reactive flows, do not rely on `ThreadLocal` to identify workflows; use an explicitly propagated context or workflow key. The supplier feeding bookmarks into the manager must also be thread-safe because SDN may invoke it from multiple threads.

### Seed Bookmarks for the Transaction Manager

SDN provides `Neo4jBookmarkManager.create(Supplier<Set<Bookmark>>)` to initialize a manager with previously saved bookmarks. The following example shows how to feed a workflow's bookmarks into a custom transaction manager:

```java
import java.util.Set;

import org.neo4j.driver.Bookmark;
import org.neo4j.driver.Driver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.DatabaseSelectionProvider;
import org.springframework.data.neo4j.core.transaction.Neo4jBookmarkManager;
import org.springframework.data.neo4j.core.transaction.Neo4jTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class BookmarkSeedConfiguration {

    @Bean
    PlatformTransactionManager transactionManager(
        Driver driver,
        DatabaseSelectionProvider databaseSelectionProvider,
        BookmarkStore bookmarkStore
    ) {
        Neo4jBookmarkManager bookmarkManager =
            Neo4jBookmarkManager.create(bookmarkStore::loadForCurrentWorkflow);

        return new Neo4jTransactionManager(
            driver,
            databaseSelectionProvider,
            bookmarkManager
        );
    }
}
```

This is an advanced configuration. `BookmarkStore.loadForCurrentWorkflow()` must return a safe bookmark set for the current workflow; workflow identification must match the application's concurrency model. When configuring both `Neo4jClient` and the transaction manager manually, pass the same `Neo4jBookmarkManager` instance to both components. For reactive stacks, use the corresponding reactive transaction manager and reactive bookmark manager.

In most SDN applications, manual bookmark capture or seeding is unnecessary. Only add this mechanism when a real process/service boundary requires maintaining a causal chain.

## 9. Read Routing and Read-Only Transactions

Bookmarks and routing solve two different problems:

- Routing picks an appropriate server to run a query, such as a primary for writes and a secondary for reads.
- Bookmarks require the selected server to catch up to the previous transaction's state before executing the query.

SDN and the Neo4j Java Driver do not parse Cypher to automatically determine whether a custom query is read-only or writes. Therefore, custom queries are typically assumed to potentially write unless the application marks them read-only. Built-in read methods such as `findById`, `findAllById`, `findAll`, and predefined existential methods are marked read-only by default.

You can mark a repository or method as read-only:

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.transaction.annotation.Transactional;

@Transactional(readOnly = true)
public interface CustomerRepository
        extends Neo4jRepository<Customer, String> {

    @Query("MATCH (c:Customer {customerNumber: $number}) RETURN c")
    Optional<Customer> findCustomer(@Param("number") String number);
}
```

`readOnly = true` lets the infrastructure select read access mode and allows the cluster to distribute queries to secondaries. However, if the secondary has not yet applied the prior transaction and no appropriate bookmark is present, the query can still return stale data. Therefore, read-only routing and causal consistency should be viewed as two settings working together.

## 10. What Is the Cost of Bookmarks?

Bookmarks strengthen causal consistency, though they can increase latency. If the chosen secondary lags behind the bookmark, the query must wait for the secondary to catch up or fail on timeout. Interdependent transaction chains can also reduce concurrency.

Several ways to reduce cost while preserving correct semantics:

1. Group causally related business operations into a single short transaction.
2. Keep sequential operations within the same session or reactive stream when appropriate.
3. Only pass bookmarks between tasks that genuinely depend on one another.
4. Do not use one workflow's bookmark to make independent reporting queries wait.
5. Measure cluster latency and timeouts before deciding to alter the bookmark manager.

Do not remove bookmarks simply because some read queries are slow. Inspect which server queries are routed to, replication lag, bookmark wait times, and query plans to find the real root cause.

## 11. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Newly created node is not found by read query | Read query hit a secondary that had not received the write transaction | Keep bookmark management or pass bookmarks from the write transaction |
| Property changed, yet screen still shows old value | Read query ran before the secondary caught up | Preserve the causal chain for read-after-write flows |
| One instance sees the data, another does not | Default bookmark manager does not auto-share across processes | Capture and seed bookmarks through a workflow-scoped sharing mechanism |
| `noop()` makes stale reads happen more frequently | Manager drops all bookmarks and supplies no new ones | Only use when business logic accepts eventual consistency |
| Custom read query is sent to the primary | Method is not marked read-only | Use `@Transactional(readOnly = true)` if the query is genuinely read-only |
| Read-only query still returns stale data | Routed to a secondary without the necessary bookmarks | Combine read-only routing with appropriate bookmarks |
| Query waits a long time before returning results | Secondary has not caught up to the bookmark | Check replication lag, timeouts, and dependent bookmark chains |
| All requests wait on an unrelated bookmark | Application shares bookmarks too broadly | Seed bookmarks scoped only to the required workflow or causal chain |
| Retrying read query still sees stale state | Retry omits new bookmarks or hits a different instance | Propagate bookmarks properly across retries and service boundaries |
| Concurrent data overwrites occur despite bookmarks | Confusing bookmarks with optimistic locking | Use `@Version`, atomic Cypher, or locking for write conflicts |

## 12. Self-Check

1. What does a bookmark represent in a Neo4j cluster?
2. Why might a read transaction on a secondary miss data just committed by the primary?
3. Does SDN manage bookmarks automatically, or is custom configuration required in standard applications?
4. What does `Neo4jBookmarkManager.noop()` do with received bookmarks and bookmarks to supply?
5. Why does disabling bookmarks not lose committed transactions yet still risk stale reads?
6. What situations prevent two application instances from automatically sharing a causal chain?
7. What is the difference between `readOnly = true` routing and bookmark management?
8. When should you capture bookmarks via `Neo4jBookmarksUpdatedEvent` and re-seed the transaction manager?
9. Why do bookmarks not replace `@Version` or atomic Cypher when multiple transactions write concurrently?
10. Which workloads can accept disabling bookmark management?

SDN manages bookmarks by default to preserve causal consistency between causally related transactions. When replaced with `Neo4jBookmarkManager.noop()`, the application no longer requires secondaries to catch up to prior transactions; on a cluster, this can cause read queries to return stale nodes, properties, or relationships. Keep bookmarks for workflows needing read-after-write, only share bookmarks across service boundaries when a causal relationship exists, and only consider disabling bookmark management for workloads that genuinely accept eventual consistency.

## References

- [Spring Data Neo4j — FAQ: Using a Neo4j cluster and disabling bookmark management](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j — `Neo4jBookmarkManager` API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/Neo4jBookmarkManager.html)
- [Spring Data Neo4j — `Neo4jBookmarksUpdatedEvent` API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/Neo4jBookmarksUpdatedEvent.html)
- [Neo4j Java Driver Manual — Coordinate parallel transactions with bookmarks](https://neo4j.com/docs/java-manual/current/bookmarks/)
- [Neo4j Operations Manual — Clustering architecture and causal consistency](https://neo4j.com/docs/operations-manual/current/clustering/introduction/)
- [Neo4j Operations Manual — Routing and cluster members](https://neo4j.com/docs/operations-manual/current/clustering/setup/routing/)