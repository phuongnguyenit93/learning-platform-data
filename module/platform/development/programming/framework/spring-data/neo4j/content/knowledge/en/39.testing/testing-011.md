# Testing Saving Partially Loaded Data and Preserving Relationships

In Spring Data Neo4j (SDN), `save(entity)` synchronizes the graph in Neo4j with the state of the passed Java object. It is not an HTTP PATCH-style partial field update. When saving an existing node, SDN may delete relationships of types declared in the domain model and recreate them according to the relationships present on the object. Consequently, if the application loads only part of a graph, modifies one property, and saves that object back, unloaded relationships risk being deleted or altered unexpectedly.

This lesson focuses on reproducing that bug, writing integration tests that verify graph state after saving, and choosing the right update strategy when only partial data is available. The goal is to ensure related nodes, relationships, and relationship properties remain intact when a change targets only part of an aggregate.

## 1. Why Can Saving a Partially Loaded Entity Lose Relationships?

Suppose the graph has this structure:

```text
                 (:Person {code: "P-2"})
                         ^
                         | [:KNOWS {since: 2020}]
                         |
(:Person {code: "P-1"})-+
       |                 |
       |                 +----> (:Person {code: "P-3"})
       |                         [:KNOWS {since: 2022}]
       |
       +--[:MEMBER_OF]--> (:Team {code: "T-1"})
```

Node `P-1` has two `KNOWS` relationships and one `MEMBER_OF` relationship. A user only wants to rename `P-1`. If a service constructs a new object containing only `code` and `name`, the relationship collections on the object may be empty or uninitialized. When `repository.save(partialPerson)` is called, SDN has no way to know those relationships were unloaded and meant to be preserved. It treats the object as the desired graph state to save.

SDN documentation describes saving as graph synchronization: updating the node, deleting relationships of mapped types, and recreating the relationships represented on the object. The documentation also advises against loading, manipulating, and saving subgraphs because relationships can be dropped from the database.

Key takeaway: **the absence of a relationship on a Java object does not mean the graph lacks that relationship**. When an object holds only partial data, do not use it as a full write model.

## 2. Distinguishing Full Aggregates, Partial Objects, and Read Projections

These three data representations serve distinct purposes:

| Type | Contents | Should Pass to `repository.save()`? |
|---|---|---|
| Full aggregate/entity | Properties and relationships to be managed in this write are fully loaded | Yes, after mutating the state to persist |
| Partial domain object | Only some properties or relationships provided by a custom query, form, or API request | Should not be saved as a full aggregate |
| Read projection/DTO | Data purely for display, reporting, or specific query results | No; use as a read model |

SDN assumes the domain model passed into save describes the state to synchronize. If a `@Query` returns a partially hydrated domain object and the service subsequently uses that object for a write, properties or relationships omitted by the query may be deleted or overwritten. SDN's FAQ directly warns against this scenario.

Choose one of these approaches:

1. Load the full aggregate portion to be managed, modify that object, and save it.
2. Use a projection as a persistence mask to update only the specified fields/relationships.
3. Use targeted Cypher to update a specific property or relationship precisely.
4. Return a DTO for read queries and never convert a DTO into an entity just to call `save()`.

## 3. Domain Model Used in Testing

The example uses `Person`, `Team`, and a relationship carrying the `since` property.

`Person` entity:

```java
import java.util.LinkedHashSet;
import java.util.Set;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;
import org.springframework.data.neo4j.core.schema.Version;

@Node("Person")
public class Person {

    @Id
    private String code;

    @Version
    private Long version;

    private String name;

    @Relationship(type = "KNOWS", direction = Relationship.Direction.OUTGOING)
    private Set<Friendship> friendships = new LinkedHashSet<>();

    @Relationship(type = "MEMBER_OF", direction = Relationship.Direction.OUTGOING)
    private Team team;

    protected Person() {
    }

    public Person(String code, String name) {
        this.code = code;
        this.name = name;
    }

    public Person(String code, String name, Long version) {
        this.code = code;
        this.name = name;
        this.version = version;
    }

    public String getCode() { return code; }
    public String getName() { return name; }
    public Set<Friendship> getFriendships() { return friendships; }
    public Team getTeam() { return team; }

    public void setName(String name) {
        this.name = name;
    }

    public void setTeam(Team team) {
        this.team = team;
    }

    public void addFriendship(Friendship friendship) {
        friendships.add(friendship);
    }
}
```

`Friendship` relationship entity:

```java
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class Friendship {

    @RelationshipId
    private Long id;

    private Integer since;

    @TargetNode
    private Person person;

    protected Friendship() {
    }

    public Friendship(Person person, Integer since) {
        this.person = person;
        this.since = since;
    }

    public Long getId() { return id; }
    public Integer getSince() { return since; }
    public Person getPerson() { return person; }
}
```

`Team` entity:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Version;

@Node("Team")
public class Team {

    @Id
    private String code;

    @Version
    private Long version;

    private String name;

    protected Team() {
    }

    public String getCode() { return code; }
    public String getName() { return name; }
}
```

`@RelationshipProperties` allows the `KNOWS` relationship to carry its own data such as `since`. When testing relationship preservation, verify both endpoints and relationship properties; counting edges alone can miss cases where a relationship was replaced with a different endpoint or lost its properties.

`Person.code` and `Team.code` are application-assigned business IDs without `@GeneratedValue`. Both entities therefore declare `@Version`: SDN uses version to distinguish new entities from existing ones and to detect concurrent updates. When creating fixture data via Cypher, initialize version to `0`; when creating new entities via SDN, let the framework manage version.

## 4. Repository and Read Projection

Repository managing `Person`:

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (p:Person {code: $code})
        RETURN p.code AS code, p.name AS name, p.version AS version
        """)
    Optional<PersonCard> findCardByCode(@Param("code") String code);

    record PersonCard(String code, String name, Long version) {
    }
}
```

`PersonCard` is a read projection. The query returns only code, name, and version, so it lacks sufficient information to reconstruct `Person`'s relationships. Version is kept so SDN properly identifies the entity with a business ID if a partial object is constructed for a projection-masked write. This is intentional: callers needing only card information do not load the surrounding graph.

Do not change the return type of that query to `Person` solely to call `save()` conveniently. If a method must return a writable domain entity, the custom Cypher must supply enough data to hydrate the full domain model, or the service must reload the full aggregate before writing.

## 5. Preparing a Graph Fixture with Multiple Relationships

Integration tests need an initial graph rich enough to expose relationship deletion:

```cypher
CREATE (p:Person {code: 'P-1', name: 'An', version: 0})
CREATE (f1:Person {code: 'P-2', name: 'Binh', version: 0})
CREATE (f2:Person {code: 'P-3', name: 'Chi', version: 0})
CREATE (t:Team {code: 'T-1', name: 'Platform', version: 0})
CREATE (p)-[:KNOWS {since: 2020}]->(f1)
CREATE (p)-[:KNOWS {since: 2022}]->(f2)
CREATE (p)-[:MEMBER_OF]->(t);
```

The fixture has two `KNOWS` relationships with distinct `since` values and one `MEMBER_OF` relationship. After saving, tests must verify all three relationships still exist and still point to the right nodes.

## 6. Configuring Integration Tests with @DataNeo4jTest and Testcontainers

`@DataNeo4jTest` is Spring Boot's test slice. It configures declared repositories, `Neo4jClient`, templates, and the transaction manager. The test slice does not provide a database by itself; you can connect it to Neo4j Testcontainers or Neo4j Test Harness. Testcontainers fits when testing against an actual Neo4j server.

Reference Maven dependencies (let Spring Boot manage compatible versions):

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-neo4j</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
```

Example test class for Spring Boot 3 and SDN 8.1.x:

```java
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.data.neo4j.core.Neo4jTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.neo4j.Neo4jContainer;

@Testcontainers
@DataNeo4jTest
class PersonSaveRelationshipTests {

    @Container
    static final Neo4jContainer<?> neo4j =
        new Neo4jContainer<>("neo4j:5").withAdminPassword("test-password");

    @DynamicPropertySource
    static void neo4jProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.neo4j.uri", neo4j::getBoltUrl);
        registry.add("spring.neo4j.authentication.username", () -> "neo4j");
        registry.add("spring.neo4j.authentication.password", neo4j::getAdminPassword);
    }

    @Autowired
    PersonRepository personRepository;

    @Autowired
    Neo4jClient neo4jClient;

    @Autowired
    Neo4jTemplate neo4jTemplate;

    @BeforeEach
    void createGraph() {
        neo4jClient.query("MATCH (n) DETACH DELETE n").run();
        neo4jClient.query("""
            CREATE (p:Person {code: 'P-1', name: 'An', version: 0})
            CREATE (f1:Person {code: 'P-2', name: 'Binh', version: 0})
            CREATE (f2:Person {code: 'P-3', name: 'Chi', version: 0})
            CREATE (t:Team {code: 'T-1', name: 'Platform', version: 0})
            CREATE (p)-[:KNOWS {since: 2020}]->(f1)
            CREATE (p)-[:KNOWS {since: 2022}]->(f2)
            CREATE (p)-[:MEMBER_OF]->(t)
            """).run();
    }
}
```

The `@DataNeo4jTest` slice opens an imperative transaction per test by default and rolls it back at the end. This keeps fixtures and test operations in the same transaction. If testing reactive transactions, do not rely on the imperative test transaction; use `TransactionalOperator` or a reactive service with its own transaction boundary.

With Spring Boot 4, the `@DataNeo4jTest` package moved into a dedicated test module. Use imports and dependencies matching your project's Spring Boot version; Testcontainers configuration and testing goals remain the same.

## 7. Helpers to Inspect the Graph Directly After Saving

Do not assert only on the Java object just saved. Query Neo4j again to confirm the actual persisted state:

```java
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

private List<String> friendCodes() {
    return neo4jClient.query("""
            MATCH (:Person {code: 'P-1'})-[:KNOWS]->(friend:Person)
            RETURN friend.code AS code
            ORDER BY code
            """)
        .fetchAs(String.class)
        .mappedBy((typeSystem, record) -> record.get("code").asString())
        .all();
}

private List<Integer> friendshipYears() {
    return neo4jClient.query("""
            MATCH (:Person {code: 'P-1'})-[r:KNOWS]->(:Person)
            RETURN r.since AS since
            ORDER BY since
            """)
        .fetchAs(Integer.class)
        .mappedBy((typeSystem, record) -> record.get("since").asInt())
        .all();
}

private List<String> teamCodes() {
    return neo4jClient.query("""
            MATCH (:Person {code: 'P-1'})-[:MEMBER_OF]->(team:Team)
            RETURN team.code AS code
            ORDER BY code
            """)
        .fetchAs(String.class)
        .mappedBy((typeSystem, record) -> record.get("code").asString())
        .all();
}

private void assertOriginalRelationshipsArePresent() {
    assertThat(friendCodes()).containsExactly("P-2", "P-3");
    assertThat(friendshipYears()).containsExactly(2020, 2022);
    assertThat(teamCodes()).containsExactly("T-1");
}
```

These helpers verify:

- Both `KNOWS` endpoints match.
- Each relationship's `since` property matches.
- The linked `Team` node matches.

Verifying endpoints and relationship properties matters more than just checking edge counts. If a relationship is deleted and recreated pointing to a different node, the count might match while the graph is corrupted.

## 8. Testing Save After Loading the Full Aggregate

The standard safe path is loading the entity using an SDN-generated repository query, modifying the loaded object, and saving it back:

```java
import org.junit.jupiter.api.Test;

@Test
void saveFullyLoadedPersonShouldPreserveAllRelationships() {
    Person person = personRepository.findById("P-1").orElseThrow();

    assertThat(person.getFriendships()).hasSize(2);
    assertThat(person.getTeam().getCode()).isEqualTo("T-1");

    person.setName("An Nguyen");
    personRepository.save(person);

    assertThat(neo4jClient.query("""
            MATCH (p:Person {code: 'P-1'})
            RETURN p.name AS name
            """)
        .fetchAs(String.class)
        .mappedBy((typeSystem, record) -> record.get("name").asString())
        .one()).contains("An Nguyen");

    assertOriginalRelationshipsArePresent();
}
```

Repository `findById` uses mapping metadata to generate queries for the entity and all relationships declared in the domain model. When the aggregate is fully loaded, updating `name` and saving synchronizes object state without losing existing links.

Do not assume every custom query loads as completely as an SDN-generated query. If an entity has multiple relationship branches or deep graphs, clearly define aggregate boundaries and which data must be loaded prior to writing.

## 9. Testing Persistence Projections for Partial Updates

When a use case only needs to update the name, you can use `Neo4jTemplate.saveAs` with a projection acting as a persistence mask.

Projection containing only the `name` property:

```java
public interface PersonNameProjection {
    String getName();
}
```

The test creates an object with only code and name, then instructs SDN to save only properties declared in the projection:

```java
@Test
void saveAsNameProjectionShouldLeaveRelationshipsUntouched() {
    PersonCard current = personRepository.findCardByCode("P-1").orElseThrow();
    Person partialPerson = new Person(
        current.code(), "An Updated By Projection", current.version()
    );

    PersonNameProjection saved =
        neo4jTemplate.saveAs(partialPerson, PersonNameProjection.class);

    assertThat(saved.getName()).isEqualTo("An Updated By Projection");
    assertOriginalRelationshipsArePresent();
}
```

`saveAs(instance, projectionType)` updates only properties and relationships defined by the projection. Here the projection includes only `name`, so `KNOWS` and `MEMBER_OF` relationships fall outside the update scope. This is the right pattern for intentional partial writes without letting SDN treat missing fields as graph state to delete.

If a projection includes an association, that association enters the write scope and will be synchronized with the object's data. Therefore, do not include a relationship in a projection if the request does not intend to update that relationship.

Never reuse the object returned from a projection save as if it were fully hydrated. SDN warns that the returned object may remain partial; if you need to perform a subsequent full-aggregate write, reload the full entity first.

## 10. Testing Custom Queries Returning Read Models Only

Custom queries can return DTOs/projections when callers only need a subset of data:

```java
@Test
void customReadProjectionShouldNotBeUsedAsWriteAggregate() {
    PersonRepository.PersonCard card =
        personRepository.findCardByCode("P-1").orElseThrow();

    assertThat(card.code()).isEqualTo("P-1");
    assertThat(card.name()).isEqualTo("An");
    assertOriginalRelationshipsArePresent();
}
```

`PersonCard` is not a `Person`, so the repository API prevents accidentally calling `save(card)`. When an update is needed after reading the card, you can:

- Call a command service that loads the full `Person`, applies changes, and saves.
- Use `Neo4jTemplate.saveAs` with a projection explicitly specifying updatable fields.
- Use Cypher to update a specific property.

This separates read models from write models: read queries stay optimized and return minimal data, while write operations have full context to preserve graph consistency.

## 11. Testing Updating a Single Property with Targeted Cypher

If you only need to change one scalar property without synchronizing an entire object graph, you can use `Neo4jClient`:

```java
@Test
void targetedCypherUpdateShouldPreserveUnrelatedRelationships() {
    neo4jClient.query("""
            MATCH (p:Person {code: $code})
            SET p.name = $name
            """)
        .bind("P-1").to("code")
        .bind("An Updated By Cypher").to("name")
        .run();

    assertOriginalRelationshipsArePresent();
}
```

The query updates only `p.name`; it neither deletes nor recreates relationships. `Neo4jClient` integrates with Spring transaction management, allowing it to join the active transaction. If using the raw Driver and opening separate sessions/transactions manually, manage transaction boundaries explicitly and do not assume it joins Spring's transaction.

With custom Cypher, the application is responsible for audit fields, callbacks, or domain events that the query bypasses. Tests should verify those required side effects separately.

## 12. Testing Against Relationship Overwrites When Using @Query

SDN recommends using `@Query` when results match the domain model shape or when the application guarantees partially mapped objects are not passed to writes. If a custom query returns only part of an entity, treat it as a read-only result.

In the card query from the repository section above, only `code`, `name`, and `version` are returned. Do not write:

```java
// Anti-pattern: do not treat an object holding only code/name as a full aggregate.
PersonCard card = personRepository.findCardByCode("P-1").orElseThrow();
Person partial = new Person(card.code(), "An Updated", card.version());
personRepository.save(partial);
```

That object carries neither `friendships` nor `team`. On save, SDN cannot infer which old relationships to keep. Replace it with one of the tested alternatives:

```java
// Full aggregate update
Person full = personRepository.findById("P-1").orElseThrow();
full.setName("An Updated");
personRepository.save(full);
```

Or:

```java
// Partial update with explicit persistence mask
PersonCard card = personRepository.findCardByCode("P-1").orElseThrow();
Person partial = new Person(card.code(), "An Updated", card.version());
neo4jTemplate.saveAs(partial, PersonNameProjection.class);
```

Or targeted Cypher as shown in the previous section. Regression tests must verify that endpoints and relationship properties remain intact across every permitted write path.

## 13. Testing Relationship Properties and Multiple Relationship Types

When an entity includes relationship entities, verify everything thoroughly:

1. Number of relationships.
2. Target node code/ID of each relationship.
3. Relationship properties, such as `since`, `role`, `weight`, or `createdAt`.
4. Relationship direction according to the mapping.
5. Other relationship types on the same node remain unaffected.

Example checking `KNOWS`:

```cypher
MATCH (p:Person {code: 'P-1'})-[r:KNOWS]->(friend:Person)
RETURN friend.code AS friendCode, r.since AS since
ORDER BY friendCode;
```

Expected results:

| friendCode | since |
|---|---:|
| `P-2` | 2020 |
| `P-3` | 2022 |

Example checking an independent relationship type:

```cypher
MATCH (p:Person {code: 'P-1'})-[:MEMBER_OF]->(team:Team)
RETURN team.code AS teamCode;
```

If a test only counts total relationships, replacing a `KNOWS` edge with a `MEMBER_OF` edge could still yield the same total edge count. Always assert per type and per specific endpoint.

## 14. Testing Bidirectional Relationships or Two Fields Mapping the Same Type

When a domain model has multiple properties mapping the same relationship type, you must clearly understand which property owns managing the link. If one side is fully loaded while the opposite side is an empty collection due to custom mapping, saving can cause the two descriptions to overwrite each other.

Tests should:

- Explicitly verify `direction` on `@Relationship`.
- Test queries along outgoing and incoming directions per the model.
- Avoid declaring two independent collections managing the same relationship type without an explicit mapping design.
- Test save operations from both start and end nodes if the application permits updates from both sides.
- Verify relationship properties are not lost when saving from the opposite side.

Do not infer relationship direction from Java field names. Direction in the graph is determined by `@Relationship(direction = ...)` and actual Cypher patterns.

## 15. Aggregate Boundaries and Load/Save Scope

For large graphs, loading every relationship of every node can be very expensive. SDN supports aggregate boundaries in `@Node` to define limits where mapping stops traversing certain related entities. Projections can also limit which fields and relationships are loaded or saved.

These are two distinct tools:

- **Aggregate boundary:** defines mapping boundaries at the entity model level.
- **Projection:** defines a specific view or persistence mask for a use case.

When an association lies outside the aggregate boundary, do not assume it was fully loaded just because the root entity was loaded. If a use case needs to mutate that association, query or load it explicitly and re-verify after saving.

Do not use aggregate boundaries to hide the fact that a use case updates a relationship without loading its data. Tests must clearly specify which boundaries are managed and which relationships must stay intact.

## 16. Testing Optimistic Locking When Multiple Requests Update Concurrently

Partial saves and concurrent saves are distinct problems that can combine. If two requests load the same `Person`, each modifies a part of the graph and saves, the second request could overwrite state just committed by the first request.

SDN supports optimistic locking via `@Version` on a `Long` field:

```java
@Node("Person")
public class VersionedPerson {

    @Id
    private String code;

    @Version
    private Long version;

    private String name;
}
```

When the current version no longer matches the version carried by the entity, saving throws `OptimisticLockingFailureException`. The application must reload current data, reapply the command against fresh state, and retry according to business policy.

The `Person` and `Team` entities in the opening examples use `String` business IDs and thus declare `@Version`. When creating fixtures directly via Cypher, set initial version (`0`) so SDN recognizes the node as an existing entity. When creating new entities via repository/template, let SDN initialize version automatically; never manually increment version in business code.

Optimistic locking does not replace loading all relationships required for a save. It detects version conflicts, but cannot infer which relationships were omitted from a partial object.

## 17. Testing Transaction Rollback When Part of the Graph Is Invalid

A save operation can update a node and multiple relationships. If a step inside the transaction fails, tests must verify the graph is not left half-updated.

Service test example:

```java
@Test
void failedUpdateShouldRollbackNodeAndRelationshipChanges() {
    Person person = personRepository.findById("P-1").orElseThrow();
    person.setName("Should Not Persist");

    assertThatThrownBy(() -> personCommandService.updateAndFail(person))
        .isInstanceOf(IllegalStateException.class);

    Person reloaded = personRepository.findById("P-1").orElseThrow();
    assertThat(reloaded.getName()).isEqualTo("An");
    assertOriginalRelationshipsArePresent();
}
```

This example assumes `updateAndFail` runs in a Spring transaction, saves the entity, and throws an unchecked exception before commit. The test must confirm both properties and relationships rolled back. If the test slice opens a transaction for the test itself, service operations must join the test transaction or the test must configure a suitable separate transaction boundary.

## 18. Key Assertions for Regression Tests

A thorough relationship-preservation test should verify multiple layers of data:

| Assertion | What It Proves |
|---|---|
| Root node property | Target field was updated and persisted |
| Unrelated properties | Other fields were not cleared or overwritten |
| Relationship count by type | No links were dropped or duplicated |
| Endpoint ID/code | Relationships still point to the right nodes |
| Relationship properties | Edge metadata remained intact |
| Other relationship types | Updating one link type did not affect other types |
| Relationship direction | Links were not accidentally recreated in reverse |
| Transaction rollback | No partial updates remain when a transaction fails |
| Optimistic lock | Concurrent updates are caught instead of silently overwriting |

Do not assert only node counts or inspect in-memory Java objects. Query the graph with `Neo4jClient` after saving to verify persisted database state.

## 19. Write-Path Testing Matrix

| Write Path | Input Data | Outcome to Verify |
|---|---|---|
| `repository.save(fullEntity)` | Entity loaded with all managed properties and relationships | Change saved; unchanged links remain intact |
| `repository.save(partialEntity)` | Entity containing only ID and some scalar fields | Not a valid write path; regression tests must expose relationship loss risk |
| `Neo4jTemplate.saveAs(entity, Projection.class)` | Partial entity and projection restricting fields explicitly | Only fields/relationships in the projection are updated |
| Repository returning DTO projection | Custom query returning partial data | DTO reads accurately; never converted into an aggregate for saving |
| `Neo4jClient` targeted Cypher | Query setting only one property | Relationships outside query scope remain untouched |
| Custom query returning full domain type | Query returns enough nodes/relationships to hydrate entity | Subsequent save preserves graph per domain model |
| Transaction rollback | Save followed by failure | Node properties and relationships roll back together |
| Concurrent save | Two transactions using the same stale version | Second transaction receives optimistic locking failure |

## 20. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Save renames node but loses friends | Newly constructed entity has empty relationship collection | Load full aggregate or use `saveAs` with scalar projection |
| Relationships deleted after custom `@Query` | Query only hydrated part of the domain object | Return DTO or write query hydrating full aggregate before writing |
| Relationship count unchanged yet endpoints are wrong | Test only checked edge counts | Assert list of target node IDs/codes |
| Relationship properties lost | Mapping or projection omitted needed relationship properties | Use `@RelationshipProperties` and assert edge properties |
| Another relationship type was deleted | Save synchronizes all associations declared on the entity | Check every relationship field on the aggregate |
| `saveAs` still updates an unintended association | Projection accidentally declared that association | Narrow the projection and test the mask |
| Reusing object returned from `saveAs` for next save loses data | Returned object is not fully hydrated | Reload full entity or keep using explicit persistence projections |
| Read-model query used as write model | Repository returns domain entity even though query loads partial fields | Use dedicated DTO/interface projection for read paths |
| Test passes yet persisted graph is wrong | Assertions checked only in-memory objects | Re-query Neo4j to assert persisted state |
| Reactive test fails to roll back as expected | Imperative `@Transactional` test applied to reactive flow | Use `TransactionalOperator` or reactive service transaction boundary |
| Concurrent updates overwrite each other | Missing optimistic locking or ignored version conflict | Use `@Version`, reload, and reapply command |

## 21. Workflow for Testing Saving Partially Loaded Data

1. Build a graph fixture with at least two relationship types, multiple endpoints, and relationship properties.
2. Record initial state via independent Cypher: endpoints, types, directions, and edge properties.
3. Test the full-aggregate save path: load via repository, modify scalar field, save, and verify graph.
4. Test partial writes with `Neo4jTemplate.saveAs` using a projection containing only fields to change.
5. Test custom queries returning DTOs and ensure DTOs are not treated as domain entities for saving.
6. If using targeted Cypher, verify the query updates only the requested properties/relationships.
7. Test rollback to ensure nodes and relationships revert together to pre-transaction state.
8. Test optimistic locking when multiple requests can update the same aggregate.
9. After each save, query Neo4j again and compare endpoints/properties against the initial fixture.
10. Run tests on Neo4j Testcontainers or Test Harness compatible with your application's server version.

## 22. Self-Check

1. Why should `repository.save()` not be treated like an HTTP PATCH?
2. How does SDN synchronize relationships of an existing entity during save?
3. Why can a partial object cause unloaded relationships to be deleted?
4. What is the difference between a full aggregate, a partial domain object, and a read projection?
5. Why can a custom `@Query` returning a partial domain type cause data loss if saved back?
6. How does `Neo4jTemplate.saveAs(entity, Projection.class)` restrict the write scope?
7. Why must tests verify relationship endpoints and properties instead of only counting edges?
8. When should `Neo4jClient` be used to update a single property?
9. How does an aggregate boundary differ from a projection persistence mask?
10. Why does `@Version` not eliminate the need to load all relationships required for a save?
11. What infrastructure does `@DataNeo4jTest` provide, and does it create a database automatically?
12. Why do reactive tests require a different transaction setup than imperative tests?

## References

- [Spring Data Neo4j — Query Creation: Save and Load](https://docs.spring.io/spring-data/neo4j/reference/appendix/query-creation.html)
- [Spring Data Neo4j — FAQ: Custom queries and partial domain mapping](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j — Projections and Persistence of Projections](https://docs.spring.io/spring-data/neo4j/reference/projections/sdn-projections.html)
- [Spring Data Neo4j — Neo4jTemplate API: save, saveAs, and saveAllAs](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/Neo4jTemplate.html)
- [Spring Data Neo4j — With Spring Boot and @DataNeo4jTest](https://docs.spring.io/spring-data/neo4j/reference/testing/testing-with-spring-boot.html)
- [Spring Data Neo4j — Optimistic Locking](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
