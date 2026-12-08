# Role of Spring Data Elasticsearch and Compatibility Matrix

Spring Data Elasticsearch is the integration layer that helps Spring applications work with Elasticsearch using the familiar Spring Data model: mapping Java objects to JSON documents, operating via Repository or `ElasticsearchOperations`, managing indices, and translating errors to Spring's `DataAccessException` hierarchy. It uses an Elasticsearch client underneath and sends requests to the cluster; analysis, indexing, storage, and Query DSL execution remain handled by Elasticsearch.

When introducing Spring Data Elasticsearch into an application, three choices must be clearly determined: which abstraction fits the business logic, which client is actually used underneath, and whether the versions of Spring Boot, Spring Data, Spring Framework, Elasticsearch Java Client, and Elasticsearch server are compatible. Choosing the right starter while mixing incompatible major client versions can cause the application to fail at startup or encounter API errors at runtime.

## 1. Where does Spring Data Elasticsearch sit in the architecture?

Spring Data Elasticsearch sits between the Spring application's business code and the Elasticsearch Java Client. It provides metadata mapping, repository proxies, template/operations, and an error translation mechanism. These abstractions share a single client/transport configured in the Spring context.

```mermaid
flowchart TD
    A[Spring Boot application / domain service] --> B[Spring Data Repository]
    A --> C[ElasticsearchOperations / ElasticsearchTemplate]
    B --> C
    C --> D[MappingElasticsearchConverter]
    C --> E[Elasticsearch Java API Client]
    E --> F[HTTP transport / Rest5Client]
    F --> G[Elasticsearch cluster]
    G --> F
```

On the write path, `MappingElasticsearchConverter` converts entities into JSON documents according to metadata and custom converters. The client sends index/update/bulk requests. On the read path, JSON responses are converted back into Java objects. Repository and `ElasticsearchOperations` are two ways to invoke the same underlying infrastructure layer; there is no need to create a separate HTTP client for each repository.

Spring Data Elasticsearch provides the following core capabilities:

- Configuring and integrating Elasticsearch clients in the Spring context.
- Mapping between POJOs and JSON documents via `MappingElasticsearchConverter`, annotations, and the Spring Conversion Service.
- Imperative and reactive repositories, including CRUD, derived query methods by name, and custom queries.
- `ElasticsearchOperations`/`ElasticsearchTemplate` for document, search, query, bulk, and index operations.
- Java query, criteria, and update DSLs to build requests without manually concatenating JSON.
- Exception translation to Spring's data access exception hierarchy.
- Entity callbacks, auditing, custom conversions, and observation/metrics depending on version capabilities.

Spring Data does not replace the Elasticsearch server and does not turn Elasticsearch into a relational database. Characteristics such as mappings, analyzers, refresh, shard routing, relevance scores, bulk limits, and consistency still follow Elasticsearch's behavior.

## 2. Distinguishing the three levels of abstraction

Not every operation needs a repository. Choose the abstraction based on the level of control required by the use case:

| Level | API | Suitable when | Example |
| --- | --- | --- | --- |
| Repository | `ElasticsearchRepository<T, ID>`, `ReactiveElasticsearchRepository<T, ID>` | Domain-driven CRUD and queries where query methods can be expressed by name or `@Query` | Fetch a product by ID, find orders by status |
| Operations/Template | `ElasticsearchOperations`, `ElasticsearchTemplate`, `ReactiveElasticsearchOperations` | Control over queries, aggregations, bulk, indices, aliases, mappings, or operating across multiple document types is needed | Search with highlighting, create an index, run bounded bulk operations |
| Java API Client | `ElasticsearchClient`, `ReactiveElasticsearchClient` | Newer APIs or specialized requests not yet covered by Spring Data abstractions are needed | Call a specific Elasticsearch endpoint, use generated request/response types |

Repositories fit simple business flows. When complex queries are needed, use `ElasticsearchOperations` to control the request and receive results as `SearchHits<T>`. When a new endpoint or parameter not yet present in Spring Data is needed, you can inject the `ElasticsearchClient` configured by Spring Boot/Spring Data to call it directly.

In current Spring Data Elasticsearch, repositories use `ElasticsearchOperations` underneath. Therefore, an application can use Repositories for most CRUD operations and Operations for specialized queries without creating two separate connection pools.

### 2.1. A Repository is not a JPA Repository

Repository names and declarations look quite similar to Spring Data JPA, but the storage semantics differ:

- An entity is typically mapped to an Elasticsearch document in an index or data stream.
- Derived query methods are translated into Elasticsearch queries according to repository query derivation support.
- There are no foreign key constraints or relational joins as in a relational database. Nested/object or parent-child structures can be used according to the Elasticsearch model, each with its own limitations.
- There are no ACID transactions spanning multiple documents/indices. Bulk requests can partially succeed; the application must handle item failures, retries, and idempotency.
- `save()` does not mean the document is immediately visible in every search request. Read-after-write visibility is affected by the refresh policy and Elasticsearch configuration.

Design documents according to query requirements, often using intentional denormalization. Do not reuse a multi-table relational entity model as-is if the document needs a different structure for efficient searching.

## 3. Mapping between Java objects and Elasticsearch documents

`MappingElasticsearchConverter` reads metadata from class and property annotations to convert objects to JSON. Common annotations include:

| Annotation | Role |
| --- | --- |
| `@Document` | Marks a class as a document; declares `indexName`, optional `createIndex`, and related metadata |
| `@Id` | Marks the property used as the Elasticsearch document ID |
| `@Field` | Declares field name, mapping type, analyzer, normalizer, date format, and field attributes |
| `@Setting` | Declares index settings such as shard, replica, or analyzer settings as supported |
| `@Transient` | Excludes the property from being written to the document and from being populated when read |
| `@ReadOnlyProperty` / `@WriteOnlyProperty` | Marks a property as read-only or write-only in appropriate cases |

Example product entity:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;

@Document(indexName = "products")
public class Product {

    @Id
    private String id;

    @Field(type = FieldType.Text)
    private String name;

    @Field(type = FieldType.Keyword)
    private String category;

    @Field(type = FieldType.Date)
    private Instant createdAt;

    // Constructors, getters and setters omitted.
}
```

`Text` fits content that needs to be analyzed by an analyzer; `Keyword` fits values requiring exact matching, sorting, or aggregation; `Date` describes time fields. `@Field` does not only rename a property: it can control the mapping type, analyzer, search analyzer, normalizer, and date format.

If `@Field(type = ...)` is omitted, the default metadata may let Elasticsearch create the mapping via dynamic mapping when the first document is written. This is convenient for prototyping but can cause incorrect data types when input data is inconsistent. For production indices, design explicit mappings, especially for text/keyword, numeric, date, and nested data.

### 3.1. Automatic index creation and intentional index management

`@Document` has a `createIndex` attribute, which defaults to `true`. When repository support initializes, Spring Data checks the declared index; if the index does not exist yet, it can create the index and write the mapping derived from annotations. `@Setting` can be placed to specify additional index settings.

Automatic index creation is useful in demos and development environments. For production environments with index templates, component templates, custom analyzers, ILM, or aliases, schema should be managed via controlled infrastructure/migration processes, and setting `createIndex = false` should be considered so the application does not automatically create misconfigured indices.

`ElasticsearchOperations` provides `indexOps(Product.class)` to operate on indices, mappings, settings, and aliases. These index operations do not run automatically just because Operations is injected; the application must invoke the corresponding API when it wants to create or update an index.

## 4. Repositories for CRUD and query methods

Example imperative repository:

```java
import java.util.List;

import org.springframework.data.elasticsearch.repository.ElasticsearchRepository;

public interface ProductRepository
        extends ElasticsearchRepository<Product, String> {

    List<Product> findByCategory(String category);
}
```

Spring Data generates the implementation for the repository interface during application context initialization. A service can inject the interface via constructor:

```java
import java.util.List;

import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public Product save(Product product) {
        return repository.save(product);
    }

    public List<Product> findByCategory(String category) {
        return repository.findByCategory(category);
    }
}
```

Repositories support standard operations like `save`, `findById`, `findAll`, and `deleteById`, along with query methods derived from their names. When you need control over highlighting, source filtering, custom queries, or result types with search metadata, you can use annotations such as `@Query`, `@Highlight`, `@SourceFilters`, or switch to `ElasticsearchOperations`.

Do not cram every query into a long method name. If a query has multiple bool clauses, nested queries, aggregations, scoring, or vector retrieval, Operations/Java API Client usually expresses the intent more clearly.

## 5. ElasticsearchOperations and ElasticsearchTemplate

`ElasticsearchOperations` combines document and search APIs. The specialized interfaces include:

- `IndexOperations`: create/delete/check indices, update mappings/settings, and work with templates/aliases.
- `DocumentOperations`: save, update, retrieve, and delete entities by ID.
- `SearchOperations`: execute queries and return search hits.
- `ElasticsearchOperations`: combines document and search operations, and is the preferred abstraction for business code that needs to work directly with Spring Data.

Example of saving and retrieving a document via Operations:

```java
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;
import org.springframework.stereotype.Service;

@Service
public class ProductIndexService {

    private final ElasticsearchOperations operations;

    public ProductIndexService(ElasticsearchOperations operations) {
        this.operations = operations;
    }

    public Product save(Product product) {
        return operations.save(product);
    }

    public Product findById(String id) {
        return operations.get(id, Product.class);
    }
}
```

Operations fits well when a service needs to construct a `Query`, `CriteriaQuery`, or `NativeQuery`, execute a search, and read `SearchHits<T>` to extract scores/highlights/metadata. It also supports bulk operations. For large batches, limit the number of operations or bytes per request; a single bulk call can partially succeed and does not automatically roll back documents that were already written successfully.

When an Elasticsearch API not yet exposed by Spring Data is needed, `ElasticsearchClient` can be injected from the same client configuration. Maintain a single source of configuration for transport, timeouts, TLS, and authentication to avoid two clients behaving differently within the same application.

## 6. Imperative and reactive

Spring Data Elasticsearch provides both blocking and reactive APIs:

| Style | Main abstraction | When to use |
| --- | --- | --- |
| Imperative | `ElasticsearchRepository`, `ElasticsearchOperations`, `ElasticsearchTemplate` | Spring MVC applications or services using thread-per-request/blocking I/O |
| Reactive | `ReactiveElasticsearchRepository`, `ReactiveElasticsearchOperations`, `ReactiveElasticsearchTemplate` | WebFlux/Reactor applications requiring asynchronous processing throughout the request pipeline |

The reactive stack uses `ReactiveElasticsearchClient` and Reactor. Spring Boot can auto-configure the reactive client/template when Spring Data Elasticsearch and Reactor are on the classpath. Do not call `.block()` arbitrarily inside a reactive pipeline or wrap a blocking API in `Mono` and treat it as non-blocking. Choose reactive only when upstream and downstream layers are also designed around this model.

## 7. Spring Boot auto-configuration and dependencies

For a Spring Boot application that needs Repositories, the simplest approach is to add `spring-boot-starter-data-elasticsearch`. Spring Boot configures the client and related beans based on dependencies on the classpath; the default endpoint is `localhost:9200`. Repositories and documents are scanned from the application package according to auto-configuration rules. `@EnableElasticsearchRepositories` can be used if specific packages need to be targeted.

Maven example for Spring Boot 4.2.0:

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>4.2.0</version>
    <relativePath/>
</parent>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-elasticsearch</artifactId>
    </dependency>
</dependencies>
```

When using the Spring Boot BOM, do not declare separate versions for the starter, Spring Data Elasticsearch, or Elasticsearch Java Client. The BOM manages compatible dependency versions together.

Endpoint configuration example:

```yaml
spring:
  elasticsearch:
    uris: https://search.example.com:9200
    username: ${ELASTICSEARCH_USERNAME}
    password: ${ELASTICSEARCH_PASSWORD}
    socket-timeout: 10s
```

Do not store real passwords in `application.yml` committed to Git. Use environment variables, a secret manager, or your deployment platform's secret mechanism. For HTTPS, the certificate chain and hostname must be verified; do not disable TLS verification to work around certificate errors.

If only the official Java API Client is needed without Spring Data repositories/object mapping, Spring Boot 4.x also provides the `spring-boot-starter-elasticsearch` starter. When using Spring Data, `spring-boot-starter-data-elasticsearch` is the right starter. Check the documentation for the exact Spring Boot branch because artifact names and module splits can change across major versions.

Repository scanning can be disabled when an application only uses the client/Operations:

```yaml
spring:
  data:
    elasticsearch:
      repositories:
        enabled: false
```

If custom client configuration is needed instead of Boot auto-configuration, Spring Data provides `ElasticsearchConfiguration` and `ClientConfiguration`. This configuration allows setting multiple node endpoints, SSL, proxy, connect/socket timeouts, headers, and authentication.

## 8. Spring Data Elasticsearch compatibility matrix

Spring Data Elasticsearch, Spring Data Commons, Spring Framework, Spring Boot, and Elasticsearch Java Client have separate version lifecycles. Do not infer version compatibility merely by matching major version numbers. Use the Spring Data Release Train BOM or Spring Boot dependency management.

Current Spring Data release train matrix as of November 29, 2026:

| Spring Data release train | Spring Data Elasticsearch | Elasticsearch baseline in train | Spring Framework |
| --- | --- | --- | --- |
| 2026.1 | 6.2.x | 9.5.6 | 7.1.x |
| 2026.0 | 6.1.x | 9.4.2 | 7.0.x |
| 2025.1 | 6.0.x | 9.2.2 | 7.0.x |
| 2025.0 | 5.5.x | 8.18.1 | 6.2.x |
| 2024.1 | 5.4.x | 8.15.5 | 6.1.x |
| 2024.0 | 5.3.x | 8.13.4 | 6.1.x |
| 2023.1 | 5.2.x | 8.11.1 | 6.1.x |

The Spring Data release train uses CalVer in the form `YYYY.MINOR.MICRO`. Each train groups module versions that have been tested together. This table shows the baseline published by Spring Data for each release train, not a guarantee that every other patch version is incompatible. The documentation notes compatibility with upcoming Elasticsearch releases and recommends using `ElasticsearchOperations` as the abstraction when broader compatibility is needed.

### 8.1. Which versions does Spring Boot manage?

The Spring Boot BOM preselects matching Spring Data Elasticsearch and Elasticsearch client versions. Some current managed dependency milestones:

| Spring Boot | Spring Data Elasticsearch managed by Boot | Elasticsearch Java Client managed by Boot | REST transport |
| --- | --- | --- | --- |
| 4.2.0 | 6.2.0 | 9.5.6 | `elasticsearch-rest5-client` 9.5.6 |
| 4.0.10 | 6.0.9 | 9.2.9 | `elasticsearch-rest5-client` 9.2.9 |
| 3.5.16 | 5.5.13 | 8.18.8 | `elasticsearch-rest-client` 8.18.8 |

Spring Data 5.5.x and older lines are marked out of maintenance on the current versions page. The fact that a version still appears in Boot dependency management does not mean that module still receives independent maintenance. For new projects, prefer a release train that is still maintained and compatible with the Spring Boot/Elasticsearch server operated by your organization.

### 8.2. Projects not using Spring Boot

If managing dependencies manually, import the Spring Data BOM to select modules from the same release train:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.data</groupId>
            <artifactId>spring-data-bom</artifactId>
            <version>2026.1.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-elasticsearch</artifactId>
    </dependency>
</dependencies>
```

Do not independently upgrade `elasticsearch-java` or the REST transport to another major version without verifying that the Spring Data release train supports it. Overriding dependencies can produce `NoSuchMethodError`, `ClassNotFoundException`, serialization failures, or runtime errors when calling APIs.

## 9. Major breaking changes from Spring Data Elasticsearch 5.x to 6.x

Spring Data Elasticsearch 6.0 moves to Elasticsearch 9 libraries. This is a major boundary that must be carefully reviewed when upgrading from 5.5.x:

- The default imperative client switches to `Rest5Client` from Elasticsearch Java Client 9.
- The legacy `RestClient` can still be configured during the transition period, but is deprecated as of Spring Data 6.0; legacy code has been moved to the `rest_client` package.
- Configuration callbacks for the legacy client moved to the `org.springframework.data.elasticsearch.client.elc.rest_client.RestClients` package.
- `UpdateQuery.ifSeqNo` and `ifPrimaryTerm` changed type from `Integer` to `Long`.
- The `ScriptType` enum was removed; use `ScriptData` to distinguish inline scripts from stored scripts.
- Some APIs such as `unfreeze` were removed because Elasticsearch Client 9 no longer supports them.

When upgrading, check the migration guide for the exact version, recompile all custom client configuration code, verify package imports, run integration tests, and confirm the target Elasticsearch server is compatible. Do not just change the version in `pom.xml` and consider it done.

## 10. How to inspect actual project dependencies

Inspect the dependency tree after building to detect overridden versions or multiple clients appearing together:

```bash
mvn dependency:tree \
  -Dincludes=org.springframework.data:spring-data-elasticsearch,co.elastic.clients:elasticsearch-java,co.elastic.clients:elasticsearch-rest5-client,org.elasticsearch.client:elasticsearch-rest-client
```

With Gradle:

```bash
./gradlew dependencyInsight \
  --dependency spring-data-elasticsearch \
  --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency elasticsearch-java \
  --configuration runtimeClasspath
```

When the application connects to the cluster, call the root endpoint or corresponding version API to determine the actual server version. The dependency tree only reveals the client on the application side; it does not prove the server is running the same version.

A verification workflow can be carried out in this order:

1. Identify the Spring Boot and Spring Framework versions.
2. Identify the Spring Data release train managed by the Boot BOM.
3. Identify Spring Data Elasticsearch and Spring Data Commons on the runtime classpath.
4. Identify the Elasticsearch Java Client and REST transport pulled in.
5. Check the Elasticsearch server version, including any remote clusters if the application uses cross-cluster capabilities.
6. Cross-reference the release train matrix and migration guide.
7. Run startup, mapping, CRUD, search, bulk, and specialized query tests in a staging environment.

## 11. Common compatibility errors

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `NoSuchMethodError` or `NoClassDefFoundError` | Spring Data and Elasticsearch client overridden to mismatched major/minor versions | Check the dependency tree, remove version overrides, and use the appropriate BOM |
| `Rest5Client` or `rest5_client` package not found | Using Spring Data 5.x or importing APIs meant for 6.x | Verify the actual version and follow the migration guide for the right major version |
| Application does not create repository beans | Missing starter, repository package not scanned, or repository auto-config disabled | Check dependencies, package scan, and `spring.data.elasticsearch.repositories.enabled` |
| Index created with unintended mapping | Dynamic mapping or `createIndex=true` creates mappings from entity metadata | Check `@Field`, index templates, and consider managing indices via IaC/migrations |
| Date serialization/deserialization error | `TemporalAccessor` lacks `FieldType.Date` or missing converter | Declare `@Field(type = FieldType.Date)` or a custom converter |
| Requests go to `localhost:9200` | `spring.elasticsearch.uris` not configured or configuration not loaded | Check active profiles, environment, and the auto-configuration report |
| TLS handshake or authentication failure | Incorrect certificate, trust chain, hostname, or credentials | Check CA/certificates, secrets, and SSL configuration; do not disable TLS verification |
| Search results do not show newly written document | Elasticsearch refresh policy and visibility semantics | Check refresh behavior; avoid forcing immediate refresh on every production operation |
| Bulk throws exception while some documents were written | Bulk item failures have no request-wide transaction rollback | Read item-level failures, perform idempotent retries, and reconcile results |

## 12. Design principles for taking Spring Data to production

- Use a BOM to synchronize Spring Boot, Spring Data, Spring Framework, and the Elasticsearch client.
- Choose Repository for simple CRUD/query methods; use Operations for queries/indices/bulk requiring control; use Java API Client directly only for necessary APIs.
- Design mappings explicitly, avoiding reliance on dynamic mapping for critical fields.
- Decide who owns the index lifecycle: the application, platform/IaC, or a migration pipeline.
- Use aliases/data streams and index templates when rollover or schema changes are needed; do not treat `@Document` as a full mapping migration tool.
- Configure timeouts, TLS, authentication, and connection pools per environment.
- Use a service account with least privilege on the required indices.
- Handle bulk operations per item, bound batch size and concurrency, and use retry with backoff for transient errors.
- Measure query latency, bulk latency, rejections, refreshes, and serialization errors at the application level.
- Test with the exact Spring Data/client/server combination before upgrading major versions.

## 13. Version and abstraction selection checklist

- [ ] Identified the Spring Boot, Spring Framework, and Java runtime versions in use.
- [ ] Identified the Spring Data release train and Spring Data Elasticsearch version.
- [ ] Identified the actual Elasticsearch Java Client and REST transport on the runtime classpath.
- [ ] Checked the Elasticsearch server version and cross-referenced the compatibility matrix.
- [ ] Used the Spring Boot BOM or Spring Data BOM instead of pinning individual versions.
- [ ] Reviewed breaking changes when moving from 5.x to 6.x.
- [ ] Chosen Repository, Operations, or Java API Client based on use-case complexity.
- [ ] Clearly defined index mappings, index lifecycle, and index creation behavior on application startup.
- [ ] Verified `spring.elasticsearch.*`, TLS, credentials, and service account permissions.
- [ ] Tested CRUD, queries, bulk partial failures, and refresh visibility on staging.
- [ ] Established an upgrade plan for client/server and dependency tree checks in CI.

## References

- [Spring Data Elasticsearch Reference](https://docs.spring.io/spring-data/elasticsearch/reference/)
- [Spring Data Elasticsearch version compatibility matrix](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/versions.html)
- [Spring Data Elasticsearch dependencies and Release Train BOM](https://docs.spring.io/spring-data/elasticsearch/reference/data-commons/dependencies.html)
- [Spring Data Elasticsearch support and features](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch.html)
- [Spring Data Elasticsearch clients](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/clients.html)
- [Spring Data Elasticsearch repositories](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/repositories/elasticsearch-repositories.html)
- [Spring Data Elasticsearch operations](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/template.html)
- [Spring Data Elasticsearch object mapping](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/object-mapping.html)
- [Spring Data Elasticsearch 5.5 to 6.0 migration guide](https://docs.spring.io/spring-data/elasticsearch/reference/6.0/migration-guides/migration-guide-5.5-6.0.html)
- [Spring Boot: Working with Elasticsearch](https://docs.spring.io/spring-boot/reference/data/nosql.html)
- [Spring Boot managed dependency coordinates](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html)

Spring Data Elasticsearch provides a consistent mapping and data access layer for Spring applications, while Elasticsearch continues to govern query and storage semantics. Start with the right release train/BOM, select the abstraction based on your needs, and verify the client-server version pair before deploying.
