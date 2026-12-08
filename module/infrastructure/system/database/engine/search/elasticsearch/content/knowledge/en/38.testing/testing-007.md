# Integration Testing with Testcontainers and Waiting for Searchable Data

Testing an Elasticsearch repository with mocks can verify that a service invokes the right method, but it does not prove that mappings are created properly, analyzers work as intended, Query DSL returns the right documents, or data has been refreshed for search. Those behaviors can only be verified when tests send requests to a real Elasticsearch server.

Testcontainers lets each integration test suite start Elasticsearch inside Docker, connect Spring Data Elasticsearch to the container's dynamic endpoint, prepare indices and sample data, and clean up the environment when tests finish. Tests run against the same engine and REST API used by the application, while each run starts from a clean state.

A common source of bugs in integration tests is confusing **a successful document write** with **the document appearing in search results**. Elasticsearch is a near-real-time system: an index operation can be acknowledged before a refresh makes the data visible to search. This lesson focuses on creating reliable test environments and waiting properly for searchable visibility without relying on fixed sleep durations.

## 1. What do unit tests and integration tests verify?

The two test types answer different questions:

| Test type | Scope | What it can verify | What it cannot verify |
|---|---|---|---|
| Unit test with mocks | A service or query factory | Conditional branches, error handling, repository call arguments, business rules | Elasticsearch mappings, analyzers, refresh, shards, and real query results |
| Integration test with Testcontainers | Application connected to real Elasticsearch | Serialization, mappings, index creation, queries, sorting, aggregations, refresh, and bulk behavior | Multi-node failover, production network partitions, or large-cluster load |
| System test with a multi-node environment | Multiple components and a production-like cluster | Replication, shard allocation, security integration, rolling upgrades, and distributed behavior | Every real-world production load or failure condition |

You do not need to start a container for every unit test. Use mocks for pure Java logic and reserve Testcontainers for behaviors that depend on Elasticsearch. This split keeps tests fast while still providing evidence for mappings and queries.

## 2. Choosing a compatible Elasticsearch version

The image used in tests should follow the Elasticsearch version supported by Spring Data Elasticsearch in your project. According to the Spring Data compatibility matrix at the time of writing:

| Spring Data Release Train | Spring Data Elasticsearch | Elasticsearch | Spring Framework |
|---|---|---|---|
| `2026.1` | `6.2.x` | `9.5.6` | `7.1.x` |
| `2026.0` | `6.1.x` | `9.4.2` | `7.0.x` |
| `2025.1` | `6.0.x` | `9.2.2` | `7.0.x` |
| `2025.0` | `5.5.x` | `8.18.1` | `6.2.x` |

The examples below use Elasticsearch `9.5.6` to align with Spring Data Elasticsearch `6.2.x`. Substitute the image tag matching your application's matrix. Never use the `latest` tag in a test suite because the image can change between runs and destabilize CI results.

Testcontainers Java provides a dedicated Elasticsearch module based on Elastic's official Docker image. The module version illustrated in current Testcontainers documentation is `2.0.5`; check the corresponding release if your project uses a Testcontainers BOM or separate dependency management.

## 3. Adding test dependencies

For Spring Boot with Maven, for example:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-testcontainers</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>testcontainers-elasticsearch</artifactId>
        <version>${testcontainers.version}</version>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.awaitility</groupId>
        <artifactId>awaitility</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Set `testcontainers.version` to your selected Testcontainers version, such as `2.0.5`. Spring Boot manages versions for dependencies included in Boot's BOM; inspect the dependency tree to avoid pulling two different versions of Testcontainers.

If using the JUnit extension with `@Testcontainers` and `@Container`, add the `testcontainers-junit-jupiter` module at the same version. The main examples in this lesson define the container as a Spring bean so Spring manages the container lifecycle alongside the `ApplicationContext`.

## 4. Starting Elasticsearch with Testcontainers

Elasticsearch 8 and later enable security and HTTPS by default in the official image. Therefore, tests must configure the client to trust the container's CA and supply credentials. Avoid disabling TLS across the entire test suite just to shorten setup; testing secured connections catches configuration issues closer to production.

### 4.1. Using Spring Boot Service Connection

Spring Boot can automatically build `ElasticsearchConnectionDetails` from `ElasticsearchContainer` via `@ServiceConnection`. With HTTPS enabled on Elasticsearch, `@Ssl` tells Boot to detect the container's SSL material and configure the client accordingly.

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.boot.testcontainers.service.connection.Ssl;
import org.springframework.context.annotation.Bean;
import org.testcontainers.elasticsearch.ElasticsearchContainer;
import org.testcontainers.utility.DockerImageName;

@TestConfiguration(proxyBeanMethods = false)
class ElasticsearchTestConfiguration {

    @Bean
    @ServiceConnection
    @Ssl
    ElasticsearchContainer elasticsearchContainer() {
        return new ElasticsearchContainer(
            DockerImageName.parse(
                "docker.elastic.co/elasticsearch/elasticsearch:9.5.6"
            )
        ).withEnv("ES_JAVA_OPTS", "-Xms512m -Xmx512m");
    }
}
```

`@ServiceConnection` generates connection details that Spring Boot auto-configuration uses instead of preconfigured endpoints. `@Ssl` enables the client to verify the Elasticsearch container's certificate. There is no need to hardcode host ports because Testcontainers assigns dynamic ports.

Declaring the container as a bean in test configuration ties its lifecycle to the Spring `ApplicationContext`. This is helpful when the Spring TestContext caches contexts across multiple test classes; a static `@Container` stopped after the first class can leave a cached context pointing at a stopped container.

### 4.2. Combining with `SpringBootTest`

```java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;

@SpringBootTest
@Import(ElasticsearchTestConfiguration.class)
class ApplicationIntegrationTest {
    // Inject ElasticsearchOperations and test services here.
}
```

`@SpringBootTest` initializes the full application context. It is a good choice when you want to verify client configuration, converters, repositories, and services together. For tests needing only the Elasticsearch data slice, you can use the test slice corresponding to your Spring Boot version to reduce startup time.

### 4.3. Using a JUnit container field when not managed by Spring

Testcontainers also supports the JUnit Jupiter extension:

```java
import org.junit.jupiter.api.Test;
import org.testcontainers.elasticsearch.ElasticsearchContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.junit.jupiter.api.Assertions.assertTrue;

@Testcontainers
class ElasticsearchContainerTest {

    @Container
    static final ElasticsearchContainer elasticsearch =
        new ElasticsearchContainer(
            DockerImageName.parse(
                "docker.elastic.co/elasticsearch/elasticsearch:9.5.6"
            )
        );

    @Test
    void startsElasticsearch() {
        assertTrue(elasticsearch.isRunning());
    }
}
```

A `static` container is shared across test methods in the class; a non-static container is created and stopped per method. The static approach is usually faster. When combining with Spring `ApplicationContext` caching, consider a container bean as shown earlier so cached contexts do not hold connections to a container stopped by JUnit.

## 5. Is the container running and is the cluster ready?

Distinguish three states:

1. The Docker container is created and the Elasticsearch process has started.
2. Elasticsearch's HTTP endpoint responds to requests.
3. The cluster has reached health status and shards needed by tests are allocated.

Testcontainers Elasticsearch uses a wait strategy to wait for service startup. `container.start()` completing means the container's wait condition is satisfied; it does not guarantee every shard is `green` or every index exists yet.

You can use the Cluster Health API to wait for a minimum status:

```http
GET /_cluster/health?wait_for_status=yellow&timeout=30s
```

On a single node, the cluster is usually `yellow` because replica shards cannot be allocated on the same node holding the primary. `yellow` still allows reads and writes via primary shards. Do not require waiting for `green` unless the test specifically verifies replicas and uses multiple nodes or sets replicas to 0.

If a test needs to verify that a specific index has active primary shards, wait on that index's health rather than only checking the process:

```http
GET /_cluster/health/products-it?wait_for_status=yellow&wait_for_no_initializing_shards=true&timeout=30s
```

Health timeouts must be bounded. If the cluster fails to satisfy the condition, let the test fail clearly instead of waiting indefinitely or proceeding against an unready environment.

## 6. Preparing indices and mappings for tests

An integration test should explicitly create the index with the mapping it intends to verify. Do not let dynamic mapping silently create unintended fields and cause tests to pass accidentally.

Example entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;

@Document(indexName = "products-it", createIndex = false)
public record Product(
    @Id String id,
    @Field(type = FieldType.Text) String name,
    @Field(type = FieldType.Keyword) String category,
    @Field(type = FieldType.Boolean) boolean active
) {}
```

`createIndex = false` lets the test control when the index is created. Before each test, create the index with its mapping:

```java
import org.springframework.data.elasticsearch.core.IndexOperations;

IndexOperations indexOperations = operations.indexOps(Product.class);
if (indexOperations.exists()) {
    indexOperations.delete();
}
indexOperations.createWithMapping();
```

`createWithMapping()` creates the index using the settings and mappings declared on the entity. If a test needs custom analyzers, normalizers, aliases, or replica counts, declare settings on the entity or create the index via `IndexOperations` with the corresponding settings/mappings.

For tests verifying mappings, read back the mapping after creation and assert field types. A search test that happens to return the right results is not enough to prove the mapping is right if the query does not actually exercise the field under inspection.

## 7. A successful write does not mean search sees the document

Elasticsearch is a near-real-time search engine. A write request can return successfully once the document is indexed into a shard, yet search will not see the document until that shard refreshes.

On Elastic Stack, `index.refresh_interval` defaults to `1s`. On Elastic Cloud Serverless, the default is `5s`. Elasticsearch optimizes refreshes for shards without active search traffic; only shards that have seen recent searches receive normal periodic refreshes. Consequently, tests must never assume a `save` call makes a document searchable immediately.

### 7.1. Three values of `refresh`

| Value | Behavior | When appropriate |
|---|---|---|
| `false` or omitted | Performs no refresh action; changes become searchable after a later refresh | Default for ordinary workloads |
| `wait_for` | Waits for a refresh to make the request's changes searchable before returning | When a flow needs read-after-write without forcing refreshes |
| `true` | Forces an immediate refresh of affected shards after the request | Use only when strictly necessary and cost is understood |

`refresh=wait_for` waits for a periodic refresh; it does not mean forcing an immediate refresh. If `index.refresh_interval` is set to `-1` (periodic refresh disabled), a `wait_for` request can block until another operation refreshes the shard. `refresh=true` creates small segments more frequently and can raise indexing, search, and merge overhead.

### 7.2. Refreshing once after preparing test fixtures

For tests writing multiple documents and then querying, the cleanest and most stable approach is to write all fixtures first, then refresh the index once:

```java
operations.save(productA);
operations.save(productB);

operations.indexOps(Product.class).refresh();

SearchHits<Product> hits = operations.search(
    Query.findAll(),
    Product.class
);
```

`IndexOperations.refresh()` acts as a clear barrier between data setup and result assertions. Avoid refreshing after every single document when loading a large batch; refreshing once after the batch reduces unnecessary force refreshes.

### 7.3. Using `RefreshPolicy.WAIT_UNTIL` for read-after-write flows

Spring Data Elasticsearch provides `RefreshPolicy` with values `NONE`, `IMMEDIATE`, and `WAIT_UNTIL`. You can apply a policy to an operation:

```java
import org.springframework.data.elasticsearch.core.RefreshPolicy;

Product saved = operations
    .withRefreshPolicy(RefreshPolicy.WAIT_UNTIL)
    .save(product);

SearchHits<Product> hits = operations.search(
    Query.findAll(),
    Product.class
);
```

`withRefreshPolicy()` returns an operations instance using that policy. `WAIT_UNTIL` is useful when the application contract requires a document to be searchable before the write call returns. In tests, ensure the index uses periodic refresh; if a test disables refresh intervals, refresh manually or restore the interval before waiting.

Avoid setting `IMMEDIATE` as a global default just to make tests pass. It can mask synchronization bugs in the application design and trigger heavier refresh behavior than production.

## 8. Waiting for eventual consistency with Awaitility

When you want to test production-like eventual consistency, do not force a refresh in the test. Instead, poll the search condition until it is satisfied or times out.

```java
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;

@Test
void documentEventuallyBecomesSearchable() {
    Product product = new Product(
        "P-1001",
        "Wireless Headphones",
        "audio",
        true
    );

    operations.save(product);

    await()
        .alias("product becomes searchable after refresh")
        .atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() -> {
            SearchHits<Product> hits = operations.search(
                Query.findAll(),
                Product.class
            );

            assertThat(hits.getSearchHits())
                .extracting(SearchHit::getId)
                .contains("P-1001");
        });
}
```

Polling search also generates search activity on the shard, activating the index's periodic search-active refresh mechanism. The 10-second timeout is an example limit; choose a value matching your refresh interval, CI environment, and test SLA. On timeout, Awaitility reports the last failing assertion instead of letting the test hang.

Never use `Thread.sleep(1000)` to assume a refresh has finished. Busy CI machines, slow Docker startup, or different refresh intervals can make the test flaky. Awaitility verifies the actual condition and is far more reliable.

## 9. Writing a complete integration test

The example below uses Spring Boot, a container bean, `ElasticsearchOperations`, and a dedicated index for the test class:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;
import org.springframework.data.elasticsearch.core.IndexOperations;
import org.springframework.data.elasticsearch.core.SearchHit;
import org.springframework.data.elasticsearch.core.SearchHits;
import org.springframework.data.elasticsearch.core.query.Query;

@SpringBootTest
@Import(ElasticsearchTestConfiguration.class)
class ProductSearchIntegrationTest {

    @Autowired
    private ElasticsearchOperations operations;

    private IndexOperations indexOperations;

    @BeforeEach
    void createIndex() {
        indexOperations = operations.indexOps(Product.class);
        if (indexOperations.exists()) {
            indexOperations.delete();
        }
        assertThat(indexOperations.createWithMapping()).isTrue();
    }

    @AfterEach
    void deleteIndex() {
        if (indexOperations != null && indexOperations.exists()) {
            indexOperations.delete();
        }
    }

    @Test
    void savesDocumentAndFindsItAfterRefresh() {
        Product product = new Product(
            "P-1001",
            "Wireless Headphones",
            "audio",
            true
        );

        Product saved = operations.save(product);
        assertThat(saved.id()).isEqualTo("P-1001");

        indexOperations.refresh();

        SearchHits<Product> hits = operations.search(
            Query.findAll(),
            Product.class
        );

        assertThat(hits.getSearchHits())
            .extracting(SearchHit::getId)
            .containsExactly("P-1001");
    }
}
```

This test validates multiple layers at once: the Spring context connects to the container, entity mapping creates the index, the document is written, refresh makes it searchable, and Spring Data deserializes the result back into an entity. On failure, container logs and exceptions typically identify the failing layer.

The test uses a dedicated `products-it` index and deletes it after each test. If JUnit parallel execution is enabled, do not share this index among concurrent tests; create a per-test index or unique namespace per class.

## 10. Testing mappings and analyzers

An integration test should verify the actual mapping rather than merely checking that the index exists.

Example verifying that `category` is `keyword` and `name` is `text`:

```java
import java.util.Map;

@Test
void createsExpectedMapping() {
    Map<String, Object> mapping = indexOperations.getMapping();

    assertThat(mapping.toString())
        .contains("category")
        .contains("keyword")
        .contains("name")
        .contains("text");
}
```

This is a simple structural check. For complex mappings, deserialize the mapping JSON or use client APIs to inspect each property and analyzer. Avoid relying solely on string matching against JSON if field ordering or formatting can vary across versions.

To verify analyzers, use the Analyze API or run targeted query tests. REST example:

```http
POST /products-it/_analyze
{
  "field": "name",
  "text": "Wireless Headphones"
}
```

Inspect output tokens to confirm lowercasing, stemming, synonyms, or custom analyzers. This test catches cases where a mapping fails to apply the expected analyzer even though the index and documents are created without errors.

## 11. Testing queries and business results

Prepare fixtures with distinguishing values so query tests check more than generic hit counts.

Example fixture:

| ID | Name | Category | Active |
|---|---|---|---|
| `P-1001` | Wireless Headphones | audio | true |
| `P-1002` | Studio Microphone | audio | true |
| `P-1003` | Gaming Keyboard | computer | false |

After saving the fixture and refreshing once, the test can verify:

```java
import java.util.List;
import org.springframework.data.elasticsearch.core.query.Criteria;
import org.springframework.data.elasticsearch.core.query.CriteriaQuery;
import org.springframework.data.elasticsearch.core.query.Query;

@Test
void filtersActiveProductsByCategory() {
    operations.save(List.of(
        new Product("P-1001", "Wireless Headphones", "audio", true),
        new Product("P-1002", "Studio Microphone", "audio", true),
        new Product("P-1003", "Gaming Keyboard", "computer", false)
    ));
    indexOperations.refresh();

    Query query = new CriteriaQuery(
        new Criteria("category").is("audio")
            .and("active").is(true)
    );

    SearchHits<Product> hits = operations.search(query, Product.class);

    assertThat(hits.getSearchHits())
        .extracting(SearchHit::getId)
        .containsExactlyInAnyOrder("P-1001", "P-1002");
}
```

When testing relevance scores, avoid asserting absolute scores unnecessarily since scores vary with analyzers, corpora, and versions. Verify relative ordering or stable business constraints instead.

## 12. Testing bulk indexing and partial failures

The Bulk API can successfully index some items in a request while other items fail. A valuable integration test should inspect the resulting data after bulk execution rather than checking only exceptions.

Sample scenario:

1. Create an index with `active` mapped as `boolean`.
2. Send a bulk request containing a valid document, a document with an unconvertible value, and another valid document.
3. Inspect the bulk response or item-level exceptions.
4. Refresh the index once.
5. Search by ID to verify which items were persisted.
6. Retry only items with transient errors; never blindly retry the entire batch.

REST Bulk API example:

```http
POST /products-it/_bulk
Content-Type: application/x-ndjson

{ "index": { "_id": "P-2001" } }
{ "name": "Wireless Headphones", "category": "audio", "active": true }
{ "index": { "_id": "P-2002" } }
{ "name": "Invalid Product", "category": "audio", "active": "not-a-boolean" }
{ "index": { "_id": "P-2003" } }
{ "name": "Studio Microphone", "category": "audio", "active": true }
```

A bulk request must end with a newline. The response contains an `errors` flag and an `items` array; inspect per-item errors to determine outcomes. In the test, verify that only valid documents appear after refresh and the invalid document was not written under the expected mapping.

When testing large imports, verify batch sizes, batch ordering, failed item counts, and resume behavior. Do not turn functional integration tests into performance benchmarks; performance requires a dedicated workload and environment.

## 13. Testing consistency and deduplication

If the application retries writes after timeouts, the server might have already indexed the document even though the client missed the response. Tests should use deterministic IDs to verify repeated writes do not create duplicates:

```java
@Test
void retryingSameDocumentIdDoesNotCreateAnotherDocument() {
    Product product = new Product(
        "P-3001",
        "Wireless Headphones",
        "audio",
        true
    );

    operations.save(product);
    operations.save(product);
    indexOperations.refresh();

    long count = operations.count(Query.findAll(), Product.class);

    assertThat(count).isEqualTo(1L);
}
```

Deterministic IDs overwrite the same document rather than creating a new one. However, this does not make every update type idempotent: counter increments, array appends, or scripted updates with side effects can still apply multiple times. Write dedicated tests for update semantics and versioning if the application depends on them.

## 14. Testing with Awaitility and bounded timeouts

Awaitility fits eventually consistent conditions such as documents becoming searchable, aliases switching, background workers finishing, or projections updating.

A good wait condition includes:

- A business-meaningful condition, such as an ID appearing in search results.
- A bounded maximum timeout.
- A moderate poll interval to avoid overloading Elasticsearch.
- An alias or description identifying what the test is waiting for.
- No swallowing of all exceptions and polling forever to mask connectivity failures.

If a query can fail due to mapping or authentication bugs, retry only the eventual-consistency condition expected by the test. Configuration errors should fail the test promptly.

Example waiting specifically for an ID:

```java
await()
    .alias("P-1001 appears in product search")
    .atMost(Duration.ofSeconds(5))
    .pollInterval(Duration.ofMillis(100))
    .until(() -> operations.search(
            Query.findAll(), Product.class
        ).getSearchHits().stream()
        .anyMatch(hit -> "P-1001".equals(hit.getId())));
```

Do not poll for an impossible condition, such as an uncreated index or a query referencing a wrong field. Set up the mapping first, then wait for eventual consistency.

## 15. Reactive integration tests

With `ReactiveElasticsearchOperations`, index and refresh operations return publishers. Tests must subscribe using `StepVerifier` or compose them into a pipeline; creating a publisher without subscribing executes nothing.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.data.elasticsearch.core.ReactiveElasticsearchOperations;
import org.springframework.data.elasticsearch.core.query.Query;
import reactor.test.StepVerifier;

@SpringBootTest
@Import(ElasticsearchTestConfiguration.class)
class ReactiveProductSearchIntegrationTest {

    @Autowired
    private ReactiveElasticsearchOperations operations;

    @Test
    void savesRefreshesAndSearchesDocument() {
        Product product = new Product(
            "P-4001",
            "Wireless Headphones",
            "audio",
            true
        );

        StepVerifier.create(
            operations.save(product)
                .then(operations.indexOps(Product.class).refresh())
                .thenMany(operations.search(Query.findAll(), Product.class))
        )
            .expectNextMatches(hit -> "P-4001".equals(hit.getId()))
            .verifyComplete();
    }
}
```

This snippet assumes the index was already created in a fixture. `refresh()` returns `Mono<Void>`, so `.thenMany(...)` begins searching only after refresh completes. Do not call `block()` or `subscribe()` inside test logic when `StepVerifier` can be used.

## 16. Data cleanup and test isolation

Testcontainers isolates the Elasticsearch process, yet test methods within the same container still share indices unless data is actively separated.

Common strategies:

| Strategy | Advantages | Limitations |
|---|---|---|
| Delete and recreate index before each test | Clean mappings and data, easy to reason about | Index creation overhead |
| Dedicated index per test class | Reduces cross-class conflicts | Requires cleanup after the class |
| Unique index namespace per test | Supports parallel execution | Requires passing dynamic `IndexCoordinates` and deleting all created indices |
| Delete by query | Preserves mappings and lowers setup cost | Must ensure cleanup refreshes before the next test |

Never share one index across parallel tests if tests perform deletes, refreshes, or total document count assertions. One test may delete data that another test is reading.

When sharing an index within a class, clean up the index in `@AfterEach` or delete fixtures by ID. Even if a test fails before cleanup, the next run's setup must still be able to restore a clean state. Do not rely on final teardown as the sole path to a clean state.

## 17. CI and environment requirements

Testcontainers requires a compatible container runtime, typically Docker Engine or Docker Desktop. CI runners must grant access to the Docker daemon and allow pulling Elasticsearch images.

Items to prepare:

- Cache Docker images under pinned tags to reduce pull times.
- Allocate sufficient RAM for the Elasticsearch JVM and avoid running too many heavy containers concurrently.
- Configure `ES_JAVA_OPTS` appropriately for runner memory limits.
- Archive container logs on test failure to separate startup, TLS, authentication, and query errors.
- Set sensible timeouts for container startup, cluster health, and Awaitility.
- Do not run Testcontainers under the unit-test profile if developer machines lack Docker; separate unit and integration tasks.
- Run integration tests in Docker-enabled CI so mapping/query changes are verified before merge.

Example Gradle task separation:

```kotlin
tasks.test {
    useJUnitPlatform {
        excludeTags("integration")
    }
}

tasks.register<Test>("integrationTest") {
    useJUnitPlatform {
        includeTags("integration")
    }
    shouldRunAfter(tasks.test)
}
```

Tagging an integration test:

```java
import org.junit.jupiter.api.Tag;

@Tag("integration")
class CatalogIntegrationTest {
}
```

The Gradle snippet only illustrates tag separation; configure source sets, dependencies, and task graphs according to your project conventions. With Maven, you can use Failsafe to run integration tests during the `integration-test` and `verify` phases.

## 18. Common issues

| Symptom | Common cause | Resolution |
|---|---|---|
| Docker fails to start | CI lacks a Docker socket or daemon is not ready | Check runtime and Docker access permissions |
| Container runs but Spring fails to connect | Service connection not created or missing `spring-boot-testcontainers` | Check dependencies, container type, and `@ServiceConnection` |
| SSL handshake failure | Client does not trust the Elasticsearch container's CA | Use `@Ssl` with Service Connection or configure CA trust properly |
| 401 Unauthorized | Credentials missing or incorrect | Use container connection details; check username/password |
| Cluster health yellow | Replicas cannot be allocated on a single node | Wait for yellow or set replicas to 0 if tests require green |
| Save succeeds but search is empty | Document not yet refreshed | Refresh after fixtures, use `WAIT_UNTIL`, or use Awaitility |
| Test fails intermittently in CI | Fixed sleeps or overly short timeouts | Wait on real conditions with bounded timeouts |
| Mapping conflict across tests | Reused index with stale mapping | Delete and recreate index or use a new index namespace |
| Parallel tests return wrong counts | Shared index and fixtures | Isolate indices per test or disable parallelism for that class |
| Subsequent test class fails to connect | Spring context cache points to a container stopped by JUnit | Manage the container as a Spring bean or adjust context lifecycle |
| Test runs abnormally slowly | Cluster health waiting for green on single node or `wait_for` when refresh interval is disabled | Wait for yellow appropriately, restore refresh interval, or refresh explicitly |
| Bulk test sees partial data | Bulk item failure or unrefreshed search | Inspect per-item responses, then refresh before assertions |

## 19. Hands-on exercise

Build an integration test suite for a product catalog with a mapping containing `name` (`text`), `category` (`keyword`), `active` (`boolean`), and `price` (`double`).

Proceed step by step:

1. Select Spring Data Elasticsearch and Elasticsearch server versions from the same compatibility matrix.
2. Add the Testcontainers Elasticsearch module and Spring Boot Testcontainers.
3. Define a container bean with `@ServiceConnection` and `@Ssl`.
4. Verify the container starts and cluster health reaches at least `yellow`.
5. Create index `products-it` with the mapping from the entity.
6. Save three products with different categories and active states.
7. Refresh the index once after preparing fixtures.
8. Verify `Query.findAll()` returns the expected IDs.
9. Verify `CriteriaQuery` filters by `category` and `active`.
10. Use Awaitility to verify a document eventually becomes searchable without forcing a refresh.
11. Use `RefreshPolicy.WAIT_UNTIL` for a read-after-write test.
12. Send a Bulk request containing one invalid-mapping item and verify partial success.
13. Run tests in parallel to surface index conflicts; fix using unique index namespaces.
14. Add a reactive test using `StepVerifier` and `ReactiveIndexOperations.refresh()`.
15. Run integration tests in Docker-enabled CI and archive container logs on failure.

**Self-check questions**

1. Why can a mocked repository not verify Elasticsearch analyzers or mappings?
2. Which Docker image does the Testcontainers Elasticsearch module use?
3. Why should image tags be pinned instead of using `latest`?
4. What does `@ServiceConnection` do for Spring Boot?
5. When is `@Ssl` used on an Elasticsearch container?
6. Why does a running container not guarantee the cluster is in the required state?
7. Why is a single-node cluster usually in the `yellow` state?
8. Why does a write acknowledgment not guarantee a document is searchable?
9. What are the differences between `refresh=false`, `refresh=wait_for`, and `refresh=true`?
10. Why should you refresh once after writing fixtures rather than after each document?
11. When should `RefreshPolicy.WAIT_UNTIL` be used?
12. Why does `Thread.sleep()` make integration tests flaky?
13. How does Awaitility help test eventual consistency?
14. Why should tests create indices with explicit mappings?
15. How do you isolate indices when tests run in parallel?
16. Why can a bulk request succeed partially?
17. How do you verify data state after a bulk item failure?
18. Why can a container bean be safer than a static `@Container` when Spring caches `ApplicationContext`?
19. What should you inspect when a test fails with an SSL error or 401?
20. Which distributed behaviors require a multi-node environment instead of a single Elasticsearch container?

## 20. References

- [Testcontainers for Java — Elasticsearch Module](https://java.testcontainers.org/modules/elasticsearch/) — dependencies, `ElasticsearchContainer`, TLS, and connection setup.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html) — container beans, JUnit extension, `@ServiceConnection`, `@Ssl`, and `ElasticsearchConnectionDetails`.
- [Spring Framework — `@DynamicPropertySource`](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-dynamicpropertysource.html) — passing dynamic container endpoints into the Spring Environment.
- [Spring Data Elasticsearch — Version Compatibility](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/versions.html) — Spring Data Elasticsearch, Elasticsearch, and Spring Framework matrix.
- [Spring Data Elasticsearch — `IndexOperations`](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/IndexOperations.html) — creating, deleting, inspecting mappings, and refreshing indices.
- [Spring Data Elasticsearch — `Query`](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/query/Query.html) — `Query.findAll()` and query configuration.
- [Spring Data Elasticsearch — `RefreshPolicy`](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/RefreshPolicy.html) — `NONE`, `IMMEDIATE`, and `WAIT_UNTIL`.
- [Elasticsearch — The refresh parameter](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/refresh-parameter) — differences between `false`, `wait_for`, and `true`.
- [Elasticsearch — Near real-time search](https://www.elastic.co/docs/manage-data/data-store/near-real-time-search) — refresh, search visibility, and refresh interval.
- [Elasticsearch — Refresh API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-refresh) — refreshing indices and cost considerations.
- [Awaitility — Usage](https://github.com/awaitility/awaitility/wiki/Usage) — polling conditions, intervals, and timeouts in Java tests.
