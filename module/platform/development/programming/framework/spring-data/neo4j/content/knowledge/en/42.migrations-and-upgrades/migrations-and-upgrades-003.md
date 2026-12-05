# Migrating Annotations, Sessions, and Depth APIs from OGM-Based Systems

This lesson belongs to the **Migrations and Upgrades** chapter of the **SPRING_DATA_NEO4J** module. Many legacy applications used Spring Data Neo4j combined with Neo4j-OGM (commonly called SDN+OGM) to map nodes and relationships to Java objects. When migrating to the modern generation of Spring Data Neo4j (SDN 6 and later), the Neo4j-OGM layer is removed. SDN uses the Spring Data Mapping Context and the Neo4j Java Driver directly.

This is a shift in the data access model, not merely a package rename. Annotations, session management, identity maps, transactions, queries, and how the number of loaded relationships is bounded all differ. If you only change imports while keeping `Session.load(..., depth)` or `@Depth` usage intact, the application will no longer compile or may read/write a different graph than expected.

This lesson focuses on the migration path from SDN+OGM 5.x/Neo4j-OGM 3.x to SDN 6+ and how to apply that mindset to current SDN versions. Always check the compatibility matrix across Spring Boot, Spring Framework, Spring Data Neo4j, Neo4j Java Driver, and the Neo4j server version before selecting a target version.

## 1. Understanding the Boundary Between SDN+OGM and Modern SDN

In the legacy architecture, Neo4j-OGM was primarily responsible for object-graph mapping. `SessionFactory` created `org.neo4j.ogm.session.Session` instances; the session tracked loaded entities, kept a working-scope cache, and detected changes to generate Cypher when `save()` was called.

In modern SDN, Neo4j-OGM is no longer the mapping backend and is not used by SDN. SDN uses the Spring Data Mapping Context to read entity metadata and perform mapping. The Neo4j Java Driver handles Bolt communication with the server. SDN provides access layers integrated with Spring:

~~~text
SDN + Neo4j-OGM

Repository / Neo4jTemplate
          |
          v
     SessionFactory
          |
          v
    OGM Session
  (identity map, dirty tracking,
   load/save depth, transaction)
          |
          v
      OGM Driver
          |
          v
       Neo4j


Modern Spring Data Neo4j

Repository
    |
    v
Neo4jTemplate --------> Neo4jClient
                              |
                              v
                       Neo4j Java Driver
                              |
                              v
                            Neo4j

Spring Mapping Context maps entities
Neo4jTransactionManager integrates transactions
~~~

Key corresponding components to understand:

| Legacy Concept | Modern SDN Component | Role |
|---|---|---|
| Neo4j-OGM mapping metadata | Spring Data Mapping Context | Reads annotations and builds entity metadata |
| `SessionFactory` | `Driver` configured by Spring Boot with SDN infrastructure | Manages Bolt connections; no longer creates OGM sessions |
| `org.neo4j.ogm.session.Session` | Repository, `Neo4jTemplate`, `Neo4jClient` | CRUD, domain queries, or running Cypher |
| OGM Session transaction | `Neo4jTransactionManager` and `@Transactional` | Manages Neo4j transactions in Spring |
| `Session.query(...)` | `Neo4jClient.query(...)` or repository `@Query` | Executes Cypher and maps results |
| OGM identity map/dirty tracking | Entity instances managed per mapping operation; explicit `save` calls | No session cache tracking the entire unit of work like OGM |
| `Session.load(..., depth)` / `@Depth` | Projections, custom Cypher, and intentional relationship modeling | Defines which part of the graph to read |

Do not maintain two mapping sets simultaneously for the same entity. Neo4j-OGM can be used standalone in a separate Java application, but modern SDN does not use OGM as its persistence backend. Two separate mapping layers will create two interpretations of entities and two unsynchronized persistence contexts.

## 2. Checking Transports and Dependencies Before Changing Code

Modern SDN communicates with Neo4j server over Bolt. If the legacy application used an embedded database started by OGM or OGM's HTTP transport, you must migrate the transport before changing the mapping.

| Legacy Configuration | Requirement When Migrating to Modern SDN |
|---|---|
| OGM embedded driver and in-process embedded database | Deploy a standalone Neo4j server or cluster, then connect over Bolt |
| OGM HTTP driver and HTTP endpoint | Switch to a Bolt URI such as `bolt://host:7687` or a routing URI `neo4j://host:7687` |
| OGM Bolt driver | Existing Bolt URI can be kept after verifying authentication and routing |

Modern SDN does not provide embedded Neo4j and does not support HTTP connections. Neo4j Test Harness can be used in tests, but it does not replace a production embedded database.

When migrating dependencies:

1. Remove `org.neo4j:neo4j-ogm-*` dependencies from the modern SDN application.
2. Add `spring-boot-starter-data-neo4j` if using Spring Boot.
3. Use Spring Boot dependency management or the Spring Data BOM to select compatible versions.
4. Inspect the dependency tree to ensure no older OGM version is pulled in transitively.
5. Do not simultaneously upgrade Neo4j server to another major version without a separate testing and DBMS upgrade plan.

Gradle dependency example for a Spring Boot application:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-neo4j'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
~~~

Do not declare arbitrary versions for Spring Data Neo4j and Neo4j Java Driver when Spring Boot already manages these dependencies. If an override is necessary, explicitly check the Driver version compatible with SDN and Neo4j server.

## 3. Changing Connection Configuration

Connection property names in Spring Boot differ between SDN+OGM and modern SDN.

| Legacy SDN+OGM Configuration | Modern SDN Configuration |
|---|---|
| `spring.data.neo4j.uri` | `spring.neo4j.uri` |
| `spring.data.neo4j.username` | `spring.neo4j.authentication.username` |
| `spring.data.neo4j.password` | `spring.neo4j.authentication.password` |
| `spring.data.neo4j.embedded.enabled` | No longer supported |
| `org.neo4j.ogm.config.Configuration` bean | Neo4j Java Driver configuration via Spring Boot |

New `application.yml` example:

~~~yaml
spring:
  neo4j:
    uri: bolt://localhost:7687
    authentication:
      username: neo4j
      password: secret
~~~

If using a cluster or Neo4j Aura, configure the URI and TLS according to the actual environment. The `neo4j://` URI uses routing; the `bolt://` URI connects directly to an endpoint. Do not copy OGM configuration verbatim into modern SDN without reviewing property names, driver options, timeouts, and authentication.

Modern SDN no longer supports legacy OGM XML configuration. With Spring Boot, the starter auto-configures most of the infrastructure. Without Boot, use SDN configuration classes such as `AbstractNeo4jConfig` or `AbstractReactiveNeo4jConfig` and declare the corresponding repository/transaction infrastructure.

## 4. Node and Property Annotation Conversion Table

Core annotations move to the `org.springframework.data.neo4j.core.schema` package.

| Legacy SDN+OGM/OGM Annotation | Modern SDN Annotation | Notes |
|---|---|---|
| `@NodeEntity` | `@Node` | Declares a class mapped to a node |
| `@Id` | SDN `@Id` | Use `org.springframework.data.neo4j.core.schema.Id` |
| `@GeneratedValue` | SDN `@GeneratedValue` | Use with `@Id` when Neo4j/SDN-generated IDs are needed |
| `@Property` | SDN `@Property` | Preserves the property name stored in the graph |
| `@Relationship` | SDN `@Relationship` | Preserves type and direction; check enum imports |
| `@RelationshipEntity` | `@RelationshipProperties` | Models properties of a relationship |
| `@StartNode`, `@EndNode` | `@TargetNode` and direction on the owning node | A relationship properties class has one target node |
| `@Fetch` / `@Depth` (if used by legacy app) | No direct replacement annotation | Use projections or custom Cypher to define the read shape |
| `@QueryResult` | Interface projection or DTO projection | For complex custom mapping, use `Neo4jClient` |

Legacy OGM example:

~~~java
import java.util.Set;

import org.neo4j.ogm.annotation.GeneratedValue;
import org.neo4j.ogm.annotation.Id;
import org.neo4j.ogm.annotation.NodeEntity;
import org.neo4j.ogm.annotation.Property;
import org.neo4j.ogm.annotation.Relationship;

@NodeEntity(label = "Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    @Property(name = "full_name")
    private String name;

    @Relationship(type = "KNOWS", direction = Relationship.OUTGOING)
    private Set<Person> friends;
}
~~~

Modern SDN version:

~~~java
import java.util.HashSet;
import java.util.Set;

import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Property;
import org.springframework.data.neo4j.core.schema.Relationship;
import org.springframework.data.neo4j.core.schema.Relationship.Direction;

@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    @Property("full_name")
    private String name;

    @Relationship(type = "KNOWS", direction = Direction.OUTGOING)
    private Set<Person> friends = new HashSet<>();

    public Long getId() {
        return id;
    }

    public void setName(String name) {
        this.name = name;
    }
}
~~~

`@Node("Person")` preserves the existing graph label. `@Property("full_name")` preserves the existing property name. Renaming a Java class does not require changing labels or properties in Neo4j if the mapping still points to the old names.

Compare actual data before and after migration. Do not arbitrarily change labels or relationship types simply because Java class names changed.

## 5. Attention to Identity and GeneratedValue

IDs are part of the mapping contract. Before changing annotations, identify what kind of ID the legacy entity uses:

- Internal Neo4j ID generated by OGM.
- ID assigned by the application or an external system.
- Business key such as email, customer code, or order code.

For internal IDs, modern SDN can use `@Id @GeneratedValue`. For application-assigned IDs, use `@Id` and assign the value before saving; do not add `@GeneratedValue` if you do not want the framework to generate IDs.

Business key example:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String personCode;

    private String name;

    public Person(String personCode, String name) {
        this.personCode = personCode;
        this.name = name;
    }
}
~~~

Do not switch internal IDs to business keys or vice versa just to make the new code compile. If you want to change the ID strategy, plan property backfills, uniqueness constraint creation, reference relationship updates, and audits of all queries using the old ID.

For entities with `@Version`, test optimistic locking separately after mapping. Do not use version as a business ID and do not increment version manually in business logic.

## 6. Migrating RelationshipEntity to RelationshipProperties

OGM uses a `@RelationshipEntity` class containing both `@StartNode` and `@EndNode`. In modern SDN, the class holding relationship properties is annotated with `@RelationshipProperties`. A `@TargetNode` field points to the node at the other end; the node declaring the `@Relationship` field is the opposite end. `direction` determines the direction from the owning node.

Legacy OGM example:

~~~java
import org.neo4j.ogm.annotation.EndNode;
import org.neo4j.ogm.annotation.GeneratedValue;
import org.neo4j.ogm.annotation.Id;
import org.neo4j.ogm.annotation.RelationshipEntity;
import org.neo4j.ogm.annotation.StartNode;

@RelationshipEntity(type = "RATED")
public class Rating {

    @Id
    @GeneratedValue
    private Long id;

    @StartNode
    private User user;

    @EndNode
    private Movie movie;

    private Integer stars;
}
~~~

In modern SDN, declare the relationship from the `User` side:

~~~java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;
import org.springframework.data.neo4j.core.schema.Relationship.Direction;

@Node("User")
public class User {

    @Id
    private String id;

    @Relationship(type = "RATED", direction = Direction.OUTGOING)
    private List<Rating> ratings = new ArrayList<>();
}
~~~

Relationship properties class:

~~~java
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class Rating {

    @RelationshipId
    private Long id;

    private Integer stars;

    @TargetNode
    private Movie movie;

    public Rating(Movie movie, Integer stars) {
        this.movie = movie;
        this.stars = stars;
    }

    public Movie getMovie() {
        return movie;
    }

    public Integer getStars() {
        return stars;
    }
}
~~~

Points to verify:

- `@RelationshipProperties` replaces the role of `@RelationshipEntity`.
- `@RelationshipId` holds the internal relationship ID so SDN can distinguish relationships when writing. This is not the business ID of `Movie` or `User`.
- `@TargetNode` appears exactly once in the relationship properties class.
- The node owning the `@Relationship` field serves as the opposite endpoint; do not declare both `@StartNode` and `@EndNode` as in OGM.
- `type` and `direction` must match the actual relationship type and direction in the graph.
- Properties such as `stars`, `joinedAt`, and `role` remain properties on the relationship.

SDN uses `OUTGOING` direction by default. Even so, when migrating legacy code, declare direction explicitly to avoid reading the wrong edges or missing relationships in queries.
In this example, `User` is the source and `Movie` is the target, so the graph maps to `(User)-[:RATED]->(Movie)`. If the relationship in the graph goes the opposite way, change `direction` and reconsider which node is placed in `@TargetNode`.

## 7. Replacing SessionFactory and OGM Session

OGM `SessionFactory` is a factory for persistence sessions. OGM `Session` keeps an entity cache, tracks loaded objects, and manages load/save depth. These objects no longer exist in modern SDN.

Modern SDN provides three access levels:

| Component | When to Use |
|---|---|
| `Neo4jRepository` | CRUD, finder methods, and declared queries |
| `Neo4jTemplate` | General domain operations when you do not want to create a repository per entity |
| `Neo4jClient` | Running custom Cypher, manual record mapping, or returning non-domain-entity results |

`Driver` can still be injected to use low-level APIs. However, transactions opened directly via Driver do not automatically participate in Spring-managed transactions. If an operation needs to coordinate with `@Transactional`, prefer repositories, template, or client.

### Migrating Load and Save Operations

Legacy OGM:

Assume `session` is already open and `fullName` is the method input:

~~~java
import org.neo4j.ogm.session.Session;
import org.neo4j.ogm.session.SessionFactory;

public class PersonService {

    private final SessionFactory sessionFactory;

    public PersonService(SessionFactory sessionFactory) {
        this.sessionFactory = sessionFactory;
    }

    public Person rename(Long id, String name) {
        Session session = sessionFactory.openSession();
        Person person = session.load(Person.class, id, 1);
        person.setName(name);
        session.save(person, -1);
        return person;
    }
}
~~~

Modern SDN with a repository:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonService {

    private final PersonRepository personRepository;

    public PersonService(PersonRepository personRepository) {
        this.personRepository = personRepository;
    }

    @Transactional
    public Person rename(Long id, String name) {
        Person person = personRepository.findById(id)
            .orElseThrow();

        person.setName(name);
        return personRepository.save(person);
    }
}
~~~

Repository:

~~~java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, Long> {
}
~~~

In modern SDN, call `save()` explicitly to persist changes. Do not assume an object is automatically dirty-checked and saved when the method ends. An entity returned from a repository is a mapped Java object, not an object tracked by an OGM session throughout the request.

### When Running Cypher Directly

Legacy OGM:

~~~java
session.query(
    "MATCH (p:Person {full_name: $fullName}) RETURN p.full_name AS name",
    Map.of("fullName", fullName)
);
~~~

Modern SDN with `Neo4jClient`:

~~~java
import java.util.Optional;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

@Repository
public class PersonQueries {

    private final Neo4jClient neo4jClient;

    public PersonQueries(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public Optional<String> findName(String fullName) {
        return neo4jClient.query("""
                MATCH (p:Person {full_name: $fullName})
                RETURN p.full_name AS name
                """)
            .bind(fullName).to("fullName")
            .fetchAs(String.class)
            .mappedBy((typeSystem, record) -> record.get("name").asString())
            .one();
    }
}
~~~

`Neo4jClient` provides APIs for binding parameters and mapping records while integrating with Spring transactions. Never concatenate input data directly into Cypher strings.

## 8. Distinguishing OGM Session from Neo4j Driver Session

The name `Session` still exists in the Neo4j Java Driver, but it is a different API:

| OGM `Session` | Driver `Session` |
|---|---|
| Manages mapping and caches object graphs | Opens a communication channel with the database via the Driver |
| Has `load`, `loadAll`, `save`, `delete` for entities | Has `run` and transaction functions |
| Tracks loaded entities and changes | Does not track application domain entities |
| Has depth APIs for load/save | Has no depth mapping API |
| Part of the OGM persistence context | Does not replace repositories or `Neo4jTemplate` |

Low-level Driver Session example:

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;

public long countPeople(Driver driver) {
    try (Session session = driver.session()) {
        return session.run(
                "MATCH (p:Person) RETURN count(p) AS total")
            .single()
            .get("total")
            .asLong();
    }
}
~~~

This code runs Cypher and reads a raw record. The Driver does not automatically turn records into SDN entities and does not automatically participate in Spring-managed transactions. Close Driver Sessions properly according to their lifecycle and use the Driver's transaction API if a low-level operation requires its own transaction.

Do not change `org.neo4j.ogm.session.Session` to `org.neo4j.driver.Session` while keeping calls to `load`, `save`, `loadAll`, or `depth`. Those methods do not exist on Driver `Session`.

## 9. Why @Depth and Load Horizons Were Removed

OGM had a persistence horizon (depth) to limit the number of relationship hops loaded or saved:

| OGM Value | Common Meaning |
|---:|---|
| `0` | Load only properties of the root node |
| `1` | Root node and direct neighbor nodes |
| `2` | Expand one additional relationship layer |
| `-1` | Unlimited depth for load/save configuration |

OGM `Session` also kept a session cache. If the same entity was loaded multiple times within one session with different depths, the cached graph could keep expanding and retain relationships already loaded at a larger depth.

Modern SDN does not have `@Depth` or an equivalent integer parameter in repositories. SDN builds queries based on the entire reachable graph from relationships declared in the domain model. There is no default numeric depth to cut off the graph by hop count.

This has two consequences:

1. An entity with many relationships or bidirectional mappings can cause queries to traverse farther than expected.
2. You cannot use `@Depth(0)` to tell a repository method to read only root properties while still returning the full domain entity as before.

If the model declares `Person.friends`, and `Person` also declares `friends` bidirectionally or has multiple other relationship branches, SDN may need to query all branches reachable from that model. On wide graphs, queries may return more data than a screen or use case actually needs.

Do not try to replace `@Depth(1)` by deleting relationships from shared domain entities. Define the read shape per use case instead.

## 10. Replacing Read Depth with Projections

Projections are the right approach when a screen or API only needs a subset of attributes and relationships. SDN supports interface projections, DTO projections, and multi-level nested projections.

The projection example below uses an entity with a `String` assigned ID stored in the `id` property; this is a separate read-model illustration from the entity using an internal ID in the previous section.

Suppose the domain entity is:

~~~java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Person")
public class Person {

    @Id
    private String id;

    private String name;

    @Relationship(type = "KNOWS")
    private List<Person> friends = new ArrayList<>();

    public String getName() {
        return name;
    }

    public List<Person> getFriends() {
        return friends;
    }
}
~~~

Projection fetching only the name:

~~~java
public interface PersonNameView {
    String getName();
}
~~~

Nested projection fetching direct friends:

~~~java
import java.util.List;

public interface PersonWithFriendsView {

    String getName();

    List<FriendView> getFriends();

    interface FriendView {
        String getName();
    }
}
~~~

The repository can declare projection methods:

~~~java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    Optional<PersonNameView> findNameById(String id);

    Optional<PersonWithFriendsView> findDetailsById(String id);
}
~~~

Projections explicitly define the data transferred over the network. `PersonNameView` needs only the name; `PersonWithFriendsView` needs only the name and the list of direct friends. If an additional nesting level is needed, declare another nested projection rather than requesting OGM depth by number.

Projections are suited for read models. Do not assume a projection interface can be edited and saved like a normal entity. If updates are needed, load the appropriate entity or construct domain operations from the projection data according to business rules.

## 11. Replacing Depth with Custom Cypher and DTOs

When a query requires custom conditions, traversals, or aggregations, use `@Query` and a DTO. This replaces many cases of OGM `Session.query()` or `@QueryResult`.

Example needing only a person's name and the names of their friends:

~~~java
import java.util.List;

public record PersonDetails(
    String name,
    List<String> friends
) {
}
~~~

Repository:

~~~java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (p:Person {id: $id})
        OPTIONAL MATCH (p)-[:KNOWS]->(friend:Person)
        RETURN p.name AS name,
               collect(friend.name) AS friends
        """)
    Optional<PersonDetails> findDetails(@Param("id") String id);
}
~~~

Cypher determines the hop count and the returned data shape. This example fetches only one `KNOWS` step and does not return the entire entity graph.

When using a custom query that returns a domain entity, the query must supply the full structure required by the mapping. If it returns only the root node while the domain entity has multiple relationships, the resulting object may represent only a partial graph. Do not pass that partial object into `save()`, because SDN treats the submitted domain object as describing the desired state to persist and may delete or modify unloaded relationships.

Safety rules:

- Query shape for a screen/report: return a projection or DTO.
- Query returning an entity for subsequent updates: ensure it maps all fields and relationships that must be preserved.
- Query requiring complex mapping that does not fit an entity: use `Neo4jClient` and a dedicated mapper.
- Do not use a reporting read DTO as a command entity to write back to the graph.

## 12. Replacing @QueryResult with Projections or Neo4jClient

Legacy OGM could use `@QueryResult` to map a Cypher row into a custom result class. In modern SDN, arbitrary result mapping via this annotation is no longer supported.

Choose a replacement based on the result type:

| Legacy Result | Replacement in Modern SDN |
|---|---|
| An entity or collection of entities | Repository method or `@Query` returning the mapped entity |
| A few scalar fields | Interface projection or DTO |
| Aggregated results, multiple aliases | DTO projection with alias names matching fields/constructor |
| Map or driver-specific structures | `Neo4jClient.fetchAs(...).mappedBy(...)` |
| Non-domain results needing special processing | Custom repository fragment using `Neo4jClient` |

Custom mapping example with `Neo4jClient`:

~~~java
public record RelationSummary(String personName, String relationType) {
}
~~~

~~~java
import java.util.List;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

@Repository
public class RelationSummaryQueries {

    private final Neo4jClient client;

    public RelationSummaryQueries(Neo4jClient client) {
        this.client = client;
    }

    public List<RelationSummary> findRelations(String movieTitle) {
        return client.query("""
                MATCH (person:Person)-[r]->(:Movie {title: $title})
                RETURN person.name AS personName,
                       type(r) AS relationType
                """)
            .bind(movieTitle).to("title")
            .fetchAs(RelationSummary.class)
            .mappedBy((typeSystem, record) ->
                new RelationSummary(
                    record.get("personName").asString(),
                    record.get("relationType").asString()
                )
            )
            .all();
    }
}
~~~

`Neo4jClient` does not automatically infer a domain model from arbitrary returned columns. You explicitly map each record and keep the query/result contract clear.

## 13. Replacing the Automatic Index Manager and Schema Annotations

Neo4j-OGM previously provided an automatic index manager with annotations such as `@Index`, `@CompositeIndex`, and `@Required`. Modern SDN does not replace these annotations with equivalent domain annotations.

Instead, manage indexes and constraints with versioned migrations, for example using Neo4j Migrations or a similar schema migration tool.

OGM example:

~~~java
@CompositeIndex(properties = {"tagline", "released"})
public class Movie {

    @Index(unique = true)
    private String title;

    private String tagline;

    @Required
    private Integer released;
}
~~~

Cypher migration example for modern Neo4j:

~~~cypher
CREATE CONSTRAINT movie_title_unique IF NOT EXISTS
FOR (m:Movie)
REQUIRE m.title IS UNIQUE;

CREATE INDEX movie_tagline_released_index IF NOT EXISTS
FOR (m:Movie)
ON (m.tagline, m.released);
~~~

`@Index(unique = true)` becomes a uniqueness constraint. `@CompositeIndex` becomes a multi-property index. `@Required` should be evaluated as an existence constraint if the target Neo4j version and edition support it, or enforced via application/migration validation.

Do not create indexes/constraints on every application startup. Versioned schema migrations help control rollout order, existing data, constraint violations, and multiple application versions running concurrently.

## 14. Bookmark Management Does Not Require Legacy OGM Configuration

Legacy OGM/Spring Data components such as:

- `@EnableBookmarkManagement`
- `@UseBookmark`
- `BookmarkManager`
- `CaffeineBookmarkManager`

have been removed from the modern SDN configuration workflow. SDN automatically uses bookmarks across transactions to support causal consistency, without needing annotations or a Caffeine bookmark manager configured the old way.

Remove configuration and dependencies that existed solely for the legacy bookmark manager after verifying no custom code still references them. If the application has special bookmark requirements, use the bookmark manager API supported by your current SDN version and test it separately.

## 15. Transactions and Direct Driver Access

In modern SDN, `Neo4jClient`, `Neo4jTemplate`, and repositories integrate with Spring transactions. You can use `@Transactional` to group multiple repository and client operations into the same transaction.

Example:

~~~java
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonCommandService {

    private final PersonRepository repository;
    private final Neo4jClient client;

    public PersonCommandService(
            PersonRepository repository,
            Neo4jClient client) {
        this.repository = repository;
        this.client = client;
    }

    @Transactional
    public void createPersonAndMarker(Person person) {
        Person saved = repository.save(person);

        client.query("""
                CREATE (:AuditMarker {personId: $id})
                """)
            .bind(saved.getId()).to("id")
            .run();
    }
}
~~~

If using `Driver` directly, transactions managed by the Driver do not automatically join Spring transactions. Use the low-level Driver only when you need an API that the client does not provide, and manage transaction/commit/rollback explicitly within that operation's scope.

Do not mix two independent transactions in a single business operation expecting them to roll back together. This is one of the most common mistakes when migrating from OGM sessions to Driver `Session`.

## 16. Important Notes on Session Cache and Partial Graphs

OGM `Session` maintained an identity map and session cache. Within the same session, reloading an entity could return the cached object; a subgraph could expand as additional relationships were loaded. OGM also tracked changes in the object graph to generate delta update Cypher.

Modern SDN does not maintain an OGM session cache and does not rely on dirty tracking via the same mechanism. Each read creates objects based on the query's mapping result. Therefore:

- Do not assume two repository calls always return the same Java object instance.
- Do not assume an object stays automatically synchronized with the database after another transaction updates it.
- Call `save()` explicitly when you want to persist changes.
- After a custom query that returns only part of a graph, do not use that object to write the entire aggregate unless all data that must be preserved was loaded.
- Avoid holding entities across multiple requests as session-managed objects.

When processing a graph aggregate, clearly define the aggregate root, owned relationships, and update boundaries. When only reading, use projections/DTOs to avoid turning a read result into an incomplete graph command.

## 17. Recommended Migration Sequence

Break the conversion into independently verifiable phases:

### Phase 1: Inventory the OGM Application

- Record the versions of Spring Data Neo4j, Neo4j-OGM, Spring Boot, and Neo4j server.
- Find all `org.neo4j.ogm.*` imports.
- Find `SessionFactory`, `Session`, `@Depth`, `@Fetch`, `@QueryResult`.
- Find `@RelationshipEntity`, `@StartNode`, `@EndNode`.
- Find `@Index`, `@CompositeIndex`, `@Required`, and bookmark managers.
- List custom Cypher, transactions, and code using `Driver` directly.

### Phase 2: Standardize Connectivity

- Move an embedded database to a Neo4j server if still in use.
- Switch HTTP transport to Bolt.
- Verify authentication, TLS, routing, and database selection.
- Verify the legacy OGM application works stably over Bolt before changing the mapping.

### Phase 3: Migrate Dependencies and Configuration

- Remove OGM dependencies.
- Add the new SDN starter.
- Update URI/authentication properties.
- Let Spring Boot manage the Driver and transaction infrastructure.
- Verify the application starts and connects to the database.

### Phase 4: Migrate Entity Mapping

- Change `@NodeEntity` to `@Node`.
- Update imports for `@Id`, `@GeneratedValue`, `@Property`, and `@Relationship`.
- Convert relationship entities to `@RelationshipProperties`.
- Convert endpoint mapping to `@TargetNode` and explicit direction.
- Verify ID strategies, labels, property names, relationship types, and directions.

### Phase 5: Migrate Sessions and Transactions

- Replace `Session.load` with repository finders or template loads.
- Replace `Session.save` with repository/template saves.
- Replace `Session.query` with `Neo4jClient` or `@Query`.
- Switch transactions to Spring `@Transactional`/transaction managers.
- Remove OGM session cache, dirty tracking, and code relying on identity maps.

### Phase 6: Migrate Depth and Result Mapping

- Remove `@Depth` and depth parameters in session methods.
- Create projections/DTOs for each read use case.
- Write custom Cypher for specialized traversals.
- Replace `@QueryResult` with DTO projections or custom mappers.
- Verify that partial objects returned from partial-graph read queries are not saved back.

### Phase 7: Migrate Schema and Bookmarks

- Convert index/constraint annotations into versioned Cypher migrations.
- Verify constraints against existing data before creating them.
- Remove legacy OGM bookmark configuration.
- Confirm SDN's bookmark management works with the new configuration.

### Phase 8: Testing and Deployment

- Test repository CRUD and mapping.
- Test relationships with properties.
- Compare critical query results between the old and new applications.
- Test rollbacks, transactions, and concurrency.
- Measure query plans, returned record counts, and memory when replacing depth with projections.
- Deploy to staging before production and keep an application rollback plan ready.

## 18. Post-Migration Verification Checklist

| Item | Question to Confirm |
|---|---|
| Dependencies | No OGM backend remains in the modern SDN application? |
| Transport | All connections use Bolt and the environment's proper URI? |
| Authentication | Username/password/TLS migrated properly? |
| Node mapping | Old labels preserved? |
| Property mapping | Graph property names not unintentionally changed? |
| Identity | Business keys/internal IDs still point to the right nodes? |
| Relationships | Types, directions, and cardinalities preserved? |
| Relationship properties | Property class has `@RelationshipId` and exactly one `@TargetNode`? |
| Session | No remaining reliance on OGM identity map or dirty tracking? |
| Depth | Each read use case has a matching projection or Cypher query? |
| Result mapping | `@QueryResult` migrated to DTOs/projections/custom mapping? |
| Partial graphs | Domain objects loaded with missing relationships are not saved back? |
| Schema | Indexes/constraints managed via migrations and verified? |
| Bookmarks | Legacy OGM configuration removed? |
| Transactions | Repositories, Template, and Client participate properly in Spring transactions? |
| Performance | New queries do not load more of the graph than the use case needs? |

## 19. Common Errors During Conversion

| Symptom | Cause | How to Handle It |
|---|---|---|
| Application fails to start due to missing OGM classes | Code still imports `org.neo4j.ogm.*` or legacy dependency was removed | Replace annotations and APIs with modern SDN |
| Cannot connect to database | Still using embedded/HTTP or legacy properties | Use Bolt and `spring.neo4j.*` properties |
| Entity reads fine but writes wrong label | `@Node` did not preserve the old label | Specify the label explicitly with `@Node("OldLabel")` |
| Relationships are not hydrated | Wrong direction or type | Compare mapping with graph data and declare direction explicitly |
| Relationship properties are not saved | Missing `@RelationshipId` or `@TargetNode` | Add the required metadata per SDN |
| Code fails to compile with `@Depth` | Depth APIs were removed | Use projections or custom Cypher |
| Query loads too many nodes | SDN follows relationships declared in the model, especially bidirectional mappings | Limit read shape with projections/DTOs and review domain mapping |
| Save loses relationships | Entity returned from custom query lacks the full graph | Do not save partial entities; load fully or use DTOs for reads |
| `@QueryResult` no longer works | SDN does not support arbitrary mapping via OGM annotations | Use DTO projections or `Neo4jClient` |
| Indexes are not created at startup | Automatic index manager was removed | Create versioned Cypher migrations |
| Bookmark class not found | Legacy OGM bookmark manager was removed | Remove old configuration and use automatic bookmarking |
| Driver operations do not roll back with service | Driver transactions are independent of Spring transactions | Use `Neo4jClient`/Template or manage separate transactions intentionally |
| Data in old objects does not update | Code previously relied on session cache/identity map | Re-read entities in a new transaction when fresh data is needed |

## 20. Key Principles to Remember

- Modern SDN does not use Neo4j-OGM; remove OGM dependencies when migrating.
- Modern SDN requires Bolt and a Neo4j server, not an embedded database or HTTP transport.
- `@NodeEntity` becomes `@Node`; mapping annotations use the SDN schema package.
- `@RelationshipEntity` becomes `@RelationshipProperties`, and the opposite endpoint is marked with `@TargetNode`.
- OGM `SessionFactory` and OGM `Session` are not equivalent to Neo4j Driver `Session`.
- Repositories, `Neo4jTemplate`, and `Neo4jClient` are the primary abstractions in SDN.
- `@Depth` and load/save depth have no direct integer-parameter replacement.
- Projections and custom Cypher define the portion of the graph to read; avoid unnecessary bidirectional mappings.
- Do not write back a domain object returned from a query that only hydrated part of the graph.
- `@QueryResult` becomes projections, DTOs, or custom mapping with `Neo4jClient`.
- `@Index`, `@CompositeIndex`, and `@Required` should be replaced with versioned schema migrations.
- Bookmark management is handled automatically by SDN; remove legacy OGM configuration.
- Direct Driver transactions do not automatically join Spring-managed transactions.
- Test labels, properties, IDs, relationship directions, query shapes, and transactions before deploying.

Migrating from Neo4j-OGM to modern Spring Data Neo4j is a change in persistence architecture. Once annotations, sessions, and depth APIs are properly replaced, the application uses the Spring Mapping Context, Neo4j Java Driver, and unified repository/client/template abstractions. The most important part is redefining which graph is read and written for each use case so new queries do not accidentally load too much data or overwrite unloaded relationships.

## References

- [Spring Data Neo4j 8.2 – Migrating from SDN+OGM to SDN](https://docs.spring.io/spring-data/neo4j/reference/appendix/migrating.html)
- [Spring Data Neo4j 8.2 – Metadata-based Mapping](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
- [Spring Data Neo4j 8.2 – Projections](https://docs.spring.io/spring-data/neo4j/reference/projections/sdn-projections.html)
- [Spring Data Neo4j 6.1 – Neo4j Client and SDN building blocks](https://docs.spring.io/spring-data/neo4j/docs/6.1.0/reference/html/)
- [Neo4j-OGM Manual – Load depth and Session API](https://neo4j.com/docs/ogm-manual/current/reference/)
- [Neo4j Cypher Manual – Indexes and constraints](https://neo4j.com/docs/cypher-manual/current/schema/)
