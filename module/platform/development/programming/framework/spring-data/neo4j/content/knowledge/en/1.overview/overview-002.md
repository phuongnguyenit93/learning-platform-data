# Roles of Neo4j, Neo4j Java Driver, Spring Data, and Spring Boot

When building a Java application that stores graph data, we commonly encounter four components: **Neo4j**, **Neo4j Java Driver**, **Spring Data Neo4j**, and **Spring Boot**. They work together, yet each handles distinct responsibilities. Understanding these boundaries helps you choose the right API, organize maintainable code, and maintain solid control over queries, data mapping, and transactions.

This lesson places all four components within a single architecture, explains how data flows across layers, and illustrates how a Spring Boot application accesses a Neo4j graph.

## 1. Neo4j: Where Graph Data Is Stored and Processed

**Neo4j is a graph database management system.** It stores data using the property graph model, consisting of three main concepts:

- **Node:** represents an entity, such as `Person`, `Movie`, or `Company`.
- **Relationship:** connects nodes, has a type and a direction, such as `ACTED_IN`, `WORKS_FOR`, or `KNOWS`.
- **Property:** key-value pairs attached to a node or relationship, such as `name`, `released`, or `since`.

For example, a person acting in a movie can be represented as follows:

```text
(Person {name: "Lan"})-[:ACTED_IN {role: "Mai"}]->(Movie {title: "Summer"})
```

This model directly expresses both entities and the links between them. When querying multi-hop connections, the application can traverse relationships instead of manually joining multiple tables using foreign keys.

Neo4j provides the **Cypher** query language to create, read, update, and delete data. For example:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WHERE p.name = $name
RETURN m.title AS title
```

The query above finds `Movie` nodes connected from a `Person` node via an `ACTED_IN` relationship. `$name` is a parameter passed separately from the query string.

Neo4j is responsible for storing the graph, executing Cypher, managing indexes and constraints, and guaranteeing transactions on the database side. It has no built-in knowledge of what Java classes in the application mean. Converting between the graph model and Java objects belongs to application-side libraries such as Neo4j Java Driver and Spring Data Neo4j.

## 2. Neo4j Java Driver: Connecting from Java to Neo4j

**Neo4j Java Driver is the official Java library for applications to communicate with a Neo4j server.** The Driver uses the Bolt protocol, manages connections, and provides APIs to send Cypher, pass parameters, receive results, and work with transactions.

The Driver provides key objects:

- `Driver` represents the connection configuration and connection pool. In a typical application, create one shared Driver for the lifetime of the application.
- `Session` is the working context with the database. Create a session for a unit of work and close it when done; do not share a single session concurrently across multiple threads.
- `Transaction` allows grouping multiple statements into a single commit or rollback unit. The Driver also supports convenient ways to execute transactions, such as managed transactions and auto-commit transactions.
- `Record`, `Value`, and `Result` represent returned data. When using the Driver directly, developers manually read values and convert them into application data types.

Example of querying directly with the Driver:

```java
try (Session session = driver.session()) {
    var result = session.run(
        "MATCH (p:Person {name: $name}) RETURN p.name AS name",
        Map.of("name", personName)
    );

    List<String> names = result.list(
        record -> record.get("name").asString()
    );
}
```

In this example, `driver` is a configured `org.neo4j.driver.Driver` instance. The session is closed automatically via `try-with-resources`; the `personName` parameter is passed separately to avoid concatenating user input directly into the Cypher string.

The Driver focuses on low-level communication and results. It does not provide Spring Data's repository model, does not automatically turn nodes into Java entities via `@Node` annotations, and does not enforce application business conventions. If using the Driver directly, the development team must organize result mapping, manage transaction boundaries, and handle resource lifecycles themselves.

## 3. Spring Data Neo4j: Mapping the Graph to a Java Model

**Spring Data Neo4j (SDN) is the Spring Data integration layer for Neo4j.** SDN builds on top of the Neo4j Java Driver and adds Object Graph Mapping (OGM), repositories, derived query methods, and Spring-style data access APIs.

SDN lets the application work with domain classes instead of manually converting each `Record` into an object. Some commonly used annotations:

| Annotation | Role |
|---|---|
| `@Node` | Marks a Java class mapped to a node; can specify node labels. |
| `@Id` | Declares the identifier property of the entity. |
| `@GeneratedValue` | Requests a configured identifier generation mechanism for the entity. |
| `@Relationship` | Declares a relationship between nodes, including relationship type and direction. |
| `@RelationshipProperties` | Marks a class describing properties located on a relationship. |
| `@TargetNode` | Specifies the target node inside a relationship properties class. |

Example modeling people and movies:

```java
@Node("Person")
public class Person {
    @Id
    @GeneratedValue
    private Long id;

    private String name;

    @Relationship(type = "ACTED_IN", direction = Relationship.Direction.OUTGOING)
    private List<Movie> movies = new ArrayList<>();
}

@Node("Movie")
public class Movie {
    @Id
    @GeneratedValue
    private Long id;

    private String title;
}
```

Here, `Person` and `Movie` correspond to two node types. The `movies` field describes outgoing `ACTED_IN` relationships from the `Person` node. When a relationship model has its own properties, such as a role or start date, `@RelationshipProperties` combined with `@TargetNode` can be used to represent data on the relationship itself.

### Repositories and Cypher Queries

SDN provides repositories to perform common operations. For example:

```java
public interface PersonRepository extends Neo4jRepository<Person, Long> {
    List<Person> findByName(String name);

    @Query("""
        MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
        WHERE p.name = $name
        RETURN m
        """)
    List<Movie> findMoviesForPerson(@Param("name") String name);
}
```

`Neo4jRepository<Person, Long>` provides operations such as saving, finding by ID, listing, and deleting entities. The `findByName` method illustrates query derivation: SDN derives the query from the method name and entity properties. For queries that need to explicitly express the graph structure, `@Query` allows writing Cypher directly and mapping results to the appropriate return type.

In addition to repositories, SDN provides:

- **`Neo4jTemplate`:** an API for working with entities with finer control, useful when you need save, read, or delete operations that repositories do not express conveniently.
- **`Neo4jClient`:** an API for working directly with Cypher and record-shaped results, useful for custom queries, projections, or results that do not correspond to a full entity.

You can choose the appropriate level of abstraction for each case: repositories for common domain operations, `@Query` for Cypher queries attached to a repository, and `Neo4jTemplate` or `Neo4jClient` for more flexible data access flows.

## 4. Spring Boot: Configuring and Bootstrapping Components

**Spring Boot helps create and configure Spring applications with minimal manual setup.** When adding the `spring-boot-starter-data-neo4j` starter, Boot can auto-configure the necessary connection and integration components based on dependencies, application configuration, and existing beans.

The starter is typically declared in Maven as follows:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-neo4j</artifactId>
</dependency>
```

This declaration brings Spring Data Neo4j and its required dependencies—including a Neo4j Java Driver version compatible with Spring Boot's managed dependency versions—into the application. When using Spring Boot dependency management, you normally do not need to manually specify individual versions for libraries in this group.

Connection details can be placed in `application.properties`:

```properties
spring.neo4j.uri=bolt://localhost:7687
spring.neo4j.authentication.username=neo4j
spring.neo4j.authentication.password=${NEO4J_PASSWORD}
```

In this example, the URI points to a Neo4j server reachable from the application. The password is read from an environment variable to avoid putting secrets in source code. Actual deployment environments must configure URIs, authentication mechanisms, and connection security appropriate for the infrastructure.

At startup, Spring Boot can use this configuration to create and manage the `Driver` lifecycle, set up Spring Data Neo4j integration, discover repositories, and provide the corresponding transaction manager. The application can therefore inject `PersonRepository` or APIs like `Neo4jClient` into services without manually creating and closing a Driver on every request.

Spring Boot does not replace Neo4j, does not execute Cypher on behalf of the database, and does not replace SDN's mapping role. Boot's role is to wire components together in the application and manage configuration and bean lifecycles according to the Spring ecosystem.

## 5. How Do the Four Components Work Together?

The overall architecture can be visualized as follows:

```mermaid
flowchart TB
    A[Controller / API] --> B[Service - business logic]
    B --> C[Spring Data Neo4j\nRepository / Template / Client]
    C --> D[Neo4j Java Driver]
    D -->|Bolt + Cypher| E[Neo4j Database]
    F[Spring Boot\nAuto-configuration / Bean lifecycle] -. configures and manages .-> C
    F -. configures and manages .-> D
```

A data read flow typically unfolds in the following steps:

1. The controller receives a request from the API caller and passes the necessary data to the service.
2. The service enforces business rules, then calls a repository, template, or client.
3. Spring Data Neo4j builds or executes the appropriate query, using entity metadata to map data when needed.
4. The Neo4j Java Driver sends the Cypher query and parameters to Neo4j over a Bolt connection.
5. Neo4j executes the query against the graph and returns the results to the Driver.
6. The Driver passes the results to SDN; SDN maps them into entities or projections according to the API used.
7. The service processes the results and returns data to the controller.

Spring Boot participates throughout via configuration and bean management. It provides the infrastructure for the service to use these components, rather than becoming a separate query step in the data flow.

## 6. Transactions in a Spring Application

Neo4j supports transactions on the database side; the Driver provides APIs to run transactions; Spring Data Neo4j integrates those transactions with Spring's transaction management mechanism. In a synchronous Spring Boot application, services typically define business boundaries with `@Transactional`:

```java
@Service
public class PersonService {
    private final PersonRepository personRepository;

    public PersonService(PersonRepository personRepository) {
        this.personRepository = personRepository;
    }

    @Transactional
    public Person savePerson(Person person) {
        return personRepository.save(person);
    }
}
```

When the method is invoked through a Spring transaction proxy, the Neo4j transaction manager participates in managing data operations within the scope of that method. If the method completes normally, the transaction is committed; if an exception marks the transaction for rollback according to Spring rules, changes within the transaction are rolled back.

Transaction boundaries should be placed around a meaningful unit of business work. When multiple repositories participate in a single operation, calling them within the same `@Transactional` scope keeps their changes in the same transaction. For operations using the Driver directly, understand how sessions and transactions integrate with the transaction manager; opening an independent transaction yourself can put that operation outside the Spring-managed transaction.

Applications using reactive APIs must choose the corresponding reactive repositories and reactive transaction managers, while keeping the reactive processing flow consistent end-to-end. Do not arbitrarily mix synchronous transactions with reactive flows.

## 7. Which API Should You Choose for Each Need?

| Need | Suitable Component or API | Reason |
|---|---|---|
| Save and find entities using standard conventions | `Neo4jRepository` | Built-in CRUD and query derivation. |
| Write specific graph queries | `@Query` with Cypher | Explicit control over patterns, relationships, parameters, and results. |
| Operate on entities outside repository methods | `Neo4jTemplate` | Provides a more flexible entity-oriented API. |
| Run custom Cypher and map projections | `Neo4jClient` | Works closer to query results while staying integrated with Spring. |
| Use Driver features directly or control sessions in detail | Neo4j Java Driver | Lower-level access to connections, sessions, and transaction APIs. |
| Application configuration, dependency injection, and bean lifecycle | Spring Boot / Spring Framework | Auto-configures and wires components in the application. |

Start with repositories for standard operations. When a query needs to be expressed in Cypher, use `@Query`. If custom results or flexible operations are needed, consider `Neo4jClient` or `Neo4jTemplate`. Only use the Driver directly when low-level control is truly required; in that case, actively manage sessions, results, errors, and transactions.

## 8. Design Considerations

- **Design the graph around domain relationships.** Choose meaningful labels, relationship types, relationship directions, and properties. Avoid turning every connection into a string property that is hard to query.
- **Use parameters for Cypher.** Pass values via `$parameter`; do not concatenate user input strings into queries. This makes queries safer and enables query plan reuse.
- **Create appropriate indexes and constraints.** Queries filtering or looking up nodes by property often need indexes; constraints help protect data uniqueness or validity according to designed rules.
- **Inspect execution plans.** Use `EXPLAIN` to view the plan without running the query and `PROFILE` to measure actual execution. Avoid unbounded path traversals or loading an overly large graph when only a portion of the data is needed.
- **Pay attention to the scope of loaded entities.** One entity may link to many other nodes. Design queries and return types to match the exact data the service needs, avoiding unnecessary loading of the entire relationship network.
- **Distinguish internal identifiers from business identifiers.** Database-generated ID values can be useful internally, but internal IDs should not be assumed to be stable identifiers for public exposure. If durable IDs are needed for APIs or external integrations, consider UUIDs or application-managed business codes with appropriate constraints.
- **Manage connection configuration securely.** Never commit passwords to the repository. Separate configurations by environment and use appropriate authentication, access control, and connection protection when deploying.

## 9. Quick Comparison of Roles

| Component | Question It Answers | Primary Responsibility |
|---|---|---|
| Neo4j | Where is graph data stored and queried? | Stores nodes, relationships, properties; executes Cypher and transactions. |
| Neo4j Java Driver | How does Java communicate with Neo4j? | Bolt connections, sessions, sending queries, receiving records, and Driver-level transaction management. |
| Spring Data Neo4j | How are Java objects mapped and data accessed? | OGM, repositories, query derivation, custom Cypher, and Spring data access APIs. |
| Spring Boot | How are Spring components configured and started? | Auto-configuration, dependency management, dependency injection, and bean lifecycle. |

When coordinated properly, Neo4j focuses on storing and querying the graph; the Driver handles communication; Spring Data Neo4j maps the Java model and provides data access APIs; and Spring Boot configures, initializes, and manages the components so the application operates cohesively. This forms the foundation for learning how to model node entities, relationships, repositories, Cypher, transactions, and query optimization in Spring Data Neo4j.
