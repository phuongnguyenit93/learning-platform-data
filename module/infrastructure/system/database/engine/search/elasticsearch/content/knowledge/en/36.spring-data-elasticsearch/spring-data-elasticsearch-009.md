# ReactiveElasticsearchClient and Limits of Using Reactive Streams

Spring Data Elasticsearch provides a reactive API based on Project Reactor so applications can compose Elasticsearch operations with other asynchronous services. Instead of returning results immediately upon method invocation, the API returns `Mono<T>` or `Flux<T>`. The application builds a processing pipeline and lets frameworks like Spring WebFlux subscribe to it when execution is needed.

The reactive API is useful when most of the application's processing flow is asynchronous: receiving HTTP requests, calling Elasticsearch, calling other services, transforming data, and writing responses. It avoids holding a thread per request while waiting on I/O. However, `Mono` and `Flux` do not make Elasticsearch execute faster, do not automatically bound concurrent requests, and do not turn a large search result into an infinite data stream from the server.

This topic focuses on `ReactiveElasticsearchClient`, `ReactiveElasticsearchOperations`, `ReactiveElasticsearchTemplate`, reactive repositories, backpressure, bulk indexing, cancellation, errors, and the limitations to account for when taking reactive streams to production.

## 1. The reactive model in Spring Data Elasticsearch

Spring Data Elasticsearch uses Project Reactor as its reactive composition library. The two most important data types are:

| Type | Element count | Examples |
|---|---:|---|
| `Mono<T>` | 0 or 1 | Fetch one document by ID, save one document, count documents |
| `Flux<T>` | 0 to many | Search multiple documents, process a document stream, save multiple documents |

A publisher typically does not perform I/O at the moment it is created. It describes work to be executed when a subscriber subscribes. Therefore, the following snippet only constructs a pipeline:

```java
Mono<Product> saved = operations.save(product);
```

When the framework subscribes to `saved`, the save operation is triggered. Without a subscriber, the operation does not run.

### 1.1. API classes

| Component | Role | When to use |
|---|---|---|
| `ReactiveElasticsearchClient` | Low-level reactive client exposing Elasticsearch APIs as `Publisher` | When specialized client operations not yet provided by higher-level abstractions are needed |
| `ReactiveElasticsearchOperations` | Interface for reactive document, search, script, SQL, index, and cluster operations | Primary choice for services and repository adapters |
| `ReactiveElasticsearchTemplate` | Default implementation of `ReactiveElasticsearchOperations` | Used via the interface; Spring Data manages mapping and object conversion |
| Reactive repositories | Auto-generated CRUD and query methods backed by operations | Common CRUD and finder methods |
| `Rest5Client` | Underlying low-level HTTP client | Mainly for transport configuration; avoid calling synchronous APIs on the event loop |

`ReactiveElasticsearchTemplate` is an implementation built on the Elasticsearch Java client. Spring Data provides `ReactiveElasticsearchOperations` as the high-level gateway; reactive repositories also use these operations underneath. In most applications, inject the operations interface or repository rather than managing the low-level client directly.

`ReactiveElasticsearchClient` in package `org.springframework.data.elasticsearch.client.elc` is the reactive client used by Spring Data. It is distinct from the synchronous `co.elastic.clients.elasticsearch.ElasticsearchClient`. Current reactive configurations may expose `ReactiveElasticsearchClient`, `ReactiveElasticsearchOperations`, `Rest5Client`, and `JsonpMapper`; the presence of a low-level bean does not mean you should invoke its blocking APIs inside a reactive pipeline.

### 1.2. Reactive does not mean every operation is non-blocking

A pipeline retains reactive benefits only if components inside do not block the thread running the pipeline. Calling synchronous JDBC, blocking file reads, or synchronous `Rest5Client` inside `map`, `flatMap`, or a WebFlux controller can stall the event loop.

Distinguish between:

- **Reactive I/O:** the client returns `Mono`/`Flux` and uses asynchronous I/O to await responses.
- **Reactive composition:** processing steps are chained via operators without waiting synchronously for results.
- **Blocking call:** a method that holds a thread until work completes, such as `block()`, `Future.get()`, or synchronous APIs.

Use reactive only when the entire path can maintain this model or when clear isolation boundaries exist for blocking parts.

## 2. Versions and dependencies

Versions of Spring Data Elasticsearch, Elasticsearch server, and Spring Framework must be compatible. According to the current release train matrix at the time of writing:

| Spring Data Release Train | Spring Data Elasticsearch | Elasticsearch | Spring Framework |
|---|---|---|---|
| `2026.1` | `6.2.x` | `9.5.6` | `7.1.x` |
| `2026.0` | `6.1.x` | `9.4.2` | `7.0.x` |
| `2025.1` | `6.0.x` | `9.2.2` | `7.0.x` |
| `2025.0` | `5.5.x` | `8.18.1` | `6.2.x` |

Check the version matrix when upgrading. For Spring Boot applications, prefer Boot dependency management. For standalone Spring Data projects, use the Spring Data Release Train BOM to pull compatible modules.

Maven example using Spring Boot starters:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-elasticsearch</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-webflux</artifactId>
    </dependency>

    <dependency>
        <groupId>io.projectreactor</groupId>
        <artifactId>reactor-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

`spring-boot-starter-webflux` provides the WebFlux stack for HTTP endpoints. If the application only uses reactive operations in another component, add dependencies matching your architecture rather than adding WebFlux unnecessarily. Do not add a different version of the Elasticsearch Java client from the one managed by Spring Data without verifying compatibility.

For standalone Spring Data, import the BOM:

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
```

Then declare `spring-data-elasticsearch` without specifying a separate version. Spring Data Elasticsearch 6.x uses the newer client; the legacy `RestClient` is deprecated as of Spring Data Elasticsearch 6.0. For the reactive stack, use `ReactiveElasticsearchConfiguration` and `ReactiveElasticsearchClient` accordingly.

## 3. Configuring ReactiveElasticsearchClient

In Spring Data Elasticsearch 6.x, reactive configuration extends `ReactiveElasticsearchConfiguration`. This class creates the beans needed for the reactive stack, including the reactive client and operations template.

```java
import java.time.Duration;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.elasticsearch.client.ClientConfiguration;
import org.springframework.data.elasticsearch.client.elc.ReactiveElasticsearchConfiguration;

@Configuration
public class ReactiveElasticsearchConfig extends ReactiveElasticsearchConfiguration {

    @Override
    public ClientConfiguration clientConfiguration() {
        return ClientConfiguration.builder()
            .connectedTo("es.internal.example:9200")
            .usingSsl()
            .withBasicAuth(
                System.getenv("ES_USERNAME"),
                System.getenv("ES_PASSWORD")
            )
            .withConnectTimeout(Duration.ofSeconds(2))
            .withSocketTimeout(Duration.ofSeconds(15))
            .build();
    }
}
```

Timeout values are examples only. Choose timeouts based on network latency and actual workloads. In production, use TLS with a verified CA or certificate fingerprint; do not disable certificate verification. Fetch credentials from a secret manager or managed environment variables; never hardcode them in source code.

`ReactiveElasticsearchConfiguration` also allows overriding `jsonpMapper()` or `transportOptions()` when custom mapping or request settings are needed. `ClientConfiguration` supports multiple endpoints, SSL, proxies, path prefixes, headers, and HTTP client configuration callbacks. When using a header supplier to refresh tokens, the supplier runs before requests and must not block in a reactive setup.

### 3.1. Injectable beans

Once configured, the application can inject:

```java
import org.springframework.stereotype.Component;
import org.springframework.data.elasticsearch.client.elc.ReactiveElasticsearchClient;
import org.springframework.data.elasticsearch.core.ReactiveElasticsearchOperations;

@Component
public class ProductSearchAdapter {

    private final ReactiveElasticsearchOperations operations;
    private final ReactiveElasticsearchClient reactiveClient;

    public ProductSearchAdapter(
            ReactiveElasticsearchOperations operations,
            ReactiveElasticsearchClient reactiveClient) {
        this.operations = operations;
        this.reactiveClient = reactiveClient;
    }
}
```

Usually only `ReactiveElasticsearchOperations` is needed. Reserve `ReactiveElasticsearchClient` for calling low-level client APIs or endpoints not yet supported by the template abstraction. Do not inject `Rest5Client` and invoke synchronous APIs inside a WebFlux controller.

Example calling the Search API directly via `ReactiveElasticsearchClient`:

```java
import co.elastic.clients.elasticsearch.core.search.ResponseBody;
import reactor.core.publisher.Mono;

public Mono<ResponseBody<Product>> searchRaw(String text) {
    return reactiveClient.search(s -> s
        .index("products")
        .size(20)
        .query(q -> q
            .match(m -> m
                .field("name")
                .query(text)
            )
        ),
        Product.class
    );
}
```

At the low-level client layer, a `search()` call returns `Mono<ResponseBody<Product>>`, meaning a single response bounded by `size`. `ReactiveElasticsearchOperations.search()` adapts results into `Flux<SearchHit<T>>`, which is more convenient for Spring Data mapping. Choose the low-level client when specific request/response control is required; for standard document and search operations, the operations template reduces boilerplate mapping and conversion code.

### 3.2. Reactive repositories

When using repositories, enable reactive repository scanning:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.elasticsearch.repository.config.EnableReactiveElasticsearchRepositories;

@Configuration
@EnableReactiveElasticsearchRepositories(basePackageClasses = ProductRepository.class)
public class ReactiveRepositoryConfig {
}
```

In Spring Boot applications, repository scanning can be handled by auto-configuration via package scanning. Declare manual configuration only when targeting specific packages or customizing infrastructure; avoid creating duplicate scan configurations.

## 4. Entities and Reactive Repositories

Spring Data reactive mapping uses the same entity metadata as imperative operations. Reactive only changes execution style and return types; it does not change document structure or Elasticsearch mappings.

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;

@Document(indexName = "products")
public class Product {

    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private String sku;

    @Field(type = FieldType.Keyword)
    private String category;

    @Field(type = FieldType.Boolean)
    private boolean active;

    @Field(type = FieldType.Double)
    private double price;

    public Product(String sku, String category, boolean active, double price) {
        this.sku = sku;
        this.category = category;
        this.active = active;
        this.price = price;
    }

    // Getters and setters omitted.
}
```

Reactive repositories can return `Mono` for at most one document and `Flux` for multiple documents:

```java
import org.springframework.data.repository.reactive.ReactiveCrudRepository;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public interface ProductRepository extends ReactiveCrudRepository<Product, String> {

    Flux<Product> findByCategoryAndActiveTrue(String category);

    Mono<Product> findFirstBySku(String sku);

    Mono<Long> countByCategory(String category);
}
```

Repositories support query derivation, `Sort`, `Pageable`, and custom queries via `@Query`. Custom query example:

```java
import org.springframework.data.elasticsearch.annotations.Query;

// Add this method to ProductRepository from the previous example.
@Query("{ \"bool\": { \"filter\": [ { \"term\": { \"category\": \"?0\" } }, { \"term\": { \"active\": true } } ] } }")
Flux<Product> findActiveInCategory(String category);
```

For dynamic or complex JSON queries, carefully verify placeholders and escaping. Never concatenate user input strings into JSON Query DSL. When tighter control over query structure is needed, use `ReactiveElasticsearchOperations` with `CriteriaQuery` or `NativeQuery`.

## 5. Using ReactiveElasticsearchOperations

`ReactiveElasticsearchOperations` is the right abstraction when more than simple CRUD is required. It provides save, read, delete, search, count, aggregation, script, SQL, and index operations reactively.

### 5.1. Saving, reading, and deleting documents

```java
import org.springframework.stereotype.Service;
import org.springframework.data.elasticsearch.core.ReactiveElasticsearchOperations;
import reactor.core.publisher.Mono;

@Service
public class ProductService {

    private final ReactiveElasticsearchOperations operations;

    public ProductService(ReactiveElasticsearchOperations operations) {
        this.operations = operations;
    }

    public Mono<Product> save(Product product) {
        return operations.save(product);
    }

    public Mono<Product> findById(String id) {
        return operations.get(id, Product.class);
    }

    public Mono<String> delete(Product product) {
        return operations.delete(product);
    }
}
```

`save` returns the saved entity. If the ID is auto-generated by Elasticsearch, the ID is populated on the returned object. `get` returns `Mono.empty()` when the document is not found; the service layer can convert empty to a business error using `switchIfEmpty`.

### 5.2. Composing multiple operations

Do not call `subscribe()` after every call. Chain publishers with operators so the whole chain shares one lifecycle and errors propagate to the caller:

```java
public Mono<Product> createAndVerify(Product product) {
    return operations.save(product)
        .flatMap(saved -> operations.get(saved.getId(), Product.class))
        .switchIfEmpty(Mono.error(
            new IllegalStateException("Saved product could not be read back")
        ));
}
```

`flatMap` is used when the next step returns a publisher. `map` is used for synchronous, fast, non-blocking transformations. When steps depend on previous results, chain them sequentially with `flatMap` or `concatMap` rather than launching all at once.

### 5.3. CriteriaQuery for simple conditions

Spring Data provides `CriteriaQuery` to build queries without writing raw Query DSL JSON:

```java
import org.springframework.data.elasticsearch.core.query.Criteria;
import org.springframework.data.elasticsearch.core.query.CriteriaQuery;
import org.springframework.data.elasticsearch.core.query.Query;
import org.springframework.data.elasticsearch.core.mapping.IndexCoordinates;
import org.springframework.data.elasticsearch.core.SearchHit;
import reactor.core.publisher.Flux;

public Flux<Product> findActiveAudioProducts() {
    Criteria criteria = new Criteria("category").is("audio")
        .and("active").is(true);

    Query query = new CriteriaQuery(criteria);

    return operations.search(
            query,
            Product.class,
            IndexCoordinates.of("products")
        )
        .map(SearchHit::getContent);
}
```

`Criteria` clauses can be combined with AND or OR. In Elasticsearch, AND typically translates to `must` and OR to `should`. For nested conditions or complex Query DSL, inspect the generated query and choose the appropriate API.

### 5.4. NativeQuery for complex Query DSL

`NativeQuery` allows direct use of Elasticsearch Java API Client Query DSL types:

```java
import org.springframework.data.elasticsearch.client.elc.NativeQuery;
import org.springframework.data.elasticsearch.core.query.Query;
import org.springframework.data.elasticsearch.core.SearchHit;

Query nativeQuery = NativeQuery.builder()
    .withQuery(q -> q
        .bool(b -> b
            .must(m -> m
                .match(mm -> mm
                    .field("name")
                    .query("wireless headphones")
                )
            )
            .filter(f -> f
                .term(t -> t
                    .field("active")
                    .value(true)
                )
            )
        )
    )
    .build();

return operations.search(nativeQuery, Product.class, IndexCoordinates.of("products"))
    .map(SearchHit::getContent);
```

`NativeQuery` implements the `org.springframework.data.elasticsearch.core.query.Query` interface. Lambdas inside `withQuery` use Elasticsearch Java API Client builders, whereas the `nativeQuery` variable has Spring Data's `Query` type. Do not import two classes both named `Query`; if both are needed in one file, use the fully qualified name for one of them.

## 6. Reading search result metadata

`search()` returns `Flux<SearchHit<T>>`, where each hit contains content plus metadata such as ID, score, sort values, highlights, and inner hits.

When full-response metadata is also needed—such as total hits, total hits relation, max score, aggregations, or execution duration—use `searchForHits()`:

```java
import org.springframework.data.elasticsearch.core.ReactiveSearchHits;
import org.springframework.data.elasticsearch.core.SearchHit;
import reactor.core.publisher.Flux;

public Flux<SearchHit<Product>> searchWithMetadata(Query query) {
    return operations.searchForHits(
            query,
            Product.class,
            Product.class,
            IndexCoordinates.of("products")
        )
        .flatMapMany((ReactiveSearchHits<Product> result) -> {
            log.info("totalHits={}, took={}",
                result.getTotalHits(), result.getExecutionDuration());
            return result.getSearchHits();
        });
}
```

`ReactiveSearchHits<T>` holds response metadata and exposes hits via `Flux<SearchHit<T>>`. If only document content is needed, map `SearchHit::getContent`. If scores or highlights are needed, retain `SearchHit<T>`.

## 7. Mono, Flux, and pipeline composition

Reactor offers many operators to coordinate asynchronous data sources.

| Operator | Purpose | Example usage |
|---|---|---|
| `map` | Transform a value synchronously | Convert `SearchHit<Product>` to `Product` |
| `flatMap` | Chain an asynchronous publisher | Save a document then read it back |
| `flatMapMany` | Expand from `Mono<T>` to multiple elements | Extract `Flux<SearchHit<T>>` from response metadata |
| `concatMap` | Process each element sequentially, waiting for the previous one | Write events in business order |
| `flatMap(mapper, concurrency)` | Bounded parallel processing | Call a secondary service for a group of documents |
| `zip` | Combine results from multiple publishers | Fetch product and independent pricing info |
| `switchIfEmpty` | Handle a publisher completing without emitting a value | Return an error when document is not found |
| `onErrorResume` | Select an alternative flow on error | Fall back to reading cache when backend temporarily fails |
| `then` | Wait for publisher completion then return `Mono<Void>` or next publisher | Complete a batch without emitting individual entities |

Example combining two independent operations:

```java
public Mono<ProductView> getProductView(String id) {
    Mono<Product> product = operations.get(id, Product.class)
        .switchIfEmpty(Mono.error(new ProductNotFoundException(id)));

    Mono<PriceInfo> price = pricingService.getPrice(id);

    return Mono.zip(product, price)
        .map(tuple -> new ProductView(tuple.getT1(), tuple.getT2()));
}
```

`zip` completes only when all sources emit values. If one source emits `Mono.empty()`, the zipped result can also complete empty; define clear empty/error contracts for each service.

### 7.1. Preserving order when needed

`flatMap` can process multiple elements concurrently and emit results in completion order. When order matters, use `concatMap`:

```java
public Flux<Product> saveInOrder(Flux<Product> products) {
    return products.concatMap(operations::save);
}
```

`concatMap` only guarantees order within this pipeline. It does not create transactions and does not guarantee ordering across multiple application instances or independent producers.

### 7.2. Limiting concurrency

Do not use default unbounded `flatMap` on a stream if every element triggers additional Elasticsearch or HTTP requests:

```java
return productIds.flatMap(
    id -> operations.get(id, Product.class),
    8
);
```

The argument `8` caps the number of concurrent inner publishers managed by the operator. Choose concurrency based on connection pools, cluster capacity, and actual latency. Raising concurrency does not always raise throughput; when nodes saturate, queues and latency rise together.

## 8. Backpressure and limits of Flux

Backpressure is the mechanism by which a consumer signals upstream how many elements it needs. In Reactive Streams, a subscriber sends `request(n)` to express demand. Reactor propagates demand backward through the operator chain, and each operator can alter how upstream requests are made.

Backpressure helps pace components inside the application. It does not automatically govern every resource on the Elasticsearch side.

### 8.1. `subscribe()` and `block()` can create unbounded demand

Common forms of `subscribe()`, `block()`, `blockFirst()`, `blockLast()`, and conversions via `toIterable()`/`toStream()` typically request upstream to emit with unbounded demand (`Long.MAX_VALUE`). Therefore, do not assume using `Flux` means a pipeline automatically has bounded backpressure.

In WebFlux, controllers should return `Mono` or `Flux` so the framework manages the subscription:

```java
@RestController
@RequestMapping("/products")
public class ProductController {

    private final ProductService service;

    public ProductController(ProductService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public Mono<Product> get(@PathVariable String id) {
        return service.findById(id);
    }

    @GetMapping
    public Flux<Product> search(@RequestParam String category) {
        return service.findActiveByCategory(category);
    }
}
```

Do not call `subscribe()` inside a controller or service to launch a detached flow and immediately return a response. That detaches the operation from the HTTP request lifecycle, depriving the caller of error control, cancellation, and completion tracking.

### 8.2. Flux from search is not an infinite server stream

The Elasticsearch Search API returns results per request with `size` and pagination mechanisms. `ReactiveSearchOperations.search()` emits `SearchHit` objects via `Flux`; `ReactiveSearchHits` also provides `Flux<SearchHit<T>>` alongside response metadata.

This does not mean the server waits for the consumer to request one hit at a time before executing the next search. A search response still has a size determined by the request; `Flux` controls how hits are consumed within the application. Backpressure does not replace `size`, `Pageable`, `search_after`, or Point in Time.

For a query fetching 10,000 documents, set a smaller `size` and fetch multiple pages if needed. For long exports, consider Point in Time (PIT) combined with `search_after` for stable traversal, closing the PIT upon completion. `ReactiveSearchOperations` offers reactive `openPointInTime` and `closePointInTime` methods; track the newly returned PIT ID via `ReactiveSearchHits.getPointInTimeId()` when using PIT APIs.

### 8.3. Tuning demand in the pipeline

Operators such as `limitRate`, `buffer`, `window`, `flatMap`, and `concatMap` alter how demand is propagated upstream.

```java
return operations.search(query, Product.class, IndexCoordinates.of("products"))
    .limitRate(32)
    .map(SearchHit::getContent);
```

`limitRate(32)` splits downstream demand into smaller batches on the publisher. It is useful when upstream can satisfy element-by-element demand; it does not alter the `size` of the already dispatched Elasticsearch request. To limit how many hits search returns, configure page size in the `Query`.

Do not use unbounded `onBackpressureBuffer()` as a default solution. If the producer is faster than the consumer, an unbounded buffer can grow the heap until the application hits memory pressure. If buffering is needed, set a bound and an overflow policy.

## 9. Bulk indexing with Flux

Reactive document operations support saving a `Mono<T>` or a `Flux<T>`. For large streams, the `save(Flux<T>, Class<?>, int bulkSize)` overload batches documents and dispatches Bulk API requests.

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public Mono<Void> importProducts(Flux<Product> source) {
    return operations.save(source, Product.class, 250)
        .then();
}
```

In the example above, `250` is the target number of documents per bulk batch. The implementation uses size-based buffering with a maximum timeout of around 200 ms so batches do not wait indefinitely when the source emits slowly. Choose batch size based on document size, request limits, throughput, and cluster capacity.

### 9.1. Bulk is not a transaction

When batches are split across multiple requests, Spring Data sends requests sequentially. If a request fails entirely, subsequent batches are not sent. If some documents within a batch fail, item errors are collected and may be reported via `BulkFailureException` after processing batches.

Documents written successfully in earlier batches are not rolled back when a later batch fails. Even within a single bulk request, individual items can succeed or fail independently. Therefore:

- Do not treat a `Flux` completing with an error as proof that no documents were written.
- Inspect per-item error details to identify which documents require reprocessing.
- Use deterministic IDs and idempotent operations wherever possible.
- Save checkpoints or import state so processing can resume from unfinished items.
- Never retry the entire source if earlier writes had side effects or generated new IDs.

### 9.2. In-memory data sources

If the data source is an existing collection, convert it to a `Flux` and still use the `bulkSize` overload:

```java
import java.util.List;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public Mono<Void> importExisting(List<Product> products) {
    return operations.save(
            Flux.fromIterable(products),
            Product.class,
            250
        )
        .then();
}
```

`BulkOptions` also appears in other Spring Data bulk APIs, whereas the reactive `save(Flux<T>, Class<?>, int)` overload uses the `bulkSize` parameter for batching. Byte-size limits should be considered separately when document sizes vary widely. Monitor request payload sizes and `413` or `429` errors instead of simply increasing document counts per batch.

## 10. Timeouts, retries, and error handling

Reactive publishers propagate failures via the `onError` signal. Use operators to apply error policies at the right layer.

### 10.1. Timeout

```java
return operations.get(id, Product.class)
    .timeout(Duration.ofSeconds(2));
```

`timeout` emits an error if the publisher does not emit a result within the allowed duration. On timeout, Reactor cancels the upstream subscription. However, cancellation does not guarantee Elasticsearch has stopped processing the request on the server side. The request may have already reached the cluster and continue running after the application stops waiting.

Reactor timeouts also differ from HTTP transport timeouts or Elasticsearch-side search timeouts. Choose business API deadlines and transport timeouts appropriately; for long-running queries, consider asynchronous tasks instead of keeping HTTP requests open too long.

### 10.2. Bounded retries with backoff

```java
import java.time.Duration;
import reactor.util.retry.Retry;

public Mono<Product> findWithRetry(String id) {
    return operations.get(id, Product.class)
        .timeout(Duration.ofSeconds(2))
        .retryWhen(
            Retry.backoff(2, Duration.ofMillis(100))
                .maxBackoff(Duration.ofSeconds(2))
                .jitter(0.5)
                .filter(this::isTransientFailure)
        );
}
```

`Retry.backoff(2, ...)` allows at most two retries after the initial attempt. Exponential backoff and jitter prevent instances from resending requests simultaneously at the exact same instant.

Only retry likely transient errors such as connection failures, certain gateway errors, or HTTP 429. Never automatically retry mapping errors, invalid queries, `401`/`403` authentication/authorization failures, missing indices, or business errors. Classify exceptions by actual client status and root cause.

### 10.3. Retries can re-execute side effects

`retryWhen` resubscribes to the source publisher. If the publisher contains multiple write operations, a retry can re-run the entire chain. Therefore:

- Search/Get operations are generally safer to retry than write operations.
- Indexing a document with a deterministic ID and stable payload can be idempotent at document state level.
- Indexing with an auto-generated ID can create duplicate documents.
- Updates that increment counters, append to arrays, or trigger notifications can execute side effects multiple times.
- Bulk operations may have written some items before failing; retry per item or per reconcilable batch.

Place retries at the smallest possible operation boundary, use idempotency keys or versioning when necessary, and do not retry ambiguous-state failures without a reconciliation strategy.

### 10.4. Fallbacks and error translation

`onErrorResume` can turn a transient error into cached data or an explicit domain exception:

```java
public Mono<ProductView> getProductView(String id) {
    return operations.get(id, Product.class)
        .map(ProductView::from)
        .onErrorResume(this::isTransientFailure,
            error -> productCache.get(id)
                .map(ProductView::fromCached)
        );
}
```

Use fallbacks only if the alternative data is meaningful to the business. If the cache has no data, propagate the error. Do not convert every exception into `Mono.empty()`, as the caller will be unable to distinguish a missing document from a failing cluster.

## 11. Cancellation and request lifecycles

When an HTTP client closes the connection or downstream no longer needs results, the framework can cancel the subscription. Cancellation propagates up the pipeline to the upstream publisher. Reactor recommends letting the framework manage subscriptions rather than creating independent subscriptions inside services.

Example returning the pipeline directly:

```java
public Mono<Product> update(Product product) {
    return operations.save(product)
        .doOnCancel(() -> log.info("Product save was cancelled"))
        .doOnError(error -> log.warn("Product save failed", error));
}
```

`doOnCancel` only observes cancellation. It is not a rollback operation. If a write request has already reached Elasticsearch, the document may still be written even though the caller disconnected. When the outcome is uncertain, perform a GET or reconcile by ID to determine state before replaying.

For long export or import jobs, do not tie the entire job to the lifecycle of a single HTTP connection where users might leave the page or gateways might time out. Create a job with an ID, persist state, run it in the background under a task manager, and expose a status-tracking API.

## 12. Avoiding blocking inside reactive pipelines

The calls below are usually signs the design needs review:

```java
// Avoid: blocking inside a WebFlux controller or service.
Product product = operations.get(id, Product.class).block();

// Avoid: creating a subscription detached from the current request.
operations.save(product).subscribe();
```

`block()` holds a thread until a result arrives. Calling it on the event loop can slow down other requests. Calling `subscribe()` inside a service prevents the service from propagating errors or cancellation from that operation back to the caller.

Return the publisher instead:

```java
public Mono<Product> load(String id) {
    return operations.get(id, Product.class);
}
```

If calling an irreplaceable blocking library is unavoidable, isolate it on a bounded elastic scheduler:

```java
public Mono<LegacyResult> callLegacyClient(String key) {
    return Mono.fromCallable(() -> legacyBlockingClient.fetch(key))
        .subscribeOn(Schedulers.boundedElastic());
}
```

This only shifts the blocking call onto an appropriate worker thread; it does not convert a blocking library into non-blocking I/O. Concurrency and timeouts of the legacy component must still be controlled.

## 13. Transaction and consistency limitations

Reactive composition does not create transactions. Elasticsearch guarantees write operations at the single-document level per API semantics, but the Bulk API does not provide ACID transactions across an entire batch or multiple batches. A `Flux` stream of multiple `save` calls does not become a transaction just because publishers are chained together.

If an application uses a relational database as its source of truth and Elasticsearch as a search projection, you cannot assume a standard `@Transactional` will commit or roll back both systems simultaneously.

A suitable pattern is the transactional outbox:

1. Write business data and the outbox event within the same transaction of the source database.
2. A worker reads events and transforms them into Elasticsearch documents.
3. Use a stable document ID or event ID so repeated processing is safe.
4. Record checkpoints and success/failure status.
5. Retry transient errors with bounds; move unprocessable events to a dead-letter or investigation queue.
6. Maintain a procedure to rebuild the projection from the source of truth when needed.

When multiple documents must be updated as a logical unit, design versioning, idempotency, event ordering, and compensating steps. Never rely on subscription cancellation to undo documents already written by Elasticsearch.

## 14. Testing reactive operations

`StepVerifier` in `reactor-test` lets you verify `Mono` and `Flux` signals without calling `block()` inside test logic.

```java
import org.junit.jupiter.api.Test;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

class ProductServiceTest {

    private final ProductService service = createServiceWithTestClient();

    @Test
    void savesAndReturnsProduct() {
        Product product = new Product("P-1001", "audio", true, 1290000.0);

        StepVerifier.create(service.save(product))
            .assertNext(saved -> {
                assertNotNull(saved.getId());
                assertEquals("audio", saved.getCategory());
            })
            .verifyComplete();
    }

    @Test
    void returnsEmptyWhenDocumentDoesNotExist() {
        StepVerifier.create(service.findById("missing-id"))
            .verifyComplete();
    }
}
```

`createServiceWithTestClient()` represents a test fixture. For integration tests, use Elasticsearch Testcontainers or a test Elasticsearch environment at a compatible version. Do not just mock `ReactiveElasticsearchOperations` and conclude mappings, analyzers, nested queries, and bulk semantics are correct.

### 14.1. Testing errors and cancellation

```java
StepVerifier.create(service.findById("bad-request"))
    .expectErrorMatches(error -> error instanceof IllegalArgumentException)
    .verify();

StepVerifier.create(service.streamProducts())
    .thenRequest(1)
    .expectNextCount(1)
    .thenCancel()
    .verify();
```

Cancellation testing confirms the pipeline responds properly when downstream no longer has demand. For write operations, still verify document state in Elasticsearch because cancellation does not prove the server has not committed.

### 14.2. Testing bulk imports

In integration tests, build a batch containing one mapping-invalid document alongside valid documents. Verify:

- Valid documents may still be indexed even though the batch emits an error.
- The exception contains item-level error details.
- Retries apply only to retryable errors.
- Deterministic IDs prevent duplication on re-import.
- Whether subsequent batches are sent aligns with policy and error type.

Do not merely assert that `StepVerifier` receives `onError`; inspect actual data state after the error.

## 15. Observability and operations

Spring Data Elasticsearch integrates Observation to record operation durations and emit traces/metrics. With the reactive template, observation starts when the subscription runs and ends when the publisher completes, errors, or cancels.

Monitor at least the following metrics:

| Group | Metrics |
|---|---|
| Latency | p50, p95, p99 per operation; timeout count |
| Throughput | Search/save/delete requests per second |
| Reactive pipeline | Active subscriptions, cancellations, error signals |
| Backpressure | Demand, buffer size, dropped or overflowed elements if using corresponding operators |
| Bulk | Batch size, byte size, duration per batch, item failure count |
| Elasticsearch | HTTP 429, shard failures, search timeouts, indexing rejections, cluster health |
| Application | Event-loop lag, heap, GC, bounded-elastic queue, pending connection pool |

`ReactiveElasticsearchTemplate` supports observation conventions. By default, index names are recorded on high-cardinality trace keys rather than metric tags to avoid creating excessive time series when an application has many indices or rotating indices. You can customize the convention if the index set is small and fixed.

Do not leave full request/response TRACE logging enabled long-term in production. Queries and documents may contain sensitive data; enable logging selectively during investigations and sanitize data before storing.

## 16. Common limitations of the reactive stack

| Limitation | Consequence | Resolution |
|---|---|---|
| `Flux` does not automatically bound search pages | A single large response can still consume memory | Set page size; use PIT and `search_after` for large exports |
| Backpressure does not directly control shard count or query cost | Elasticsearch still has to process received requests | Bound concurrency, page size, timeouts, and query complexity |
| `subscribe()` spawns an independent execution flow | Caller loses control over errors/cancellation | Return `Mono`/`Flux` to the framework or caller |
| `block()` holds a thread | Can stall the event loop | Keep pipelines reactive; isolate blocking libraries on bounded elastic when unavoidable |
| `flatMap` runs concurrently | Result ordering can shift and load increases | Bound concurrency; use `concatMap` if order is required |
| Unbounded buffers | Heap grows when consumer is slow | Use bounded buffers with overflow policies |
| Bulk splits into multiple requests | Partial success possible, no rollback | Reconcile per item, stable IDs, checkpoints, and selective retries |
| Cancellation does not guarantee immediate server stop | Write outcome may be ambiguous | Check state by ID and use idempotency |
| Reactive does not create multi-document transactions | Partial data may already be committed | Use outbox, versioning, compensation, and rebuilds |
| Mixing synchronous and reactive APIs | Blocking calls erode WebFlux benefits | Pick one clear model or establish an isolation boundary |

## 17. When to use reactive vs imperative?

| Scenario | Recommended choice | Reason |
|---|---|---|
| WebFlux application calling multiple async I/O services | Reactive | Keeps pipeline non-blocking end-to-end |
| API needing to stream bounded results to callers | Reactive | `Flux` integrates well with WebFlux and cancellation |
| Batch import from a streaming data source | Reactive | Can batch and bound concurrency by demand |
| Synchronous Spring MVC app under moderate load | Imperative may fit better | Reactive does not inherently speed up business logic |
| Heavy CPU-bound processing | Depends on model | Reactive does not increase CPU capacity; must bound workers and measure load |
| Libraries depending on JDBC or blocking clients | Imperative or isolated boundary | Avoids blocking the event loop |
| Scheduled index administration jobs | Either | Choose based on existing stack and orchestration needs |

Do not convert an entire application to reactive merely to call one Elasticsearch API. Benefits emerge when multiple components coordinate non-blocking I/O and the team understands how to operate Reactor.

## 18. Workflow for designing a safe reactive flow

When implementing a search or import endpoint, follow these steps:

1. Define the contract: `Mono` for single results, `Flux` for multiple elements; clearly define empty, error, and cancellation behavior.
2. Verify Spring Data Elasticsearch, Spring Framework, and Elasticsearch server versions are compatible.
3. Configure `ReactiveElasticsearchConfiguration`, TLS, credentials, and timeouts.
4. Use `ReactiveElasticsearchOperations` or reactive repositories for data access.
5. Choose `CriteriaQuery` for simple criteria, `NativeQuery` for complex Query DSL.
6. Set `size` and pagination mechanisms for searches; do not rely on backpressure to shrink response sizes.
7. Bound `flatMap` concurrency, buffers, and bulk sizes.
8. Set timeouts, classify errors, and apply bounded retries; only retry safe operations.
9. Ensure tenant/security filters are injected from server-side context.
10. Test `Mono`, `Flux`, errors, cancellation, bulk partial success, and mappings against real Elasticsearch.
11. Monitor latency, event-loop lag, connection pools, batch failures, and cluster rejections.

## 19. Hands-on exercise

A catalog service uses Spring WebFlux to search products on Elasticsearch. The API needs to search by category, active status, and price range. An import stream receives products from a message source and writes them into the index in batches.

Complete the following tasks:

1. Create a `Product` entity with `@Document` and fields mapped with the right types.
2. Configure `ReactiveElasticsearchConfiguration` with HTTPS, credentials from environment variables, and appropriate timeouts.
3. Create `ReactiveProductRepository` with finder methods returning `Flux<Product>` and `Mono<Product>`.
4. Create a service using `ReactiveElasticsearchOperations` to save, get, delete, and count.
5. Use `CriteriaQuery` to find active products by category and price range.
6. Use `searchForHits()` to read total hits, execution duration, and `SearchHit` items.
7. Create a WebFlux controller returning `Mono`/`Flux` directly; do not call `subscribe()` in the controller.
8. Use `flatMap` with bounded concurrency to enrich results from a pricing service; use `concatMap` for a sequence requiring order preservation.
9. Import 10,000 products using `save(Flux<Product>, Product.class, bulkSize)`; experiment with different batch sizes.
10. Inject one mapping-invalid document among valid documents and inspect bulk partial success.
11. Configure timeouts and backoff retries for HTTP 429 or transient network errors; verify mapping and authorization errors are not retried.
12. Cancel a subscription mid-stream while reading results and observe cancellation; check whether a request already sent to Elasticsearch continues processing.
13. Use `StepVerifier` to verify results, empty states, errors, and cancellation.
14. Build a dashboard tracking p95 latency, event-loop lag, concurrency, bulk failures, retries, and cluster rejections.
15. Compare the same workload with imperative `ElasticsearchOperations` and explain when reactive brings clear benefits.

**Self-check questions**

1. How does `Mono<T>` differ from `Flux<T>`?
2. How do the roles of `ReactiveElasticsearchClient` and `ReactiveElasticsearchOperations` differ?
3. Why does Spring Data recommend the operations abstraction for most tasks?
4. Why is `subscribe()` inside a service usually an anti-pattern?
5. How does backpressure propagate demand from subscriber to upstream?
6. Why can `subscribe()` and `block()` generate unbounded demand?
7. Does `limitRate()` change the `size` of the Elasticsearch Search API?
8. What metadata does `ReactiveSearchHits` provide beyond documents?
9. Why does `Flux<SearchHit<T>>` not mean Elasticsearch returns an infinite stream of documents?
10. How does bulk `save(Flux<T>, ..., bulkSize)` split batches?
11. Why does a bulk error not mean zero documents were written?
12. How does cancellation differ from rollback?
13. Why can retrying a pipeline with side effects cause duplicate writes?
14. When should `concatMap` be used instead of `flatMap`?
15. Why does reactive not automatically create multi-document transactions?
16. When should PIT and `search_after` be used instead of increasing page size?
17. How do you test reactive publishers without calling `block()`?
18. When should you keep an imperative stack instead of switching to reactive?

## 20. References

- [Spring Data Elasticsearch — Reactive Elasticsearch Operations](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/reactive-template.html) — reactive template API and using operations.
- [Spring Data Elasticsearch — Reactive Repositories](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/repositories/reactive-elasticsearch-repositories.html) — `ReactiveCrudRepository`, `Flux`, `Mono`, finder methods, and repository configuration.
- [Spring Data Elasticsearch — Client Configuration](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/clients.html) — `ReactiveElasticsearchConfiguration`, `ReactiveElasticsearchClient`, `Rest5Client`, and timeouts.
- [Spring Data Elasticsearch — Version Compatibility](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/versions.html) — Spring Data, Elasticsearch, and Spring Framework matrix.
- [Spring Data Elasticsearch — Elasticsearch Operations](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/template.html) — query types, `CriteriaQuery`, `NativeQuery`, bulk, and search result types.
- [ReactiveDocumentOperations API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/ReactiveDocumentOperations.html) — `save`, `saveAll`, bulk signatures, and document operations.
- [ReactiveSearchOperations API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/ReactiveSearchOperations.html) — search, `searchForHits`, PIT, count, and aggregations.
- [ReactiveSearchHits API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/ReactiveSearchHits.html) — metadata and `Flux<SearchHit<T>>`.
- [ReactiveElasticsearchClient API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/client/elc/ReactiveElasticsearchClient.html) — low-level client operations returning `Mono`.
- [Project Reactor Reference Guide — Subscribe and Backpressure](https://projectreactor.io/docs/core/release/reference/coreFeatures/simple-ways-to-create-a-flux-or-mono-and-subscribe-to-it.html) — subscription, cancellation, demand, `BaseSubscriber`, `limitRate`, and backpressure.
- [Project Reactor Reference Guide — Error Handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html) — `onErrorResume`, retry, and handling errors in pipelines.
