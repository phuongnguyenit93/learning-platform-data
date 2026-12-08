# Completing a Java/Spring Search Service with Security and Observability

This lab builds a product search service suitable for a multi-tenant e-commerce platform. A Spring Boot application receives client requests, verifies JWTs, extracts the tenant from the authenticated identity, validates search parameters, constructs a bounded Query DSL request, and reads documents via Spring Data Elasticsearch. An indexer service writes data through a write alias, while the search API reads through a read alias. Micrometer and OpenTelemetry record latency, errors, and end-to-end request traces.

The end result is a complete pipeline: product data enters the index, clients submit queries, the application enforces tenant filters, Elasticsearch returns results, the API maps them into safe responses, and operations teams can observe both the service and cluster health.

## 1. Objectives and Completion Criteria

After this lab, you can:

- Design a product index with explicit mapping and read/write aliases.
- Build a Spring Boot application using Spring Data Elasticsearch and the Elasticsearch Java API Client.
- Implement a search API with input validation, bounded page size, sort allowlisting, and mandatory tenant filtering.
- Authenticate users via JWT and connect to Elasticsearch using a least-privilege service account.
- Index single documents or data batches, handling refreshes and partial failures.
- Expose health, metrics, and traces via Spring Boot Actuator, Micrometer, and OpenTelemetry.
- Test mapping, tenant isolation, queries, and near-real-time consistency with Testcontainers.
- Prepare deployment workflows, swap indices via aliases, and troubleshoot basic incidents.

The lab is complete when all of the following criteria are met:

| ID | Acceptance Criterion | Evidence |
|---|---|---|
| AC-01 | Index has explicit mapping and `dynamic: strict` | Inspect mapping of `products-v1` |
| AC-02 | `products-read` and `products-write` point to the right index | Inspect aliases and verify write index |
| AC-03 | API returns only documents belonging to the JWT's tenant | Test verifies tenant A cannot see tenant B documents |
| AC-04 | Invalid requests or unsupported sorts are rejected | Validation test returns HTTP 400 |
| AC-05 | Search supports full-text, category, brand, and price range | Integration test with fixtures yields deterministic results |
| AC-06 | Elasticsearch service account lacks cluster admin privileges | Role grants access only to the two data aliases |
| AC-07 | Refresh is handled deliberately | Test distinguishes write acknowledgment from search visibility |
| AC-08 | Metrics and traces are observable | `/actuator/prometheus` and trace backend receive data |
| AC-09 | Elasticsearch errors do not leak internal details | API returns standardized error payloads |
| AC-10 | Index version can be swapped without changing the API | Alias cutover documented and practiced |

## 2. Business Context

An e-commerce platform hosts multiple stores. Each store is a tenant and may view only its own products. Product data is synchronized from a catalog service into Elasticsearch for fast search.

Documents require these fields:

| Field | Type | Purpose |
|---|---|---|
| `tenant_id` | `keyword` | Tenant data scope |
| `name` | `text` | Full-text search on product name |
| `description` | `text` | Full-text search on description |
| `category` | `keyword` | Filter by category |
| `brand` | `keyword` | Filter by brand |
| `price_cents` | `long` | Price in smallest currency unit to avoid floating-point errors |
| `active` | `boolean` | Display only active products |
| `updated_at` | `date` | Sort by last update timestamp |

Public API:

```http
GET /api/v1/products?q=wireless%20headphones&category=audio&minPriceCents=500000&maxPriceCents=3000000&sort=relevance&size=20
Authorization: Bearer <access-token>
```

The request carries no `tenant_id`. The application extracts the tenant from the `tenant_id` claim inside the verified JWT. Never let clients supply their own tenant via query parameters or request bodies.

## 3. Overall Architecture

```mermaid
flowchart LR
    Client[Web / Mobile Client] --> Gateway[API Gateway]
    Gateway --> App[Spring Boot Catalog Search]
    IdP[Identity Provider] -->|JWT| Gateway
    App --> Auth[JWT Security Context]
    Auth --> Service[Product Search Service]
    Service -->|tenant filter + validated query| ES[(Elasticsearch)]
    Indexer[Catalog Event / Import Worker] -->|bulk index| ES
    ES --> ReadAlias[products-read]
    ES --> WriteAlias[products-write]
    App --> Obs[Micrometer Observation]
    Obs --> Metrics[Prometheus]
    Obs --> Traces[OTel Collector / Trace Backend]
    App --> Logs[Structured Logs]
```

Each component owns distinct responsibilities:

| Component | Responsibility |
|---|---|
| API Gateway / Identity Provider | Issues or forwards signed access tokens |
| Spring Security | Verifies JWT signature, issuer, audience, and expiration |
| Controller | Binds and validates HTTP requests into DTOs |
| Tenant resolver | Extracts tenant from the authenticated principal |
| Search service | Builds queries, adds tenant filter, and bounds results |
| `ElasticsearchOperations` | Maps objects and executes CRUD/search |
| Indexer | Writes single documents or bulk batches via write alias |
| Elasticsearch | Stores documents, searches, scores relevance, and aggregates |
| Actuator / Micrometer | Health, metrics, and observations |
| OpenTelemetry | Exports traces to collector/backend |

The application only needs to know the `products-read` and `products-write` aliases. Physical indices can be swapped from `products-v1` to `products-v2` in a single cutover without modifying endpoints or service code.

## 4. Selecting Versions and Creating the Project

This example uses a compatible version matrix:

| Component | Target Version |
|---|---|
| Java | 25 |
| Spring Boot | 4.1.3 |
| Spring Data Release Train | 2026.1 |
| Spring Data Elasticsearch | 6.2.x |
| Spring Framework | 7.1.x |
| Elasticsearch | 9.5.6 |
| Testcontainers | 2.0.5 |

Spring Data Release Train 2026.1 pairs Spring Data Elasticsearch 6.2.x with Elasticsearch 9.5.6 and Spring Framework 7.1.x. Spring Boot 4.1.3 belongs to the Boot 4.1 line. Check the compatibility matrix when upgrading; do not manually force an Elasticsearch Java client version different from Spring Boot/Spring Data dependency management.

### 4.1. Suggested Package Structure

```text
catalog-search/
  src/main/java/com/example/catalogsearch/
    CatalogSearchApplication.java
    config/
      SecurityConfiguration.java
    product/
      ProductDocument.java
      ProductSearchController.java
      ProductSearchRequest.java
      ProductSearchResponse.java
      ProductSearchService.java
      ProductIndexer.java
    support/
      ApiExceptionHandler.java
  src/main/resources/
    application.yml
  src/test/java/com/example/catalogsearch/
    ProductSearchIntegrationTest.java
  docker-compose.yml
  pom.xml
```

Separating query building and HTTP binding from the entity keeps index mapping decoupled from the public API contract. `ProductDocument` models the Elasticsearch document; `ProductSearchRequest` models client parameters; `ProductSearchResponse` models returned data.

### 4.2. Maven Dependencies

Abbreviated `pom.xml` example:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>catalog-search</artifactId>
    <version>1.0.0</version>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.1.3</version>
        <relativePath/>
    </parent>

    <properties>
        <java.version>25</java.version>
        <testcontainers.version>2.0.5</testcontainers.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-webmvc</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-data-elasticsearch</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-security</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-validation</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-actuator</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-opentelemetry</artifactId>
        </dependency>
        <dependency>
            <groupId>io.micrometer</groupId>
            <artifactId>micrometer-registry-prometheus</artifactId>
        </dependency>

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
            <groupId>org.testcontainers</groupId>
            <artifactId>testcontainers-junit-jupiter</artifactId>
            <version>${testcontainers.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
```

Spring Boot manages versions of Spring Data and the Elasticsearch Java client. Testcontainers is pinned explicitly so CI does not switch module versions unexpectedly across builds.

## 5. Starting Local Elasticsearch

To focus on application flow, the local profile can run a single Elasticsearch node in Docker Compose. This example disables security strictly for local development on a personal machine:

```yaml
services:
  elasticsearch:
    image: docker.elastic.co/elasticsearch/elasticsearch:9.5.6
    container_name: catalog-search-es
    environment:
      discovery.type: single-node
      xpack.security.enabled: "false"
      ES_JAVA_OPTS: -Xms1g -Xmx1g
    ports:
      - "9200:9200"
    volumes:
      - catalog-search-es-data:/usr/share/elasticsearch/data

volumes:
  catalog-search-es-data:
```

Start:

```bash
docker compose up -d elasticsearch
```

Check:

```http
GET http://localhost:9200/_cluster/health
```

A single node may report `yellow` when replicas are unallocated. For this lab, that status suffices for testing indexing and search. Never run with security disabled in shared, staging, or production environments.

## 6. Configuring Spring Boot

`application.yml`:

```yaml
spring:
  application:
    name: catalog-search
  elasticsearch:
    uris: ${ES_URIS:http://localhost:9200}
    username: ${ES_USERNAME:}
    password: ${ES_PASSWORD:}
    socket-timeout: 5s
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: ${OIDC_ISSUER_URI}

server:
  shutdown: graceful

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
  metrics:
    tags:
      application: catalog-search
  tracing:
    sampling:
      probability: ${TRACE_SAMPLE_PROBABILITY:0.1}
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: ${OTEL_EXPORTER_OTLP_TRACES_ENDPOINT:http://localhost:4318/v1/traces}

logging:
  level:
    root: INFO
    org.springframework.data.elasticsearch: INFO
```

Spring Boot auto-configures `ElasticsearchClient`, `ElasticsearchOperations`, and repository infrastructure from `spring.elasticsearch.*`. In production, set `ES_URIS` to an HTTPS endpoint, supply credentials from a secret manager, and configure Elasticsearch CA trust in the JVM or SSL client configuration. Never disable certificate verification to work around TLS errors.

`OIDC_ISSUER_URI` must point to the real issuer. The JWT resource server validates issuer and signatures using the issuer's metadata/JWKs. In production, also configure audience validation matching your identity provider's token contract.

## 7. Creating the Index, Mapping, and Aliases

Do not let the application auto-generate mappings ad hoc upon receiving the first document. Create the index via controlled migration or deployment jobs.

Request to create index `products-v1`:

```http
PUT /products-v1
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "normalizer": {
        "folded_keyword": {
          "type": "custom",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "tenant_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword",
            "normalizer": "folded_keyword"
          }
        }
      },
      "description": { "type": "text" },
      "category": { "type": "keyword" },
      "brand": { "type": "keyword" },
      "price_cents": { "type": "long" },
      "active": { "type": "boolean" },
      "updated_at": { "type": "date" }
    }
  },
  "aliases": {
    "products-read": {},
    "products-write": {
      "is_write_index": true
    }
  }
}
```

In the local lab, `number_of_replicas: 0` avoids unallocated-replica warnings on a single node. Production must size replicas according to node count, availability requirements, and topology.

`dynamic: strict` causes documents containing undeclared fields to be rejected. This catches upstream schema drift instead of silently generating new mappings. The `name.keyword` field uses a normalizer to support case- and accent-insensitive sorting or exact matching where appropriate.

Inspect the index and aliases:

```http
GET /products-v1/_mapping
GET /_alias/products-read
GET /_alias/products-write
```

The read alias serves queries only. The write alias sets `is_write_index: true`, allowing the indexer to write through the alias without knowing the physical index name.

## 8. Entity and Document Model

Create `ProductDocument.java`:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;

@Document(indexName = "products-read", createIndex = false)
public record ProductDocument(
    @Id
    String id,

    @Field(name = "tenant_id", type = FieldType.Keyword)
    String tenantId,

    @Field(type = FieldType.Text)
    String name,

    @Field(type = FieldType.Text)
    String description,

    @Field(type = FieldType.Keyword)
    String category,

    @Field(type = FieldType.Keyword)
    String brand,

    @Field(name = "price_cents", type = FieldType.Long)
    long priceCents,

    @Field(type = FieldType.Boolean)
    boolean active,

    @Field(name = "updated_at", type = FieldType.Date)
    Instant updatedAt
) {}
```

`@Document` binds the entity to the read alias for default reads. When writing, the indexer passes the write alias explicitly. Physical mappings are provisioned by deployment jobs; `createIndex = false` prevents Spring Data from creating indices out of band.

`priceCents` uses `long` rather than `double` to avoid floating-point representation errors when storing monetary values. The API can convert from display currency units to the smallest unit before building the document.

## 9. DTO and Input Validation

Create `ProductSearchRequest.java`:

```java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record ProductSearchRequest(
    @Size(max = 100)
    String q,

    @Pattern(regexp = "[a-z0-9-]{1,40}")
    String category,

    @Pattern(regexp = "[a-z0-9-]{1,40}")
    String brand,

    @Min(0)
    Long minPriceCents,

    @Min(0)
    Long maxPriceCents,

    @Min(1)
    @Max(50)
    Integer size,

    @Pattern(regexp = "relevance|newest|price_asc|price_desc")
    String sort
) {}
```

These bounds prevent overly long query strings, excessive page sizes, and arbitrary sort fields. `@Pattern` permits `null`, so category, brand, and sort can be omitted. Defaults are applied inside the service.

Validate the price range in the service:

```java
private void validatePriceRange(ProductSearchRequest request) {
    if (request.minPriceCents() != null
            && request.maxPriceCents() != null
            && request.minPriceCents() > request.maxPriceCents()) {
        throw new IllegalArgumentException(
            "minPriceCents must be less than or equal to maxPriceCents"
        );
    }
}
```

Never accept raw Query DSL, field names, index names, or scripts from clients. The API accepts only DTOs with allowlisted fields; the server controls query structure and index aliases.

## 10. Building Queries with Mandatory Tenant Filtering

This is the most critical boundary in a multi-tenant service. `tenant_id` is always added to `filter` from the verified principal. All other business filters are appended afterward.

Create `ProductSearchResponse.java`:

```java
import java.util.List;

public record ProductSearchResponse(
    List<ProductSearchItem> items,
    long totalHits
) {
    public record ProductSearchItem(
        String id,
        String name,
        String category,
        String brand,
        long priceCents,
        Double score
    ) {}
}
```

Create `ProductSearchService.java`:

```java
import java.util.List;

import co.elastic.clients.elasticsearch._types.query_dsl.BoolQuery;
import co.elastic.clients.elasticsearch._types.query_dsl.Query;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.data.elasticsearch.client.elc.NativeQuery;
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;
import org.springframework.data.elasticsearch.core.SearchHit;
import org.springframework.data.elasticsearch.core.SearchHits;
import org.springframework.data.elasticsearch.core.mapping.IndexCoordinates;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;

@Service
public class ProductSearchService {

    private static final IndexCoordinates READ_INDEX =
        IndexCoordinates.of("products-read");

    private final ElasticsearchOperations operations;
    private final ObservationRegistry observationRegistry;

    public ProductSearchService(
            ElasticsearchOperations operations,
            ObservationRegistry observationRegistry) {
        this.operations = operations;
        this.observationRegistry = observationRegistry;
    }

    public ProductSearchResponse search(
            String tenantId,
            ProductSearchRequest request) {

        if (!StringUtils.hasText(tenantId)) {
            throw new IllegalArgumentException("Authenticated tenant is required");
        }
        validatePriceRange(request);

        String mode = StringUtils.hasText(request.q()) ? "text" : "filter";

        return Observation.createNotStarted("catalog.search", observationRegistry)
            .lowCardinalityKeyValue("search.mode", mode)
            .observe(() -> executeSearch(tenantId, request));
    }

    private ProductSearchResponse executeSearch(
            String tenantId,
            ProductSearchRequest request) {

        BoolQuery.Builder bool = new BoolQuery.Builder()
            .filter(Query.of(q -> q.term(t -> t
                .field("tenant_id")
                .value(tenantId)
            )))
            .filter(Query.of(q -> q.term(t -> t
                .field("active")
                .value(true)
            )));

        if (StringUtils.hasText(request.q())) {
            bool.must(Query.of(q -> q.multiMatch(m -> m
                .fields("name", "description")
                .query(request.q().trim())
            )));
        }

        if (StringUtils.hasText(request.category())) {
            bool.filter(Query.of(q -> q.term(t -> t
                .field("category")
                .value(request.category())
            )));
        }

        if (StringUtils.hasText(request.brand())) {
            bool.filter(Query.of(q -> q.term(t -> t
                .field("brand")
                .value(request.brand())
            )));
        }

        if (request.minPriceCents() != null || request.maxPriceCents() != null) {
            bool.filter(Query.of(q -> q.range(r -> r.number(n -> {
                n.field("price_cents");
                if (request.minPriceCents() != null) {
                    n.gte(request.minPriceCents().doubleValue());
                }
                if (request.maxPriceCents() != null) {
                    n.lte(request.maxPriceCents().doubleValue());
                }
                return n;
            }))));
        }

        Query elasticQuery = Query.of(q -> q.bool(bool.build()));
        int size = request.size() == null ? 20 : request.size();

        NativeQuery query = NativeQuery.builder()
            .withQuery(elasticQuery)
            .withPageable(PageRequest.of(0, size, resolveSort(request.sort())))
            .build();

        SearchHits<ProductDocument> hits = operations.search(
            query,
            ProductDocument.class,
            READ_INDEX
        );

        List<ProductSearchResponse.ProductSearchItem> items = hits.getSearchHits()
            .stream()
            .map(this::toItem)
            .toList();

        return new ProductSearchResponse(items, hits.getTotalHits());
    }

    private Sort resolveSort(String requestedSort) {
        String sort = requestedSort == null ? "relevance" : requestedSort;
        return switch (sort) {
            case "newest" -> Sort.by(
                Sort.Order.desc("updatedAt")
            );
            case "price_asc" -> Sort.by(
                Sort.Order.asc("priceCents")
            );
            case "price_desc" -> Sort.by(
                Sort.Order.desc("priceCents")
            );
            default -> Sort.by(
                Sort.Order.desc("_score"),
                Sort.Order.desc("updatedAt")
            );
        };
    }

    private ProductSearchResponse.ProductSearchItem toItem(
            SearchHit<ProductDocument> hit) {
        ProductDocument product = hit.getContent();
        return new ProductSearchResponse.ProductSearchItem(
            hit.getId(),
            product.name(),
            product.category(),
            product.brand(),
            product.priceCents(),
            (double) hit.getScore()
        );
    }

    private void validatePriceRange(ProductSearchRequest request) {
        if (request.minPriceCents() != null
                && request.maxPriceCents() != null
                && request.minPriceCents() > request.maxPriceCents()) {
            throw new IllegalArgumentException(
                "minPriceCents must be less than or equal to maxPriceCents"
            );
        }
    }
}
```

The query uses `must` for full-text relevance and `filter` for tenant, status, category, brand, and price. Filters do not contribute to score. Sorting is chosen from a fixed allowlist; clients cannot request sorting on internal or unindexed fields.

The example intentionally returns only the first page. When deep pagination is needed, add `search_after` with deterministic sorting and Point in Time; do not increase `from`/`size` indefinitely. Page size remains capped at a maximum.

When enabling deep pagination, add a unique `keyword` field such as `sort_key` and sort on it as a tie-breaker. Do not rely on `_id` as a default sort field; Elasticsearch does not enable doc values on `_id` for normal sorting.

## 11. Extracting Tenant from JWT and Securing Endpoints

Create `ProductSearchController.java`:

```java
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.ModelAttribute;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import jakarta.validation.Valid;

@RestController
@RequestMapping("/api/v1/products")
public class ProductSearchController {

    private final ProductSearchService searchService;

    public ProductSearchController(ProductSearchService searchService) {
        this.searchService = searchService;
    }

    @GetMapping
    public ProductSearchResponse search(
            @AuthenticationPrincipal Jwt jwt,
            @Valid @ModelAttribute ProductSearchRequest request) {

        String tenantId = jwt.getClaimAsString("tenant_id");
        if (tenantId == null || tenantId.isBlank()) {
            throw new AccessDeniedException("Authenticated token has no tenant scope");
        }

        return searchService.search(tenantId, request);
    }
}
```

If a token lacks `tenant_id`, the request is rejected. Never substitute a default tenant for a missing claim, never read tenant from client-supplied headers, and never allow request bodies to override tenant.

Create `SecurityConfiguration.java`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/actuator/health", "/actuator/health/**").permitAll()
                .requestMatchers("/actuator/**").hasAuthority("SCOPE_observability")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
            .build();
    }
}
```

In production, restrict Actuator endpoints via network policies and operational roles. Liveness/readiness probes may be reachable from the orchestrator; Prometheus endpoints and administrative details require dedicated authorization.

### 11.1. Elasticsearch Service Role

Application end users and the Elasticsearch service account are two separate identities. The JWT identifies the end user and tenant. The service credential defines only the application's permissions when calling Elasticsearch.

Create a role scoped strictly to the data aliases:

```http
PUT /_security/role/catalog-search-runtime
{
  "cluster": [],
  "indices": [
    {
      "names": ["products-read"],
      "privileges": ["read", "view_index_metadata"]
    },
    {
      "names": ["products-write"],
      "privileges": ["write"]
    }
  ]
}
```

Create the service user:

```http
POST /_security/user/catalog-search-runtime
{
  "password": "<secret-from-secret-manager>",
  "roles": ["catalog-search-runtime"],
  "full_name": "Catalog search runtime"
}
```

The application uses these credentials via `ES_USERNAME` and `ES_PASSWORD`. Credentials reside in a secret manager with a rotation process and are never committed to source control or written to logs.

The role above has no cluster privileges to create indices, edit mappings, change cluster settings, or administer users. Index and alias creation belong to deployment jobs running with separate credentials. If the API is read-only, separate a read-only role and dedicated indexer credentials to further minimize runtime search service privileges.

### 11.2. Tenant Isolation and Defense in Depth

Application tenant filters must always be constructed from the verified principal. Mandatory testing must include at least two tenants and verify tenant A cannot read tenant B's documents.

If tenant isolation must also be enforced directly inside Elasticsearch, consider Document-Level Security (DLS) with per-tenant principals or restricted API keys, or tenant-separated indices. DLS attaches to the authenticated Elasticsearch identity; an end user's JWT is not automatically propagated into DLS context when all requests share a single service credential. Design an explicit identity mapping before relying on DLS.

## 12. Indexing Data and Bulk Import

Create `ProductIndexer.java`:

```java
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;
import org.springframework.data.elasticsearch.core.mapping.IndexCoordinates;
import org.springframework.stereotype.Service;

@Service
public class ProductIndexer {

    private static final IndexCoordinates WRITE_INDEX =
        IndexCoordinates.of("products-write");

    private final ElasticsearchOperations operations;

    public ProductIndexer(ElasticsearchOperations operations) {
        this.operations = operations;
    }

    public ProductDocument index(ProductDocument document) {
        if (document.tenantId() == null || document.tenantId().isBlank()) {
            throw new IllegalArgumentException("tenantId is required for indexing");
        }
        return operations.save(document, WRITE_INDEX);
    }
}
```

`tenantId` during indexing must originate from catalog events or a trusted source of truth. Never take tenant from untrusted public endpoint parameters. Document IDs should be deterministic based on the product's key within the tenant, such as `tenantId:productId`, or use a unique ID issued by the source of truth.

For batch imports, use the Bulk API rather than sending individual requests. REST Bulk NDJSON example:

```http
POST /products-write/_bulk
Content-Type: application/x-ndjson

{ "index": { "_id": "tenant-a:P-1001" } }
{ "tenant_id": "tenant-a", "name": "Wireless Headphones", "description": "Bluetooth noise cancelling", "category": "audio", "brand": "acme", "price_cents": 1290000, "active": true, "updated_at": "2026-11-29T08:00:00Z" }
{ "index": { "_id": "tenant-b:P-2001" } }
{ "tenant_id": "tenant-b", "name": "Studio Microphone", "description": "USB condenser microphone", "category": "audio", "brand": "soundlab", "price_cents": 890000, "active": true, "updated_at": "2026-11-29T08:10:00Z" }
```

Bulk requests use newline-delimited JSON and must end with a newline. The response contains `errors` and per-item results. HTTP 200 does not mean every item succeeded; inspect each item and record failed IDs for retry or investigation.

Deterministic IDs allow indexing operations to be retried without creating duplicate documents. However, scripted updates that increment counters or append data may remain non-idempotent. For asynchronous imports, store checkpoints and retry only eligible items.

After seeding fixtures in the lab, refresh once:

```http
POST /products-v1/_refresh
```

In production, never force a refresh after every document. Use the default refresh interval or `refresh=wait_for` only at explicit business boundaries requiring read-after-write. Refreshing makes segments searchable, but increases indexing and merge overhead if triggered too frequently.

## 13. Calling the Search API

Example request:

```bash
curl -G 'http://localhost:8080/api/v1/products' \
  -H 'Authorization: Bearer <access-token>' \
  --data-urlencode 'q=wireless headphones' \
  --data-urlencode 'category=audio' \
  --data-urlencode 'minPriceCents=500000' \
  --data-urlencode 'maxPriceCents=2000000' \
  --data-urlencode 'sort=relevance' \
  --data-urlencode 'size=20'
```

Example response:

```json
{
  "items": [
    {
      "id": "tenant-a:P-1001",
      "name": "Wireless Headphones",
      "category": "audio",
      "brand": "acme",
      "priceCents": 1290000,
      "score": 4.82
    }
  ],
  "totalHits": 1
}
```

The response does not return `tenant_id`, credentials, raw Elasticsearch responses, or internal Query DSL. If display formatting is needed, convert `priceCents` to currency formatting at the API/presentation layer.

## 14. Standardizing API Errors

Never return verbatim Elasticsearch exceptions to clients. Mapping, shard, index, or transport errors can expose internal details and violate the HTTP API contract.

```java
import org.springframework.dao.DataAccessException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(AccessDeniedException.class)
    ResponseEntity<ProblemDetail> forbidden() {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.FORBIDDEN,
            "The authenticated identity is not allowed to access this resource"
        );
        return ResponseEntity.status(HttpStatus.FORBIDDEN).body(problem);
    }

    @ExceptionHandler({IllegalArgumentException.class, MethodArgumentNotValidException.class})
    ResponseEntity<ProblemDetail> badRequest(Exception exception) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.BAD_REQUEST,
            "The search request is invalid"
        );
        return ResponseEntity.badRequest().body(problem);
    }

    @ExceptionHandler(DataAccessException.class)
    ResponseEntity<ProblemDetail> searchUnavailable() {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.SERVICE_UNAVAILABLE,
            "Search is temporarily unavailable"
        );
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE).body(problem);
    }
}
```

In a real application, log the exception alongside the trace ID on the server and classify errors by root cause. Never turn mapping or authorization errors into infinite retries. For 429 or transient network errors, apply bounded retries with backoff at the appropriate layer; for validation, malformed query, or 401/403 errors, fail immediately.

## 15. Observability with Metrics, Traces, and Logs

A search service requires observing both API behavior and Elasticsearch cluster state. Three signals complement each other:

| Signal | Question Answered | Examples |
|---|---|---|
| Metrics | How often does an issue occur and how long does it take? | QPS, p95 latency, timeouts, 429s, error rate |
| Traces | Which step in a request is slow? | Gateway → controller → search service → Elasticsearch client |
| Logs | What happened during a specific request? | trace ID, operation, index alias, error category |

Spring Boot uses Micrometer Observation to unify metrics and traces. The `catalog.search` observation in the service already records query mode as a low-cardinality tag. Never add `tenant_id`, product IDs, raw query text, tokens, or API keys as metric tags; high-cardinality values explode time-series counts and can leak sensitive data.

### 15.1. Prometheus Metrics

`micrometer-registry-prometheus` is included and exposes the endpoint:

```http
GET /actuator/prometheus
```

Minimal Prometheus scrape configuration:

```yaml
scrape_configs:
  - job_name: catalog-search
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["catalog-search:8080"]
```

Monitor these metric groups:

- `http.server.requests`: request count, status, and latency.
- JVM heap, GC pauses, thread counts, and process CPU.
- Connection pool and HTTP client request latency.
- `catalog.search` observation: processing duration and outcome.
- Elasticsearch: search/indexing latency, indexing pressure, thread pool queues/rejections, circuit breakers, shard failures, and cluster health.

Metric names exported to Prometheus may be normalized by the registry. Use `/actuator/metrics` to inspect exact meter names in the application before writing dashboards.

### 15.2. OpenTelemetry Tracing

`spring-boot-starter-opentelemetry` together with OTLP configuration exports traces to a collector. Choose a sampling probability suitable for traffic volume; production typically does not need 100% sampling of successful requests.

Useful traces should show:

1. Request arrival at the gateway and JWT verification time.
2. Controller receiving and validating the query.
3. Search service constructing the query and adding the tenant filter.
4. Elasticsearch client executing the request.
5. Results mapped into the response and returned to the client.

Spring Data or the HTTP client may already emit observations. Avoid adding duplicate annotations or instrumentation onto the same method if doing so creates redundant spans/metrics. Keep one business observation at the search service boundary and rely on framework instrumentation for HTTP/client calls.

### 15.3. Logs and Correlation

Logs can record:

```text
event=catalog.search.completed trace_id=... span_id=... query_mode=text result_count=12 duration_ms=42 outcome=success
```

Never log access tokens, passwords, API keys, raw request bodies, or sensitive tenant data. If tenant correlation is needed, use a controlled identifier in a separate audit log or a policy-compliant hash; never place tenant IDs in metric labels.

## 16. Health Checks and Runbook

Actuator health endpoints:

```http
GET /actuator/health
GET /actuator/health/readiness
GET /actuator/health/liveness
```

Readiness reflects whether the application can accept traffic. Liveness reflects whether the process is alive. Do not convert transient Elasticsearch errors into liveness failures that trigger orchestrator restart storms across instances. If the search dependency is unavailable, readiness can reflect degraded status per system policy, while liveness should still reflect process health.

When the API slows down or errors, investigate in this order:

1. HTTP error rate and p95/p99 latency of `/api/v1/products`.
2. Traces to determine whether time is spent in JWT validation, application logic, or the Elasticsearch call.
3. Elasticsearch cluster health and shard status.
4. Node CPU, JVM heap, GC, disk watermarks, and indexing/search thread pools.
5. Search rejections, 429 responses, circuit breakers, and query latency.
6. Current mappings/aliases, shard failures, and any refresh backlog.
7. Whether query shape, page size, sort, or aggregations expanded unexpectedly.

REST APIs to inspect cluster and nodes:

```http
GET /_cluster/health
GET /_cat/nodes?v
GET /_cat/indices/products-*?v
GET /_nodes/stats/jvm,process,fs,thread_pool,breaker
GET /products-read/_stats/search,indexing,refresh,merge
```

These administrative endpoints require dedicated operational privileges; never expose them through the public application API.

## 17. Integration Testing and Tenant Isolation

Use Testcontainers to test against real Elasticsearch. Starting with Elasticsearch 8+, containers enable security and HTTPS by default. Spring Boot supports `@ServiceConnection` and `@Ssl` to supply connection details and configure client certificate trust for tests.

Integration test skeleton example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.boot.testcontainers.service.connection.Ssl;
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;
import org.springframework.data.elasticsearch.core.mapping.IndexCoordinates;
import org.testcontainers.elasticsearch.ElasticsearchContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@SpringBootTest
@Testcontainers
class ProductSearchIntegrationTest {

    @Container
    @ServiceConnection
    @Ssl
    static final ElasticsearchContainer elasticsearch =
        new ElasticsearchContainer(DockerImageName.parse(
            "docker.elastic.co/elasticsearch/elasticsearch:9.5.6"
        ));

    @Autowired
    ElasticsearchOperations operations;

    @Autowired
    ProductSearchService searchService;

    @Test
    void searchAlwaysRestrictsResultsToAuthenticatedTenant() {
        // Arrange: create the test index and aliases with the lab mapping.
        operations.save(product("tenant-a:P-1", "tenant-a", "Headphones"),
            IndexCoordinates.of("products-write"));
        operations.save(product("tenant-b:P-2", "tenant-b", "Headphones"),
            IndexCoordinates.of("products-write"));
        operations.indexOps(IndexCoordinates.of("products-v1")).refresh();

        // Act: tenant is passed from a verified test principal.
        ProductSearchResponse response = searchService.search(
            "tenant-a",
            new ProductSearchRequest("Headphones", null, null,
                null, null, 20, "relevance")
        );

        // Assert: the other tenant's document never appears.
        assertThat(response.items())
            .extracting(ProductSearchResponse.ProductSearchItem::id)
            .containsExactly("tenant-a:P-1");
    }

    private ProductDocument product(
            String id, String tenantId, String name) {
        return new ProductDocument(
            id, tenantId, name, "Test product", "audio", "acme",
            1290000L, true, java.time.Instant.parse("2026-11-29T08:00:00Z")
        );
    }
}
```

This skeleton focuses on tenant isolation. Test fixtures must create `products-v1` with its mapping and aliases before calling `save`. When Spring TestContext caching is shared across multiple classes, manage container lifecycle consistently; avoid stopping a static JUnit container while an ApplicationContext remains cached and reused.

### 17.1. Other Required Tests

| Test | How to Verify |
|---|---|
| Mapping | Inspect mapping and verify field types, normalizer, and `dynamic: strict` |
| Full-text | Seed names/descriptions with distinct tokens and verify returned IDs |
| Filters | Check category, brand, active, and boundary price ranges |
| Sort allowlist | Valid sorts accepted; unsupported values return HTTP 400 |
| Page size | `size=51` rejected; omitted value uses default |
| Tenant isolation | Tenant A token cannot see tenant B documents |
| Missing tenant claim | Request rejected without running a broad query |
| Refresh | Writes can succeed before search sees documents; refresh makes data visible in tests |
| Bulk partial failure | Verify successful and failed items are handled independently |
| Dependency outage | API returns standardized error and emits matching traces/logs |

## 18. Deployment and Index Version Swaps

When mappings require incompatible changes, create a new index rather than attempting to alter existing field types.

Cutover workflow:

1. Create `products-v2` with new mappings/settings.
2. Reindex or replay data from the source of truth into v2.
3. Compare document counts, sample IDs, tenant distributions, and key query results.
4. Run integration/smoke tests against v2.
5. Switch `products-read` and `products-write` to v2 in a single `_aliases` request.
6. Monitor latency, error rates, and search results after cutover.
7. Retain v1 for the planned rollback window before deleting per retention policy.

Alias cutover example:

```http
POST /_aliases
{
  "actions": [
    { "remove": { "index": "products-v1", "alias": "products-read" } },
    { "remove": { "index": "products-v1", "alias": "products-write" } },
    { "add": { "index": "products-v2", "alias": "products-read" } },
    { "add": { "index": "products-v2", "alias": "products-write", "is_write_index": true } }
  ]
}
```

An alias update is an atomic cluster-state operation across all actions in the request. If ingestion is active during cutover, pause or synchronize producers/checkpoints so events do not land in the wrong index. Systems with strict zero-downtime needs require a clear dual-write or event-replay strategy and reconciliation before switching aliases.

## 19. Optimization and Production Limits

Do not throw cluster hardware at unconstrained queries. Start with API guardrails and workload measurement:

- Bound query text length, filter counts, and page sizes.
- Permit sorting only on indexed fields with appropriate doc values.
- Use `filter` for exact predicates and `must` for scored full-text clauses.
- Avoid leading wildcards/prefixes and broad regexes without explicit justification.
- Use `search_after` + PIT for deep pagination or large exports.
- Bound aggregation bucket sizes and response payloads.
- Bound bulk batches by operation count and byte size; track per-item failures.
- Set connect/socket timeouts, request deadlines, and concurrency limits in the application.
- Retry 429s or transient network errors with exponential backoff and jitter; never retry mapping or authentication errors.
- Monitor shard counts, heap, disk, indexing pressure, circuit breakers, and thread pool rejections.

Never place `tenant_id`, raw queries, product IDs, or access tokens into metric labels. Use low-cardinality tags such as `search.mode`, `outcome`, and `sort.type`.

## 20. Incident Scenarios and Remediation

| Symptom | Check | Action |
|---|---|---|
| API returns 401 | Issuer, signature, exp, audience, and JWK availability | Fix identity provider configuration; never disable auth as a workaround |
| API returns 403 | Scope/authority and tenant claim | Verify principal permissions; never let clients pass another tenant |
| Elasticsearch returns 401/403 | Service username/password and index privileges | Rotate secret or update least-privilege role |
| Search returns empty right after indexing | Refresh visibility and target alias | Check write alias, refresh interval, and fixtures |
| Mapping exception | Field types, `dynamic: strict`, upstream payload | Fix upstream contract or perform mapping migration; never relax dynamic mapping carelessly |
| 429/rejections | Thread pools, indexing pressure, concurrency | Throttle producers, cap concurrency, apply backoff |
| Rising p95 | Traces, query shape, shard count, node stats | Isolate time in app vs. Elasticsearch and optimize the right layer |
| Yellow cluster | Replica allocation and node count | Check allocation; yellow on a single node may be expected |
| Red cluster | Unassigned primary shard | Run allocation explain, check disk and node failures; prioritize shard recovery |
| Missing traces | OTLP endpoint, collector, sampling, and exporter logs | Check exporter config and context propagation |
| Prometheus cannot scrape | Endpoint exposure, network, and security rules | Expose endpoint on internal network and grant monitoring scope |

## 21. Capstone Practice Lab

Complete the catalog search service through these tasks:

1. Create the Spring Boot project using the dependencies in Section 4.
2. Start local Elasticsearch and verify cluster health.
3. Create `products-v1` with `dynamic: strict` mapping and both aliases.
4. Index at least six products across two tenants using the Bulk API.
5. Create a service role authorized only to read `products-read` and write `products-write`.
6. Configure the JWT resource server and `tenant_id` claim.
7. Implement controller, DTO validation, and tenant resolver.
8. Implement full-text search, category/brand/price filters, and sort allowlisting.
9. Verify tenant A cannot discover tenant B's documents.
10. Verify oversized page sizes and query strings are rejected.
11. Seed data, refresh the index once, and compare search results before/after refresh.
12. Add an integration test with Testcontainers and `@ServiceConnection`/`@Ssl`.
13. Expose health/readiness and Prometheus metrics.
14. Send traces through an OTLP collector and inspect spans for a search request.
15. Simulate Elasticsearch unavailability and verify the API returns standardized 503 errors.
16. Create `products-v2`, reindex data, verify results, and cut over aliases.
17. Write a runbook for 401/403, 429, yellow/red cluster, elevated latency, and empty search results.

### Self-Check Questions

1. Why does the API not accept `tenant_id` from a query parameter?
2. Should `tenant_id` sit inside `filter` or `must`, and why?
3. When should you use `text`, `keyword`, and multi-fields?
4. Why does `dynamic: strict` fit indices with strict contracts?
5. What problem do read and write aliases solve?
6. Why should a runtime API never hold cluster privilege `manage`?
7. How does an Elasticsearch API key/service user differ from an end user's JWT?
8. Why does DLS not automatically inherit a JWT's tenant claim when all requests share one service credential?
9. Why must sort fields and page sizes be allowlisted?
10. Does a Bulk HTTP 200 response guarantee every item succeeded?
11. When should you use `refresh=wait_for` instead of `refresh=true`?
12. Why should deep pagination use PIT and `search_after`?
13. Which metric tags risk causing extreme cardinality?
14. How do traces distinguish latency at the gateway, application, and Elasticsearch?
15. Why should a liveness probe not restart the app merely because Elasticsearch is temporarily unavailable?
16. Which reconciliation checks are required during alias cutover?
17. When hitting 429 errors, why can reducing concurrency with backoff work better than immediately raising retry counts?
18. Which indicators should you inspect when search p95 climbs while HTTP request rate stays flat?

## 22. Pre-Production Checklist

- [ ] Elasticsearch endpoint uses HTTPS with proper CA trust.
- [ ] Credentials live in a secret manager, rotate regularly, and never appear in logs.
- [ ] Elasticsearch role grants only necessary privileges on data aliases.
- [ ] JWT validation checks issuer, signature, expiration, and audience.
- [ ] Tenant filter comes from the principal and is always present in queries.
- [ ] Tests confirm tenant isolation and rejection of missing tenant claims.
- [ ] Mappings and index migrations are managed by deployment jobs.
- [ ] API enforces bounds on query length, page size, sorting, and filters.
- [ ] Timeouts, retries, backoff, and concurrency are bounded.
- [ ] Bulk item failures are reconciled with checkpoints.
- [ ] Health/readiness probes avoid restart storms on transient dependency outages.
- [ ] Metrics contain no high-cardinality labels or sensitive data.
- [ ] Traces are exported with an appropriate sampling policy.
- [ ] Dashboards monitor HTTP p95/p99, 4xx/5xx, 429, JVM, heap, GC, and Elasticsearch rejections.
- [ ] Runbooks exist for yellow/red clusters, disk watermarks, breakers, and alias rollback.
- [ ] Snapshot/restore plan exists and recovery has been tested.

## 23. References

- [Spring Data Elasticsearch — Version Compatibility](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/versions.html) — release trains and matching Elasticsearch/Spring Framework versions.
- [Spring Boot 4.1 — Developing Your First Application](https://docs.spring.io/spring-boot/4.1/tutorial/first-application/index.html) — WebMVC starter and Boot 4.1 application layout.
- [Spring Boot — Working with NoSQL Technologies](https://docs.spring.io/spring-boot/reference/data/nosql.html) — Elasticsearch auto-configuration, clients, and Spring Data integration.
- [Spring Data Elasticsearch — Elasticsearch Operations](https://docs.spring.io/spring-data/elasticsearch/reference/6.2/elasticsearch/template.html) — IndexOperations, DocumentOperations, SearchOperations, and templates.
- [Spring Data Elasticsearch — Client Configuration](https://docs.spring.io/spring-data/elasticsearch/reference/6.2/elasticsearch/clients.html) — TLS, timeouts, authentication, and client settings.
- [Spring Boot — OAuth2 Resource Server](https://docs.spring.io/spring-boot/reference/security/oauth2.html) — configuring JWT resource servers.
- [Elasticsearch — Mapping](https://www.elastic.co/docs/manage-data/data-store/mapping) — field types, explicit mapping, and dynamic mapping.
- [Elasticsearch — Index aliases](https://www.elastic.co/docs/manage-data/data-store/aliases) — read/write aliases and cutover.
- [Elasticsearch — Bulk API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk) — bulk indexing and per-item responses.
- [Elasticsearch — Security privileges](https://www.elastic.co/docs/reference/elasticsearch/security-privileges) — cluster and index privileges.
- [Elasticsearch — Create API key](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-security-create-api-key) — creating API keys and role descriptors.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html) — Micrometer Observation and OpenTelemetry.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — Actuator metrics and Prometheus registry.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html) — Micrometer Tracing, OTLP, and trace propagation.
- [Testcontainers — Elasticsearch Module](https://java.testcontainers.org/modules/elasticsearch/) — Elasticsearch container, HTTPS, and authentication.
