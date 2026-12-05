# Distinguishing Modern Spring Data Neo4j from Neo4j-OGM-Based Generations

Spring Data Neo4j (SDN) and Neo4j-OGM both help map graph data to Java objects, but they are not the same library. In older generations of Spring Data Neo4j, Neo4j-OGM handled most of the mapping and session management work. From Spring Data Neo4j 6 onward, SDN has its own mapping layer and accesses the database through the Neo4j Java Driver. This shift directly affects annotations, data access APIs, transaction management, and how code is structured.

Understanding the boundary between the two generations helps you choose the right APIs when building new applications, while avoiding mixing OGM components into an application using modern SDN.

## 1. Distinguishing the Roles of the Two Technologies

**Spring Data Neo4j** is part of the Spring Data ecosystem. The library provides a repository model, entity mapping mechanism, Spring transaction integration, and APIs for working with Cypher. Its goal is to let Spring applications work with nodes and relationships in a way consistent with other Spring Data modules.

**Neo4j-OGM (Object Graph Mapping)** is a library that maps an object graph to a Neo4j graph. OGM provides annotations describing nodes and relationships, along with APIs such as `SessionFactory` and `Session` to open sessions, load, and save the graph. In older generations of Spring Data Neo4j, SDN relied on OGM for mapping and interacting with Neo4j.

Starting with the **Spring Data Neo4j 6.x** generation, SDN switched to using the Neo4j Java Driver and implemented its own mapping layer. Therefore, an application using modern SDN does not need Neo4j-OGM for entity mapping. OGM remains a separate library; seeing it in an older project does not mean OGM APIs continue to be the APIs of modern SDN.

## 2. Comparing the Two Generations

| Aspect | Legacy OGM-Based Spring Data Neo4j | Modern Spring Data Neo4j (6.x and Later) |
|---|---|---|
| Mapping layer | Relies on Neo4j-OGM | Mapping layer provided by SDN |
| Database connectivity | OGM manages interaction through corresponding drivers | Neo4j Java Driver |
| Entity annotations | Commonly uses `@NodeEntity` and annotations from `org.neo4j.ogm.annotation` | Uses `@Node`, `@Relationship`, `@Property` from `org.springframework.data.neo4j.core.schema` |
| Data access APIs | OGM `SessionFactory`, `Session`; SDN could provide repositories at the Spring layer | `Neo4jRepository`, `Neo4jTemplate`, `Neo4jClient` |
| Querying | OGM sessions and query mechanisms integrated in the corresponding SDN generation | Derived queries, `@Query` with Cypher, or `Neo4jClient` |
| Transactions | Tied to legacy session lifecycle and OGM integration | Integrates Spring transactions with the Neo4j Java Driver via SDN's transaction manager |
| Annotation package | `org.neo4j.ogm.annotation` | `org.springframework.data.neo4j.core.schema` |

Annotation names can look identical across the two ecosystems, such as `@Id` or `@Relationship`, yet their packages and execution mechanisms can differ. When reading or migrating source code, inspect the actual imports rather than just looking at annotation names.

## 3. Data Access Model in Modern SDN

In an application using modern SDN, components are typically organized along the following flow:

```mermaid
flowchart TD
    A[Spring application service] --> B[Repository or Neo4jTemplate]
    A --> C[Neo4jClient when direct Cypher is needed]
    B --> D[Spring Data Neo4j mapping]
    C --> E[Neo4j Java Driver]
    D --> E
    E --> F[(Neo4j Database)]
```

The components have distinct roles:

- `Neo4jRepository` provides CRUD operations and queries by method name convention or `@Query`.
- `Neo4jTemplate` provides a template-level entity operations API, useful when finer-grained control over reading and writing workflows is needed beyond repositories.
- `Neo4jClient` executes Cypher and maps returned values. It is an appropriate choice when query results are aggregated data, scalars, or custom projections.
- The Neo4j Java Driver manages connections and executes transactions at the communication layer with the Neo4j server.

You can use repositories for ordinary domain operations, and then use `@Query` or `Neo4jClient` for specialized graph queries. There is no need to create an OGM `Session` to use these APIs.

## 4. Entity and Repository Example in Modern SDN

The entity below describes a `Person` node with a directed `KNOWS` relationship to other `Person` nodes:

```java
import java.util.HashSet;
import java.util.Set;

import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Property;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    @Property("full_name")
    private String name;

    @Relationship(type = "KNOWS", direction = Relationship.Direction.OUTGOING)
    private Set<Person> friends = new HashSet<>();

    protected Person() {
    }

    public Person(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public Set<Person> getFriends() {
        return friends;
    }
}
```

The annotations in the example belong to Spring Data Neo4j's schema package:

- `@Node("Person")` specifies the node's label.
- `@Id` marks the entity's identifier property; `@GeneratedValue` instructs SDN to generate identifier values via the configured mechanism.
- `@Property("full_name")` maps the Java property `name` to the `full_name` property in Neo4j.
- `@Relationship` describes the type and direction of the relationship. `OUTGOING` means the relationship goes from the current `Person` node to the nodes in `friends`.

A repository can be declared as follows:

```java
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;

public interface PersonRepository extends Neo4jRepository<Person, Long> {

    List<Person> findByName(String name);

    @Query("""
        MATCH (p:Person)-[:KNOWS]->(friend:Person)
        WHERE p.full_name = $name
        RETURN friend
        """)
    List<Person> findFriendsByName(String name);
}
```

The `findByName` method illustrates querying by a Java property on the entity. The `findFriendsByName` method uses explicit Cypher to express the graph relationship. The `RETURN friend` result returns nodes to be mapped into `Person`. When writing custom queries, ensure the returned data structure matches the declared return type; if returning only a few columns, use a projection or matching data type rather than asking SDN to construct a full entity.

## 5. Direct Cypher Queries with Neo4jClient

When you need to retrieve a simple value or aggregated result, `Neo4jClient` helps avoid having to map the entire result into entities. The following example fetches the names of people a person knows:

```java
import java.util.List;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

@Repository
public class PersonQueryRepository {

    private final Neo4jClient neo4jClient;

    public PersonQueryRepository(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public List<String> findFriendNames(String name) {
        return neo4jClient.query("""
                MATCH (p:Person)-[:KNOWS]->(friend:Person)
                WHERE p.full_name = $name
                RETURN friend.full_name AS friendName
                """)
            .bind(name).to("name")
            .fetchAs(String.class)
            .mappedBy((typeSystem, record) -> record.get("friendName").asString())
            .all();
    }
}
```

The `name` parameter is bound to `$name`, preventing input data from being concatenated directly into the Cypher string. `fetchAs(String.class)` declares the result type, while `mappedBy` converts each record into a string. For queries returning multiple columns, you can map each record to an appropriate DTO or projection type.

## 6. OGM-Style Code in Legacy Projects

An entity using Neo4j-OGM typically looks like this (this is an example for recognizing legacy code, not how to declare entities for modern SDN):

```java
import java.util.Set;

import org.neo4j.ogm.annotation.GeneratedValue;
import org.neo4j.ogm.annotation.Id;
import org.neo4j.ogm.annotation.NodeEntity;
import org.neo4j.ogm.annotation.Relationship;

@NodeEntity
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    @Relationship(type = "KNOWS", direction = Relationship.Direction.OUTGOING)
    private Set<Person> friends;
}
```

This code uses annotations from `org.neo4j.ogm.annotation`, notably `@NodeEntity`. In the data access layer, OGM applications typically work with `SessionFactory` and `Session`, such as opening a session and calling `load` or `save`. That is OGM's API model. In modern SDN, you use Spring Data Neo4j's repositories, templates, or clients instead of passing an OGM `Session` into services.

Do not merely swap `@NodeEntity` to `@Node` and consider the upgrade complete. You must migrate connection setup, queries, entity persistence, and transaction management over to modern SDN APIs as well.

## 7. Transactions in Modern SDN

Modern SDN integrates with Spring's transaction mechanism. When a business operation requires multiple Neo4j operations to succeed together or roll back together, place the transaction boundary at the service layer using `@Transactional` and ensure the application uses the appropriate Neo4j transaction manager. SDN provides transaction managers for both imperative and reactive programming models; the choice must match the APIs the application uses.

Example of a business boundary:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonService {

    private final PersonRepository personRepository;

    public PersonService(PersonRepository personRepository) {
        this.personRepository = personRepository;
    }

    @Transactional
    public Person createPerson(String name) {
        return personRepository.save(new Person(name));
    }
}
```

This example illustrates where to place a transaction for a data write operation. In real applications, check the driver configuration, transaction manager, and synchronous or reactive programming model to ensure all operations in the business flow participate in the intended transaction.

## 8. Checklist When Migrating from OGM to SDN

When upgrading an application that uses an OGM-based SDN generation, review the following areas in sequence:

1. **Dependencies and imports:** identify where OGM dependencies are still used directly. Switch entity annotations to `org.springframework.data.neo4j.core.schema` and remove OGM imports once no components require them.
2. **Entity model:** verify node labels, property names, relationship directions, data types, and classes holding relationship properties. Ensure the Java model accurately reflects the graph structure to persist.
3. **Identifiers:** review how IDs are generated and stored. Do not build long-term business identifiers on Neo4j internal IDs; if stable identifiers outside the system are needed, consider application-managed IDs such as UUIDs.
4. **Read and write APIs:** replace `Session.load` or `Session.save` calls with repositories, `Neo4jTemplate`, `Neo4jClient`, or the driver at the appropriate layer. Choose the API by goal: entities, template operations, or custom Cypher results.
5. **Queries:** re-verify Cypher and returned record shapes. Queries returning nodes, relationships, paths, or aggregated columns have different mapping requirements.
6. **Transactions:** move transaction configuration and boundaries to SDN's Spring integration mechanism. Verify rollback behavior when a step in the business flow fails.
7. **Graph testing:** verify saving and reading back nodes and relationships, relationship directions, mapped properties, custom query results, and transaction behavior.
8. **Performance:** use `EXPLAIN` or `PROFILE` in Neo4j to inspect execution plans, and verify indexes and constraints for frequently searched properties.

Do not perform an upgrade by replacing dependencies first and mechanically fixing compilation errors. Changes in mapping and querying can leave the application compiling and running while returning an incomplete graph or data differing from expectations. Verify read/write behavior against a representative dataset.

## 9. Which Approach Should You Choose?

- For **new Spring applications**, start with modern Spring Data Neo4j and the Neo4j Java Driver. Use repositories for standard entity operations, `@Query` for domain queries needing Cypher, and `Neo4jClient` for custom results.
- For **legacy applications using SDN and OGM**, first identify the exact version and which OGM APIs are being called. Plan migrating mapping, queries, and transactions as a tested architectural change.
- For **applications using standalone OGM**, continue with OGM only when it is an intentional choice compatible with the project's platform. Do not pull OGM into a project simply because an old example uses `SessionFactory` or `@NodeEntity`.

## 10. Self-Check

1. Why does an entity with `@NodeEntity` and imports from `org.neo4j.ogm.annotation` usually indicate the project uses the OGM model?
2. Since Spring Data Neo4j 6.x, which component handles connecting to and executing queries against Neo4j?
3. When you need to return a list of names instead of entities, why might `Neo4jClient` be a better fit than a repository?
4. When migrating from OGM, why do you need to re-verify both relationship mapping and transaction boundaries?

If you can answer these questions, you have grasped the core architectural difference: OGM used to serve as the mapping foundation for older SDN generations, whereas modern SDN owns its own mapping layer and works directly over the Neo4j Java Driver.
