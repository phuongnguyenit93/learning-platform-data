# Testing Dynamic Relationships, Relationship Properties, and Multiple Relationships Between the Same Pair of Nodes

In a Neo4j graph, two nodes can be connected by multiple relationships. Those relationships can have different types, or the same type while carrying different properties. Spring Data Neo4j (SDN) also supports dynamic relationships, where the relationship type comes from the key of a `Map` rather than being fixed with `@Relationship`.

These structures must be tested against a real database compatible with your target Neo4j version. Unit tests checking only Java objects cannot confirm that SDN writes the right relationship types, preserves relationship properties, or hydrates multiple edges between the same pair of nodes. A solid integration test needs to write the graph, read it back via the repository, and verify the graph structure directly using Cypher.

## 1. Three Cases to Distinguish

Before writing tests, determine what kind of relationship the domain model needs to represent:

| Case | Graph Example | SDN Mapping Approach |
|---|---|---|
| Dynamic relationship type | One Person `MENTORS` another Person; the same node can also have type `COLLABORATES_WITH` | `Map<String, Person>` or `Map<Enum, Person>`; the key is the relationship type |
| Relationship with properties | `CONNECTED_TO {channel: 'EMAIL', status: 'ACTIVE'}` | `@RelationshipProperties`, `@TargetNode`, and `@RelationshipId` |
| Multiple relationships of the same type between the same two nodes | Two `CONNECTED_TO` edges from A to B, one via EMAIL and one via CHAT | Collection of relationship-properties objects, each edge with its own internal ID |

Dynamic relationship types and relationship properties are two distinct mechanisms. A dynamic relationship map selects the type by key and points to a target node. When each edge needs its own properties, use `@RelationshipProperties` with an explicitly declared relationship type. Do not turn a dynamic map into a container for edge metadata that SDN does not support.

## 2. Domain Model for Testing

The example uses `Person` as the node. A person can have multiple `CONNECTED_TO` connections; each connection carries `channel` and `status`. In addition, the person has two dynamic relationship types such as `MENTORS` and `COLLABORATES_WITH`.

### Person Node

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;
import org.springframework.data.neo4j.core.schema.Relationship.Direction;

@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    private String name;

    @Relationship(type = "CONNECTED_TO", direction = Direction.OUTGOING)
    private List<Connection> connections = new ArrayList<>();

    // Map keys represent dynamic relationship types; do not place @Relationship on this field.
    private Map<String, Person> dynamicRelationships = new HashMap<>();

    protected Person() {
    }

    public Person(String name) {
        this.name = name;
    }

    public Long getId() { return id; }
    public String getName() { return name; }
    public List<Connection> getConnections() { return connections; }
    public Map<String, Person> getDynamicRelationships() { return dynamicRelationships; }

    public void addConnection(Connection connection) {
        connections.add(connection);
    }

    public void addDynamicRelationship(String type, Person target) {
        dynamicRelationships.put(type, target);
    }
}
```

SDN supports dynamic relationships via `Map<String, AnnotatedDomainClass>` or `Map<Enum, AnnotatedDomainClass>`. Keys serve as relationship types, so do not configure `@Relationship(type = ...)` on the map property. The example uses `String` so types can be provided by the domain model; if the set of types is fixed, an enum helps reduce typos.

The map above represents one target node per key. If a relationship type must point to multiple nodes, use a collection relationship with a static type or another suitable domain design rather than assuming this map automatically represents a list of targets.

### Connection Relationship Properties

```java
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class Connection {

    @RelationshipId
    private Long id;

    private String channel;
    private String status;

    @TargetNode
    private Person target;

    protected Connection() {
    }

    public Connection(Person target, String channel, String status) {
        this.target = target;
        this.channel = channel;
        this.status = status;
    }

    public Long getId() { return id; }
    public Person getTarget() { return target; }
    public String getChannel() { return channel; }
    public String getStatus() { return status; }

    public void setStatus(String status) {
        this.status = status;
    }
}
```

`@RelationshipProperties` marks the class describing edge data. The class needs exactly one `@TargetNode` field identifying the node at the other end and one `@RelationshipId` field so SDN recognizes the internal relationship when writing. This ID is managed by SDN/Neo4j; do not use it as a business code or assign values to it manually.

### Repository

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, Long> {
    Optional<Person> findOneByName(String name);
}
```

## 3. Setting Up Neo4j for Integration Tests

`@DataNeo4jTest` is the test slice that configures SDN's mapping context, repositories, templates, client, and transaction manager. This annotation does not provide a database on its own; tests must connect to Neo4j Testcontainers or Neo4j Test Harness.

Example using Testcontainers and `@DynamicPropertySource`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.boot.data.neo4j.test.autoconfigure.DataNeo4jTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.neo4j.Neo4jContainer;

@DataNeo4jTest
@Testcontainers
class RelationshipMappingTest {

    @Container
    static final Neo4jContainer<?> neo4j =
            new Neo4jContainer<>("neo4j:5")
                    .withAdminPassword("test-password");

    @DynamicPropertySource
    static void neo4jProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.neo4j.uri", neo4j::getBoltUrl);
        registry.add("spring.neo4j.authentication.username", () -> "neo4j");
        registry.add("spring.neo4j.authentication.password", neo4j::getAdminPassword);
    }

    @Autowired
    PersonRepository people;

    @Autowired
    Neo4jClient neo4jClient;
}
```

With Spring Boot 4, `@DataNeo4jTest` belongs to package `org.springframework.boot.data.neo4j.test.autoconfigure` and the corresponding Neo4j test module. With Spring Boot 3.x, the standard package is `org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest`, provided via `spring-boot-starter-test`. Use the exact package and dependencies matching your application's major version.

Pin the Neo4j image to a version compatible with SDN and production instead of letting tags float in the CI pipeline. The container lets tests run against a real database, verifying mapping and Cypher instead of only verifying mocks.

## 4. Testing Saving and Reloading Multiple Relationships Between the Same Pair of Nodes

The following test methods belong inside the `RelationshipMappingTest` class from the configuration section. The first test creates a source node and a target node. It then attaches two relationships of the same type `CONNECTED_TO` from source to the same target node, each edge having different `channel` and `status` values.

```java
@Test
void savesAndReloadsParallelRelationshipsWithDifferentProperties() {
    Person target = people.save(new Person("target"));
    Person source = new Person("source");

    source.addConnection(new Connection(target, "EMAIL", "ACTIVE"));
    source.addConnection(new Connection(target, "CHAT", "PENDING"));

    Person saved = people.save(source);
    Person reloaded = people.findById(saved.getId()).orElseThrow();

    assertThat(reloaded.getConnections())
            .hasSize(2)
            .extracting(Connection::getChannel)
            .containsExactlyInAnyOrder("EMAIL", "CHAT");

    assertThat(reloaded.getConnections())
            .extracting(Connection::getStatus)
            .containsExactlyInAnyOrder("ACTIVE", "PENDING");

    assertThat(reloaded.getConnections())
            .extracting(Connection::getId)
            .doesNotContainNull()
            .doesNotHaveDuplicates();
}
```

What needs confirmation is not merely that the collection has two elements. The test must also confirm that the two relationships have distinct internal IDs and retain each edge's own properties. If mapping leaves only one edge, or both edges share the same metadata, the bug likely lies in collection modeling or relationship identity.

### Verifying the Graph Directly with Cypher

Repository round-trip tests check how SDN hydrates objects. To verify the real database holds two edges, use `Neo4jClient` or `Driver` to read directly:

```java
@Test
void graphContainsTwoConnectedToEdges() {
    Person target = people.save(new Person("target"));
    Person source = new Person("source");
    source.addConnection(new Connection(target, "EMAIL", "ACTIVE"));
    source.addConnection(new Connection(target, "CHAT", "PENDING"));
    people.save(source);

    Long count = neo4jClient.query("""
            MATCH (source:Person {name: $source})
                  -[relationship:CONNECTED_TO]->
                  (target:Person {name: $target})
            RETURN count(relationship) AS total
            """)
            .bind("source").to("source")
            .bind("target").to("target")
            .fetchAs(Long.class)
            .one()
            .orElseThrow();

    assertThat(count).isEqualTo(2L);
}
```

Place both tests in the same class or use a shared fixture to create data before querying. When using the imperative test slice, operations inside a test run inside a test transaction by default and roll back when the test finishes.

## 5. Testing Dynamic Relationship Types

Dynamic relationships use map keys as relationship types. In this example, the same `source` has two different relationship types both pointing to `target`:

```java
@Test
void savesAndReloadsDynamicRelationshipTypes() {
    Person target = people.save(new Person("target"));
    Person source = new Person("source");

    source.addDynamicRelationship("MENTORS", target);
    source.addDynamicRelationship("COLLABORATES_WITH", target);

    Person saved = people.save(source);
    Person reloaded = people.findById(saved.getId()).orElseThrow();

    assertThat(reloaded.getDynamicRelationships())
            .containsKeys("MENTORS", "COLLABORATES_WITH");
    assertThat(reloaded.getDynamicRelationships().get("MENTORS").getId())
            .isEqualTo(target.getId());
    assertThat(reloaded.getDynamicRelationships().get("COLLABORATES_WITH").getId())
            .isEqualTo(target.getId());
}
```

To verify the actual types in the database, query the relationships starting from `source`:

```java
@Test
void dynamicMapKeysBecomeRelationshipTypes() {
    Person target = people.save(new Person("target"));
    Person source = new Person("source");
    source.addDynamicRelationship("MENTORS", target);
    source.addDynamicRelationship("COLLABORATES_WITH", target);
    people.save(source);

    List<String> types = neo4jClient.query("""
            MATCH (:Person {name: $source})-[relationship]->(:Person {name: $target})
            RETURN DISTINCT type(relationship) AS relationshipType
            ORDER BY relationshipType
            """)
            .bind("source").to("source")
            .bind("target").to("target")
            .fetchAs(String.class)
            .all();

    assertThat(types).containsExactly("COLLABORATES_WITH", "MENTORS");
}
```

These two tests verify both directions: the map is hydrated with the right keys, and the keys are genuinely written as relationship types in the graph. Checking only the map right after saving is insufficient if the test never reads back from the database.

## 6. Testing Dynamic Relationships and Relationship Properties Together

A node can carry both a dynamic relationship map and a relationship-properties collection. Verify they do not overwrite each other and that each mechanism retains its own data:

```java
@Test
void keepsDynamicTypesAndParallelRelationshipPropertiesTogether() {
    Person target = people.save(new Person("target"));
    Person source = new Person("source");

    source.addConnection(new Connection(target, "EMAIL", "ACTIVE"));
    source.addConnection(new Connection(target, "CHAT", "PENDING"));
    source.addDynamicRelationship("MENTORS", target);
    source.addDynamicRelationship("COLLABORATES_WITH", target);

    Person saved = people.save(source);
    Person reloaded = people.findById(saved.getId()).orElseThrow();

    assertThat(reloaded.getConnections()).hasSize(2);
    assertThat(reloaded.getDynamicRelationships())
            .containsKeys("MENTORS", "COLLABORATES_WITH");
}
```

After hydration, you can check total relationship count and grouping by type with an independent Cypher query. This catches bugs where one collection writes properly yet the dynamic map drops or alters part of the graph.

## 7. Testing Selective Relationship Updates and Deletions

Relationships with properties often change through business workflows. For instance, a connection status transitions from `PENDING` to `ACTIVE`. When updating an entity, confirm SDN preserves the relationship ID and unrelated properties:

```java
@Test
void updatesOneRelationshipWithoutLosingTheOther() {
    Person target = people.save(new Person("target"));
    Person source = new Person("source");
    source.addConnection(new Connection(target, "EMAIL", "PENDING"));
    source.addConnection(new Connection(target, "CHAT", "ACTIVE"));

    Person saved = people.save(source);
    Long emailRelationshipId = saved.getConnections().stream()
            .filter(connection -> connection.getChannel().equals("EMAIL"))
            .findFirst()
            .orElseThrow()
            .getId();

    saved.getConnections().stream()
            .filter(connection -> connection.getChannel().equals("EMAIL"))
            .findFirst()
            .orElseThrow()
            .setStatus("ACTIVE");

    Person updated = people.save(saved);
    Person reloaded = people.findById(updated.getId()).orElseThrow();

    Connection email = reloaded.getConnections().stream()
            .filter(connection -> connection.getChannel().equals("EMAIL"))
            .findFirst()
            .orElseThrow();
    Connection chat = reloaded.getConnections().stream()
            .filter(connection -> connection.getChannel().equals("CHAT"))
            .findFirst()
            .orElseThrow();

    assertThat(email.getId()).isEqualTo(emailRelationshipId);
    assertThat(email.getStatus()).isEqualTo("ACTIVE");
    assertThat(chat.getStatus()).isEqualTo("ACTIVE");
}
```

When removing an item from a relationship collection, SDN can delete the corresponding relationship when saving the aggregate. Write a separate test confirming the removed edge disappears, the remaining edge stays intact, and dynamic relationships are unaffected. Do not assert only the in-memory collection before calling `save()`.

## 8. Creating Fixtures via Cypher to Test the Read Path

Sometimes you need to verify that SDN can hydrate a graph created by another application or directly via Cypher. Use `Neo4jClient` to create two edges of the same type between the same pair of nodes with different properties:

```cypher
MERGE (source:Person {name: 'source'})
MERGE (target:Person {name: 'target'})
CREATE (source)-[:CONNECTED_TO {channel: 'EMAIL', status: 'ACTIVE'}]->(target)
CREATE (source)-[:CONNECTED_TO {channel: 'CHAT', status: 'PENDING'}]->(target);
```

Then load `source` via the repository and check that `connections` contains both relationship-properties objects. This separates two capabilities:

- Write mapping: Java objects are persisted into the right graph.
- Read mapping: an existing graph is hydrated into the right Java objects.

Read-path test example:

```java
@Test
void mapsParallelRelationshipsCreatedDirectlyByCypher() {
    neo4jClient.query("""
            MERGE (source:Person {name: 'source'})
            MERGE (target:Person {name: 'target'})
            CREATE (source)-[:CONNECTED_TO {channel: 'EMAIL', status: 'ACTIVE'}]->(target)
            CREATE (source)-[:CONNECTED_TO {channel: 'CHAT', status: 'PENDING'}]->(target)
            """).run();

    Person source = people.findOneByName("source").orElseThrow();

    assertThat(source.getConnections())
            .extracting(Connection::getChannel)
            .containsExactlyInAnyOrder("EMAIL", "CHAT");
}
```

If tests only save through the repository and read back, the same mapping mistake can appear in both directions and go unnoticed. Independent Cypher fixtures test the read direction more clearly.

When creating fixtures directly, pay attention to test transactions. When `@DataNeo4jTest` has an open transaction, fixtures and repository queries inside the same test usually see each other's data. Do not open an independent Driver session/transaction and assume it shares Spring's transaction.

## 9. Verifying Relationship Direction

SDN defaults relationship mapping to `OUTGOING` when no direction is specified. With `INCOMING`, the field on the entity represents relationships going from the other node into the current node. Tests should create graphs with explicit direction and verify query mapping does not invert the direction.

Cypher example:

```cypher
MATCH (source:Person {name: 'source'})
CREATE (target:Person {name: 'target'})
CREATE (source)-[:FOLLOWS]->(target);
```

If the `Person` entity declares `@Relationship(type = "FOLLOWS", direction = Direction.OUTGOING)`, `source`'s field must contain `target`. If declared `INCOMING`, the corresponding field on `target` represents `source`.

Do not declare the same relationship bidirectionally on both entities merely for convenient navigation. SDN can expand queries across the entire modeled graph and hydrate far more nodes than expected. Use projections or custom queries when only a narrow view is needed.

## 10. Notes on Transactions and the Test Slice

`@DataNeo4jTest` creates an imperative test transaction by default and rolls back when the test finishes. This keeps tests independent without deleting data after each method. However:

- The test transaction is imperative. It does not prove reactive transaction behavior.
- Reactive repositories/services are not wrapped by the imperative test transaction as expected; use `TransactionalOperator` or a dedicated reactive setup for reactive flows.
- If you need to test post-commit behavior or interactions through an HTTP server running on another thread, the test's transaction will not automatically roll back transactions committed on the server.
- If you disable the test transaction via `Propagation.NOT_SUPPORTED`, you must clean up data yourself or use a dedicated database/container for tests.

For parallel tests, use unique names or IDs for fixtures so methods do not contend over the same nodes. Never rely on test execution order. If tests alter schema or use separate databases, manage database lifecycle explicitly instead of sharing uncontrolled state.

## 11. Common Pitfalls

| Mistake | Consequence | Resolution |
|---|---|---|
| Using `Map<String, Person>` and also placing `@Relationship(type = ...)` | Conflicts with the dynamic type mechanism taken from map keys | Do not configure `@Relationship` on dynamic maps |
| Using a dynamic map when per-edge metadata is needed | Cannot represent relationship properties as intended | Use `@RelationshipProperties` with a static type |
| Missing `@TargetNode` | SDN does not know the node at the other end of the relationship | Annotate exactly one target field |
| Missing `@RelationshipId` in relationship-properties class | SDN cannot safely identify edges on write and mapping may fail | Declare the internal ID field required by SDN |
| Reusing one relationship object for multiple edges | Edges may be merged or lose distinct metadata | Create a separate relationship-properties object for each edge |
| Asserting only collection size | Can miss wrong metadata or wrong relationship types | Assert IDs, properties, targets, and cross-check with Cypher |
| Testing only with mocked repositories | Does not test real mapping or Cypher | Use Neo4j Testcontainers/Test Harness |
| Creating fixtures in an independent session and reading in another transaction | Test might not see uncommitted data | Use the same transaction/client or commit fixtures before reading |
| Testing reactive code with `@DataNeo4jTest`'s imperative transaction | Rollback/commit outcomes do not reflect reactive transactions | Use `TransactionalOperator` and dedicated reactive tests |
| Declaring unnecessary bidirectional relationships | Hydration queries can expand too widely | Pick one aggregate direction or use projections |
| Inspecting objects only before `save()` | Does not prove data was persisted properly | Save, reload, and assert the graph directly |

## 12. Practice Exercises

Build a collaboration network graph:

1. Create two `Person` nodes, `source` and `target`.
2. Add two `CONNECTED_TO` relationships both linking `source` to `target`, with `channel` set to `EMAIL` and `CHAT` respectively.
3. Add two dynamic relationship types `MENTORS` and `COLLABORATES_WITH` both pointing to `target`.
4. Save the graph through the repository, reload it, and confirm both relationship-properties objects and both dynamic map keys are restored.
5. Use Cypher to count `CONNECTED_TO` edges specifically and retrieve the list of dynamic relationship types.
6. Update `status` on one edge and verify the other edge remains unchanged.
7. Remove one edge from the collection, save, and verify only that edge was removed.
8. Create fixtures via Cypher beforehand, then verify SDN hydrates two edges of the same type.
9. Run the tests with Testcontainers and confirm the database is cleaned after each test by the transaction lifecycle.
10. Write a separate test for a reactive repository if the application includes a reactive stack.

After the exercise, explain the difference between a dynamic relationship map and relationship properties, the role of `@RelationshipId`, how SDN distinguishes multiple edges between the same pair of nodes, and why repository assertions should be combined with Cypher assertions.

## Conclusion

Testing relationships must verify both object mapping and actual graph structure. Dynamic relationships use keys of `Map<String, Person>` or `Map<Enum, Person>` as relationship types; relationships carrying metadata use `@RelationshipProperties`, `@TargetNode`, and `@RelationshipId`. When multiple relationships of the same type connect the same pair of nodes, create a separate relationship-properties object for each edge and verify both IDs and properties after round-trip. Use `@DataNeo4jTest` paired with Neo4j Testcontainers or Test Harness, reload through the repository, and cross-check with Cypher to catch bugs in both write and read paths.

## References

- [Spring Data Neo4j – Metadata-based Mapping](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
- [Spring Data Neo4j – RelationshipProperties API](https://docs.spring.io/spring-data/neo4j/docs/current/api/org/springframework/data/neo4j/core/schema/RelationshipProperties.html)
- [Spring Data Neo4j – Testing with Spring Boot and @DataNeo4jTest](https://docs.spring.io/spring-data/neo4j/reference/testing/testing-with-spring-boot.html)
- [Spring Boot – Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html)
