# Testing Query Regressions, Graph Volume, and Test Isolation

A Spring Data Neo4j query may continue executing cleanly after a code change yet return the wrong number of nodes, omit relationships, sort differently, or degrade sharply as the graph grows. Moreover, a test might pass in isolation yet fail when run in parallel due to a shared database, shared business IDs, or overly broad cleanup. Therefore, testing the data layer must cover three layers: **query semantic regressions**, **behavior under graph scale**, and **data isolation across tests**.

This lesson uses a simple graph of `Customer`, `Product`, and `PURCHASED` relationships. The examples use JUnit 5, AssertJ, Spring Data Neo4j, `Neo4jClient`, and Testcontainers. You can substitute your application's nodes/relationships, while the fixture, assertion, and isolation principles remain the same.

## 1. Three Distinct Testing Layers

| Test Layer | Question to Answer | Primary Verification Approach |
| --- | --- | --- |
| Query regression | Does the query still return the right graph, counts, ordering, and fields? | Deterministic fixtures, result assertions, and edge cases |
| Graph volume / performance | Do results and query plans stay sound as node/relationship counts grow? | Cardinality-controlled datasets, `EXPLAIN`, `PROFILE`, metrics |
| Test isolation | Can tests run repeatedly, in parallel, and in any order without interfering? | Testcontainers, unique IDs, scoped cleanup, stable schema setup |

Do not try to answer all three questions in a single test. Query regression should prioritize correctness and stability; volume tests need large enough datasets and separate measurement; isolation tests must prove one test's fixtures cannot be read or deleted by another test.

```mermaid
flowchart TD
    A[Neo4j Test Suite] --> B[Query regression]
    A --> C[Graph volume]
    A --> D[Test isolation]
    B --> E[Correct results and semantics]
    C --> F[Plan, cardinality, and latency]
    D --> G[Dedicated fixtures and safe cleanup]
```

## 2. Using Real Neo4j for Integration Tests

Unit tests can mock repositories or `Neo4jClient` to test service logic, but mocks do not prove that Cypher runs cleanly, relationship mapping works, or transactions actually roll back. For custom Cypher, repository queries, and graph mapping, include integration tests connected to a real Neo4j instance.

Testcontainers can launch Neo4j in Docker for tests:

```java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.Neo4jContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
@Import(ProductFixture.class)
abstract class ProductQueryIntegrationTest {

    private static final String NEO4J_PASSWORD = "test-password";

    @Container
    static final Neo4jContainer<?> neo4j =
        new Neo4jContainer<>("neo4j:5.26-community")
            .withAdminPassword(NEO4J_PASSWORD);

    @DynamicPropertySource
    static void neo4jProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.neo4j.uri", neo4j::getBoltUrl);
        registry.add("spring.neo4j.authentication.username", () -> "neo4j");
        registry.add("spring.neo4j.authentication.password", () -> NEO4J_PASSWORD);
    }
}
```

This example assumes the project already includes Spring Boot test, `spring-boot-starter-data-neo4j`, Testcontainers JUnit Jupiter, and the Testcontainers Neo4j module. Pick a Neo4j image compatible with the SDN/Driver versions in your project's dependency management; pin a specific version so CI outcomes stay reproducible. Docker must be ready when tests run.

`@SpringBootTest` initializes the application context and uses the Neo4j configuration from the container. For repository-focused tests, you can use the `@DataNeo4jTest` slice if your project setup supports it; import auxiliary beans that the slice does not scan automatically. Whether using a slice or full context, real query tests must connect to Neo4j rather than merely mocking.

### Do Not Use Production Databases for Tests

Integration tests can create, modify, and delete data. Use a dedicated container or dedicated test database. Never point a test suite at a database holding real data, even if you intend to roll back after every test.

## 3. Designing Fixtures with Unique Identifiers

A good fixture should be small, easy to understand, produce deterministic expected results, and not depend on test order. Example testing a query for total quantities of products purchased by a customer:

```cypher
MATCH (c:Customer {customerId: $customerId})-[r:PURCHASED]->(p:Product)
WITH p, sum(r.quantity) AS totalQuantity
WHERE totalQuantity >= $minimumQuantity
RETURN p.sku AS sku,
       p.name AS name,
       totalQuantity
ORDER BY totalQuantity DESC, sku ASC
```

Fixture contents:

| Customer | Product | Quantity per Relationship | Total |
| --- | --- | --- | ---: |
| C-TEST | SKU-A | 2 and 1 | 3 |
| C-TEST | SKU-B | 3 | 3 |
| C-TEST | SKU-C | 1 | 1 |

With `minimumQuantity = 3`, the expected output is `SKU-A` then `SKU-B`. Both products share the same total quantity, so `sku ASC` guarantees deterministic ordering. `SKU-C` must be filtered out by the post-aggregation `WHERE` clause.

In real tests, generate a distinct `testRunId` per test and attach it to all created nodes/relationships. Customer/Product IDs should also embed `testRunId` to prevent collisions with other tests.

## 4. Testing Query Regressions Through Repositories

Entity used in the example:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Product")
public class Product {

    @Id
    private String sku;

    private String name;

    public String getSku() { return sku; }
    public String getName() { return name; }
    public void setSku(String sku) { this.sku = sku; }
    public void setName(String name) { this.name = name; }
}
```

Repository declaring the custom query:

```java
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface ProductRepository extends Neo4jRepository<Product, String> {

    @Query("""
        MATCH (c:Customer {customerId: $customerId})-[r:PURCHASED]->(p:Product)
        WITH p, sum(r.quantity) AS totalQuantity
        WHERE totalQuantity >= $minimumQuantity
        RETURN p
        ORDER BY totalQuantity DESC, p.sku ASC
        """)
    List<Product> findPurchasedProducts(
        @Param("customerId") String customerId,
        @Param("minimumQuantity") long minimumQuantity
    );
}
```

The repository returns `Product`, so tests focus on entity mapping results. If a query returns a DTO/projection, add assertions for every aliased field in Cypher. Do not only assert that the list is non-empty; assert full cardinality, ordering, and values.

### Creating Fixtures with `Neo4jClient`

```java
import java.util.List;
import java.util.Map;
import org.springframework.data.neo4j.core.Neo4jClient;

public class ProductFixture {

    private final Neo4jClient neo4jClient;

    public ProductFixture(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public void createPurchaseGraph(String runId) {
        String customerId = "C-" + runId;

        neo4jClient.query("""
                CREATE (c:Customer {
                    customerId: $customerId,
                    testRunId: $runId
                })
                WITH c
                UNWIND $rows AS row
                MERGE (p:Product {sku: row.sku})
                SET p.name = row.name,
                    p.testRunId = $runId
                CREATE (c)-[:PURCHASED {
                    quantity: row.quantity,
                    testRunId: $runId
                }]->(p)
                """)
            .bind(customerId).to("customerId")
            .bind(runId).to("runId")
            .bind(List.of(
                Map.of("sku", "A-" + runId, "name", "Product A", "quantity", 2),
                Map.of("sku", "A-" + runId, "name", "Product A", "quantity", 1),
                Map.of("sku", "B-" + runId, "name", "Product B", "quantity", 3),
                Map.of("sku", "C-" + runId, "name", "Product C", "quantity", 1)
            )).to("rows")
            .run();
    }
}
```

This fixture creates one Customer and three Products, with two relationships pointing to the same SKU-A to exercise aggregation. The `Product` entity uses `sku` as `@Id`; the fixture appends the run ID suffix to each SKU so every test gets its own business keys.

## 5. Assertions for Results, Ordering, and Edge Cases

Tests should clearly express the query's contract:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.neo4j.core.Neo4jClient;

class ProductQueryRegressionTest extends ProductQueryIntegrationTest {

    @Autowired ProductRepository productRepository;
    @Autowired ProductFixture productFixture;
    @Autowired Neo4jClient neo4jClient;

    private String runId;
    private String customerId;

    @BeforeEach
    void setUp() {
        runId = UUID.randomUUID().toString();
        customerId = "C-" + runId;
        productFixture.createPurchaseGraph(runId);
    }

    @AfterEach
    void cleanUp() {
        neo4jClient.query("""
                MATCH (n {testRunId: $runId})
                DETACH DELETE n
                """)
            .bind(runId).to("runId")
            .run();
    }

    @Test
    void aggregatesQuantityAndUsesStableTieBreakOrder() {
        List<Product> result = productRepository.findPurchasedProducts(customerId, 3);

        assertThat(result)
            .extracting(Product::getSku)
            .containsExactly("A-" + runId, "B-" + runId);
    }

    @Test
    void returnsEmptyWhenCustomerDoesNotExist() {
        assertThat(productRepository.findPurchasedProducts("missing-" + runId, 1))
            .isEmpty();
    }

    @Test
    void appliesMinimumQuantityBoundary() {
        assertThat(productRepository.findPurchasedProducts(customerId, 4)).isEmpty();
    }
}
```

This example uses an abstract base test class to share Testcontainers and Spring Test configuration across regression test classes. If your project prefers avoiding base class inheritance, move container configuration into a shared test configuration and import it into each test class; avoid extending a concrete test class containing `@Test` methods because the test runner may re-run inherited tests.

Other valuable assertions:

- Exact relationship direction: `Customer -[:PURCHASED]-> Product`, rejecting the reverse direction.
- No duplicate results when a Product has multiple relationships.
- Accurate aggregated totals when multiple relationships target the same node.
- Thresholds equal to, below, and above actual values.
- Empty result when the root node does not exist.
- Null or missing properties handled per defined semantics.
- Stable sorting when two results share the same score/total.
- Pagination neither duplicates nor drops records across pages.
- Parameters are bound safely without concatenating user data into Cypher.

## 6. Testing Query Mapping and Relationships

For repositories returning entities with relationships, confirm the graph hydrates accurately:

1. Create source and target nodes via fixtures with dedicated IDs.
2. Create relationships with the right type, direction, and properties.
3. Call `findById` or the custom query.
4. Verify target nodes, relationship properties, and cardinality.
5. Add cases with zero relationships and cases with multiple relationships.

Example query checking relationship properties:

```cypher
MATCH (c:Customer {customerId: $customerId})-[r:PURCHASED]->(p:Product)
RETURN p.sku AS sku, r.quantity AS quantity
ORDER BY sku, quantity
```

Do not check only the count of returned Products. A mapping bug can return the right nodes while dropping `quantity`, reading the wrong direction, or fabricating duplicate relationships. For custom queries using aggregation, verify row counts both before and after aggregation.

## 7. Regression Testing with Boundary Data

A strong query regression suite uses small fixtures that cover cases capable of altering query semantics:

| Case | What to Verify |
| --- | --- |
| Missing root node | Empty result, no unexpected exception outside the contract |
| Root node with no relationships | Empty result, or root still returned if `OPTIONAL MATCH` is required |
| Single node with multiple relationships | No unintended result duplication |
| Two relationship branches targeting the same node | Aggregation and `DISTINCT` are accurate |
| Missing or null properties | `WHERE` predicates, `coalesce`, and mapping honor semantics |
| Value right on threshold | Exact boundary condition |
| Two results tied on score | Stable tie-breaker applied |
| Last page smaller than page size | Total record count across pages is accurate |
| Reversed relationship direction | Query does not accidentally match |
| Parameter with special characters | Safe binding and accurate results |

Do not snapshot entire query plans or generated Cypher strings as immutable golden files. Frameworks and planners can alter query phrasing without changing results. Prioritize testing the data contract; check query plans in dedicated performance tests.

## 8. Inspecting Query Plans with `EXPLAIN` and `PROFILE`

`EXPLAIN` asks Neo4j to plan the query without executing it. `PROFILE` executes the query and collects actual operator metrics. Because `PROFILE` actually runs the statement, never run it casually with write queries on a shared database.

Example inspecting a query's plan:

```cypher
EXPLAIN
MATCH (c:Customer {customerId: $customerId})-[r:PURCHASED]->(p:Product)
RETURN p.sku, sum(r.quantity)
```

When profiling in an isolated test environment:

```cypher
PROFILE
MATCH (c:Customer {customerId: $customerId})-[r:PURCHASED]->(p:Product)
RETURN p.sku, sum(r.quantity)
```

Key observations to check:

- Whether node lookups by business key use an appropriate index seek or scan the entire label.
- Whether row counts spike unexpectedly across operators due to relationship fan-out.
- Whether any unintended `CartesianProduct` appears.
- Whether sorting/aggregation occurs over an excessively large dataset.
- How database hits and per-operator timings scale as cardinality increases.
- Whether the query returns unnecessary columns or hydrates unneeded graphs.

Do not assert that every query must contain an exact `NodeIndexSeek` operator name or a rigid plan tree. Operator names and planner choices can vary with Neo4j version, statistics, indexes, and data. Verify practical goals: bounded lookups, reasonable row counts, and no unexpected scans/Cartesian products.

## 9. Creating Controlled-Volume Graphs

Volume tests need fixtures at deterministic scales. You can use `UNWIND` to generate test data rapidly while attaching `testRunId` for cleanup:

```cypher
UNWIND range(1, $nodeCount) AS i
CREATE (:Product {
    sku: $runId + '-' + toString(i),
    name: 'Product ' + toString(i),
    testRunId: $runId,
    sequence: i
})
```

Creating relationships at a deterministic density:

```cypher
MATCH (p:Product {testRunId: $runId})
WITH p ORDER BY p.sequence
WITH collect(p) AS products
UNWIND range(0, size(products) - 2) AS i
WITH products[i] AS source, products[i + 1] AS target
CREATE (source)-[:RELATED_TO {testRunId: $runId}]->(target)
```

The second query builds a linear chain of relationships. For graphs with fan-out, parameterize the average number of relationships per node to test different density levels.

Do not use unseeded random data for benchmarks; identical test runs must have reproducible cardinality and data distribution. You can generate levels like 1,000, 10,000, and 100,000 nodes, selecting sizes suited to CI resources and pipeline duration.

## 10. Measuring Results as the Graph Scales

Volume testing is more than counting nodes. Define the graph shape:

| Parameter | Examples | Impact |
| --- | ---: | --- |
| Node count | 1k / 10k / 100k | Graph size |
| Relationship count | 2k / 50k / 500k | Traversal and fan-out cost |
| Average degree | 2 / 5 / 20 | Number of neighbors to traverse |
| Maximum degree | 100 / 1k | Hot nodes and skew |
| Property size | small / medium / large | Payload and heap during mapping |
| Filter match ratio | 1% / 10% / 100% | Query selectivity |

At each data scale, record:

- Accurate results and returned record count.
- Query latency p50/p95 across multiple runs, not a single execution.
- Batch execution throughput.
- Database hits, rows processed, and query plan.
- Heap usage, transaction memory, and transaction hold duration.
- Lock waits, deadlocks, and retries if concurrent writers exist.

Separate fixture creation time from measured query execution time. Warm up the connection pool and query plan cache before recording numbers. If a test includes container startup in its measurement, the timing reflects startup overhead rather than query performance.

## 11. Writing Reproducible Volume Tests

Example batch node creation helper:

```java
import java.util.Map;

import org.springframework.data.neo4j.core.Neo4jClient;

public class GraphVolumeFixture {

    private final Neo4jClient neo4jClient;

    public GraphVolumeFixture(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public long createProducts(String runId, int nodeCount) {
        Map<String, Object> result = neo4jClient.query("""
                UNWIND range(1, $nodeCount) AS i
                CREATE (:Product {
                    sku: $runId + '-' + toString(i),
                    name: 'Product ' + toString(i),
                    testRunId: $runId,
                    sequence: i
                })
                RETURN count(*) AS created
                """)
            .bind(nodeCount).to("nodeCount")
            .bind(runId).to("runId")
            .fetch()
            .one()
            .orElseThrow();

        return ((Number) result.get("created")).longValue();
    }
}
```

Test verifying cardinality before running queries:

```java
long created = graphVolumeFixture.createProducts(runId, 10_000);
assertThat(created).isEqualTo(10_000);

long actual = neo4jClient.query("""
        MATCH (p:Product {testRunId: $runId})
        RETURN count(p) AS total
        """)
    .bind(runId).to("runId")
    .fetchAs(Long.class)
    .one()
    .orElseThrow();

assertThat(actual).isEqualTo(10_000L);
```

When testing relationship volume, count relationships tagged with `testRunId` separately. Never infer relationship count from node count because graphs can have uneven degree distributions.

## 12. Performance Assertions: Avoiding Fragile Time Thresholds

Avoid writing unit-style assertions like:

```java
assertThat(Duration.between(start, end).toMillis()).isLessThan(50);
```

Tight absolute thresholds easily flake due to CPU noise, GC, Docker scheduling, CI load, or cold caches. Instead:

- Functional CI: verify accurate results, absence of blatantly bad query plans, and no unexpected cardinality blow-up.
- Dedicated performance pipeline: run larger datasets, warm up, repeat multiple iterations, and track p50/p95/throughput.
- Compare versions relatively on the same runner class, same container image, same dataset, and same configuration.
- Use a regression budget with sensible margins and require multiple threshold violations before flagging a regression.
- Record Neo4j version, SDN/Driver version, heap, indexes, dataset size, and container configuration alongside results.

When alerting on plan regressions, check meaningful characteristics such as a query falling back to scanning a large label or introducing a Cartesian product. Avoid asserting the entire plan tree since the planner can change operators while keeping good performance.

## 13. Verifying Indexes and Constraints in Tests

Volume tests must run with the same indexes/constraints as the application environment. Example:

```cypher
CREATE CONSTRAINT product_sku_unique IF NOT EXISTS
FOR (p:Product)
REQUIRE p.sku IS UNIQUE
```

```cypher
CREATE INDEX customer_id_index IF NOT EXISTS
FOR (c:Customer)
ON (c.customerId)
```

Ensure indexes reach the `ONLINE` state before benchmarking. Newly created indexes may take time to populate; measuring queries before indexes are ready skews results. Do not create/drop schemas in every test method; run schema setup once for the test database or via migration tests.

Do not rely on `IF NOT EXISTS` alone to prove the schema is right: if a constraint with the same name exists under a different definition, tests still need to check expected labels/properties/types. Schema regressions should have dedicated assertions for required indexes and constraints.

## 14. Isolating Data Across Tests with `testRunId`

A test must never depend on data created by an earlier test. A simple and effective strategy is generating a unique `testRunId` per test and attaching it to every fixture node and relationship:

```java
private String runId;

@BeforeEach
void setUp() {
    runId = UUID.randomUUID().toString();
}
```

When creating data:

```cypher
CREATE (c:Customer {
    customerId: $customerId,
    testRunId: $runId
})
CREATE (p:Product {
    sku: $sku,
    testRunId: $runId
})
CREATE (c)-[:PURCHASED {testRunId: $runId, quantity: 1}]->(p)
```

Cleanup deletes only data belonging to the current test:

```cypher
MATCH (n {testRunId: $runId})
DETACH DELETE n
```

`DETACH DELETE` removes nodes along with relationships attached to them. Only use this when the test's fixtures do not connect to shared nodes. If relationships link to shared data, delete relationships bearing `testRunId` first, then delete the test nodes; never detach a test node from a shared graph unintentionally.

Never use broad cleanup such as:

```cypher
MATCH (n)
DETACH DELETE n
```

on a database shared by multiple tests or test workers. That statement can wipe data in use by another test and cause flaky failures.

## 15. Scoped Cleanup of Relationships and Nodes

When a test might connect fixture nodes to non-fixture nodes, delete relationships tagged with the run ID first:

```cypher
MATCH ()-[r {testRunId: $runId}]-()
DELETE r
```

Then delete nodes belonging to the run:

```cypher
MATCH (n {testRunId: $runId})
DELETE n
```

If all nodes and relationships are owned by the test, a single `MATCH (n {testRunId}) DETACH DELETE n` is shorter. Pick a consistent convention across fixture builders and cleanup helpers.

For volume tests creating hundreds of thousands of nodes, cleanup itself can be a heavy workload. Run cleanup after finishing measurements, or tear down a dedicated test container/database instead of running a massive delete when the environment lifecycle permits. Never include cleanup time in benchmarked query latency.

## 16. Is Transaction Rollback Enough to Isolate Tests?

Transaction rollback helps, yet should not be the sole isolation mechanism:

- Repository methods can open separate transactions if the test does not run in the same transaction context.
- Tests spawning multiple threads/sessions can create independent transactions.
- Async workers may keep writing after the test method returns.
- Reactive transactions attach to the Reactor Context; a test publisher does not automatically join an imperative test-managed transaction.
- Tests invoking `REQUIRES_NEW` can commit independently of the outer transaction.
- DDL/schema operations can follow separate transaction rules.

If using Spring's test-managed transactions, verify actual rollback with the Neo4j transaction manager and the exact invocation path under test. For reactive tests, use `StepVerifier` to subscribe/await publishers and manage transactions with `TransactionalOperator` or proper service boundaries. Even then, unique fixture IDs and scoped cleanup keep tests far more resilient.

`@DirtiesContext` resets the Spring application context; it does not wipe data inside a running Neo4j container. Never use it as a substitute for database cleanup.

## 17. Running Parallel Tests Safely

JUnit can execute test methods or classes in parallel. When multiple tests share a Neo4j container/database:

1. Generate a unique `testRunId` per test, not merely per class.
2. Use business IDs suffixed/prefixed with the run ID.
3. Attach the run ID to every fixture node and relationship.
4. Clean up only data belonging to the current run.
5. Never alter schema inside individual test methods; create schema once before the suite.
6. Never use a mutable singleton fixture builder holding state across tests.
7. If a test must alter global schema or database configuration, run it sequentially or use a separate database/container.
8. Avoid having one test wipe an entire label while another test queries that label.

If isolation by unique keys cannot be guaranteed, disable parallel execution for tests sharing a database using JUnit `@ResourceLock` or suite configuration. That is a synchronization measure, not a replacement for proper fixtures and scoped cleanup.

## 18. Organizing Testcontainers by Cost

| Strategy | Advantages | Trade-offs |
| --- | --- | --- |
| Static container shared within one test class | Starts once, fast tests | Requires unique fixture IDs and strict cleanup |
| Singleton container for the entire suite | Reduces startup time across many classes | Classes must obey shared isolation and schema lifecycle |
| Dedicated container per class | Stronger inter-class isolation | Higher startup time and Docker resource usage |
| Dedicated container per method | Strongest isolation | Very slow, CPU/RAM heavy; rarely needed |
| Dedicated database per test | Strong data isolation if edition supports multi-database | Complex provisioning and may require Enterprise |

For typical CI, one container per class or per suite paired with unique `testRunId` values is usually a good balance. When using a singleton container, do not let individual tests stop the container or drop shared schema.

## 19. Testing Isolation with a Negative Test

Beyond testing each test independently, you can verify that data from run A never appears in queries for run B:

```cypher
MATCH (p:Product {testRunId: $runId})
RETURN count(p) AS total
```

The test creates two run IDs and two separate datasets, then confirms each query sees only its own run's data. After cleaning up run A, run B must remain intact:

```java
assertThat(countProducts(runA)).isEqualTo(2);
assertThat(countProducts(runB)).isEqualTo(3);

deleteRun(runA);

assertThat(countProducts(runA)).isZero();
assertThat(countProducts(runB)).isEqualTo(3);
```

This is an essential test for cleanup helpers, especially when CI splits tests across multiple workers or runs test classes concurrently.

## 20. Reactive Tests and Isolation

For reactive repositories, publishers execute only when subscribed to. Use `StepVerifier` to await completion before cleanup:

```java
StepVerifier.create(reactiveProductRepository.findById(productId))
    .assertNext(product -> assertThat(product.getSku()).isEqualTo(productId))
    .verifyComplete();
```

Do not call `subscribe()` and exit the test immediately; cleanup could run before the query completes. To test multiple operations in a single reactive transaction, compose them in the same pipeline and use `TransactionalOperator` or reactive `@Transactional` with the right transaction manager.

Example:

```java
Mono<Void> work = reactiveProductRepository.save(product)
    .then(reactiveProductRepository.findById(product.getSku()))
    .switchIfEmpty(Mono.error(new AssertionError("Product was not visible")))
    .then();

StepVerifier.create(transactionalOperator.transactional(work))
    .verifyComplete();
```

If a test needs to verify rollback, read from a new transaction after the transactional publisher finishes to confirm the node does not exist. Do not rely on a query running inside the same transaction to conclude data rolled back.

## 21. CI: Splitting Tests by Goal

A pipeline can separate tests into groups:

| Group | Contents | Suggested Cadence |
| --- | --- | --- |
| Unit | Mapping helpers, service logic, parameter preparation | Every commit |
| Query integration | Custom Cypher, repository mapping, transactions | Every pull request |
| Isolation | Cleanup, run IDs, parallel execution | Every pull request or nightly |
| Graph volume | Large datasets, cardinality, `PROFILE`, p95 | Nightly or pre-release |
| Compatibility | Supported Neo4j versions/editions | Per release matrix |

Do not let heavy volume tests slow down every developer feedback loop. Yet do not omit them completely either: small regression tests cannot catch issues that appear only when a graph holds millions of relationships or heavily skewed degrees.

## 22. Common Pitfalls

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Passes alone yet fails in suite | Fixed business IDs or leftover data | Generate `testRunId` and perform scoped cleanup |
| Query result ordering shifts | Missing `ORDER BY` tie-breaker | Sort deterministically by secondary key |
| Row count multiplies several times | Relationship fan-out or missing aggregation/`DISTINCT` | Assert cardinality and inspect plan |
| Query slows down on large graph | Label scan, missing index, overly broad traversal | `EXPLAIN`/`PROFILE`, index right properties, bound traversal |
| CI benchmark flakes pass/fail | Tight latency threshold or cold fixture | Separate performance pipeline, warm up, measure repeatedly |
| Test deletes another test's data | Overly broad `MATCH (n) DETACH DELETE n` cleanup | Delete by `testRunId` |
| Reactive test ends prematurely | Did not wait for publisher completion | Use `StepVerifier` or appropriate await |
| `@DirtiesContext` yet data remains | Context reset does not clear the database | Clean up graph or tear down container |
| Profiling query mutates database | `PROFILE` executes the query | Use dedicated test database and cleanup; use `EXPLAIN` for non-executing plans |
| Volume test shows abnormally low throughput | Measuring fixture/index creation time too | Separate setup, index population, and query measurement |

## 23. Pre-Merge Checklist

1. Every custom query has tests for primary results, empty results, and boundary conditions.
2. Assertions verify cardinality, ordering, relationship direction, and required properties.
3. Fixtures run against real Neo4j for critical queries/mappings.
4. Test data carries a dedicated `testRunId` per test.
5. Cleanup never deletes nodes/relationships outside the test's scope.
6. Schemas/indexes are created once and reach `ONLINE` before volume tests.
7. Graph volume covers multiple node counts, relationship counts, and degrees.
8. `EXPLAIN`/`PROFILE` are used appropriately without rigidly snapshotting plans.
9. Performance budgets are measured in stable environments with warm-up and multiple runs.
10. Parallel tests never share business IDs or mutable fixture state.
11. Reactive publishers are subscribed to and finish before cleanup.
12. Rollback tests are verified via a new transaction or post-transaction read.

## Conclusion

Query regression testing must verify graph semantics: right nodes, right relationships, aggregations, cardinality, ordering, and boundary cases. Volume testing requires building graphs of controlled size and degree, inspecting `EXPLAIN`/`PROFILE`, measuring across multiple iterations, and separating setup from query timing. Isolation is ensured through dedicated Neo4j test instances, unique `testRunId` markers, avoiding unintended shared fixtures, and scoped cleanup; rollback or `@DirtiesContext` alone does not replace those safeguards. When all three layers are designed distinctly yet executed in the pipeline, query and mapping regressions become far easier to catch—even at large graph scales or under parallel execution.

## References

- [Spring Boot — `@DataNeo4jTest` test slice](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [Spring Data Neo4j 8.1.2 — Testing and repository integration](https://docs.spring.io/spring-data/neo4j/reference/testing.html)
- [Testcontainers — Neo4j module](https://java.testcontainers.org/modules/databases/neo4j/)
- [Neo4j Cypher Manual — `EXPLAIN` and `PROFILE`](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/execution-plans/)
- [Neo4j Cypher Manual — `UNWIND`](https://neo4j.com/docs/cypher-manual/current/clauses/unwind/)
- [Neo4j Operations Manual — Indexes](https://neo4j.com/docs/operations-manual/current/performance/index-configuration/)
- [JUnit 5 User Guide — Parallel Execution and Resource Locks](https://junit.org/junit5/docs/current/user-guide/#writing-tests-parallel-execution)
