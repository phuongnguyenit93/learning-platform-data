# Integration Testing Spring with Elasticsearch via Testcontainers

Spring Data Elasticsearch provides repositories, mappings, and APIs for working with Elasticsearch in Spring applications. To verify that these components behave properly when connected to a real Elasticsearch cluster, you can launch Elasticsearch in Docker using Testcontainers and run tests directly against that container.

This lesson belongs to the **Spring Data Elasticsearch** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. Its practical scope focuses on integration testing across Spring Boot, Spring Data Elasticsearch, and Elasticsearch: configuring connections, creating indices with mappings, saving and querying documents, isolating data across tests, and handling common errors.

## 1. Why is integration testing with Elasticsearch needed?

Unit tests fit testing pure business logic inside a service. When mocking `ElasticsearchRepository` or `ElasticsearchOperations`, tests can verify that a service invokes the right methods, but cannot verify how Spring Data serializes objects into documents, sends queries to Elasticsearch, or interprets returned results.

An integration test with Testcontainers runs a real Elasticsearch instance inside a container. As a result, tests can catch defects that mocks typically miss:

- Mismatched mappings between Java classes and Elasticsearch documents.
- Field names, data types, or analyzers not matching queries.
- Repository derived queries generating unexpected queries.
- URI configurations, authentication, or client versions incompatible with the server.
- Tests searching immediately after writing without refreshing the index.
- Indices not created or mappings not applied as expected.

Testcontainers gives each test run an Elasticsearch environment that can be spun up and torn down automatically. The test machine needs Docker or a Docker-compatible runtime; the application does not require a permanent local Elasticsearch installation.

Three layers of testing should be distinguished:

| Test Type | Components under test | Appropriate environment |
|---|---|---|
| Unit test | Business rules and data processing in services | Mocked dependencies |
| Slice test | Repositories, mappings, and Spring Data Elasticsearch configuration | `@DataElasticsearchTest` with container |
| Integration test | End-to-end flow from Spring context or services to Elasticsearch | `@SpringBootTest` with container |

Do not push every business case into integration tests. Keep most pure logic in unit tests and reserve integration tests for touchpoints that depend on actual Elasticsearch behavior.

## 2. How Testcontainers works

A typical test follows this sequence:

1. JUnit starts the Elasticsearch container.
2. Testcontainers waits until Elasticsearch is ready to accept connections.
3. `@DynamicPropertySource` registers the HTTP address that the container mapped onto the host machine.
4. Spring Boot initializes the context and configures Spring Data Elasticsearch using that address.
5. The test creates the index, saves documents, refreshes the index, and executes queries.
6. After tests complete, Testcontainers stops and removes the container.

This flow can be visualized as follows:

```mermaid
flowchart TD
    A["JUnit test"] --> B["Testcontainers starts Elasticsearch"]
    B --> C["Container ready"]
    C --> D["@DynamicPropertySource registers URI"]
    D --> E["Spring Boot creates ApplicationContext"]
    E --> F["Repository / ElasticsearchOperations"]
    F --> G["Create index, write and query documents"]
    G --> H["Assertions"]
    H --> I["Stop container and clean up data"]
```

Container addresses and ports are usually dynamically mapped. Therefore, do not hardcode `localhost:9200` in tests. Retrieve the address from `ElasticsearchContainer` and supply it to Spring configuration.

## 3. Declaring dependencies

The example below uses Maven with Spring Boot and JUnit Jupiter. The core Spring Data Elasticsearch dependency is usually already in the application; the two Testcontainers dependencies are only needed in `test` scope.

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-elasticsearch</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>elasticsearch</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

If the project uses a Spring Boot parent or BOM that manages Testcontainers versions, the version tags on the dependencies above can be omitted. If the project does not manage these versions, import `org.testcontainers:testcontainers-bom` and select a Testcontainers version compatible with the project's JUnit and Java versions.

Maintain compatibility between the Elasticsearch server version in the image and the Elasticsearch Java client version managed by Spring Boot/Spring Data. Choose a server version within the range supported by your project's Spring Data Elasticsearch version. Do not use the `latest` tag, as the image can change without corresponding changes in test code.

## 4. Preparing documents and repositories

Suppose an application manages products. We need to verify saving a product, reading by ID, and finding products by category.

Declare the document:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;

@Document(indexName = "products-it", createIndex = false)
public class ProductDocument {

    @Id
    private String id;

    @Field(type = FieldType.Text)
    private String name;

    @Field(type = FieldType.Keyword)
    private String category;

    @Field(type = FieldType.Double)
    private double price;

    public ProductDocument() {
    }

    public ProductDocument(String id, String name, String category, double price) {
        this.id = id;
        this.name = name;
        this.category = category;
        this.price = price;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getCategory() {
        return category;
    }

    public double getPrice() {
        return price;
    }
}
```

In this example:

- `@Document` binds the class to the `products-it` index.
- `@Id` maps the `id` property as the document ID.
- `name` is a `text` field, suitable for full-text search.
- `category` is a `keyword` field, suitable for filtering and exact matching.
- `createIndex = false` lets the test explicitly create the index and mapping during each run.

In a real application, automatic index creation may be enabled if that is the project's choice. In tests, explicitly creating the index provides clear control over timing and data structure setup.

Repository:

```java
import java.util.List;
import org.springframework.data.elasticsearch.repository.ElasticsearchRepository;

public interface ProductRepository
        extends ElasticsearchRepository<ProductDocument, String> {

    List<ProductDocument> findByCategory(String category);
}
```

`findByCategory` is a derived query. Spring Data Elasticsearch parses the method name to build a query on the `category` property. The integration test below confirms this method works against a real server.

## 5. Writing an integration test

Example using `@SpringBootTest` to load the application's Spring context and `@Testcontainers` to manage the container lifecycle.

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;
import org.springframework.data.elasticsearch.core.IndexOperations;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.elasticsearch.ElasticsearchContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@SpringBootTest
@Testcontainers
class ProductRepositoryIntegrationTest {

    private static final DockerImageName ELASTICSEARCH_IMAGE =
            DockerImageName.parse(
                    "docker.elastic.co/elasticsearch/elasticsearch:8.12.2");

    @Container
    static final ElasticsearchContainer elasticsearch =
            new ElasticsearchContainer(ELASTICSEARCH_IMAGE)
                    .withEnv("xpack.security.enabled", "false");

    @DynamicPropertySource
    static void registerElasticsearchProperties(
            DynamicPropertyRegistry registry) {
        registry.add(
                "spring.elasticsearch.uris",
                elasticsearch::getHttpHostAddress);
    }

    @Autowired
    private ProductRepository productRepository;

    @Autowired
    private ElasticsearchOperations operations;

    @BeforeEach
    void recreateIndex() {
        IndexOperations index =
                operations.indexOps(ProductDocument.class);

        if (index.exists()) {
            index.delete();
        }

        index.createWithMapping();
    }

    @Test
    void savesAndFindsProduct() {
        ProductDocument product = new ProductDocument(
                "product-101",
                "Mechanical Keyboard",
                "keyboard",
                89.90);

        productRepository.save(product);

        // Search needs to see newly written data, so refresh the index before querying.
        operations.indexOps(ProductDocument.class).refresh();

        ProductDocument loaded = productRepository.findById("product-101")
                .orElseThrow();

        assertThat(loaded.getName()).isEqualTo("Mechanical Keyboard");
        assertThat(loaded.getCategory()).isEqualTo("keyboard");

        assertThat(productRepository.findByCategory("keyboard"))
                .extracting(ProductDocument::getId)
                .containsExactly("product-101");
    }
}
```

Key points to note in the test:

**Container is declared static.** Testcontainers starts one container for the test class and stops it after the class finishes. This avoids starting a new Elasticsearch instance for each test method.

**URI is registered dynamically.** `getHttpHostAddress()` returns the HTTP address with the container's mapped port. The `spring.elasticsearch.uris` property is used by Spring Boot to configure the connection. This property name applies to Spring Boot 3.x configuration; projects using older Boot lines must check the property name for their version.

**Index is recreated before each test.** The test deletes the old index if it exists and recreates it with the mapping from `ProductDocument`. Each test therefore starts with a deterministic data state. If running tests in parallel or sharing one Elasticsearch instance across multiple processes, generate a unique index name per test run to avoid contention.

**Refresh command after writing.** Elasticsearch is a near-real-time search engine. A successful write operation does not mean the document appears immediately in search results. `findById` uses a get-by-ID operation, whereas `findByCategory` is a search query. Refreshing the index before querying keeps results deterministic and avoids waiting for the automatic refresh interval.

The example above intentionally disables security in the test container to focus on mappings and repositories. If authentication needs testing, configure the container with test credentials and register the corresponding username/password in `DynamicPropertyRegistry`. Never put real environment credentials in tests.

## 6. Choosing @DataElasticsearchTest vs @SpringBootTest

The two annotations serve different scopes.

`@DataElasticsearchTest` fits when only testing the data access layer: repositories, mappings, and Elasticsearch operations auto-configured by Spring Boot. Slice tests initialize fewer beans, generally run faster, and keep failures focused on the data layer.

`@SpringBootTest` fits when testing an end-to-end flow through services or application configuration beans. For example, a service calling a repository, combining returned data, and building a business result. The context scope is wider, so startup time is usually longer.

Both approaches can use `@Testcontainers` and `@DynamicPropertySource` to point Spring at the container. Choose the smallest scope that proves the behavior under test.

One lifecycle note: the JUnit extension stops static containers after the test class, while Spring TestContext may cache `ApplicationContext` for reuse across classes. If multiple classes share a context while the first class's container has already stopped, subsequent classes may hold configuration pointing to the stopped container. For large test suites, manage a singleton container in a shared base class across the test suite, or design consistent context/container lifecycles. Do not address this by adding `Thread.sleep` or arbitrarily launching containers inside each test method.

## 7. Expanding test coverage

Once CRUD and derived query tests work, add cases reflecting how the application actually uses Elasticsearch.

| Area | What to verify |
|---|---|
| Mapping | `text`, `keyword`, numeric, date types, and object structures are created accurately |
| Derived queries | Repository filtering, sorting, and pagination methods return accurate results |
| Custom queries | JSON queries or query builders produce right results on the server |
| Analyzers | Text is tokenized according to the declared analyzer |
| Sorting and pagination | Result ordering and limits are deterministic |
| Serialization | Java data types are written and read back accurately |
| Index lifecycle | Indices, aliases, or mappings are created and deleted according to application workflow |
| Connection errors | Application handles scenarios where Elasticsearch is unavailable or returns errors |

For example, if the application uses `@Query` to search with multiple conditions, test at least one matching case and one non-matching case. For full-text queries, test data should include sufficiently distinct keywords so assertions genuinely reflect the analyzer and query behavior.

For sorting, create multiple documents with different sort values and assert the order of IDs. For pagination, check both page content and total element counts if the application API depends on them. These assertions catch mapping or query bugs that tests merely checking `isNotEmpty()` can miss.

## 8. Isolating data and keeping tests stable

Elasticsearch does not provide relational-style transaction rollback. Therefore, do not expect `@Transactional` to automatically revert documents written during an integration test.

Several principles keep tests repeatable:

- Create a dedicated index for tests, or delete and recreate the index before each test.
- Never let one test depend on data created by another test.
- If a query involves ordering, declare explicit sort criteria before using `containsExactly`.
- Refresh the index when verifying search results immediately after write operations.
- Use a pinned image version compatible with Spring Data Elasticsearch.
- Do not share a test index with a running application or other developers' data.
- Avoid enabling container reuse on CI machines without a clear state management process.

When running tests in parallel, using a single fixed index name can cause two tests to delete or overwrite each other's data. Append a unique per-run suffix to the index name, or disable parallelism for tests sharing an index.

## 9. Running tests in development and CI

Before running, the Docker daemon must be running and the user executing tests must have permission to access Docker. On the first run, Docker may need to pull the Elasticsearch image, making execution slower than subsequent runs.

With the class name `ProductRepositoryIntegrationTest`, Maven Surefire typically recognizes it as a standard test:

```bash
./mvnw -Dtest=ProductRepositoryIntegrationTest test
```

To run all tests:

```bash
./mvnw test
```

On Windows PowerShell, use the corresponding wrapper:

```powershell
mvnw.cmd -Dtest=ProductRepositoryIntegrationTest test
```

If the project names integration tests with an `*IT` suffix, configure Maven Failsafe to run that group in the `integration-test` and `verify` phases, then use:

```bash
./mvnw verify
```

In CI, runners need Docker or a compatible container service. Run integration tests in a job with adequate resources, as Elasticsearch needs more memory and startup time than standard mocks. Preserving container logs on test failure helps distinguish server startup errors, connection errors, and assertion failures.

## 10. Common errors

| Symptom | Possible cause | How to investigate |
|---|---|---|
| Cannot connect to Elasticsearch | Docker not running, container not ready, or wrong URI | Check container logs and `spring.elasticsearch.uris` value |
| Authentication connection failure | Server has security enabled while tests do not send matching credentials | Check container security settings and Spring properties |
| Index does not exist | Index not created or entity index name differs from test index name | Check `@Document` and the `createWithMapping()` step |
| Query does not find newly saved document | Index not refreshed or query mismatches mapping | Refresh index, then check field types and query conditions |
| Mapping error when creating index | Annotations or mapping invalid for the server version | Check Elasticsearch response and generated mapping |
| Test passes in isolation, fails in full suite | Shared data or index; cached context points to a stopped container | Check container lifecycle, context caching, and index names |
| Test fails after upgrading image version | New server incompatible with current client or mappings | Cross-reference Spring Data, Java client, and Elasticsearch server versions |

Do not fix connection errors by mechanically raising timeouts or adding waits. First determine whether the container is ready, which URI Spring is receiving, and whether Elasticsearch accepts the protocol/authentication used by the client.

## 11. Recommended practice workflow

Integration tests can be implemented in the following sequence:

1. Choose an Elasticsearch version compatible with the application's Spring Data Elasticsearch version.
2. Add Testcontainers dependencies for Elasticsearch and JUnit Jupiter.
3. Declare a representative document and repository for application data.
4. Create a container with a pinned image version, then register the URI via `@DynamicPropertySource`.
5. Create the index from the document's mapping during test setup.
6. Verify writing, reading by ID, and a realistic search query.
7. Add index refresh, data cleanup, and an isolated index strategy so tests run independently.
8. Run tests in CI with Docker and retain logs on failure.

A solid integration test must prove the behaviors the application relies upon: Spring establishes the right connection, mappings align, repositories send the right queries, and real results match expectations. Testcontainers provides reproducible Elasticsearch instances for that verification, catching integration issues early before deployment.
