# Read-Write Routing in a Neo4j Cluster

A Neo4j cluster can have multiple servers to distribute load and maintain availability. In a causal clustering architecture, servers hold responsibilities for handling writes and handling reads. An application needs to send write transactions to a server with write privileges while taking advantage of read servers for read-only queries.

Spring Data Neo4j (SDN) uses the Neo4j Java Driver for connecting and routing. The driver can automatically fetch the routing table from the cluster, while SDN passes the transaction's read-only flag down to the driver. Therefore, to distribute load properly, the application must explicitly declare which operations are read-only and which may write. SDN does not parse Cypher content to infer this automatically.

## 1. Roles of Primary, Secondary, and the Routing Table

In a Neo4j cluster, servers have different roles:

- **Primary/writer:** receives and coordinates write transactions. A primary can also serve read queries.
- **Secondary/reader:** serves read queries and receives changes replicated from the primary. Readers do not accept regular write transactions.
- **Router:** an entry point that the driver uses to obtain routing information. A cluster can advertise multiple router addresses to avoid depending on a single machine.

The driver does not require the application to manually choose server names for individual queries. With a routing driver, the driver fetches a routing table containing suitable addresses for read, write, and routing information operations. The routing table is refreshed upon expiration or when the driver detects stale information, such as when the current writer no longer accepts writes.

```text
                         Neo4j Java Driver
                                  |
                            Routing table
                                  |
                  +---------------+---------------+
                  |                               |
             WRITE transaction              READ transaction
                  |                               |
                  v                               v
              Primary / Writer               Reader pool
                  |                          +----+----+
                  |                          |         |
                  v                          v         v
             Commit changes              Secondary  Secondary
                  |
                  +------ replication -------> Readers
```

The diagram shows the general routing direction. The actual member selected depends on the routing table, cluster state, and routing policy configuration; applications should not hardcode business logic to a specific server address.

## 2. Choosing a URI to Enable Routing

The scheme in the URI determines which type of driver is created:

| URI scheme | Behavior |
|---|---|
| `neo4j://` | Creates a routing driver, able to discover cluster members and route by access mode |
| `neo4j+s://` | Routing driver with TLS and trusted CA certificates |
| `neo4j+ssc://` | Routing driver with TLS, accepting self-signed certificates per driver configuration |
| `bolt://` | Direct connection to the specified host, without cluster routing |
| `bolt+s://` | Direct Bolt connection with TLS and trusted CA certificates |
| `bolt+ssc://` | Direct Bolt connection with TLS and self-signed certificates per driver configuration |

For applications connecting to a cluster, `neo4j://` or the TLS variant required by infrastructure is normally used. `bolt://` is only suitable when intentionally connecting directly to a single server, such as administrative tools or special configurations. If a direct Bolt URI is used, the driver does not fetch a routing table to distribute reads and writes across members.

Spring Boot configuration example:

```properties
spring.neo4j.uri=neo4j+s://<cluster-endpoint>
spring.neo4j.authentication.username=${NEO4J_USERNAME}
spring.neo4j.authentication.password=${NEO4J_PASSWORD}
spring.data.neo4j.database=neo4j
```

`<cluster-endpoint>` is the address provided by the Neo4j administrator. For a self-managed cluster without TLS, the URI can be `neo4j://<cluster-host>:7687`. For Aura or environments requiring TLS, use the corresponding scheme and endpoint. Do not arbitrarily change the scheme just to test connectivity; the scheme must match the server's security and routing configuration.

The driver must be able to reach the addresses the cluster advertises in the routing table. DNS, firewall rules, and `server.routing.advertised_address` must be configured so the application can connect to those addresses. If only a single seed endpoint is configured and that endpoint goes down before the driver obtains the routing table, connection initialization may fail; production environments should have an appropriate endpoint/DNS/resolver setup.

## 3. READ and WRITE Are Transaction Access Modes

The Neo4j Java Driver uses two primary access modes:

| Access mode | Purpose | Server chosen in cluster |
|---|---|---|
| `AccessMode.READ` | Read-only transaction | A server from the reader group in the routing table |
| `AccessMode.WRITE` | Transaction that may modify data | Primary/writer with write privileges |

When the driver executes a read transaction, the routing driver can choose a reader. Write transactions are routed to a writer. On a single standalone Neo4j server, this routing distinction has no effect because that server handles both reads and writes.

A common point of confusion: access mode describes the access privilege a transaction requests, not a Cypher analysis mechanism. If a transaction is marked READ but the statement runs `CREATE`, `SET`, `DELETE`, or a write procedure, the reader server will reject the operation. Conversely, a read-only query running in a WRITE transaction can still succeed, though it misses out on offloading reads to readers.

## 4. The Driver Defaults to WRITE If Unspecified

By default, a Neo4j Java Driver session has a WRITE access mode. The reason is that the driver does not parse Cypher to determine whether a query string might write data; procedures and custom queries can also mutate the graph.

When using the Java Driver directly, choose the transaction API that reflects the true intent:

```java
import java.util.List;

import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public List<String> findNames(Driver driver) {
    try (Session session = driver.session(
            SessionConfig.builder()
                .withDatabase("neo4j")
                .build())) {

        return session.executeRead(tx ->
            tx.run("MATCH (p:Person) RETURN p.name AS name")
                .list(record -> record.get("name").asString())
        );
    }
}
```

`executeRead` creates a read transaction and informs the routing driver that it may pick a reader. For write operations, use `executeWrite`:

```java
import java.util.Map;

import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public void createPerson(Driver driver, String name) {
    try (Session session = driver.session(
            SessionConfig.builder()
                .withDatabase("neo4j")
                .build())) {

        session.executeWrite(tx -> {
            tx.run("CREATE (:Person {name: $name})", Map.of("name", name))
                .consume();
            return null;
        });
    }
}
```

The `executeRead` and `executeWrite` methods automatically select the corresponding access mode for the transaction. If using auto-commit `session.run(...)` or configuring sessions manually, understand the default access mode and set `withDefaultAccessMode(AccessMode.READ)` when truly read-only. Do not use READ as an authorization mechanism; data access permissions must still be managed via Neo4j users/roles.

In a Spring Data Neo4j application, you typically do not need to create sessions manually like in this example. Declare read-only via transaction annotations so SDN and the driver coordinate routing.

## 5. Marking Read Queries with @Transactional(readOnly = true)

SDN does not parse Cypher to recognize read-only queries. Therefore, most operations are treated as read-write by default to ensure custom queries can perform writes. Built-in finders such as `findById`, `findAllById`, `findAll`, and predefined existential methods are already marked read-only.

The example below assumes a `Person` entity with properties `personId`, `city`, and `name`:

```java
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String personId;

    @Version
    private Long version;

    private String city;
    private String name;

    protected Person() {
    }

    public Person(String personId, String name) {
        this.personId = personId;
        this.name = name;
    }

    public String getPersonId() {
        return personId;
    }

    public void rename(String newName) {
        this.name = newName;
    }
}
```

For a read-only service, declare:

```java
import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonQueryService {

    private final PersonRepository personRepository;

    public PersonQueryService(PersonRepository personRepository) {
        this.personRepository = personRepository;
    }

    @Transactional(readOnly = true)
    public List<Person> findPeople(String city) {
        return personRepository.findByCity(city);
    }
}
```

When the method is invoked through the Spring transaction proxy, `readOnly = true` is translated into a read-only transaction. The routing driver can route this transaction to a reader in the cluster.

If an entire repository only serves reads, `@Transactional(readOnly = true)` can be placed at the repository interface level. If a repository has both reads and writes, mark individual methods or place transactions at the service layer according to business logic.

## 6. Derived Queries and Custom @Query Must Be Explicitly Declared

A derived finder is usually read-only, yet SDN does not automatically mark every user-defined method as read-only. Custom `@Query` methods require even greater care because Cypher may contain `MERGE`, `CREATE`, `SET`, `DELETE`, or call procedures with side effects.

Example repository containing both types of methods:

```java
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.transaction.annotation.Transactional;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Transactional(readOnly = true)
    List<Person> findByCity(String city);

    @Transactional
    @Query("""
        MATCH (p:Person {personId: $personId})
        SET p.lastSeenAt = datetime()
        RETURN p
        """)
    Person markAsSeen(String personId);
}
```

`findByCity` is declared read-only so it can be routed to a reader. `markAsSeen` modifies a property, so it must run in a read-write transaction and be routed to a writer.

Do not mark a method read-only just because its name starts with `find`. If custom Cypher calls a procedure, check whether that procedure writes data, creates logs, or causes side effects. Similarly, if a method is marked read-only but internally calls another service that performs writes in the same transaction, that design is mismatched and can fail on a reader.

## 7. Distinguishing Read-Only and Read-Write Transactions in a Service

A service can contain both flows. You can put read-only at the class level and override it on write methods:

```java
import java.util.Optional;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@Transactional(readOnly = true)
public class PersonService {

    private final PersonRepository repository;

    public PersonService(PersonRepository repository) {
        this.repository = repository;
    }

    public Optional<Person> getPerson(String personId) {
        return repository.findById(personId);
    }

    @Transactional
    public Person rename(String personId, String newName) {
        Person person = repository.findById(personId)
            .orElseThrow();
        person.rename(newName);
        return repository.save(person);
    }
}
```

`getPerson` joins a read-only transaction. `rename` overrides the transaction metadata at the method level with a read-write transaction. When the method is called through the Spring proxy, repository operations inside participate in the corresponding transaction.

If a service calls multiple repositories within the same method, all operations belong to the same transaction and share the same access mode. You cannot expect a read statement inside a read-write transaction to be diverted to a reader while a write statement in the same transaction runs on a writer; routing is determined per transaction, not per individual statement.

## 8. Custom Procedures and Queries with Side Effects

A query may look like a read query yet invoke a procedure that performs writes. For example, a procedure might update nodes, create relationships, write audit entries, or trigger side tasks. Since SDN cannot inspect the logic inside a procedure, methods calling it should not be read-only by default.

Before marking a custom query as read-only, verify:

- All Cypher clauses only read data.
- Invoked procedures do not write nodes, relationships, or properties.
- No server-side triggers or extensions mutate data.
- The method does not subsequently call a write service in the same transaction.

If you cannot prove a query is read-only, keep the transaction read-write. That may reduce offloading to readers, but avoids sending a write operation to a server without write privileges.

## 9. Bookmarks Guarantee Reading Newly Written Data

In a cluster, a write transaction is executed on the primary and changes are synchronized to readers via replication. There can be a brief window where a reader has not yet finished applying the latest changes. If an application writes and then immediately reads from an arbitrary reader without causal consistency, it risks receiving stale data.

Neo4j solves causal ordering using **bookmarks**. A bookmark is a token representing a committed transaction and the state a subsequent transaction needs to observe. When a subsequent transaction carries that bookmark, the driver only starts reading on a member that has reached at least the corresponding state. If a reader has not caught up yet, the query may wait or be rerouted according to the driver/cluster mechanism.

Spring Data Neo4j manages bookmarks automatically for transactions without requiring extra annotations or configuration in typical cases. Consecutive transactions on the same imperative thread or within the same reactive stream can read changes just committed by the previous transaction.

Example service writing and then reading:

```java
import java.util.Optional;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonWorkflow {

    private final PersonRepository repository;

    public PersonWorkflow(PersonRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public Person create(String personId, String name) {
        return repository.save(new Person(personId, name));
    }

    @Transactional(readOnly = true)
    public Optional<Person> read(String personId) {
        return repository.findById(personId);
    }
}
```

When a caller invokes `create` and then `read` as two separate calls on the same thread, each method gets its own transaction. SDN manages the bookmark automatically so the subsequent read transaction respects the preceding write transaction. If two methods are called internally via `this.method()` within the same bean, the Spring proxy does not create separate transaction boundaries as expected; call through a Spring-managed bean.

A bookmark is not a copy of data, does not lock readers, and does not force every subsequent query to read the latest data from all users across the whole cluster. It guarantees that the subsequent transaction respects the transactions in the causal chain indicated by the bookmark.

## 10. When Is Passing Bookmarks Between Independent Flows Needed?

In a typical SDN application, automatic bookmark management is sufficient. However, passing bookmarks externally may be needed when a workflow spans multiple JVMs, multiple applications, or when a component using the Neo4j Driver directly needs to continue reading after another component has written.

SDN publishes `Neo4jBookmarksUpdatedEvent` when bookmarks are updated. An application can listen for this event to collect bookmarks, store them, or pass them along using the system's thread-safe mechanism. When the transaction manager needs to be initialized with external bookmarks, `Neo4jBookmarkManager` can be configured with a supplier providing the bookmarks to seed.

This is an advanced integration point, not a mandatory setup step for every cluster. It requires defining clearly who owns the bookmarks, how they are synchronized across instances, and when old bookmarks are cleared. Do not share a mutable set of bookmarks across threads without concurrency-safe mechanisms.

Do not use `@EnableBookmarkManagement` or `@UseBookmark` annotations from legacy Neo4j-OGM. Current Spring Data Neo4j bookmark management is automatic and does not require those annotations.

## 11. Why You Should Not Arbitrarily Disable Bookmark Management

SDN provides `Neo4jBookmarkManager.noop()` to skip storing and sending bookmarks. When using this manager, transactions no longer carry SDN-managed causal consistency information.

In a cluster with asynchronous replication, a subsequent read may hit a reader that has not finished applying the just-written changes. The application could see stale data or overwrite data based on stale state unless business logic has other safeguards.

Only consider disabling bookmarks when the application tolerates stale reads and the business impact has been thoroughly evaluated. Do not disable bookmarks merely to shave off slight latency without measuring and identifying flows that require read-your-own-writes.

## 12. Choosing Read Routing vs. Write Routing by Business Scenario

| Scenario | Recommended transaction | Reason |
|---|---|---|
| Loading profiles or lists for display | Read-only | Can be distributed to readers |
| Running read-only reports | Read-only | Reduces read query load on writers |
| Searching with derived queries | Read-only if the method only reads | Must be explicitly declared for application-defined methods |
| Custom `@Query` with `MERGE`, `CREATE`, `SET` | Read-write | Needs a writer to mutate the graph |
| Calling a procedure with side effects | Read-write | Cannot assume the procedure is read-only |
| Writing data then reading immediately in the same workflow | Write transaction and causal bookmark across split transactions | Ensures reads respect committed changes |
| Checking data where replication lag is acceptable | Read-only | Can read from readers, but stale reads must be acceptable if no bookmark constrains it |

Choosing read-only must be based on the actual semantics of the entire transaction. Do not rely solely on method names, HTTP GET, or whether the Cypher statement begins with `MATCH`.

## 13. Observing and Verifying Routing

When deploying to a cluster, confirm the application is using the routing driver and transactions are marked with the proper access mode. You can verify:

1. The runtime URI uses `neo4j://` or a TLS routing variant, not direct `bolt://`, if automatic driver routing is desired.
2. Router/reader/writer addresses advertised by the cluster are reachable from the application network.
3. Custom read methods have `@Transactional(readOnly = true)` at the appropriate method or service boundary.
4. Methods performing writes or calling procedures with side effects are not inside a read-only transaction.
5. Write-followed-by-read operations still use default bookmark management.
6. Logs/metrics and administrative tools show transactions going to the intended server groups.

You can inspect the routing table and member roles using Neo4j administrative tools appropriate for the deployed version. Do not infer routing merely from queries succeeding: a read query running on a primary will still succeed even if it has not been offloaded to a reader.

## 14. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Read load still concentrates on primary | Using direct `bolt://` URI or transactions default to read-write | Use a routing URI and mark read transactions with `readOnly = true`. |
| Write fails on reader | Method contains writes but is marked read-only | Switch to a read-write transaction and check called procedures. |
| Derived finder is not routed to reader | User-defined method is not declared read-only | Add `@Transactional(readOnly = true)` at the method or service level. |
| Custom `@Query` runs on writer despite only reading | SDN does not parse Cypher to auto-detect read-only | Explicitly mark read-only once the entire query is verified read-only. |
| Reading immediately after write returns stale data | Bookmarks disabled, lost, or not propagated across application boundaries | Keep default bookmark management or pass bookmarks across independent workflows. |
| Driver fails to connect to members after fetching routing table | Advertised address, DNS, or firewall unreachable from application | Check routing configuration and DNS resolution/connectivity to each address. |
| A transaction with both reads and writes is sent to a reader | Transaction was marked read-only despite write operations | Choose access mode for the whole transaction; split workflows if different boundaries are needed. |
| Disabling bookmarks increases stale data errors | Cluster has not finished replicating when querying a reader | Re-enable bookmarks or only accept stale reads where business logic allows. |

## 15. Read-Write Routing Configuration Workflow

1. Confirm the Neo4j cluster supports routing and obtain the endpoint and scheme from the administrator.
2. Configure Spring Boot with `neo4j://` or the appropriate TLS variant; avoid direct `bolt://` when automatic routing is needed.
3. Ensure the router address and advertised member addresses are reachable from the application.
4. Mark read-only services with `@Transactional(readOnly = true)`.
5. Mark individual derived/custom query methods as read-only after verifying there are no side effects.
6. Keep read-write transactions for write operations and procedures that may mutate data.
7. Use an appropriate transaction boundary for workflows coordinating multiple repositories.
8. Keep default bookmark management to maintain causal consistency across sequential transactions.
9. Only pass or seed bookmarks manually when workflows cross application/JVM boundaries with a clear requirement.
10. Verify actual routing, write failures on readers, and read-your-own-writes behavior in cluster integration tests.

## 16. Key Takeaways

Read-write routing in a Neo4j cluster relies on transaction access modes. The routing driver is enabled with the `neo4j://` URI or its TLS variants; READ transactions can be sent to readers, while WRITE transactions are sent to the primary/writer. The `bolt://` URI connects directly to a single machine and does not distribute requests across the cluster.

Spring Data Neo4j does not parse Cypher to determine read-only queries. Built-in finders such as `findById`, `findAllById`, `findAll`, and existential methods are marked read-only; derived finders and custom `@Query` methods must be explicitly declared when read-only. Place `@Transactional(readOnly = true)` at the appropriate service or method level to utilize readers, and never mark transactions containing writes or side-effecting procedures as read-only.

Bookmark management is handled automatically by SDN to preserve causal consistency and read-your-own-writes across sequential transactions. Manual bookmark handling is only needed when passing causal state across independent threads or applications. Keeping the proper routing URI, access mode, and bookmarks enables the cluster to distribute read-write load while preserving the data ordering required by business logic.

## References

- [Spring Data Neo4j – FAQ: Using a Neo4j cluster instance](https://docs.spring.io/spring-data/neo4j/reference/faq.html#using-a-neo4j-cluster-instance-from-spring-data-neo4j)
- [Neo4j Java Driver – Run your own transactions](https://neo4j.com/docs/java-manual/current/transactions/)
- [Neo4j Java Driver – Advanced connection information](https://neo4j.com/docs/java-manual/current/connect-advanced/)
- [Neo4j Operations Manual – Leadership, routing, and load balancing](https://neo4j.com/docs/operations-manual/current/clustering/setup/routing/)