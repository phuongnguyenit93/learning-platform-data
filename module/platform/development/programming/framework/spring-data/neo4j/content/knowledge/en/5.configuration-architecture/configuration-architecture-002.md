# The Component Chain: repository → template → client → driver

Spring Data Neo4j (SDN) organizes graph data access across multiple API layers. At the application layer, you typically call a repository to work with entities. The repository delegates to `Neo4jTemplate` operations; the template coordinates entity mapping with `Neo4jClient`; the client sends statements and parameters down to the Neo4j Java Driver; and the driver manages connections and communicates with the Neo4j server.

Understanding the role of each layer helps you pick the right data access entry point: repositories for standard business logic, the template when you need finer control over entity operations, the client when you need custom Cypher and result shapes, or the driver when you need low-level APIs. Together these layers form an abstraction chain; an application can enter at the layer that fits its needs rather than always stepping through every API in sequence.

## 1. Architectural Overview

```mermaid
flowchart TD
    A[Service / use case] --> B[Neo4jRepository]
    B --> C[Neo4jTemplate / Neo4jOperations]
    C --> D[Mapping metadata and converters]
    C --> E[Neo4jClient]
    E --> F[Neo4j Java Driver]
    F --> G[(Neo4j Database)]
    H[Service needing custom Cypher] --> C
    I[Service needing low-level access] --> E
    J[Specialized integration component] --> F
```

In the repository flow, the template handles entity-model operations and uses mapping metadata to convert data. `Neo4jClient` provides a driver-backed query API, while the driver handles communication with the server. The diagram shows the core responsibility layers; depending on the entry point, a use case can use the template or client directly and bypass the repository layer.

| Component | Primary Responsibility | When to Use |
|---|---|---|
| `Neo4jRepository` | CRUD, supported pagination/sorting APIs, derived queries, and declarative `@Query` methods | Business logic operating on entities via the repository pattern |
| `Neo4jTemplate` | Template-based entity operations, coordinating SDN metadata and mapping | When you need more flexible save, read, delete, or entity operations than a repository provides |
| `Neo4jClient` | Sends Cypher, binds parameters, and maps records or return values | Custom queries, aggregations, scalars, projections, or non-full-entity results |
| Neo4j Java Driver | Manages connections, sessions, driver-level transactions, and command transport to the server | Low-level integration or cases requiring specialized driver APIs |

## 2. Repository: The Familiar Data-Layer Entry Point

A repository is a domain-oriented API. You declare an interface extending `Neo4jRepository` with the entity type and identifier type. SDN provides the implementation to perform the data operations.

```java
import java.util.List;
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    Optional<Person> findByEmail(String email);

    List<Person> findByActiveTrue();

    @Query("""
        MATCH (p:Person)-[:KNOWS]->(friend:Person)
        WHERE p.email = $email
        RETURN friend
        """)
    List<Person> findFriendsByEmail(@Param("email") String email);
}
```

`findByEmail` and `findByActiveTrue` are derived queries: SDN interprets the method names against entity metadata to generate the queries. `findFriendsByEmail` uses explicit Cypher because the business rule requires traversing the `KNOWS` relationship. In both cases, the return type is `Person`, so SDN can map the returned nodes into entities.

Repositories fit well when the data API can be expressed through entity operations and domain queries. Keep repositories focused by grouping methods related to a single aggregate or entity in the same interface. Services should call repositories to carry out use cases, rather than letting controllers construct Cypher themselves.

## 3. Template: More Flexible Entity Operations

`Neo4jTemplate` implements the `Neo4jOperations` API and provides entity-level operations. It is useful when a use case needs fine-grained control over finding, saving, or deleting entities that does not fit cleanly into a specific repository method.

```java
import java.util.Optional;

import org.springframework.data.neo4j.core.Neo4jTemplate;
import org.springframework.stereotype.Service;

@Service
public class PersonLookupService {

    private final Neo4jTemplate neo4jTemplate;

    public PersonLookupService(Neo4jTemplate neo4jTemplate) {
        this.neo4jTemplate = neo4jTemplate;
    }

    public Optional<Person> findPerson(String id) {
        return neo4jTemplate.findById(id, Person.class);
    }
}
```

In this example, `findById` takes an identifier and the target entity type. The template uses `Person` mapping metadata to read the node and convert the data into a Java object. As a result, the service does not have to manually read each field from a Cypher record.

The template also provides operations for saving and deleting entities. When you need to create or update an entity, you can call `save` on the template; when you need to delete, choose the deletion API matching your goal and SDN version. For straightforward CRUD operations, repositories usually express intent more clearly; the template shines when composing multiple entity operations or needing finer-grained control.

## 4. Client: Working Directly with Cypher and Records

`Neo4jClient` is a lower-level query API than the template. The client lets you write Cypher, bind parameters, and control how each record is mapped. It is the right choice when results are aggregations or projections that do not map to a full entity.

Example fetching friend names and friend counts per person:

```java
import java.util.List;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

record FriendCount(String name, long count) {
}

@Repository
public class PersonAnalyticsRepository {

    private final Neo4jClient neo4jClient;

    public PersonAnalyticsRepository(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public List<FriendCount> countFriendsByPerson() {
        return neo4jClient.query("""
                MATCH (p:Person)-[:KNOWS]->(friend:Person)
                RETURN p.name AS name, count(friend) AS friendCount
                ORDER BY friendCount DESC
                """)
            .fetchAs(FriendCount.class)
            .mappedBy((typeSystem, record) -> new FriendCount(
                record.get("name").asString(),
                record.get("friendCount").asLong()))
            .all();
    }
}
```

The query returns two aggregated columns rather than a `Person` node. `mappedBy` converts each record into a `FriendCount` DTO. If a query accepts input data, bind parameters instead of concatenating strings:

```java
return neo4jClient.query("""
        MATCH (p:Person)-[:KNOWS]->(friend:Person)
        WHERE p.email = $email
        RETURN friend.name AS friendName
        """)
    .bind(email).to("email")
    .fetchAs(String.class)
    .mappedBy((typeSystem, record) -> record.get("friendName").asString())
    .all();
```

Binding parameters separates input values from the Cypher statement, preventing errors when values contain special characters and reducing the risk of unintended syntax injection. The parameter name in `.to("email")` must match `$email` in the Cypher query.

## 5. Driver: The Communication Layer with Neo4j

The Neo4j Java Driver is the official library for Java applications to communicate with a Neo4j server. In a Spring Boot application using SDN, connection configuration is typically auto-configured from properties such as URI, username, and password; SDN uses that driver for data operations.

The driver exposes several key concepts:

- `Driver`: the object managing connections and shared resources; typically created once and reused across the application.
- `Session`: the driver-side unit of work for running statements and managing transactions. This `Session` is not the Neo4j-OGM `Session`.
- `Transaction`: a group of statements that must obey atomicity; either all commit together or all roll back on failure.
- `Result`, `Record`, and `Value`: represent query results, individual records, and individual values within a record.

Example illustrating direct interaction with the driver:

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;

public class Neo4jHealthCheck {

    private final Driver driver;

    public Neo4jHealthCheck(Driver driver) {
        this.driver = driver;
    }

    public long countPeople() {
        try (Session session = driver.session()) {
            return session.run("MATCH (p:Person) RETURN count(p) AS total")
                .single()
                .get("total")
                .asLong();
        }
    }
}
```

This snippet illustrates how to open and close a driver session. In application code, keep the `Driver` shared across the application lifecycle, while closing each session after its unit of work. Do not store a driver session as a shared field across requests or threads. When using the driver directly for writes, you must explicitly choose the appropriate transaction API and map results yourself; SDN's entity mapping utilities and transaction integration do not automatically apply to self-managed driver calls.

## 6. A Use Case Flowing Through the Component Chain

Suppose a business operation needs to find a person by email, add a friend, and return the updated entity. If the entity model defines a `KNOWS` relationship, the service can call the repository inside a Spring transaction:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class FriendshipService {

    private final PersonRepository personRepository;

    public FriendshipService(PersonRepository personRepository) {
        this.personRepository = personRepository;
    }

    @Transactional
    public Person addFriend(String ownerEmail, Person friend) {
        Person owner = personRepository.findByEmail(ownerEmail)
            .orElseThrow(() -> new IllegalArgumentException("Person not found"));

        owner.getFriends().add(friend);
        return personRepository.save(owner);
    }
}
```

At an architectural level, the flow can be understood as follows:

1. The service starts the use case and establishes the transaction boundary with `@Transactional`.
2. `PersonRepository` receives the requests to find and save the entity.
3. The repository implementation invokes SDN operations at the template/operations layer.
4. The template coordinates entity mapping and executes queries through the client.
5. The client sends Cypher and parameters down to the Neo4j Java Driver.
6. The driver communicates with Neo4j; results flow back up through the layers to return the entity.

This example assumes the `Person` entity already has a `friends` relationship collection mapped with `@Relationship` and an appropriate accessor. In a real system, clearly define the owning side of updates, relationship direction, and how entities are saved according to the graph model. A direct Cypher query adding the relationship may be more appropriate if the operation only needs to update an edge without loading the entire entity graph.

## 7. Transactions Across the Layers

A transaction defines a business boundary and is typically placed on the service layer. With imperative APIs, `@Transactional` combined with SDN's Neo4j transaction manager lets SDN operations participate in the same Spring transaction. Both template and client calls executed within that boundary operate on the managed transaction accordingly.

Key principles to remember:

- Place transactions around business operations that require atomicity, rather than opening separate transactions for each small statement.
- Do not assume a driver call that opens its own session outside a Spring transaction will automatically join an active transaction. Use the proper integration mechanism or manage the driver transaction explicitly.
- Do not mix imperative and reactive transactions. For reactive flows, use the reactive APIs and corresponding transaction manager, keeping the publisher chain intact so the transaction context propagates properly.
- Test both success paths and failure scenarios where a step fails to verify rollback behavior.

For example, if a use case creates a node and then creates a relationship, and the second step fails, a proper transaction must revert the database to its state before the use case. If each operation commits independently, the graph can end up with orphaned nodes or partially written data.

## 8. Choosing the Right API Layer

| Need | API Layer to Start With | Reason |
|---|---|---|
| Save, find, delete entities by ID or property | Repository | Concise, domain-oriented API |
| Query entities with custom Cypher | Repository with `@Query` | Keeps the query inside the repository contract while still returning mapped entities |
| Compose multiple entity operations or need flexible entity APIs | `Neo4jTemplate` | Works directly with entities and mapping metadata |
| Return aggregations, scalars, or custom DTOs | `Neo4jClient` | Full control over record mapping without constructing full entities |
| Use driver-specific features or integrate outside SDN | Neo4j Java Driver | Access to the low-level communication API |

Do not drop down to the driver simply because you want to write Cypher directly. Repositories, the template, and the client already provide appropriate abstraction levels for most Spring applications. Using the driver directly means taking on more responsibility for sessions, transactions, type conversion, and result handling.

## 9. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Letting controllers call the driver and write Cypher | Query logic and connection details leak into the presentation layer | Move queries into repositories or dedicated data-access classes |
| Using repositories for every aggregated result | Awkward to express non-entity results; unnecessary mapping | Use `Neo4jClient` and DTO projections |
| Using the client and manually mapping complex entities everywhere | Repeated mapping code and easy to miss relationships | Use repositories or the template when you need the entity graph |
| Using the driver directly while expecting Spring transactions to manage it automatically | Statements may execute outside the intended transaction | Use transaction-integrated APIs or manage driver transactions explicitly |
| Keeping a driver `Session` as a shared instance | Violates session lifecycle and thread-safety guarantees | Create sessions per unit of work and close them after use |
| Confusing driver `Session` with OGM `Session` | Wrong API usage and wrong mapping expectations | Check package imports and the architecture version in use |

## 10. Self-Check

1. Why is `Neo4jRepository` well suited for entity CRUD and derived queries?
2. What does `Neo4jTemplate` add compared to a repository?
3. When a query returns `count(friend)` or an aggregated DTO, why is `Neo4jClient` usually a better fit?
4. What is the Neo4j Java Driver responsible for in the data access chain?
5. Why must a driver `Session` be closed after use and never kept as a shared object?
6. What can happen if a direct driver statement does not participate in the use case's Spring transaction?

Once you distinguish the four layers—repository, template, client, and driver—you can choose the right abstraction level for each operation. Your application keeps a clean entity model at the business layer, leverages Cypher whenever needed, and drops down to the driver directly only when lower-level control is genuinely required.
