# readOnly and Its Impact on Read–Write Query Routing

In Spring Data Neo4j (SDN), the `readOnly` attribute of `@Transactional` describes the access mode a transaction needs to use. For synchronous transactions, `@Transactional(readOnly = true)` informs Spring that the current unit of work only reads data. The Neo4j transaction manager uses this metadata to open a transaction in read access mode; when connecting through a routing driver, the access mode can influence which Neo4j server is selected to execute queries.

The key point is that read–write routing happens at the transaction level and depends on driver configuration and Neo4j topology. `readOnly` is not an automatic Cypher analyzer that inspects each individual statement to route reads to a reader and writes to a writer. The application must declare proper transaction boundaries so all operations within a transaction share the same access mode.

## 1. Read and Write Access Modes in Neo4j

The Neo4j Java Driver has two main access modes:

- `AccessMode.READ`: the transaction is declared as read-only.
- `AccessMode.WRITE`: the transaction may perform write operations.

In a standalone single-instance Neo4j environment, both modes still describe the transaction's access intent, though there is no server cluster across which to distribute queries by role. In a Neo4j cluster with routing, the driver uses the access mode along with the routing table to pick an appropriate server.

Conceptually:

| Transaction Type | Access Mode | Execution Target in a Routing Cluster |
|---|---|---|
| Read-only transaction | `READ` | A server with a read-serving role per the routing table |
| Read–write transaction | `WRITE` | A server with a write-accepting role, typically the database primary/leader |

Specific role names and how routing tables are distributed depend on the Neo4j version and cluster topology. Applications should let the driver handle routing rather than manually picking the address of a reader or writer server.

## 2. How Does SDN Use `readOnly = true`?

When an imperative method is called through a Spring transaction proxy, the transaction manager receives the transaction definition from `@Transactional`. With `readOnly = true`, the Neo4j transaction manager opens a transaction with read access mode. SDN operations joining that transaction use the session/transaction bound to read access mode.

Example of a read-only service:

~~~java
import java.util.Optional;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonQueryService {

    private final PersonRepository people;

    public PersonQueryService(PersonRepository people) {
        this.people = people;
    }

    @Transactional(readOnly = true)
    public Optional<Person> findByPersonKey(String personKey) {
        return people.findByPersonKey(personKey);
    }
}
~~~

The transaction begins when the call passes through the proxy. SDN opens a read transaction, the repository executes the query inside that transaction, and the transaction closes when the method ends. If configured with a routing driver and the cluster has read-serving servers, `AccessMode.READ` (`READ`) allows the driver to route the transaction to a suitable read target.

Without `@Transactional(readOnly = true)`, the transaction manager receives no read-only directive from this annotation. For a default transaction, the access mode is typically write to ensure update operations can execute.

## 3. Configuring the URI for Driver Routing Support

For the driver to perform routing in a Neo4j cluster, the application must use a suitable routing URI, typically the `neo4j://` scheme or its secure counterpart. Spring Boot configuration example:

~~~yaml
spring:
  neo4j:
    uri: neo4j://neo4j-router.example.com:7687
    authentication:
      username: neo4j
      password: secret-from-environment
    database: neo4j
~~~

`neo4j://` instructs the driver to use the routing mechanism and fetch the routing table from the cluster. The initial address can be a router or cluster entry point; the driver discovers the addresses permitted to serve reads and writes.

Distinction from direct connections:

| URI Scheme | Connection Type | Significance for Read/Write Routing |
|---|---|---|
| `neo4j://` | Routing driver | Can choose read or write targets based on access mode |
| `bolt://` | Direct Bolt connection to a single endpoint | No cluster routing mechanism from the driver |
| `neo4j+s://` | Routing driver with TLS and certificate verification | Routing like `neo4j://`, with TLS security |
| `neo4j+ssc://` | Routing driver with TLS using self-signed certificates per driver config | Use only when environment security policy permits |
| `bolt+s://` | Direct Bolt connection with TLS | Direct secure connection, not a routing driver |

If `bolt://` is used to connect directly to a single server, `readOnly = true` still describes the transaction's access mode but cannot make the driver look for another read server. To achieve read/write routing across cluster members, configure a routing URI and a supporting topology.

Do not configure the application with the address of a specific reader and expect the driver to switch to a writer automatically when writing. Use the cluster's routing entry point and let the driver follow the routing table.

## 4. Read Transactions and Write Transactions at the Service Layer

A clear organizational approach is distinguishing read-only service methods from graph-mutating service methods:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonService {

    private final PersonRepository people;

    public PersonService(PersonRepository people) {
        this.people = people;
    }

    @Transactional(readOnly = true)
    public PersonView getProfile(String personKey) {
        Person person = people.findByPersonKey(personKey)
            .orElseThrow(() -> new IllegalArgumentException("Person not found"));

        return new PersonView(person.getPersonKey(), person.getName());
    }

    @Transactional
    public void rename(String personKey, String newName) {
        Person person = people.findByPersonKey(personKey)
            .orElseThrow(() -> new IllegalArgumentException("Person not found"));

        person.rename(newName);
        people.save(person);
    }
}
~~~

In this example:

- `getProfile` uses a read transaction.
- `rename` uses a default transaction with write permission.
- Repository operations called inside the method join the service's transaction.

Placing boundaries at the service ensures a use case with multiple reads and writes still uses the right transaction. For example, when updating a node along with related relationships, all operations that need to write should belong to a single write transaction so they commit or roll back together.

## 5. Access Mode Is Chosen When the Transaction Starts

The access mode is determined when the transaction is opened. Statements running inside the same transaction share that access mode. Therefore, if a transaction starts in read mode, a write statement appearing later does not automatically switch the transaction to a writer.

Unsuitable example:

~~~java
@Transactional(readOnly = true)
public void loadThenUpdate(String personKey, String newName) {
    Person person = people.findByPersonKey(personKey)
        .orElseThrow();

    person.rename(newName);
    people.save(person);
}
~~~

This method declares a read-only transaction yet calls `save`. In an SDN/driver setup using read access mode, the write operation is incompatible with the transaction and may be rejected by the server. The driver does not automatically split out the write statement to send it to a writer.

Remove `readOnly = true` if the use case performs writes:

~~~java
@Transactional
public void loadThenUpdate(String personKey, String newName) {
    Person person = people.findByPersonKey(personKey)
        .orElseThrow();

    person.rename(newName);
    people.save(person);
}
~~~

If a use case genuinely needs to read from a reader and then write on a writer, design it as separate transactions with clear boundaries and consider data consistency requirements. Do not attempt to switch access modes in the middle of an active transaction.

## 6. `readOnly` on Classes and Methods

You can place `@Transactional(readOnly = true)` at the class level to default methods to read-only:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@Transactional(readOnly = true)
public class CatalogService {

    public CatalogView findCatalog(String code) {
        // Read query.
        return loadCatalog(code);
    }

    @Transactional
    public void renameCatalog(String code, String newName) {
        // This method needs a write transaction when called independently through the proxy.
        updateCatalog(code, newName);
    }
}
~~~

A method-level annotation overrides class-level metadata for that call. However, this only allows the method to open a write transaction when it actually starts a new transaction through the proxy. If the write method is called from inside an active read transaction and propagation is `REQUIRED`, it joins the current read transaction; the inner annotation cannot change the access mode of an already open transaction.

If a step truly needs an independent transaction, `REQUIRES_NEW` can suspend the outer transaction and open a new one. Only use this approach when an independent commit is valid for the business logic; it no longer guarantees the entire use case rolls back together.

## 7. Custom Queries and Neo4jClient Must Also Follow the Transaction

`@Transactional(readOnly = true)` takes effect when queries run inside a Spring-managed transaction. Repository methods, `Neo4jTemplate`, and `Neo4jClient` configured to join SDN transactions can all use the same access mode.

Example of a custom read query using `Neo4jClient`:

~~~java
import java.util.List;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

@Repository
public class PersonReadRepository {

    private final Neo4jClient neo4jClient;

    public PersonReadRepository(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    @Transactional(readOnly = true)
    public List<String> findActiveNames() {
        return neo4jClient.query("""
                MATCH (p:Person)
                WHERE p.active = true
                RETURN p.name AS name
                ORDER BY p.name
                """)
            .fetchAs(String.class)
            .mappedBy((typeSystem, record) -> record.get("name").asString())
            .all();
    }
}
~~~

Do not manually open another `Driver` session or transaction inside this method if you want the query to use Spring's read access mode. A standalone manually created session does not automatically join the transaction bound to the current thread.

For custom-declared repository query methods, do not assume all of them automatically have a transaction just because the repository extends `Neo4jRepository`. Place the transaction at the service or declare it explicitly on methods needing a specific transaction boundary.

## 8. `readOnly` Does Not Replace Security Permissions

`readOnly = true` provides information about the transaction's access intent and serves as input for access mode/routing. Do not use it as a user authorization mechanism:

- It does not replace a read-only Neo4j database account.
- It does not replace authorization checks at the service layer.
- It does not guarantee that other access paths in the application cannot write.
- It does not prevent another application with write credentials from accessing the database.

If a component should only be allowed to read, grant it a Neo4j account or role with appropriate privileges. You can combine database privileges with `readOnly = true`: database privileges act as the protection layer, while read-only transactions help the application route and express access intent properly.

## 9. Consistency When Reading After Writing

In a Neo4j cluster, a read transaction can be routed to a read-serving server. If the application writes and immediately reads back, ensure the read operation has a causal relationship with the prior write.

The Driver and SDN provide a bookmark mechanism to maintain causal consistency across transactions when using proper configuration and the same bookmark management flow. A bookmark tells the read transaction that it must observe at least the previously confirmed changes. Do not arbitrarily create standalone sessions/drivers and bypass bookmarks if the use case needs to immediately read newly written data.

If the system has multiple instances or services accessing the graph, define how bookmarks and transaction contexts are shared according to your deployment architecture. Do not assume every read query from any reader will automatically see a recently completed write if the causal consistency flow is not preserved.

## 10. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Using `readOnly = true` for a method calling `save` | Transaction opened in read access mode may reject write operations | Annotate write methods with a write-capable transaction |
| Assuming the driver classifies each Cypher statement automatically | Write queries in a read transaction do not switch to a writer automatically | Choose the right access mode at the transaction boundary |
| Using `bolt://` while expecting cluster routing | Direct connections do not discover readers/writers | Use a routing URI `neo4j://` or corresponding secure scheme |
| Placing `readOnly = true` on a class and calling a write method from an outer read transaction | The write method joins the open transaction without changing access mode | Start write use cases with a write transaction; only use `REQUIRES_NEW` when independent commit is required |
| Treating `readOnly` as a security permission | Other access paths can still write | Use database roles and authorization |
| Manually opening a driver session inside a transactional method | Standalone session does not join the Spring transaction automatically | Use SDN-managed clients/templates or integrate transactions explicitly |
| Reading immediately after writing while bypassing bookmarks | A reader may not yet observe changes per causal requirements | Maintain bookmarks/causal consistency in the access flow |
| Assuming `readOnly` always selects a different server | Single instances or direct Bolt have no routing options | Verify URI and topology before expecting read/write splitting |

## 11. Checklist for Verifying Read–Write Routing

1. Determine whether the environment is a single Neo4j server or a cluster with routing.
2. Check the URI: use a routing scheme if you want the driver to pick read/write targets from the routing table.
3. Place `@Transactional(readOnly = true)` on read-only use cases and default transactions on use cases with writes.
4. Ensure repositories, `Neo4jTemplate`, and `Neo4jClient` share the same SDN transaction manager.
5. Verify that write methods are not called inside an existing read transaction with `REQUIRED` propagation.
6. Inspect the routing table, server roles, and driver logs in the cluster environment to confirm execution targets.
7. Test read, write, and read-after-write scenarios; verify causal consistency if required.
8. Use database privileges to enforce read/write permissions rather than relying solely on annotations.

## 12. Self-Check

1. How does `readOnly = true` affect a Neo4j transaction's access mode?
2. Why is the access mode chosen at the transaction level rather than changing per Cypher statement?
3. What is the difference between `neo4j://` and `bolt://` regarding routing?
4. What happens if a `readOnly = true` method calls `repository.save(...)`?
5. Why might a write method annotated with `@Transactional` still join the caller's read transaction?
6. Does `readOnly` replace read-only database permissions?
7. How do bookmarks help when reading from a reader after a write transaction has committed?

`readOnly` helps SDN pass the right access intent to the Neo4j transaction manager. When combined with a routing driver and a Neo4j cluster, read/write access modes allow the driver to select appropriate targets. Design transactions per use case, use routing URIs when read–write distribution is needed, and ensure write operations do not accidentally join a read-only transaction.
