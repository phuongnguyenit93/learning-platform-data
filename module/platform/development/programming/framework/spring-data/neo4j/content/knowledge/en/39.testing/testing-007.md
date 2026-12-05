# Preparing Fixtures, Constraints, Indexes, and Test Data

A Spring Data Neo4j test is valuable when it runs against a graph in a deterministic state, with a schema matching the application and data sufficiently representative of business rules. If fixtures are unstable, constraints have not been created, or indexes are still populating, test results can diverge between a developer's machine and CI.

In this lesson, a fixture refers to the dataset and schema prepared for a test scenario. Fixtures can include nodes, relationships, properties, constraints, and indexes. Each part needs its own lifecycle management: business data is typically recreated per test, whereas schemas are usually created once for the test database and kept intact for the container's lifetime.

After this lesson, you will be able to:

- Choose Neo4j Test Harness or Testcontainers according to your testing goals.
- Use **@DataNeo4jTest** to test repositories and mapping.
- Start an isolated Neo4j instance with Testcontainers and configure dynamic connections.
- Prepare constraints and indexes with Cypher before loading data.
- Create node/relationship fixtures with stable business keys.
- Isolate data across tests and clean up within the proper scope.
- Verify uniqueness, existence, index state, and query plans.
- Handle differences between imperative and reactive transactions in tests.

## 1. What Does a Test Fixture Include?

A Neo4j fixture typically consists of four parts:

| Component | Contents | Example |
|---|---|---|
| Environment | Neo4j version, edition, database, and connection | Neo4j container matching the production version |
| Schema | Constraints and indexes required by the application | Unique Person.personCode |
| Graph fixture | Nodes, relationships, and properties | Person placed Order, Order contains Product |
| Lifecycle rules | Creating, isolating, rolling back, or deleting data | Load fixture before test, roll back after test |

All parts must be compatible with each other. For example, if the schema requires `orderCode` to be unique, any fixture creating multiple Orders must use distinct codes. If a repository queries by `status` and `createdAt`, the fixture should include multiple statuses and timestamps to test both filtering and ordering.

Do not use completely random data for fields that tests compare with exact values. Keep fixture contents stable and only create a distinct namespace per test when needed to prevent collisions.

## 2. Choosing Neo4j Test Harness or Testcontainers

These two popular options serve different purposes:

| Criterion | Neo4j Test Harness | Testcontainers Neo4j |
|---|---|---|
| How it runs | Embedded Neo4j inside the same JVM as the test | Neo4j running inside a Docker container |
| Best suited for | Testing extensions, procedures, or logic requiring Neo4j inside the test process | Integration testing repositories, Driver, transactions, and Cypher against a real server |
| Isolation | Each harness instance has its own lifecycle | Container uses an image and config pinned by version |
| Speed | Usually fast startup, low container overhead | Incurs Docker and server startup overhead |
| Production similarity | Timing and performance in-JVM can differ from a deployed server | Closer to how the app connects to a standalone Neo4j server |
| Environment requirement | Harness library compatible with Neo4j/JDK | Docker or a compatible container runtime |

For Spring Data Neo4j integration tests, Testcontainers is usually a strong choice to verify Bolt interactions against the exact Neo4j version. Neo4j Test Harness remains helpful when testing stored procedures or extensions loaded into an embedded instance.

Never point tests at shared development or production databases. A test might create constraints, delete nodes, or alter indexes; a dedicated environment avoids corrupting others' data and lets every run begin from a known state.

## 3. Using @DataNeo4jTest to Test the Data Layer

**@DataNeo4jTest** is a Spring Boot test slice. It configures components needed for Spring Data Neo4j such as repositories, client, template, and transaction manager, while scanning mapped node classes. Regular **@Component** beans are not scanned automatically; if a test needs a service, import the service or use **@SpringBootTest** for broader tests.

With Spring Boot 4.x, the annotation resides in package:

~~~java
import org.springframework.boot.data.neo4j.test.autoconfigure.DataNeo4jTest;
~~~

With Spring Boot 3.x, the legacy package is:

~~~java
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;
~~~

Use the package and test module corresponding to your project's Spring Boot version. Spring Boot 4 splits the Neo4j test slice into the `spring-boot-data-neo4j-test` module; earlier Boot versions provide the annotation via the test autoconfigure infrastructure.

The test slice does not supply a Neo4j server on its own. You still need to configure an endpoint, such as Testcontainers or Test Harness. For imperative tests, **@DataNeo4jTest** runs inside a transaction by default and rolls back at the end of each test method. This ensures graph data created by a test does not persist afterward.

You can inject repositories directly:

~~~java
@DataNeo4jTest
class OrderRepositoryTest {

    @Autowired
    private OrderRepository orderRepository;

    @Test
    void findsOrderByBusinessCode() {
        // Fixture prepared before the test.
    }
}
~~~

The default test transaction is imperative. Do not assume this annotation automatically rolls back reactive operations. For reactive repositories or services, test with Reactor and **TransactionalOperator** or perform explicit cleanup.

## 4. Starting a Dedicated Neo4j Instance with Testcontainers

Add the test dependencies matching the versions managed in your build:

~~~gradle
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-data-neo4j-test")
    testImplementation("org.testcontainers:testcontainers-neo4j:2.0.5")
    testImplementation("org.testcontainers:testcontainers-junit-jupiter:2.0.5")
}
~~~

If your project does not yet use Spring Boot 4, adjust the test slice dependency to your Boot version. Manage Testcontainers dependencies via a BOM rather than letting modules drift across versions.

Example container configuration for JUnit Jupiter:

~~~java
import org.springframework.boot.data.neo4j.test.autoconfigure.DataNeo4jTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.neo4j.Neo4jContainer;

@Testcontainers
@DataNeo4jTest
class OrderRepositoryTest {

    @Container
    static final Neo4jContainer neo4j =
        new Neo4jContainer("neo4j:5.26")
            .withAdminPassword("test-password");

    @DynamicPropertySource
    static void neo4jProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.neo4j.uri", neo4j::getBoltUrl);
        registry.add("spring.neo4j.authentication.username", () -> "neo4j");
        registry.add("spring.neo4j.authentication.password", neo4j::getAdminPassword);
        registry.add("spring.data.neo4j.database", () -> "neo4j");
    }
}
~~~

The image tag in the example is illustrative. Pin the image to the Neo4j version and edition supported by your deployed application; avoid floating tags like `latest`. A static container is shared across methods in the same test class and stopped after the class finishes. Docker must be operational on developer machines and in CI.

Testcontainers JUnit Jupiter currently supports sequential lifecycle execution. Do not enable parallel execution across tests sharing a static container without designing database isolation or distinct data namespaces per test.

## 5. Creating Schema Fixtures Before Loading Data

Schema fixtures should mirror the schema the application uses in real environments. Prefer running the exact Cypher migrations used by your deployment process. If tests write a separate DDL script differing from production migrations, tests can pass even when the real schema is missing or wrong.

For example, a commerce app requires unique `orderCode` values and frequently filters orders by `status` and `createdAt`:

~~~cypher
CREATE CONSTRAINT order_code_unique IF NOT EXISTS
FOR (o:Order)
REQUIRE o.orderCode IS UNIQUE;

CREATE RANGE INDEX order_status_created_at IF NOT EXISTS
FOR (o:Order)
ON (o.status, o.createdAt);
~~~

A uniqueness constraint creates a backing range index on `orderCode`. Do not create another range index on the same label and property solely to look up by `orderCode`; the constraint's backing index already serves that lookup. The second index in the example serves a different query pattern.

`IF NOT EXISTS` lets statements be re-run when the corresponding schema already exists. However, it is no substitute for inspecting the schema. Another index or constraint with the same name, schema, or type can prevent the statement from creating what you expect. Verify metadata after bootstrapping.

### Creating Schema Outside Per-Test Data Transactions

Schemas are usually created once after the container starts. You can use a separate Driver session inside `@BeforeAll`, before Spring test methods begin their transactions:

~~~java
import org.junit.jupiter.api.BeforeAll;
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;

@BeforeAll
static void prepareSchema() {
    try (Driver driver = GraphDatabase.driver(
            neo4j.getBoltUrl(),
            AuthTokens.basic("neo4j", neo4j.getAdminPassword()));
         Session session = driver.session()) {

        session.run("""
            CREATE CONSTRAINT order_code_unique IF NOT EXISTS
            FOR (o:Order)
            REQUIRE o.orderCode IS UNIQUE
            """).consume();

        session.run("""
            CREATE RANGE INDEX order_status_created_at IF NOT EXISTS
            FOR (o:Order)
            ON (o.status, o.createdAt)
            """).consume();

        session.run("CALL db.awaitIndexes(60)").consume();
    }
}
~~~

In the same test class, combine this schema bootstrap with the container configuration from the previous section. If using the application's migration runner, invoke that migration directly instead of duplicating DDL into a separate test-only script.

Indexes are built asynchronously and may be in the `POPULATING` state right after creation. `CALL db.awaitIndexes(60)` waits for indexes to finish within a 60-second limit. Tests that rely on indexes should only run once indexes are ready.

## 6. Verifying Constraints and Indexes Are Active

After bootstrapping, inspect the constraint:

~~~cypher
SHOW CONSTRAINTS
YIELD name, type, entityType, labelsOrTypes, properties
WHERE name = 'order_code_unique'
RETURN name, type, entityType, labelsOrTypes, properties
~~~

Inspect the index:

~~~cypher
SHOW INDEXES
YIELD name, state, type, labelsOrTypes, properties, owningConstraint
WHERE name = 'order_status_created_at'
RETURN name, state, type, labelsOrTypes, properties, owningConstraint
~~~

The index state should be `ONLINE`. `POPULATING` means the index is still building and not yet ready to serve queries. You can wait for a specific index via `CALL db.awaitIndex('order_status_created_at', 60)` or wait for all indexes via `CALL db.awaitIndexes(60)`.

Do not merely check that DDL statements threw no exceptions. Verify the exact name, label/type, properties, and constraint ownership. This catches cases where `IF NOT EXISTS` silently skipped creating the schema object your test expected.

## 7. What Should Constraint Fixtures Test?

Constraints enforce data rules in the database. Tests should prove both that valid data is accepted and that violating data is rejected.

| Rule | Valid Data Test | Violating Data Test |
|---|---|---|
| Uniqueness | Two distinct codes are saved | Two nodes of the same label with the same business key are rejected |
| Existence | Node/relationship with required property is saved | Missing property is rejected |
| Property type | Property with expected type is saved | Writing wrong property type is rejected |
| Key | Existing and unique identifier is saved | Missing or duplicate key component is rejected |

Property existence, property type, and key constraints require Neo4j Enterprise Edition. Uniqueness constraints are available in Neo4j Community Edition. If tests depend on Enterprise-only constraints, the test container must run a valid Enterprise image and accept the license terms as required by Neo4j.

Common misconception: a uniqueness constraint does not require the property to exist. If every Order must have an `orderCode`, you need an existence or key constraint on a supported edition, or service-layer validation if running an edition without those constraints.

### Testing Uniqueness in Independent Transactions

Constraint tests need to observe actual write failures. You can disable the test slice's default transaction so each client call executes in its own transaction:

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.neo4j.driver.exceptions.Neo4jException;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import java.util.UUID;

@DataNeo4jTest
@Transactional(propagation = Propagation.NOT_SUPPORTED)
class OrderConstraintTest {

    @Autowired
    private Neo4jClient neo4jClient;

    @Test
    void rejectsDuplicateOrderCode() {
        String code = "ORD-CONSTRAINT-" + UUID.randomUUID();

        try {
            neo4jClient.query("""
                CREATE (:Order {orderCode: $code})
                """)
                .bind(code).to("code")
                .run();

            assertThatThrownBy(() ->
                neo4jClient.query("""
                    CREATE (:Order {orderCode: $code})
                    """)
                    .bind(code).to("code")
                    .run()
            ).isInstanceOf(Neo4jException.class);
        } finally {
            neo4jClient.query("""
                MATCH (o:Order {orderCode: $code})
                DETACH DELETE o
                """)
                .bind(code).to("code")
                .run();
        }
    }
}
~~~

This constraint test complements a test context using the same container and schema bootstrap shown above; if placed in a separate class, reuse the container configuration and migration bootstrap. Use dedicated test business keys so they do not collide with other fixtures. In real projects, you can additionally assert the specific Neo4j error code rather than just the exception class.

With the default test transaction enabled, a constraint error may mark the current transaction as rollback-only. Therefore, tests verifying write errors should isolate transactions as shown above or use a separate Driver session.

## 8. Designing Deterministic Graph Fixtures

Fixtures should reflect the relationships mapped by repositories. Example:

~~~cypher
(:Person {personCode: 'P-001'})
    -[:PLACED {placedAt: datetime('2026-11-20T09:00:00Z')}]->
(:Order {orderCode: 'ORD-001', status: 'NEW'})
    -[:CONTAINS {quantity: 2}]->
(:Product {sku: 'SKU-001', title: 'Graph Book'})
~~~

Use business keys such as `personCode`, `orderCode`, and `sku` in fixtures. Never rely on internal node IDs or assume Neo4j assigns the same ID across runs. Internal IDs are not stable fixture identifiers.

A useful fixture set should include:

- Nodes with all required properties and nodes missing optional properties.
- Relationships with properties, directions, and types matching entity mappings.
- Multiple statuses or categories to exercise filter predicates.
- One node with no relationships and one node with multiple relationships to check cardinality.
- Boundary values such as start/end dates or zero quantities if allowed by business rules.
- Unique business keys that are easy to read in assertions and logs.

Keep fixtures small for repository tests. Datasets with hundreds of thousands of nodes belong in dedicated performance tests rather than being reloaded in every test method.

## 9. Batch-Loading Fixtures with UNWIND

You can place a single Cypher statement in `src/test/resources/fixtures/orders.cypher`:

~~~cypher
UNWIND $rows AS row
CREATE (p:Person {
    personCode: row.personCode,
    testScope: $scope
})
CREATE (o:Order {
    orderCode: row.orderCode,
    status: row.status,
    createdAt: row.createdAt,
    testScope: $scope
})
CREATE (p)-[:PLACED {
    placedAt: row.createdAt,
    testScope: $scope
}]->(o)
~~~

The test passes data as parameters:

~~~java
import java.nio.charset.StandardCharsets;
import java.time.ZonedDateTime;
import java.util.List;
import java.util.Map;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.core.io.Resource;
import org.springframework.core.io.ResourceLoader;
import org.springframework.data.neo4j.core.Neo4jClient;

@Autowired
private ResourceLoader resourceLoader;

@Autowired
private Neo4jClient neo4jClient;

Resource fixture = resourceLoader.getResource(
    "classpath:fixtures/orders.cypher"
);
String fixtureCypher = fixture.getContentAsString(StandardCharsets.UTF_8);

String scope = "order-repository-test";

List<Map<String, Object>> rows = List.of(
    Map.of(
        "personCode", "P-001",
        "orderCode", "ORD-001",
        "status", "NEW",
        "createdAt", ZonedDateTime.parse("2026-11-20T09:00:00Z")
    ),
    Map.of(
        "personCode", "P-002",
        "orderCode", "ORD-002",
        "status", "PAID",
        "createdAt", ZonedDateTime.parse("2026-11-21T10:00:00Z")
    )
);

neo4jClient.query(fixtureCypher)
    .bind(rows).to("rows")
    .bind(scope).to("scope")
    .run();
~~~

Invoke this fixture loader inside `@BeforeEach` for imperative tests. `UNWIND` creates graph fixtures in batches, reducing database round-trips. Parameters keep data separate from the Cypher query and pass temporal values in proper Java types. `testScope` tags which fixture owns each node and relationship for scoped cleanup.

If a fixture is stored as a resource file, read the file content as a single Cypher statement and bind parameters. Avoid string-concatenating input values into queries or writing a multi-statement file and splitting manually on semicolons; semicolons can appear inside literals or expressions.

## 10. Cleaning Up Data and Isolating Tests

For imperative tests using `@DataNeo4jTest`'s default transaction, graph creations and updates inside a test are rolled back after each method. This prevents fixtures from leaking to the next test.

If tests do not run inside a transaction, you can delete data by scope:

~~~cypher
MATCH (n)
WHERE n.testScope = $scope
DETACH DELETE n
~~~

Attach `testScope` to every fixture node and relationship owned by the test. `DETACH DELETE` deletes nodes along with their attached relationships; if multiple tests share a graph, only delete nodes carrying the current test's scope.

Never run `MATCH (n) DETACH DELETE n` on a database shared across multiple test classes. That command wipes all graph data and can destroy another test's fixtures. On a container dedicated exclusively to a single test class, wiping the whole graph may be acceptable, though scoped cleanup is still preferable for scalability.

Constraints and indexes are schema metadata. Deleting nodes does not drop constraints or indexes. With Testcontainers, schemas persist until the container is destroyed. Therefore:

- Create the schema once during bootstrap.
- Load and roll back or delete graph fixtures per test.
- Tear down the container after the test class or test suite.
- Do not drop indexes/constraints after each method if other methods share the same schema.

If parallel execution is enabled, use separate containers/databases or separate scopes per test and ensure no cross-test cleanup occurs. Testcontainers' JUnit extension is currently tested for sequential execution; running in parallel can cause unexpected side effects.

## 11. Testing Repositories and Relationship Mapping

A repository test should verify both query results and that the graph mapped properly:

~~~java
@Test
void findsOrderAndItsPlacedRelationship() {
    Order order = orderRepository.findByOrderCode("ORD-001")
        .orElseThrow();

    assertThat(order.getOrderCode()).isEqualTo("ORD-001");
    assertThat(order.getStatus()).isEqualTo("NEW");
    assertThat(order.getPerson().getPersonCode()).isEqualTo("P-001");
}
~~~

Ensure the query/repository method loads the relationships needed for assertions. If an entity declares relationships yet a query returns only a single node without loading related graph paths, assertions on relationships may not reflect the mapping you intended to test.

Include tests for:

- Saving an entity with relationships and reading the graph back.
- Relationship properties such as `placedAt`, `quantity`, or `role`.
- Derived repository queries and custom Cypher queries.
- Empty results when no business key matches.
- Multiple related nodes to catch duplication or missing-result bugs.

## 12. Testing Indexes and Query Plans

Indexes have two aspects to verify:

1. The index is created with the right schema and is in the `ONLINE` state.
2. The query has compatible predicates so the planner can utilize the index.

Example checking that an index is online:

~~~cypher
SHOW INDEXES
YIELD name, state, properties
WHERE name = 'order_status_created_at'
RETURN name, state, properties
~~~

Then inspect the query plan:

~~~cypher
EXPLAIN
MATCH (o:Order)
WHERE o.status = $status
  AND o.createdAt >= $from
RETURN o
ORDER BY o.createdAt
~~~

`EXPLAIN` shows the estimated plan without executing the query. `PROFILE` executes the query and adds actual metrics such as rows and database hits. Use both on a representative dataset when evaluating performance.

Avoid asserting in a functional test that a plan must contain a specific operator or fixed number of database hits. The planner can change across Neo4j versions, statistics, data sizes, and selectivity. In functional tests, verify that the index is `ONLINE` and the query results are right. Reserve assertions on latency, throughput, or query plans for dedicated performance test suites with controlled data and environments.

## 13. Imperative and Reactive Transaction Tests

For imperative repositories, `@DataNeo4jTest` uses a test transaction by default and rolls back when the method finishes. You can create fixtures via repositories or `Neo4jClient` in `@BeforeEach`, run assertions in the test, and let Spring roll back.

For reactive repositories:

- Do not rely on the default imperative transaction to roll back reactive pipelines.
- Use `TransactionalOperator` when verifying reactive transactions.
- Await pipeline completion using Reactor Test such as `StepVerifier`.
- Use distinct business keys or scopes and perform explicit cleanup when tests do not roll back.

With `@SpringBootTest(webEnvironment = RANDOM_PORT)`, HTTP requests run on a separate thread and transaction from the test method's transaction. Rolling back the test's transaction does not automatically roll back transactions committed by the server. Clean up data created via HTTP or design scoped fixtures.

## 14. Testing Enterprise-Only Constraints

Property existence, property type, and key constraints are available only in Neo4j Enterprise Edition. If the application depends on these rules, tests must run against the right edition to avoid missing bugs.

Example Enterprise image in Testcontainers requiring license acceptance per Neo4j's guidelines:

~~~java
Neo4jContainer neo4j = new Neo4jContainer("neo4j:5.26-enterprise")
    .withEnv("NEO4J_ACCEPT_LICENSE_AGREEMENT", "yes")
    .withAdminPassword("test-password");
~~~

This example requires an Enterprise image and valid license terms. If the project only uses Community Edition, test uniqueness constraints in Neo4j and test required-field/type rules in the corresponding service validators.

Do not simulate Enterprise constraints with a test that only checks Java validation and then conclude the database protects the rule. Both protection layers must be tested separately.

## 15. Common Pitfalls

**Using a database with leftover data from a prior run.** Tests may depend on stale data. Use dedicated Testcontainers or Test Harness instances with controlled fixtures.

**Using a Neo4j version differing from production.** Tests may miss Cypher, constraint, or planner differences. Pin the image matching the deployment version.

**Assuming `@DataNeo4jTest` starts Neo4j itself.** The test slice configures Spring Data Neo4j; the database endpoint still must be supplied.

**Loading fixtures before creating constraints.** Duplicate data or missing properties can cause constraint creation to fail. Create the schema first, then load valid data.

**Assuming `IF NOT EXISTS` verifies the schema.** This clause does not replace checking actual names, types, labels, and properties via `SHOW CONSTRAINTS`/`SHOW INDEXES`.

**Creating an index and querying immediately.** The index may still be `POPULATING`. Call `db.awaitIndex()` or `db.awaitIndexes()` before tests that rely on the index.

**Using the same business keys across parallel tests.** Uniqueness constraints will collide. Use separate namespaces or separate containers per test.

**Wiping the entire graph during cleanup.** `MATCH (n) DETACH DELETE n` can delete fixtures owned by other tests. Clean up by `testScope`.

**Assuming rollback removes schema.** Data rollback is not how index and constraint lifecycles should be managed. Bootstrap schemas separately and destroy the container after the suite.

**Relying on internal node IDs in fixtures.** Internal IDs can change across runs. Use meaningful business keys.

**Comparing rigid query plans across every version.** The planner and statistics evolve. Verify index state in functional tests, and measure performance in dedicated suites.

**Using imperative `@Transactional` for reactive tests.** Reactive transactions need `TransactionalOperator` or dedicated reactive lifecycle management.

## 16. Self-Check

1. What components make up a Neo4j fixture?
2. When should you choose Test Harness versus Testcontainers?
3. What components does `@DataNeo4jTest` configure, and does it start a Neo4j server automatically?
4. Why should you pin the Neo4j image to the production version?
5. Why must constraints be created before loading fixture data?
6. Does a uniqueness constraint require the property to exist?
7. Does `IF NOT EXISTS` replace verifying the schema?
8. Why must you wait for indexes to reach the `ONLINE` state?
9. How do you clean up fixtures without deleting data from other tests?
10. Why does default transaction rollback not apply identically to reactive access or HTTP requests handled by a server?
11. When should you inspect `EXPLAIN` versus `PROFILE`?

**Practice exercise:** Create a test slice for `OrderRepository` using `@DataNeo4jTest` and a Neo4j Testcontainer matching the production version. Bootstrap a uniqueness constraint on `Order.orderCode` and a range index on `(status, createdAt)`, then wait for indexes to go online. Create fixtures containing two Persons, three Orders, and `PLACED` relationships, each test using its own scope. Write a test reading an Order along with its Person relationship, a test filtering Orders by status and date range, a test rejecting duplicate `orderCode` in an independent transaction, and a test verifying the index state is `ONLINE`. Run the entire suite twice consecutively to confirm data does not leak between runs.

## References

- [Spring Data Neo4j — Testing](https://docs.spring.io/spring-data/neo4j/reference/testing.html)
- [Spring Data Neo4j — Testing with Spring Boot and @DataNeo4jTest](https://docs.spring.io/spring-data/neo4j/reference/testing/testing-with-spring-boot.html)
- [Spring Boot 4.2 — Auto-configured Data Neo4j Tests](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [Testcontainers for Java — Neo4j Module](https://java.testcontainers.org/modules/databases/neo4j/)
- [Testcontainers for Java — Jupiter / JUnit 5](https://java.testcontainers.org/test_framework_integration/junit_5/)
- [Neo4j Cypher Manual — Constraints](https://neo4j.com/docs/cypher-manual/current/schema/constraints/)
- [Neo4j Cypher Manual — Create constraints](https://neo4j.com/docs/cypher-manual/current/schema/constraints/create-constraints/)
- [Neo4j Cypher Manual — Indexes](https://neo4j.com/docs/cypher-manual/current/indexes/)
- [Neo4j Cypher Manual — Show indexes](https://neo4j.com/docs/cypher-manual/current/indexes/performance-indexes/list-indexes/)
- [Neo4j Operations Manual — Built-in procedures (db.awaitIndex/db.awaitIndexes)](https://neo4j.com/docs/operations-manual/current/procedures/built-in-procedures/)
