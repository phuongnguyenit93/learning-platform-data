# Choosing Unit Tests, Repository Tests, and Integration Tests by Goal

A Spring Data Neo4j (SDN) application has multiple layers that need testing: domain rules, services that orchestrate business logic, mapping entities to nodes/relationships, Cypher queries, transactions, and full-application configuration. Not every test needs to start Spring or connect to Neo4j. Choosing the right level keeps tests fast, pinpoints failures at the right layer, and still verifies behaviors that only a real database can demonstrate.

The three commonly used levels are unit tests, repository tests, and integration tests. Unit tests focus on Java logic; repository tests run persistence operations against a real Neo4j instance; integration tests initialize most or all of the application context to verify that components work together properly.

## 1. Choosing the Test Level Based on the Question to Answer

Before writing a test, determine what needs to be proven:

| Question | Appropriate Level | Real Neo4j Needed? |
| --- | --- | --- |
| Are the Order confirmation/cancellation rules correct? | Unit test | No |
| Does the service call collaborators according to the business flow? | Unit test | Usually no |
| Are nodes and relationships saved and loaded correctly? | Repository test | Yes |
| Does a derived query or custom Cypher query return the right graph? | Repository test | Yes |
| Are custom converters, callbacks, or repository fragments invoked properly by SDN? | Repository test | Yes |
| Do multiple repository/client operations commit or roll back together? | Integration test | Yes |
| Do Spring wiring, transaction manager, and application configuration work together? | Integration test | Yes |
| Do the API, security, services, and Neo4j coordinate properly? | Integration/end-to-end test | Yes |

There is no need to use @SpringBootTest for every case. If you are testing a pure Java domain rule, starting the entire Spring context only slows down the test and increases the number of reasons a test might fail.

Conversely, mocking a repository cannot prove that SDN maps relationships correctly, that Cypher executes cleanly, or that Neo4j rolls back data as expected. Those behaviors require a real database.

## 2. Unit Tests: Testing Domain and Service Logic

Unit tests run a single Java class or a small group of classes without starting a Spring ApplicationContext or connecting to Neo4j. JUnit Jupiter is used to structure tests; Mockito can create fake collaborators when a service depends on repositories, a clock, or external gateways.

Suitable targets:

- Aggregate state transition rules.
- Domain validation and invariants.
- Value calculations, business authorization, or workflow decisions.
- How a service reacts when a collaborator returns data or throws an exception.
- Pure Java mapping from commands to domain objects when it does not depend on SDN mapping.

Example testing Order rules:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class OrderTest {

    @Test
    void confirmsPendingOrder() {
        Order order = Order.pending("order-100");

        order.confirm();

        assertEquals(OrderStatus.CONFIRMED, order.getStatus());
    }

    @Test
    void cannotConfirmCancelledOrder() {
        Order order = Order.cancelled("order-101");

        assertThrows(
            IllegalStateException.class,
            order::confirm
        );
    }
}
~~~

This test verifies domain behavior directly. It does not need to mock Neo4j because the valid states of an Order should be decided by the domain model.

If a service coordinates a repository and a notification gateway, you can mock those collaborators:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderApplicationServiceTest {

    @Mock
    OrderRepository orderRepository;

    @Mock
    NotificationGateway notificationGateway;

    @InjectMocks
    OrderApplicationService service;

    @Test
    void confirmsOrderAndRequestsNotification() {
        Order order = Order.pending("order-100");
        when(orderRepository.findById("order-100"))
            .thenReturn(Optional.of(order));
        when(orderRepository.save(order)).thenReturn(order);

        Order result = service.confirm("order-100");

        assertEquals(OrderStatus.CONFIRMED, result.getStatus());
        verify(orderRepository).save(order);
        verify(notificationGateway).requestConfirmation("order-100");
    }
}
~~~

This example assumes the service issues a notification request according to the application's contract. The unit test confirms the service calls the collaborator; it does not prove that the notification was actually sent or that the Neo4j transaction committed.

### 2.1. What Not to Test with Unit Tests

Do not use mocks to conclude that the following behaviors are correct:

- Whether SDN writes the right labels and properties.
- Whether relationship direction, relationship properties, and graph hydration are correct.
- Whether a derived query or Cypher query has valid syntax.
- Whether a custom converter is used by the mapping context.
- Whether @Transactional rolls back a real Neo4j transaction.

These behaviors depend on the mapper, Driver, database, and Spring infrastructure. Reserve them for repository tests or integration tests.

## 3. Repository Tests: Testing Mapping and Queries Against Real Neo4j

Repository tests focus on the persistence boundary. With Spring Boot, @DataNeo4jTest is the test slice designed for Neo4j applications. This slice configures the necessary data components such as Neo4jTemplate, repositories, and entity mapping; regular application components are not automatically loaded as in a full application context.

Use repository tests to verify:

- @Node, @Id, and property mapping.
- @Relationship, relationship direction, and relationship properties.
- Saving and reloading entity graphs.
- Derived queries, @Query, projections, and custom result mapping.
- Custom repository fragments.
- Neo4jConversions, converters, and entity callbacks.
- Constraints and database behaviors that repositories rely on.

Neo4j is a graph database. H2 or an embedded relational database cannot replace testing Cypher, traversals, and graph mapping. A real Neo4j instance in a container is a suitable choice for repeatable repository tests.

## 4. Starting Neo4j with Testcontainers

Testcontainers creates a dedicated Neo4j instance in a container for tests and automatically cleans up the container when tests finish. Use a specific image tag compatible with the project's Neo4j/Driver version; avoid using `latest` because the database version could change unexpectedly.

Typical test dependencies needed:

~~~xml
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>neo4j</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
~~~

If the project manages versions through the Testcontainers BOM, do not declare an individual version for each dependency. Use the version managed by the project that is compatible with the current JUnit/Spring Boot setup.

Repository test example:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.Neo4jContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@DataNeo4jTest
@Testcontainers
class PersonRepositoryTest {

    @Container
    static final Neo4jContainer<?> neo4j =
        new Neo4jContainer<>("neo4j:5.26")
            .withAdminPassword("test-password");

    @DynamicPropertySource
    static void neo4jProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.neo4j.uri", neo4j::getBoltUrl);
        registry.add("spring.neo4j.authentication.username",
            () -> "neo4j");
        registry.add("spring.neo4j.authentication.password",
            () -> "test-password");
        registry.add("spring.data.neo4j.database", () -> "neo4j");
    }

    @Autowired
    PersonRepository personRepository;

    @Test
    void savesAndLoadsPerson() {
        Person person = new Person("person-test-100", "An");

        personRepository.save(person);

        Person loaded = personRepository.findById("person-test-100")
            .orElseThrow();

        assertEquals("An", loaded.getName());
    }
}
~~~

This example assumes Person has a constructor taking an ID and name, is annotated with @Node, and PersonRepository extends Neo4jRepository<Person, String>. Replace the image tag with the Neo4j version supported by your project. The connection properties in @DynamicPropertySource override configuration so Spring connects to the running container.

@DataNeo4jTest helps restrict the ApplicationContext to the data layer. If you need additional converters, callbacks, or custom configuration beans, import the corresponding configuration with @Import instead of turning every repository test into a full application test.

## 5. Testing Relationships and Graph Hydration

An entity might be saved properly as a node while its associations fail to hydrate as expected. Therefore, you need tests that verify both ends of a relationship and its direction.

Simplified domain example:

~~~java
import java.util.Set;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Person")
public class Person {

    @Id
    private String id;

    private String name;

    @Relationship(type = "MEMBER_OF", direction = Relationship.Direction.OUTGOING)
    private Set<Team> teams;

    protected Person() {
    }

    public Person(String id, String name, Set<Team> teams) {
        this.id = id;
        this.name = name;
        this.teams = teams;
    }

    public Set<Team> getTeams() {
        return teams;
    }

    public String getName() {
        return name;
    }
}
~~~

~~~java
@Node("Team")
public class Team {

    @Id
    private String id;

    private String name;

    protected Team() {
    }

    public Team(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }
}
~~~

A repository test should save Person along with Team, then load Person back and verify the association:

~~~java
@Test
void persistsAndHydratesMembershipRelationship() {
    Team team = new Team("team-test-1", "Platform");
    Person person = new Person(
        "person-test-1",
        "An",
        Set.of(team)
    );

    personRepository.save(person);

    Person loaded = personRepository.findById("person-test-1")
        .orElseThrow();

    assertTrue(
        loaded.getTeams().stream()
            .anyMatch(candidate -> "team-test-1".equals(candidate.getId()))
    );
}
~~~

This test should be adapted to the project's actual constructors, accessors, and aggregate mapping. If the relationship has its own properties such as joinedAt, also verify those values via @RelationshipProperties rather than only checking the nodes on both ends.

Do not merely assert that findById returns an entity. Verify that the graph has the exact structure required by the use case.

## 6. Testing Custom Cypher and Repository Methods

Derived queries can be tested with standard repository tests. For @Query, create data with enough relationships and properties to distinguish right results from wrong ones, then call the repository method just as application code does.

Example:

~~~java
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (person:Person)-[:MEMBER_OF]->(team:Team)
        WHERE team.name = $teamName
        RETURN person
        """)
    List<Person> findMembersOf(
        @Param("teamName") String teamName
    );
}
~~~

The test should create at least two Teams and multiple Persons, with only a subset of Persons belonging to the queried Team. This catches cases where the query misses a predicate, uses the wrong relationship direction, or returns overly broad data.

For custom Cypher returning a DTO, check the alias names, data types, and nullability of each column. If the query uses aggregations, OPTIONAL MATCH, collect(), or UNWIND, prepare fixtures that reflect both matching and non-matching cases.

If a method returns an entity with relationship mappings, confirm that the custom query returns enough nodes/relationships for the mapper to hydrate the graph. Returning only a single node might not provide sufficient data to reconstruct all associations as a regular repository load does.

Do not assert only the result count. Assert specific IDs or business keys so the test cannot accidentally pass when returning the wrong entity.

## 7. Testing Converters, Callbacks, and Repository Fragments

SDN extensions need to be tested through the actual mapping context or repository proxy:

| Component | Required Test |
| --- | --- |
| Custom converter | Save a value object and read it back to verify round-trip |
| BeforeBindCallback | Save an entity and verify the normalized value in the graph |
| AfterConvertCallback | Load an entity and verify the derived field is populated |
| ReactiveBeforeBindCallback | Subscribe to the reactive operation and verify the callback runs in the pipeline |
| Repository fragment | Call the method through the repository bean, not by instantiating the implementation with new |
| Custom result mapping | Execute real Cypher and verify the DTO/record receives the right aliases, types, and nulls |

Isolated unit tests for a converter remain useful for checking null cases or invalid data. However, an integration test through the repository is what proves the converter is registered and actually used by SDN.

Similarly, calling `new PersonSearchImpl(...)` directly only tests the implementation class. It does not test fragment discovery, naming conventions, or repository composition.

## 8. Integration Tests: Testing the Entire Application Context

Repository tests do not load all services, security, controllers, or application configuration. When you need to verify that these components work together, use @SpringBootTest with a real Neo4j instance.

Integration tests are suitable for checking:

- A service calling multiple repositories and Neo4jClient within a single transaction.
- That the transaction manager and Driver configuration are selected properly.
- That Spring discovers custom repository fragments.
- That event listeners or callbacks are registered in the ApplicationContext.
- That converters and mapping configuration work alongside services.
- That database configuration, security, or the web layer coordinates properly with persistence.

Example of a reusable container configuration in a base integration test class:

~~~java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.Neo4jContainer;

@SpringBootTest
abstract class Neo4jIntegrationTestBase {

    static final Neo4jContainer<?> neo4j =
        new Neo4jContainer<>("neo4j:5.26")
            .withAdminPassword("test-password");

    static {
        neo4j.start();
    }

    @DynamicPropertySource
    static void neo4jProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.neo4j.uri", neo4j::getBoltUrl);
        registry.add("spring.neo4j.authentication.username",
            () -> "neo4j");
        registry.add("spring.neo4j.authentication.password",
            () -> "test-password");
        registry.add("spring.data.neo4j.database", () -> "neo4j");
    }

    // Autowire services and repositories under test.
}
~~~

This is an abstract base test class using a singleton container: the container starts once, and Testcontainers cleans it up when the JVM exits. This avoids the situation where Spring's TestContext cache reuses an ApplicationContext after the container bound to one test class has stopped. If you choose a per-class container lifecycle, ensure the context is not reused after the container has closed.

### 8.1. Testing Transaction Rollback

Suppose a service creates an Order, writes an Audit record, and throws an unchecked exception after the write operations. An integration test calls the service bean from the Spring context and checks that the graph no longer contains the changes from that transaction:

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

class OrderWorkflowIntegrationTest extends Neo4jIntegrationTestBase {

    @Autowired
    OrderWorkflowService orderWorkflowService;

    @Autowired
    OrderRepository orderRepository;

    @Test
    void rollsBackAllGraphWritesWhenWorkflowFails() {
        assertThrows(
            IllegalStateException.class,
            () -> orderWorkflowService.createThenFail("order-test-rollback")
        );

        assertFalse(
            orderRepository.existsById("order-test-rollback")
        );
    }
}
~~~

Neo4jIntegrationTestBase represents the base test class providing the @SpringBootTest configuration, container, and dynamic properties shown above. createThenFail must be a public method annotated with @Transactional that writes the Order and then throws IllegalStateException; the test itself must not open an outer transaction if it wants to verify commit/rollback at the service boundary.

If the service catches the exception and returns normally, the rollback outcome depends on the rollback-only state and rollback rules. Write dedicated tests for the exact exception-handling branches your application uses.

A Neo4j rollback does not undo emails, HTTP calls, or messages already sent externally. If a use case has side effects, tests must verify the corresponding outbox or compensation mechanism.

## 9. Testing Reactive Repositories and Transactions

For reactive SDN, use ReactiveNeo4jRepository, ReactiveNeo4jClient, and Reactor Test. StepVerifier subscribes to the publisher and asserts signals; do not call block() merely to write assertions more conveniently in reactive tests.

Example:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import reactor.test.StepVerifier;

class ReactivePersonRepositoryTest extends ReactiveNeo4jIntegrationTestBase {

    @Autowired
    ReactivePersonRepository personRepository;

    @Test
    void savesAndLoadsPerson() {
        Person person = new Person("person-reactive-1", "An");

        StepVerifier.create(
            personRepository.save(person)
                .then(personRepository.findById("person-reactive-1"))
        )
        .assertNext(loaded ->
            assertEquals("An", loaded.getName())
        )
        .verifyComplete();
    }
}
~~~

The base test class needs to configure reactive SDN and the corresponding Neo4j container. The example illustrates a save-then-find chain; tests for multi-operation transactions must verify that all publishers are chained in the same pipeline and use the reactive transaction manager.

Key principles:

- Return publishers from services and subscribe using StepVerifier.
- Do not call subscribe() inside a service or callback.
- Do not create an independent subscription for an operation that needs to participate in a transaction.
- Verify onNext, onComplete, and onError signals.
- When testing rollback, query the graph after the transactional publisher completes to verify the actual data.

## 10. Preparing Fixtures and Isolating Test Data

Tests might pass when run individually on a developer machine but fail when run in parallel or when one test leaves data behind for the next test. Design fixtures with distinct identifiers and explicit cleanup.

Key principles:

1. Use dedicated test IDs, such as `person-test-<case>`, instead of common business IDs.
2. Create only the minimal graph needed by the test.
3. Delete data by test ID or test namespace.
4. If using DETACH DELETE, restrict the pattern to test IDs; do not wipe an entire shared database.
5. Do not depend on test execution order.
6. Use dedicated databases/containers per test suite or test worker when running in parallel.
7. Do not reuse data from development or production environments.

Example of cleanup by ID:

~~~java
@AfterEach
void cleanup() {
    neo4jClient.query("""
            MATCH (node)
            WHERE node.id IN $ids
            DETACH DELETE node
            """)
        .bind(List.of("person-test-100", "team-test-100")).to("ids")
        .run();
}
~~~

This example assumes entities use an id property stored in the graph, the test uses these exact IDs, and java.util.List is imported. The ID list must contain only nodes created by the current fixture; do not use this cleanup with shared data IDs.

A dedicated container per class or suite is usually simpler than sharing a single Neo4j database across multiple test processes. If using a static container reused across multiple test classes, manage the database and cleanup more carefully.

## 11. Do Not Replace Neo4j with Mocks or Relational Databases

Mocking a repository is appropriate when unit testing a service that needs orchestration verified. It cannot adequately simulate:

- The Cypher parser and planner.
- Node/relationship identity and traversal.
- Neo4j constraints, indexes, and transaction semantics.
- The SDN mapping context and entity hydration.
- Driver behavior and database selection.

H2 or PostgreSQL also cannot verify that Cypher runs correctly. Do not use a relational database in place of Neo4j in repository tests just to make tests run faster.

You can mock collaborators outside the graph such as an email gateway, payment client, or clock. Keep a real Neo4j instance for tests verifying persistence. This split keeps tests fast where appropriate and reliable at the database boundary.

## 12. Data, Transaction, and Schema Tests Should Have Separate Goals

Do not cram everything into one giant test. Separate tests by what needs to be proven:

| Test Group | Example Assertions |
| --- | --- |
| Entity mapping | Properties, IDs, and labels are saved and loaded properly |
| Relationship mapping | Type, direction, target nodes, and relationship properties are correct |
| Query behavior | Predicates, sorting, pagination, and projections return expected results |
| Constraints | Duplicate keys are rejected by the database |
| Converters/callbacks | Values are converted or normalized properly |
| Transactions | Multiple operations commit or roll back together |
| Database selection | Tenant requests select the right database |
| Performance | Query plans and latency meet targets on representative data |

Performance tests should not rely solely on a repository integration test with a handful of nodes. Use a dataset with production-like scale, degree distribution, and cardinality, and measure with PROFILE or dedicated benchmarks.

Schema migrations also need testing according to the project's migration workflow: create a clean database, run migrations, verify constraints/indexes, and check data compatibility. Do not assume test slices automatically verify the entire migration pipeline.

## 13. Organizing Test Source Sets and Naming

A simple structure:

~~~text
src/
  main/
    java/
      .../domain/
      .../repository/
      .../service/
  test/
    java/
      .../domain/
        OrderTest.java
      .../service/
        OrderApplicationServiceTest.java
      .../repository/
        PersonRepositoryTest.java
      .../integration/
        OrderWorkflowIntegrationTest.java
        ReactiveOrderIntegrationTest.java
~~~

Test names should express the behavior and condition, for example:

- confirmsPendingOrder
- rejectsConfirmationForCancelledOrder
- hydratesOutgoingMembershipRelationship
- findsPeopleByTenantAndEmail
- rollsBackOrderAndAuditWhenWorkflowFails

Avoid generic names such as testSave, test1, or works. When a test fails, its name should immediately tell the reader which contract was violated.

## 14. Process for Selecting and Writing Tests

1. State the behavior to be proven in a single sentence.
2. If the behavior depends only on Java logic, choose a unit test.
3. If you need to verify mapping, Cypher, or repositories, choose @DataNeo4jTest with a real Neo4j instance.
4. If you need to verify multiple beans, transactions, or application configuration, choose @SpringBootTest.
5. Use Testcontainers with a Neo4j image pinned to a compatible version.
6. Create minimal fixtures with dedicated IDs and test-scoped cleanup.
7. Assert both the content and the required graph structure, not just result counts.
8. Test errors and rollbacks at real transaction boundaries.
9. Keep side effects outside the database mocked or verify them via an outbox.
10. Run unit tests frequently; run repository/integration tests in a CI pipeline suited for containers.
11. When a test fails, distinguish between domain, mapping, Cypher, database, configuration, and Docker environment errors.
12. Add regression tests for bugs that have previously occurred.

## 15. Self-Check Exercises

1. When should a unit test use a mocked repository?
2. Why can a mocked repository not prove that @Relationship mapping is correct?
3. How does @DataNeo4jTest differ from @SpringBootTest in terms of ApplicationContext scope?
4. Why do repository tests need a real Neo4j instance instead of H2?
5. How does Testcontainers help control the version and lifecycle of the test database?
6. When is it necessary to test @Query with an integration test?
7. How can you prove that two repository operations roll back together?
8. Why must you call a service through a Spring bean when testing @Transactional?
9. What role does StepVerifier play when testing reactive repositories?
10. How can you clean up fixtures without deleting data from other tests?
11. Why should a custom converter be tested both in isolation and through a repository?
12. How do performance tests differ from repository correctness tests in their goals?

Upon completing this lesson, you should be able to choose the testing level based on the behavior you need to prove: unit tests for domain/service logic, repository tests for mapping and Cypher on a real Neo4j instance, and integration tests for transactions and full-application wiring. This layering keeps a Spring Data Neo4j test suite both fast and faithful at the boundaries that mocks cannot represent.

## References

- [Spring Boot – DataNeo4jTest](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/test/autoconfigure/data/neo4j/DataNeo4jTest.html)
- [Spring Boot – Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/index.html)
- [Spring Data Neo4j – Testing](https://docs.spring.io/spring-data/neo4j/reference/testing.html)
- [Testcontainers – Neo4j Module](https://java.testcontainers.org/modules/databases/neo4j/)
- [Project Reactor – Testing with StepVerifier](https://projectreactor.io/docs/core/release/reference/testing.html)
