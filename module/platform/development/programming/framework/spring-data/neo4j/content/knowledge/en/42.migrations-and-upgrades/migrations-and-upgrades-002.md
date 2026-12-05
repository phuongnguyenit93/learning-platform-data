# Distinguishing Modern SDN Documentation from Legacy OGM Documentation

When looking up Spring Data Neo4j (SDN) examples, you may encounter two different architectures: SDN 5.x integrated with Neo4j-OGM, and SDN 6+ using Spring Data's mapping infrastructure together with the Neo4j Java Driver. Both map nodes/relationships to Java objects, but their APIs, annotations, transactions, configuration, and query approaches differ. Therefore, a code snippet with `SessionFactory`, `Session`, or `@NodeEntity` may work in an older application while not applying to modern SDN.

In the `SPRING_DATA_NEO4J` module, identify the version and architecture before following any documentation. Modern SDN still performs object-graph mapping (OGM in the conceptual sense), but it does not use the separate Neo4j-OGM library as its backend. Mapping is performed by the Spring Data mapping context; the application interacts through repositories, `Neo4jTemplate`, `Neo4jClient`, and the Neo4j Java Driver. Neo4j-OGM still has documentation and can be used standalone in some applications, but it is not a dependency of modern SDN.

## 1. The Turning Point: Legacy SDN+OGM vs. Modern SDN

The key boundary lies at major version 6:

| Version Line | Architecture | Mapping and Data Access |
|---|---|---|
| SDN 5.x with Neo4j-OGM 3.x | SDN uses the separate Neo4j-OGM library underneath | OGM `SessionFactory`, `Session`, OGM annotations, and OGM driver |
| SDN 6.x and later | SDN handles mapping itself via Spring Data infrastructure | Spring Data mapping context, Neo4j Java Driver, `Neo4jClient`, `Neo4jTemplate`, SDN repositories, and SDN transaction manager |
| Standalone Neo4j-OGM | Separate object-graph mapping library, usable without SDN | `SessionFactory`, `Session`, OGM annotations, and drivers supported by that OGM version |

SDN 6 is a major architectural shift, not just a package rename. From that point onward, SDN neither requires nor supports Neo4j-OGM as a separate dependency. The object-graph mapping concept remains: Java entities continue to represent nodes and relationships, but the framework performing the mapping has changed.

Neo4j-OGM is not synonymous with the entire OGM concept. If documentation refers to "OGM" in the general sense of object-graph mapping, that still applies to modern SDN. If documentation refers to specific classes/packages such as `org.neo4j.ogm.session.Session`, those are APIs of the Neo4j-OGM library.

## 2. How to Identify the Documentation You Are Reading

Before copying an example, check the following signs:

| Indicator in Documentation or Source Code | Usually Belongs to Architecture | Meaning |
|---|---|---|
| `org.neo4j.ogm.*` | Neo4j-OGM / SDN+OGM | Package of the separate OGM library |
| `SessionFactory`, `Session`, `session.load(...)`, `session.save(...)` | Neo4j-OGM | Unit of Work and persistence session API |
| `@NodeEntity`, `@RelationshipEntity`, `@StartNode`, `@EndNode` | Neo4j-OGM | OGM domain model annotations |
| `org.springframework.data.neo4j.core.schema.*` | Modern SDN | SDN 6+ mapping annotations |
| `@Node`, `@RelationshipProperties`, `@TargetNode` | Modern SDN | Node and relationship properties mapping |
| `Neo4jClient`, `ReactiveNeo4jClient`, `Neo4jTemplate` | Modern SDN | SDN query and persistence APIs |
| `Neo4jTransactionManager`, `ReactiveNeo4jTransactionManager` | Modern SDN | Spring-integrated transaction managers |
| `spring.neo4j.uri` | Spring Boot with modern SDN | Current driver connection configuration |
| `spring.data.neo4j.uri` | Legacy documentation/configuration | Property belonging to previous SDN+OGM configuration |

Do not identify based solely on a single word like "Neo4jTemplate" or "repository". Check full imports, dependencies in the build file, and the Spring Data Neo4j version. An older article may use the same conceptual term while the actual class resides in a different package.

## 3. Architectural Component Differences

### Legacy SDN+OGM

In the legacy architecture, Neo4j-OGM was primarily responsible for metadata mapping, session management, tracking the object graph, and generating Cypher to persist changes. `SessionFactory` scanned domain packages to build metadata and create `Session` instances when needed. `Session` provided operations such as `load`, `loadAll`, `save`, `delete`, and Cypher execution.

Spring Data Neo4j 5.x added Spring Data integration and repository abstractions on top of OGM. Legacy repositories typically operated through an underlying OGM session. Applications could access `Session` directly when operations could not be expressed through a repository.

```java
// Example illustrating the legacy Neo4j-OGM API; do not use for modern SDN.
SessionFactory sessionFactory = new SessionFactory(configuration, "com.example.domain");

Session session = sessionFactory.openSession();
Person person = session.load(Person.class, personId, 1);
person.setName("An Nguyen");
session.save(person);
```

This example is shortened to illustrate the OGM API; in real applications, session and transaction lifecycles are managed according to the OGM configuration of the version in use.

OGM's `Session` tracks loaded object graphs, maintains a session-scoped cache, and supports persisting changes across the graph. Load depth affects which part of the graph is hydrated. This is an important characteristic when reading OGM documentation: an object loaded in a session can be managed according to that session's state.

### Modern SDN

SDN 6+ uses the Spring Data mapping context to analyze domain metadata. The Neo4j Java Driver handles communication with the database. `Neo4jClient` provides a Cypher API integrated with Spring transactions; `Neo4jTemplate` provides template-level mapping/persistence operations; repositories provide the familiar Spring Data abstraction.

```mermaid
flowchart TD
    A[Service / Application] --> B[Repository]
    A --> C[Neo4jTemplate]
    A --> D[Neo4jClient]
    B --> C
    C --> E[Spring Data Mapping Context]
    D --> F[Neo4j Java Driver]
    E --> F
    G[Spring Transaction Manager] --> F
    F --> H[Neo4j Database via Bolt]
```

There is no OGM `SessionFactory` or OGM `Session` sitting between SDN and the driver. SDN manages mapping metadata via Spring Data, and the transaction manager binds driver operations to Spring transactions.

This changes how you think about persistence: do not carry assumptions about a long-lived session cache/dirty tracking from OGM into SDN. Use repositories/templates around transaction boundaries, and use `Neo4jClient` when you need explicit control over Cypher or manual result mapping.

## 4. Annotation and Package Differences

Legacy OGM annotations live in `org.neo4j.ogm.annotation`. Modern SDN mapping annotations live in `org.springframework.data.neo4j.core.schema`. Having a similar conceptual name does not mean two annotations are the same class.

| Legacy SDN+OGM | Modern SDN | Notes |
|---|---|---|
| `org.neo4j.ogm.annotation.NodeEntity` | `org.springframework.data.neo4j.core.schema.Node` | Marks a class mapped to a node/label |
| `org.neo4j.ogm.annotation.Id` | `org.springframework.data.neo4j.core.schema.Id` or Spring Data `@Id` | Entity identifier |
| `org.neo4j.ogm.annotation.GeneratedValue` | `org.springframework.data.neo4j.core.schema.GeneratedValue` | ID generation strategy |
| `org.neo4j.ogm.annotation.Property` | `org.springframework.data.neo4j.core.schema.Property` | Renames a graph property |
| `org.neo4j.ogm.annotation.Relationship` | `org.springframework.data.neo4j.core.schema.Relationship` | Maps a relationship |
| `@RelationshipEntity` with `@StartNode`/`@EndNode` | `@RelationshipProperties` with `@TargetNode` | Models a relationship with properties |
| Legacy SDN `@QueryResult` | Projection interface/DTO or `Neo4jClient` mapper | No more arbitrary mapping like legacy `@QueryResult` |
| OGM `@Index`, `@CompositeIndex`, `@Required` | Cypher schema migrations | Index/constraint management separated from domain annotations |

Annotations do not have a blind one-to-one replacement. Before migrating, list all annotations in use and check the migration guide for the target SDN version. Do not batch-rename imports and assume the mapping is equivalent.

### Node Mapping Example

Legacy OGM:

```java
import org.neo4j.ogm.annotation.GeneratedValue;
import org.neo4j.ogm.annotation.Id;
import org.neo4j.ogm.annotation.NodeEntity;
import org.neo4j.ogm.annotation.Property;

@NodeEntity(label = "Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    @Property(name = "full_name")
    private String name;
}
```

Modern SDN:

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Property;

@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    @Property("full_name")
    private String name;
}
```

The graph still has label `Person` and property `full_name` if the new mapping keeps the same names. Changing Java annotations does not automatically change labels or properties in the database. If label/property names remain the same and data representations are compatible, existing graph data can continue to be used; if names or semantics change, a separate data migration is required.

## 5. Relationships with Properties: @RelationshipEntity and @RelationshipProperties

This is a common difference encountered during upgrades. Neo4j-OGM uses `@RelationshipEntity` to represent a relationship with properties. The relationship class typically has `@StartNode` and `@EndNode` to denote both ends of the edge.

Legacy OGM:

```java
import org.neo4j.ogm.annotation.EndNode;
import org.neo4j.ogm.annotation.GeneratedValue;
import org.neo4j.ogm.annotation.Id;
import org.neo4j.ogm.annotation.RelationshipEntity;
import org.neo4j.ogm.annotation.StartNode;

@RelationshipEntity(type = "MEMBER_OF")
public class Membership {

    @Id
    @GeneratedValue
    private Long id;

    @StartNode
    private Person person;

    @EndNode
    private Group group;

    private String role;
}
```

Modern SDN models relationship properties from the perspective of the root node. The class has `@RelationshipProperties`, an internal ID for the relationship, and a `@TargetNode` field pointing to the node at the other end:

```java
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class Membership {

    @RelationshipId
    private Long id;

    private String role;

    @TargetNode
    private Group group;

    public Membership(Group group, String role) {
        this.group = group;
        this.role = role;
    }

    public Group getGroup() {
        return group;
    }

    public String getRole() {
        return role;
    }
}
```

The root node declares the relationship:

```java
import java.util.List;
import java.util.ArrayList;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Person")
public class Person {

    @Id
    private String id;

    private String email;
    private String name;
    private boolean active;

    @Relationship(type = "MEMBER_OF")
    private List<Membership> memberships = new ArrayList<>();

    public void rename(String name) {
        this.name = name;
    }

    public void addMembership(Membership membership) {
        memberships.add(membership);
    }
}
```

`@TargetNode` identifies the target node of the relationship according to the direction declared on the `@Relationship` field. `@RelationshipId` tells SDN the internal identity of the relationship so it can determine which edge can be safely updated without accidentally overwriting another edge's properties. Do not replace `@TargetNode` with two `@StartNode`/`@EndNode` fields as in the legacy OGM model.

Note: an SDN relationship properties class is not a `@Node` and is not a standalone node entity. It represents data on the edge together with the node at the other end. When converting a domain model, check the relationship direction and root node placement; a relationship may need a corresponding model from the perspective of each aggregate.

## 6. OGM Session vs. SDN Repository, Template, and Client

In OGM, applications commonly work directly with the session:

| OGM API | Role |
|---|---|
| `SessionFactory` | Builds metadata and creates OGM sessions |
| `Session` | Loads/saves/deletes object graphs and executes Cypher |
| `session.load(type, id, depth)` | Loads an entity with a specified graph depth |
| `session.save(entity)` | Persists changes of the managed object graph |
| `session.clear()` | Clears state/cache tracked by the session |

In modern SDN, use the API appropriate for the level of abstraction:

| SDN API | Role |
|---|---|
| `Neo4jRepository<T, ID>` | Spring Data CRUD and query methods |
| `Neo4jTemplate` | Template-level mapping/persistence operations |
| `Neo4jClient` | Runs Cypher, binds parameters, and maps results flexibly |
| `ReactiveNeo4jClient` | Reactive version of the client |
| `Neo4jTransactionManager` | Manages imperative Neo4j transactions in Spring |
| `ReactiveNeo4jTransactionManager` | Manages reactive transactions |

Modern repository example:

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, String> {
    Optional<Person> findByEmail(String email);
}
```

Service using a repository and Spring transactions:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonService {

    private final PersonRepository people;

    public PersonService(PersonRepository people) {
        this.people = people;
    }

    @Transactional
    public Person rename(String id, String newName) {
        Person person = people.findById(id).orElseThrow();
        person.rename(newName);
        return people.save(person);
    }
}
```

Do not manually create a `Session` per request in modern SDN. Let repositories/template/client participate in the active Spring transaction. If custom Cypher is needed, use `Neo4jClient` with parameters instead of trying to access an OGM session.

## 7. Transactions and Bookmarks

An OGM session can open a transaction via OGM's session/transaction API; persistence operations run within that transaction. In SDN+OGM, Spring transaction integration was built around the OGM session and corresponding OGM configuration.

Modern SDN uses `Neo4jTransactionManager` to integrate Neo4j Java Driver transactions with `@Transactional`. For reactive stacks, use `ReactiveNeo4jTransactionManager` and reactive APIs. Bookmark management is handled by SDN by default; legacy bookmark annotations/beans such as `@EnableBookmarkManagement`, `@UseBookmark`, and `CaffeineBookmarkManager` do not need to be carried over.

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class MembershipService {

    private final PersonRepository people;

    public MembershipService(PersonRepository people) {
        this.people = people;
    }

    @Transactional
    public Person addMembership(String personId, Membership membership) {
        Person person = people.findById(personId).orElseThrow();
        person.addMembership(membership);
        return people.save(person);
    }
}
```

Do not copy legacy transaction configuration into a new application without identifying the transaction type in use. A reactive application needs reactive transaction infrastructure and must compose operations in a reactive pipeline; adding imperative `@Transactional` or calling a blocking repository from a reactive flow does not make code reactive.

## 8. Neo4jClient and ReactiveNeo4jClient Instead of Querying via OGM Session

OGM `Session` allowed executing Cypher directly, but legacy code often tied queries to the OGM session lifecycle. Modern SDN provides a thin client over the Neo4j Java Driver, integrated with Spring transactions and offering consistent imperative/reactive APIs.

Example using `Neo4jClient`:

```java
import java.util.Map;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

@Repository
public class PersonLookup {

    private final Neo4jClient client;

    public PersonLookup(Neo4jClient client) {
        this.client = client;
    }

    public Map<String, Object> findByEmail(String email) {
        return client.query("""
                MATCH (p:Person {email: $email})
                RETURN p.id AS id, p.name AS name
                """)
            .bind(email).to("email")
            .fetch()
            .one()
            .orElseThrow();
    }
}
```

`Neo4jClient` is suitable when you need to return projections, maps, or DTOs with manual control. If you want to hydrate an entity graph, return the exact result structure required by SDN mapping or use a repository/template. `ReactiveNeo4jClient` has a similar call style but returns publishers and only executes when the publisher is subscribed to.

When constructing `Driver`, client, and transaction manager manually, you must use the same `Driver` instance so the client can participate in transactions managed by the transaction manager. In Spring Boot, the starter usually auto-configures and provides matching beans; do not create a new driver/client per query.

## 9. Connection Configuration Differences

SDN+OGM uses OGM `Configuration` and legacy properties. Modern SDN configures the Neo4j Java Driver via Spring Boot properties or Java configuration.

| Legacy SDN+OGM | Modern SDN |
|---|---|
| `spring.data.neo4j.uri` | `spring.neo4j.uri` |
| `spring.data.neo4j.username` | `spring.neo4j.authentication.username` |
| `spring.data.neo4j.password` | `spring.neo4j.authentication.password` |
| `spring.data.neo4j.embedded.enabled` | No longer supported |
| `org.neo4j.ogm.config.Configuration` | Spring Boot / Java Driver configuration |
| OGM XML configuration | Java configuration / Spring Boot auto-configuration |

Legacy configuration example:

```properties
spring.data.neo4j.embedded.enabled=false
spring.data.neo4j.uri=bolt://localhost:7687
spring.data.neo4j.username=neo4j
spring.data.neo4j.password=secret
```

Modern SDN configuration:

```properties
spring.neo4j.uri=bolt://localhost:7687
spring.neo4j.authentication.username=neo4j
spring.neo4j.authentication.password=secret
```

In clustered environments, the `neo4j://` URI can be used to support routing; choose the scheme and driver configuration that match your topology. Do not migrate properties mechanically if the legacy application used embedded or HTTP transport.

## 10. Drivers and Transports

Legacy SDN+OGM applications could use an embedded driver, HTTP driver, or Bolt driver depending on the OGM version. Modern SDN works through the Neo4j Java Driver and connects to a Neo4j server over Bolt. Embedded Neo4j is no longer initialized inside modern SDN.

If the legacy application uses an embedded database:

1. Provision a standalone Neo4j server.
2. Migrate data from the embedded database to the server using the backup/restore or migration procedure appropriate for the version.
3. Configure the Bolt connection.
4. Verify the legacy application runs stably against the server before swapping the mapping framework.

If the legacy application uses the OGM HTTP driver, plan the transition to Bolt prior to or as part of the upgrade plan according to the migration guide. If it already uses the OGM Bolt driver, the URI can often be reused, though dependencies and Spring properties still need to move to the new architecture.

Separating the transport migration step from the mapping migration step makes isolating issues easier. When both transport and framework change together, a connection error can be mistaken for an annotation or repository bug.

## 11. Query Results and Projections

Legacy SDN+OGM documentation may use `@QueryResult` to map arbitrary Cypher results to a class. This mechanism is no longer the way custom results are mapped in modern SDN. Use a projection interface/DTO for structured results, or use `Neo4jClient` to map records manually.

Modern projection example:

```java
public interface PersonSummary {
    String getPersonId();
    String getFullName();
}
```

```java
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonSummaryRepository
        extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (p:Person)
        WHERE p.active = $active
        RETURN p.id AS personId, p.name AS fullName
        """)
    List<PersonSummary> findSummaries(@Param("active") boolean active);
}
```

Alias names in `RETURN` must match the projection's accessors. This projection only returns scalar data; it does not hydrate the full `Person` graph and relationships. If entities are needed, return the root node and related data as required by mapping.

For complex results or procedures returning maps/lists, use `Neo4jClient` and an explicit mapper. Do not assume any custom query can be mapped to an entity simply because result columns share names with Java fields.

## 12. Indexes and Constraints: Moving from Annotations to Schema Migrations

Legacy Neo4j-OGM had annotations such as `@Index`, `@CompositeIndex`, and `@Required`, along with an automatic index manager in some SDN+OGM versions. These annotations have been removed in modern SDN. A key reason is that database schemas need controlled management when multiple application versions run concurrently and during production deployments.

Instead of declaring indexes/constraints on entities, use Cypher migrations or a schema management tool such as Neo4j Migrations/Liquigraph appropriate for your system.

Example creating a uniqueness constraint:

```cypher
CREATE CONSTRAINT person_email_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.email IS UNIQUE;
```

Example creating an index:

```cypher
CREATE RANGE INDEX person_created_at_idx IF NOT EXISTS
FOR (p:Person)
ON (p.createdAt);
```

Before creating constraints on existing data, check for duplicates and resolve violating data. Assign explicit migration versions and run them in the database deployment pipeline. Do not expect SDN to auto-create schemas just because an entity has `@Id` or `@Node`.

## 13. Dependencies and Build Files

In legacy SDN+OGM, build files could contain multiple `org.neo4j:neo4j-ogm-*` artifacts, such as `neo4j-ogm-core`, `neo4j-ogm-bolt-driver`, or `neo4j-ogm-http-driver`. When migrating to modern SDN, remove standalone OGM dependencies and use the SDN dependency aligned with your Spring Boot/Spring Data release train.

For Spring Boot applications, the starter is typically used:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-neo4j</artifactId>
</dependency>
```

If integrating directly without Spring Boot, use `org.springframework.data:spring-data-neo4j` along with the Neo4j Java Driver and required Spring configuration. Let the Spring Boot BOM or Spring Data release train manage compatible versions; do not mix SDN, Spring Framework, and Driver versions ad hoc.

Do not re-add `neo4j-ogm-core` just because an old tutorial shows `Session`. If the application genuinely has a standalone module using Neo4j-OGM, evaluate it as a separate integration and prevent legacy dependencies from conflicting with modern SDN.

## 14. Roadmap for Migrating an SDN+OGM Application to Modern SDN

Break the migration into small steps so each step can be tested independently.

### Step 1 — Inventory the Legacy Architecture

Record:

- Versions of SDN, Neo4j-OGM, Neo4j server, and Java Driver.
- `neo4j-ogm-*` dependencies and OGM drivers in use.
- `org.neo4j.ogm.*` imports across domain/service/configuration code.
- Places creating `SessionFactory`, opening `Session`, or calling `load`, `save`, `delete`.
- `@NodeEntity`, `@RelationshipEntity`, `@QueryResult`, `@Index`, and other annotations.
- OGM configuration, XML, bookmark manager, transactions, and schema setup.
- Custom queries and how results are mapped.

### Step 2 — Move the Database to Neo4j Server Over Bolt

If the application uses embedded or HTTP transport, move the database to a server and verify the Bolt connection. If already using Bolt, check the URI, authentication, database name, and routing capability.

### Step 3 — Update Dependencies and Configuration

Select compatible SDN/Spring Boot versions, remove legacy OGM dependencies, migrate connection properties, and replace OGM `Configuration` with Java Driver/Spring Boot configuration.

### Step 4 — Migrate Domain Annotations

Change `@NodeEntity` to `@Node`, move ID/property/relationship annotations to SDN packages, convert relationship entities to relationship properties, and review annotations without direct replacements.

### Step 5 — Migrate Session APIs to Repositories/Template/Client

Replace `SessionFactory`/`Session` with repositories for standard CRUD; use `Neo4jTemplate` for controlled persistence mapping; use `Neo4jClient` for custom Cypher. Redefine transaction boundaries and remove logic relying on the legacy session cache.

### Step 6 — Migrate Custom Query Results and Schema Management

Replace `@QueryResult` with projections/DTOs or mappers. Move indexes/constraints to migration scripts and remove legacy bookmark managers.

### Step 7 — Test Mapping and Business Logic

Test IDs, relationship directions, relationship properties, custom conversions, query results, transactions, rollbacks, optimistic locking, and read-after-write flows. Compare graphs before and after migration to confirm existing data maps properly.

### Step 8 — Controlled Rollout

Deploy to test/staging environments with representative data copies, run schema migrations, verify queries and logs, and only then promote the new version to production. Have an application rollback plan and data recovery plan if the migration alters the graph.

## 15. What Does Not Automatically Change When Switching Frameworks

Migrating from SDN+OGM to modern SDN changes the data access and mapping layer. It does not automatically:

- Change node labels, property keys, or relationship types in the database.
- Convert business rules inside custom OGM event listeners into Spring events/callbacks.
- Recreate indexes/constraints previously managed by OGM's automatic index manager.
- Convert `@QueryResult` classes into projections.
- Translate custom OGM converters into `Neo4jConversions`.
- Preserve legacy session cache, load depth, or dirty-tracking behavior.
- Fix Cypher queries relying on legacy internal IDs, schemas, or data types.

If the graph schema stays the same, much of the data can continue to be used without copying. However, mappings must match existing labels/properties/relationships precisely, and integration tests must run against representative data. If property names, types, or relationship structures change, create a separate data migration before or during a compatible deployment phase.

## 16. Common Errors When Misreading Documentation

| Symptom | Cause | How to Handle It |
|---|---|---|
| `SessionFactory` or `Session` not found | Using SDN 6+ while following an OGM tutorial | Switch to repositories, `Neo4jTemplate`, or `Neo4jClient` |
| `@NodeEntity` import does not exist | OGM annotation is not in modern SDN dependencies | Use `@Node` from `org.springframework.data.neo4j.core.schema` |
| `@RelationshipEntity` not recognized | Legacy relationship entity API | Use `@RelationshipProperties` and `@TargetNode` |
| `@QueryResult` fails to map | Legacy arbitrary result mapping mechanism | Use a projection interface/DTO or `Neo4jClient` mapper |
| OGM `Configuration` is unused | Modern SDN configures Java Driver via Spring | Switch to `spring.neo4j.*` or a `Driver` bean |
| Application fails to connect after upgrade | Still using legacy properties or embedded/HTTP transport | Verify URI, Bolt, authentication, and database |
| Indexes are not created automatically | OGM automatic index manager no longer exists | Create indexes/constraints via schema migrations |
| Legacy bookmark manager fails to compile | Legacy bookmark annotations/beans were removed | Use SDN's default bookmark management |
| Relationship data missing after migration | Incorrect `@RelationshipProperties` model or relationship direction | Check `@TargetNode`, direction, and graph mapping |
| Save creates new node instead of updating | Changed ID strategy or state detection | Check `@Id`, `@GeneratedValue`, `@Version`, and business IDs |
| Custom query returns wrong result types | `@QueryResult` replaced with projection or client mapper | Check aliases, Java types, and conversions |
| Tests pass with OGM but fail with SDN | Differences in load depth, session cache, or transactions | Write new integration tests matching modern SDN behavior |

## 17. Checklist Before Applying an Example

- [ ] Identified the Spring Data Neo4j version in the application.
- [ ] Identified whether the example belongs to SDN+OGM 5.x, SDN 6+, or standalone Neo4j-OGM.
- [ ] Checked package imports rather than looking only at annotation names.
- [ ] Checked dependencies for `neo4j-ogm-*`.
- [ ] Distinguished OGM `Session` from SDN `Neo4jClient`/repositories.
- [ ] Identified the driver/transport and URI in use.
- [ ] Verified transaction and bookmark management.
- [ ] Verified mapping of relationship properties and query results.
- [ ] Identified where indexes/constraints are managed.
- [ ] Cross-checked documentation for the exact major version before copying code.

## 18. Self-Check

1. Which component responsible for object-graph mapping distinguishes SDN+OGM 5.x from SDN 6+?
2. Why is modern SDN still conceptually OGM even though it does not use the separate Neo4j-OGM library?
3. Which library do `SessionFactory` and `Session` belong to?
4. Which packages help distinguish legacy OGM annotations from modern SDN annotations?
5. How is `@RelationshipEntity` migrated to the `@RelationshipProperties` model?
6. How is legacy `@QueryResult` replaced with projections or `Neo4jClient`?
7. Why are `@Index`, `@CompositeIndex`, and `@Required` no longer schema annotations in modern SDN?
8. Which property group does the legacy `spring.data.neo4j.*` connection configuration move to?
9. Why should embedded/HTTP transport be migrated to Bolt before or as part of the upgrade plan?
10. Does switching frameworks automatically change labels, properties, and relationship types in the graph?
11. Which session cache/load depth behaviors need to be re-tested after removing OGM `Session`?
12. How can you break a migration into testable and rollback-safe steps?

When reading Spring Data Neo4j documentation, always verify the major version, package imports, and dependencies before applying code. Legacy SDN+OGM relied on Neo4j-OGM's `SessionFactory`/`Session`; modern SDN uses the Spring Data mapping context, Neo4j Java Driver, repositories, `Neo4jTemplate`, and `Neo4jClient`. Migration therefore requires updating annotations, transactions, query results, configuration, and schema management. Graph data can be preserved if the mapping remains unchanged, but it must be verified with integration tests against a real database.

## References

- [Spring Data Neo4j — Migrating from SDN+OGM to SDN](https://docs.spring.io/spring-data/neo4j/reference/appendix/migrating.html)
- [Spring Data Neo4j — FAQ: How does SDN relate to Neo4j-OGM?](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j — Metadata-based Mapping](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
- [Spring Data Neo4j — Neo4jClient](https://docs.spring.io/spring-data/neo4j/reference/appendix/neo4j-client.html)
- [Neo4j-OGM — Reference Manual](https://neo4j.com/docs/ogm-manual/current/reference/)
- [Neo4j-OGM — Session and persistence](https://neo4j.com/docs/ogm-manual/current/reference/#reference:session)
