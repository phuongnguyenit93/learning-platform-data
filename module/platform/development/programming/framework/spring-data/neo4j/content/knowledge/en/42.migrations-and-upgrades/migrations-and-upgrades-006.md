# Migrating from Raw Driver Usage to Client/Template/Repository by Use Case

An application using Neo4j may already have many classes calling the Neo4j Java Driver directly: opening sessions, running Cypher, reading records, manually constructing DTOs, and managing transactions. When introducing Spring Data Neo4j (SDN), you do not need to replace all of these calls at once. You can migrate use case by use case to `Neo4jClient`, `Neo4jTemplate`, or repositories, while keeping the Driver for operations that genuinely require low-level APIs.

The most important step is understanding the boundaries between abstractions. The Java Driver remains the connection foundation. `Neo4jClient` adds Spring transaction integration and a parameterized Cypher execution API. `Neo4jTemplate` adds domain-model mapping. Repositories provide a stable aggregate/domain persistence API. Choose the abstraction based on the data shape and responsibility of each use case, then migrate one flow at a time and re-verify behavior.

## 1. Understanding Data Access Layers in SDN

SDN builds on top of the Neo4j Java Driver and provides layers of increasing abstraction:

~~~mermaid
flowchart TB
    A[Service / use case] --> B[Repository]
    A --> C[Neo4jTemplate]
    A --> D[Neo4jClient]
    A --> E[Neo4j Java Driver]
    B --> C
    C --> D
    D --> E
~~~

| Component | Role | Choose When |
|---|---|---|
| Neo4j Java Driver | Low-level Bolt connection API; manages sessions, transactions, routing, retries, and records | You need specific Driver features, direct session/transaction control, or operations outside SDN's mapping model |
| `Neo4jClient` | Runs Cypher, binds parameters, and maps results as specified by the application; joins Spring transactions | Custom queries, projections/DTOs, reports, or results that do not require entity hydration |
| `Neo4jTemplate` | Operates on domain objects via SDN's mapping context without creating a dedicated repository | Dynamic domain save/find/delete or queries in a service |
| Spring Data repository | Entity/aggregate persistence API, CRUD, derived queries, and custom `@Query` | Business flows with stable data operations expressible through clear domain methods |

These layers can coexist in a single application. Repositories and template use SDN mapping; `Neo4jClient` does not understand domain models and does not automatically hydrate entities. The Java Driver can still be injected from Spring Boot, but transactions opened directly via the Driver do not automatically participate in Spring-managed transactions.

## 2. Keeping the Driver as the Connection Foundation

When using Spring Boot with the Neo4j starter, the Driver is typically auto-configured from the `spring.neo4j` namespace. SDN client, template, and repositories are configured on top of this infrastructure. Inject the existing bean rather than creating a new `GraphDatabase.driver(...)` inside each service.

Configuration example:

~~~yaml
spring:
  neo4j:
    uri: neo4j+s://graph.example.com:7687
    authentication:
      username: app_user
      password: ${NEO4J_PASSWORD}
  data:
    neo4j:
      database: appdb
~~~

SDN's property for selecting the database is `spring.data.neo4j.database`. The `spring.neo4j.*` namespace configures the Driver such as URI and authentication; do not confuse these two property groups when migrating configuration from raw Driver code to Spring Boot.

In a Spring application:

~~~java
@Service
public class LegacyGraphReader {

    private final Driver driver;

    public LegacyGraphReader(Driver driver) {
        this.driver = driver;
    }
}
~~~

The `Driver` bean remains useful during the transition phase. However, a `Driver` created manually inside a service will maintain its own connection pool and will not be managed by SDN's transaction manager. If creating `Neo4jClient` manually, pass the same `Driver` instance used by the transaction manager. The Spring Boot starter usually provides a properly wired client already, so there is no need to instantiate one manually without special configuration requirements.

For applications without Spring Boot, configure SDN infrastructure manually, typically via `AbstractNeo4jConfig`, `@EnableNeo4jRepositories`, and transaction management. Ensure the same `Driver` is shared across client, template, repositories, and `Neo4jTransactionManager`.

## 3. Classifying Use Cases Before Changing Code

Do not migrate a data access layer based solely on API names. Classify each existing operation by its purpose and required output:

| Existing Use Case | Suitable Migration Target | Reason |
|---|---|---|
| Find a `Person` by ID or simple attribute | Repository derived query | Expresses domain intent, easy to reuse |
| CRUD for the `Person` aggregate and mapped relationships | Repository or `Neo4jTemplate` | SDN manages entity mapping and graph persistence |
| Custom Cypher returning a DTO for a screen/report | `Neo4jClient` | Explicit control over Cypher and DTO mapping |
| Complex query needing a mapped domain entity | Repository `@Query` or `Neo4jTemplate` | Leverages SDN's mapping context |
| Dynamic queries across multiple domain types without creating many repositories | `Neo4jTemplate` | Shared domain-aware operations |
| Specialized Driver session, bookmark, or transaction management | Driver | Needs lower-level control than SDN abstractions provide |
| Multiple repository/client operations needing atomicity | Spring `@Transactional` with SDN transaction manager | Operations through SDN participate together in Spring-managed transactions |

One use case can combine multiple abstractions. For example, a service might use a repository to load an aggregate, `Neo4jClient` to read a reporting projection, and still call the Driver directly for one specialized operation. Place these operations behind clear service boundaries and avoid letting controllers depend directly on the Driver or Cypher.

## 4. Migrating from Driver to Neo4jClient When Keeping Cypher

This is usually the least disruptive migration step. Cypher can remain unchanged while parameter binding and result reading move to the client's fluent API.

### Before Migration: Using the Driver Directly

~~~java
import java.util.Map;
import java.util.Optional;

public Optional<PersonSummary> findSummary(String personId) {
    try (var session = driver.session()) {
        return session.executeRead(tx -> {
            var result = tx.run("""
                MATCH (p:Person {personId: $personId})
                RETURN p.personId AS personId, p.name AS name
                """, Map.of("personId", personId));

            var records = result.list();
            if (records.isEmpty()) {
                return Optional.empty();
            }

            var record = records.get(0);
            return Optional.of(new PersonSummary(
                record.get("personId").asString(),
                record.get("name").asString()
            ));
        });
    }
}
~~~

### After Migration: Using Neo4jClient

~~~java
import java.util.Optional;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

@Repository
public class PersonSummaryReader {

    private final Neo4jClient client;

    public PersonSummaryReader(Neo4jClient client) {
        this.client = client;
    }

    public Optional<PersonSummary> findSummary(String personId) {
        return client.query("""
                MATCH (p:Person {personId: $personId})
                RETURN p.personId AS personId, p.name AS name
                """)
            .bind(personId).to("personId")
            .fetchAs(PersonSummary.class)
            .mappedBy((typeSystem, record) -> new PersonSummary(
                record.get("personId").asString(),
                record.get("name").asString()
            ))
            .one();
    }
}

public record PersonSummary(String personId, String name) {
}
~~~

Both Cypher and parameter names are preserved. Mapping logic moves into `mappedBy`, while `one()` returns an `Optional` for a single result. If a query can return multiple records, use `all()` or `first()` matching the result contract. `one()` is appropriate when the query must return at most one record; do not use it for queries that may return multiple rows.

Benefits of migrating:

- The client joins Spring-managed transactions when configured with SDN's `Driver`.
- No need to manually open and close sessions in every method.
- Parameters are bound separately from the Cypher string, avoiding string concatenation of input data.
- You can define custom DTO mapping without creating entities solely to receive results.
- Matching imperative and reactive APIs are available.

`Neo4jClient` is mapping-agnostic. It does not understand `@Node`, `@Relationship`, or entity constructors. If the result is a domain entity, consider repository `@Query` or `Neo4jTemplate` rather than rewriting a full entity mapper by hand.

## 5. Using Neo4jClient for Projections and Custom Cypher

A reporting read use case rarely needs the full graph. It can return a flat DTO:

~~~java
import java.util.List;

public record TeamMemberCount(String teamName, long memberCount) {
}
~~~

~~~java
public List<TeamMemberCount> countMembersByTeam() {
    return client.query("""
            MATCH (t:Team)<-[:MEMBER_OF]-(p:Person)
            RETURN t.name AS teamName, count(p) AS memberCount
            ORDER BY teamName
            """)
        .fetchAs(TeamMemberCount.class)
        .mappedBy((typeSystem, record) -> new TeamMemberCount(
            record.get("teamName").asString(),
            record.get("memberCount").asLong()
        ))
        .all()
        .stream()
        .toList();
}
~~~

This is an ideal fit for the client: the output is reporting data and does not need graph entity hydration. DTO mapping is the application code's responsibility, so verify aliases, data types, and nullability for each returned column.

If you do not need records and only want the summary/counters of a write command, use `run()`:

~~~java
var summary = client.query("""
        MATCH (p:Person {personId: $personId})
        SET p.status = $status
        """)
    .bind(personId).to("personId")
    .bind("ACTIVE").to("status")
    .run();

long propertiesSet = summary.counters().propertiesSet();
~~~

In the imperative client, `run()` executes the query immediately and returns the summary. In the reactive client, `run()` returns a publisher; the query executes only when the publisher is subscribed to. Do not call `subscribe()` inside a service just to fire off a reactive operation and discard the publisher.

## 6. Migrating to Neo4jTemplate When Preserving Domain Mapping

If existing Driver code reads or writes the graph and manually translates records into domain objects, `Neo4jTemplate` can replace that manual mapping. The template knows SDN's mapping metadata and operates on entities annotated with `@Node`.

Example reading and saving a domain object:

~~~java
import java.util.Optional;
import org.springframework.data.neo4j.core.Neo4jTemplate;
import org.springframework.stereotype.Service;

@Service
public class PersonGraphService {

    private final Neo4jTemplate template;

    public PersonGraphService(Neo4jTemplate template) {
        this.template = template;
    }

    public Optional<Person> findPerson(String personId) {
        return template.findById(personId, Person.class);
    }

    public Person save(Person person) {
        return template.save(person);
    }
}
~~~

`findById` takes both the ID and the domain class because the template is not bound to a single entity type like a repository. `save` uses SDN metadata to persist the entity along with relationships declared in the mapping. Ensure the domain type has `@Node`, the ID is properly declared, and relationships match the graph model.

The template fits well when:

- A service works across multiple entity types without wanting a separate repository per type.
- Queries must be built dynamically while results still need mapping into domain objects.
- You need to save or read graph objects via the mapping context without a repository abstraction.
- You want to use SDN's fluent operations.

When you need a stable, domain-expressive API for a specific aggregate, a repository is usually easier to understand and test than calling the template directly from every service.

## 7. Migrating Standard CRUD to Repositories

For repetitive domain operations, repositories eliminate most data-access boilerplate:

~~~java
import java.util.Optional;
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository
        extends Neo4jRepository<Person, String> {

    Optional<Person> findByEmail(String email);
}
~~~

The service uses pure domain vocabulary:

~~~java
@Service
public class PersonService {

    private final PersonRepository people;

    public PersonService(PersonRepository people) {
        this.people = people;
    }

    public Person requireByEmail(String email) {
        return people.findByEmail(email)
            .orElseThrow(() -> new IllegalArgumentException("Person not found"));
    }
}
~~~

Repository derived queries work well when search criteria are clearly expressible via method names. If Cypher is complex or needs projection control, declare `@Query`:

~~~java
import java.util.Optional;
import org.springframework.data.neo4j.repository.query.Query;

public interface PersonRepository
        extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (p:Person {personId: $personId})
        RETURN p
        """)
    Optional<Person> findGraphByPersonId(String personId);
}
~~~

For custom queries returning domain objects with relationships, design the result shape according to SDN mapping requirements. Typically, each root node needs one record, with related nodes and relationships aggregated via `collect()` into collections within that record. Returning multiple rows repeating the same root node can cause mapping to produce duplicate entities or fail to reconstruct the graph accurately.

Repositories can also be extended with custom repository fragments. This lets you combine standard CRUD APIs with specialized queries powered by `Neo4jClient` or `Neo4jTemplate` while keeping services dependent on a single repository interface.

## 8. Combining Repositories with Custom Fragments

When a repository is already the primary entry point for an aggregate but one specialized reporting query is needed, you do not have to create another public persistence service:

~~~java
import java.util.List;
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonSearch {
    List<PersonSummary> searchByRegion(String region);
}

public interface PersonRepository
        extends Neo4jRepository<Person, String>, PersonSearch {
}
~~~

The fragment implementation uses the client:

~~~java
import java.util.List;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

@Repository
public class PersonSearchImpl implements PersonSearch {

    private final Neo4jClient client;

    public PersonSearchImpl(Neo4jClient client) {
        this.client = client;
    }

    @Override
    public List<PersonSummary> searchByRegion(String region) {
        return client.query("""
                MATCH (p:Person)
                WHERE p.region = $region
                RETURN p.personId AS personId, p.name AS name
                ORDER BY p.name
                """)
            .bind(region).to("region")
            .fetchAs(PersonSummary.class)
            .mappedBy((typeSystem, record) -> new PersonSummary(
                record.get("personId").asString(),
                record.get("name").asString()
            ))
            .all()
            .stream()
            .toList();
    }
}
~~~

The implementation class follows the repository fragment naming convention—here `PersonSearchImpl`. Callers then use `PersonRepository` for both CRUD operations and specialized queries. If custom logic grows large, split fragments into smaller interfaces to avoid turning one repository into a dumping ground for every query.

## 9. Keeping Transactions Consistent During Migration

This is the most critical area to watch when a service uses both raw Driver calls and SDN.

`Neo4jClient`, `Neo4jTemplate`, and repositories configured by SDN can participate in Spring-managed transactions. For example:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TeamMembershipService {

    private final PersonRepository people;
    private final Neo4jClient client;

    public TeamMembershipService(
            PersonRepository people,
            Neo4jClient client) {
        this.people = people;
        this.client = client;
    }

    @Transactional
    public void renamePersonAndAudit(String personId, String newName) {
        Person person = people.findById(personId)
            .orElseThrow();
        person.setName(newName);
        people.save(person);

        client.query("""
                MATCH (p:Person {personId: $personId})
                CREATE (p)-[:HAS_AUDIT_EVENT]->(
                    :AuditEvent {eventType: 'PERSON_RENAMED'}
                )
                """)
            .bind(personId).to("personId")
            .run();
    }
}
~~~

Because the repository and client share SDN's Driver and transaction manager infrastructure, both operations execute within the same Neo4j transaction. If either operation throws an exception triggering rollback, changes from both are rolled back.

Conversely, a direct `driver.session()` call inside a `@Transactional` method does not automatically participate in the Spring transaction. If code calls `session.executeWrite()` separately, that operation has its own independent transaction and commit/rollback lifecycle. When the outer Spring transaction rolls back, an already-committed separate Driver transaction will not automatically undo its changes.

Therefore:

- Use client/template/repositories for operations that must share a transaction with SDN services.
- Keep direct Driver calls behind an independent boundary if they need separate transaction management.
- Do not assume two transaction managers automatically coordinate atomically just because they connect to the same Neo4j DBMS.
- If you must use the Driver directly in a multi-step flow, explicitly design commit ordering, compensation, or idempotency.

If legacy code uses Driver-managed transactions such as `executeRead` or `executeWrite`, note that the Driver can automatically retry callbacks on transient failures. Moving to Spring `@Transactional` does not automatically preserve that retry policy. Decide whether retries are still required, place them at the right boundary, and ensure the operation can be retried safely.

## 10. Distinguishing Imperative and Reactive When Migrating APIs

SDN provides two corresponding API sets:

| Imperative | Reactive |
|---|---|
| `Neo4jClient` | `ReactiveNeo4jClient` |
| `Neo4jTemplate` | `ReactiveNeo4jTemplate` |
| `Neo4jRepository` | `ReactiveNeo4jRepository` |
| `Optional<T>`, `List<T>` | `Mono<T>`, `Flux<T>` |
| Executes when terminal method is called | Executes when publisher is subscribed to |

The two clients share a similar vocabulary but are not API-compatible. With the reactive client, queries do not execute until the publisher is subscribed to, and publishers are typically subscribed to only once. Compose publishers using `map`, `flatMap`, `then`, and return them to the caller.

Do not call `block()` or manually invoke `subscribe()` to make reactive code look imperative. Avoid mixing imperative and reactive database access in the same application without a clear architectural reason; pick one consistent programming model for services and transaction boundaries.

## 11. Preserving Cypher and Mapping Behavior During Migration

Migrating from the Driver to SDN is more than renaming classes. Verify differences in data and behavior:

### IDs and Domain Mapping

- Keep the same business keys or internal IDs used by legacy code.
- Confirm `@Id`, `@GeneratedValue`, and `@Property` map the right node properties.
- Verify labels and relationship types match the existing graph.
- If relationship properties exist, verify the model uses `@RelationshipProperties`, `@RelationshipId`, and `@TargetNode` properly.

### Query Results

- The Driver returns records and legacy code picks columns manually; the client can likewise map manually to DTOs.
- Template/repositories use SDN's mapping context, so they require the proper result shape to construct entity graphs.
- For custom queries returning aggregates with multiple relationships, avoid repeating the same root node across multiple records; use `collect()` for related nodes/relationships where appropriate.
- Verify nulls, empty collections, numeric types, temporal values, and spatial values do not change unexpectedly.

### Data Writes

- Compare exact `MERGE`, `CREATE`, `SET`, `DELETE`, and filter conditions against legacy code.
- Do not assume `template.save(entity)` is equivalent to every handwritten `MERGE` query. Entity-mapped saves can write relationships belonging to the graph described by the object.
- For specialized updates or operations touching data outside the aggregate mapping, keep explicit Cypher in `Neo4jClient` or repository `@Query`.
- Verify query counters, counts of created/updated/deleted nodes, relationships, properties, and idempotency.

## 12. Binding Parameters and Handling Dynamic Query Parts Safely

When migrating code, avoid concatenating input data directly into Cypher:

~~~java
// Not recommended: concatenating input into the query
String cypher = "MATCH (p:Person {name: '" + name + "'}) RETURN p";
~~~

Use named parameters:

~~~java
client.query("""
        MATCH (p:Person {name: $name})
        RETURN p
        """)
    .bind(name).to("name")
    .fetch()
    .all();
~~~

Parameterizing values does not mean labels, relationship types, or property names can be parameterized. If a query needs dynamic labels or types, use an allowlist of valid values and an appropriate literal/query builder mechanism from SDN/Cypher DSL. Never accept arbitrary label or relationship type names directly from requests.

## 13. Step-by-Step Migration Roadmap

A safe roadmap can be broken into small waves:

1. **Inventory Driver calls:** document Cypher, parameters, database names, results, transaction boundaries, retries, bookmarks, and specialized Driver features.
2. **Define the domain model:** choose which entities need `@Node`, which IDs to retain, which relationships to map, and where aggregate roots lie.
3. **Categorize by use case:** CRUD/derived queries to repositories; Cypher queries returning DTOs to client; dynamic domain mapping operations to template; low-level features kept on Driver.
4. **Pick a simple read flow:** migrate to a repository or client, keeping query semantics identical and comparing returned data.
5. **Migrate write flows:** verify `CREATE`/`MERGE`/`SET`, transactions, rollbacks, and query counters before enabling for live traffic.
6. **Move transaction boundaries to services:** group repository/client/template calls inside Spring-managed transactions where atomicity is required.
7. **Migrate remaining use cases in batches:** prioritize groups sharing mappings and query shapes; do not swap the entire API in one batch.
8. **Monitor after each migration:** latency, errors, connection counts, transaction rollbacks, created/updated data, and query plans.
9. **Remove legacy code after verification:** delete session helpers, mappers, or Driver repository wrappers only once no callers remain.

Do not run two write flows in parallel against the same data just to compare results; doing so can create duplicate nodes/relationships or double side effects. If shadow comparison is needed, run only safe read queries and throttle load.

## 14. Testing Before and After Migration

For each use case, keep a representative test dataset and verify:

| Test Group | What to Compare |
|---|---|
| Read semantics | Result count, ordering if applicable, null/empty values, hydrated relationships |
| Write semantics | Created, updated, or deleted nodes/relationships/properties |
| Transactions | Commit on success, rollback when an intermediate step fails |
| Concurrency | Two concurrent requests updating the same node and retries |
| Mapping | IDs, enums, temporal, spatial, collections, and relationship properties |
| Performance | p50/p95, records, payload size, DB hits, and allocations if needed |
| Operational | Logs, metrics, timeouts, pool usage, and database selection |

If using repository `@Query`, verify the query returns the right record shape for SDN. If using `Neo4jClient`, test the mapping function with null values and real data types. If keeping the Driver, confirm sessions and transactions are closed properly.

## 15. Common Mistakes During Migration

| Mistake | Consequence | How to Handle It |
|---|---|---|
| Creating a new `Driver` in every service | Multiple connection pools and transactions out of sync with SDN | Inject the Spring-managed `Driver` bean |
| Assuming direct Driver sessions join `@Transactional` | Driver transactions can commit independently | Use client/template/repositories for operations needing Spring transactions |
| Using `Neo4jClient` and expecting automatic `@Node` mapping | DTOs/entities are not hydrated via mapping context | Provide `mappedBy` manually or use template/repositories |
| Using repositories for every query even when output is just a report | Unnecessary entities and abstractions | Use client with projections |
| Using template for every simple operation | Services become coupled to persistence details | Use repositories for stable domain APIs |
| Migrating a query while altering its result shape | Broken relationship mapping or duplicate entities | Return one record per root node, collect related branches |
| Concatenating input strings into Cypher | Cypher injection risk and escaping bugs | Bind parameters and allowlist dynamic identifiers |
| Using `save` as if it always equals legacy `MERGE` | Graph can mutate according to entity mapping | Compare write semantics and persisted relationships |
| Using reactive client without subscribing/composing the publisher | Query never executes | Return the final publisher and let the caller manage subscription |
| Calling `block()` inside a reactive service | Blocks threads and corrupts transaction context | Use reactive chains end to end |
| Shadow-writing two implementations concurrently | Double side effects and duplicate data | Use shadow reads or compare in a test environment |
| Deleting Driver code before testing transactions | Loss of specialized behavior or changed rollback semantics | Migrate use case by use case, test, and monitor before cleanup |

## 16. Self-Check

1. How does `Neo4jClient` differ from `Neo4jTemplate` at the domain-mapping level?
2. Why are repositories suited for aggregate CRUD and derived queries?
3. When should you keep raw Java Driver usage in a Spring application?
4. Why must the same `Driver` instance be used for the SDN client and transaction manager?
5. What happens if you call `driver.session()` directly inside a `@Transactional` method?
6. Why should queries returning an entity graph pay attention to returning one record per root node?
7. How do you migrate a Driver query returning a DTO to `Neo4jClient` while preserving the Cypher?
8. Why is `template.save(entity)` not automatically equivalent to every handwritten `MERGE` statement?
9. When does the reactive client actually execute a query?
10. Why is shadow-writing unsafe for comparing two implementations?

Migrating from raw Driver usage to SDN should proceed use case by use case. Use repositories for domain persistence, template for flexible domain-mapped operations, client for custom Cypher and projections, and the Driver where low-level APIs are required. Keep a single Spring-managed `Driver`, place operations needing atomicity inside proper transaction boundaries, and verify read/write semantics before removing legacy code.

References:

- [Spring Data Neo4j – Building blocks](https://docs.spring.io/spring-data/neo4j/reference/introduction-and-preface/building-blocks.html)
- [Spring Data Neo4j – Neo4jClient](https://docs.spring.io/spring-data/neo4j/reference/appendix/neo4j-client.html)
- [Spring Data Neo4j – Repositories](https://docs.spring.io/spring-data/neo4j/reference/repositories.html)
- [Spring Data Neo4j – Custom queries](https://docs.spring.io/spring-data/neo4j/reference/appendix/custom-queries.html)
- [Spring Data Neo4j – Neo4jTemplate API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/Neo4jTemplate.html)
- [Spring Boot – Working with Neo4j](https://docs.spring.io/spring-boot/reference/data/nosql.html)
