# Fluent Builders, Request/Response Types, and Compile-Time Checking

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, you learn how to use Elasticsearch for indexing, full-text search, and document data analysis—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search. This lesson belongs to the **Java API Client** chapter and focuses on constructing requests with fluent builders, how the Java API Client represents requests/responses with concrete types, and how to leverage the compiler to catch errors early.

The Java API Client is the official Java library for calling Elasticsearch. The client provides request/response classes generated from the API specification, supporting explicit data types, nested builders, lambda expressions, and object mappers. These mechanisms allow IDEs to suggest valid properties, the compiler to check argument types, and applications to read structured responses.

However, type checking in Java has a boundary: the compiler understands Java types and API signatures, but it does not know the actual mapping in the cluster, whether an index exists, or whether the user has access permissions. Some required properties are also validated when the builder runs `build()`, rather than at compile time. This lesson clearly distinguishes these validation layers so you know where errors occur and how to handle them in the right place.

## 1. Java API Client and Library Versions

The Java API Client has the following key characteristics:

- Requests and responses have concrete Java types for each Elasticsearch API.
- Blocking and asynchronous APIs can share the same transport.
- Fluent builders and lambdas help construct nested requests without manually assembling JSON.
- An object mapper converts between Java documents and JSON.
- The transport handles HTTP, TLS, connection pooling, node selection, and network details.

### 1.1. Choosing a compatible version

Current documentation illustrates Java 17 or higher and the artifact `co.elastic.clients:elasticsearch-java:9.5.0`. Choose a client branch matching the major version of the Elasticsearch server you are running. The client has a documented forward compatibility policy, but older clients do not automatically gain new APIs or features from newer servers.

| Elasticsearch server | Java API Client branch to consider |
|---|---|
| 9.x | 9.x |
| 8.x | Supported 8.x branch; check the current compatibility matrix, currently documented up to 8.19 |

Client 8.12 does not automatically include methods corresponding to new APIs introduced in server 8.13. To use new features, upgrade the client to a version that supports them. Conversely, before upgrading a major version, check breaking changes and the accompanying HTTP libraries.

### 1.2. Adding the Maven dependency

Example with Java API Client 9.5.0:

~~~xml
<dependency>
    <groupId>co.elastic.clients</groupId>
    <artifactId>elasticsearch-java</artifactId>
    <version>9.5.0</version>
</dependency>
~~~

Gradle:

~~~groovy
dependencies {
    implementation("co.elastic.clients:elasticsearch-java:9.5.0")
}
~~~

In the 9.x branch, the REST 5 Client is the default HTTP implementation and is pulled in by the `elasticsearch-java` dependency. The Legacy REST Client based on Apache HttpClient 4 is the older option; starting in 9.0, if an application continues using the legacy client, it must declare that dependency explicitly.

Do not arbitrarily mix multiple versions of `elasticsearch-java`, `elasticsearch-rest-client`, Jackson, or Jakarta JSON-P. If you encounter `NoSuchMethodError`, `NoClassDefFoundError`, or `ClassNotFoundException`, inspect the dependency tree and library compatibility before modifying business code.

## 2. Client Structure and API Namespaces

The Java API Client is organized by API groups called namespaces. `ElasticsearchClient` is the main entry point. Groups such as `indices`, `cluster`, `cat`, `snapshot`, and `security` have their own sub-clients; search and document APIs are called directly on the root client.

Example:

~~~java
// Index management
CreateIndexResponse createResponse = esClient.indices()
    .create(c -> c.index("products"));

// Index document
IndexResponse indexResponse = esClient.index(i -> i
    .index("products")
    .id("bk-1")
    .document(product)
);

// Search document
SearchResponse<Product> searchResponse = esClient.search(s -> s
    .index("products")
    .query(q -> q.match(m -> m
        .field("name")
        .query("city bike")
    )),
    Product.class
);
~~~

Namespace clients are lightweight and can be obtained from `ElasticsearchClient` whenever needed. You do not have to instantiate a namespace object manually for each request.

~~~mermaid
flowchart TD
    A["ElasticsearchClient"] --> B["indices()"]
    A --> C["cluster()"]
    A --> D["snapshot()"]
    A --> E["search() / index() / get()"]
    B --> F["CreateIndexRequest"]
    E --> G["SearchRequest"]
    F --> H["CreateIndexResponse"]
    G --> I["SearchResponse<TDocument>"]
~~~

## 3. Requests and Responses as Dedicated Java Types

Each API has corresponding request and response types. For example:

| API | Request | Response |
|---|---|---|
| Create index | **CreateIndexRequest** | **CreateIndexResponse** |
| Index document | **IndexRequest<TDocument>** | **IndexResponse** |
| Get document | **GetRequest** | **GetResponse<TDocument>** |
| Search | **SearchRequest** | **SearchResponse<TDocument>** |
| Delete document | **DeleteRequest** | **DeleteResponse** |

You can pass a builder lambda directly into the API method, or create a request into a separate variable and pass that request to the client. The second approach is useful when you want to unit-test the request, log selectively, reuse configurations, or separate construction from execution.

~~~java
SearchRequest request = SearchRequest.of(s -> s
    .index("products")
    .query(q -> q.match(m -> m
        .field("name")
        .query("city bike")
    ))
    .size(20)
);

SearchResponse<Product> response =
    esClient.search(request, Product.class);
~~~

`SearchRequest` is an immutable object once created. You can keep this request and reuse it if the query is identical. Each execution still sends a request to the cluster.

## 4. Builder Pattern and Fluent API

Data types in the Java API Client are immutable. To construct them, the client uses the builder pattern:

1. Create a builder.
2. Call setters to populate properties.
3. Call `build()` to create the complete object.
4. Use that object to call the API.

Full explicit example:

~~~java
CreateIndexRequest request = new CreateIndexRequest.Builder()
    .index("products")
    .build();

CreateIndexResponse response =
    esClient.indices().create(request);
~~~

Builders support method chaining because setters return the current builder. This is a fluent API: each line describes part of the request configuration.

### 4.1. Lambda builders

Every property setter in the Java API Client also accepts a lambda that receives a new builder and returns the configured builder. Therefore, the snippet above can be written more concisely:

~~~java
CreateIndexResponse response = esClient.indices()
    .create(b -> b.index("products"));
~~~

Lambda builders are the idiomatic style because:

- There is no need to declare explicit builder class names.
- The IDE infers the type of the lambda parameter.
- Builders can be nested to mirror the JSON structure.
- Fewer temporary variables and fewer `build()` calls are needed.
- The compiler still checks method names and parameter types on every setter.

### 4.2. Nested builders

A Search request has multiple layers: the request contains a `query`; the `query` can be `bool`; `bool` contains multiple child queries; child queries each have their own builders.

~~~java
SearchResponse<Product> response = esClient.search(s -> s
    .index("products")
    .query(q -> q
        .bool(b -> b
            .must(m -> m
                .match(t -> t
                    .field("name")
                    .query("city bike")
                )
            )
            .filter(f -> f
                .range(r -> r
                    .number(n -> n
                        .field("price")
                        .gte(100.0)
                        .lte(500.0)
                    )
                )
            )
        )
    )
    .size(20),
    Product.class
);
~~~

Reading from outside in: search in the `products` index, build a `bool` query, require the product name to match the phrase, filter price within a range, and limit to at most 20 hits. Each lambda receives the exact builder type for the current level.

### 4.3. Naming lambda variables by depth

In deeply nested builders, repeating `b` can make code hard to read. You can name parameters by their role:

~~~java
SearchRequest request = SearchRequest.of(search -> search
    .index("products")
    .query(query -> query
        .bool(bool -> bool
            .must(must -> must
                .match(match -> match
                    .field("name")
                    .query("bike")
                )
            )
        )
    )
);
~~~

For very deep snippets, you can use names like `b0`, `b1`, `b2` by nesting level. Keep indentation consistent so the query structure stands out clearly.

## 5. Fluent Builders Are Not Reusable Builders

Builders are mutable and not thread-safe. Do not share a builder across multiple threads and do not call setters after `build()` has been called.

Do not write:

~~~java
SearchRequest.Builder builder = new SearchRequest.Builder()
    .index("products")
    .size(10);

SearchRequest first = builder.build();

// Do not reuse the builder after build()
SearchRequest second = builder.size(50).build();
~~~

Create a new builder for a new request:

~~~java
SearchRequest first = SearchRequest.of(s -> s
    .index("products")
    .size(10)
);

SearchRequest second = SearchRequest.of(s -> s
    .index("products")
    .size(50)
);
~~~

Once built, `SearchRequest` is immutable and thread-safe. If a request or request fragment is used repeatedly, you can prepare it ahead of time and reuse it across multiple calls.

## 6. Variant Types: Query, Aggregation, and Tagged Unions

Elasticsearch has many JSON fields that accept one of several structural variants. For example, a `query` can be `match`, `term`, `range`, `bool`, `knn`, or other query types. The Java API Client represents this group using a variant type—that is, a tagged union.

A `Query` object holds one concrete variant together with a tag identifying its kind. The builder provides methods for each variant:

~~~java
Query query = Query.of(q -> q
    .match(m -> m
        .field("name")
        .query("city bike")
    )
);
~~~

Similarly, you can create a `term` query:

~~~java
Query query = Query.of(q -> q
    .term(t -> t
        .field("status")
        .value(v -> v.stringValue("ACTIVE"))
    )
);
~~~

### 6.1. Combining pre-built queries

When a query has multiple conditions, build each child query and combine them into a `bool` query:

~~~java
Query byName = MatchQuery.of(m -> m
    .field("name")
    .query("bike")
)._toQuery();

Query byPrice = RangeQuery.of(r -> r
    .number(n -> n
        .field("price")
        .gte(100.0)
    )
)._toQuery();

Query combined = Query.of(q -> q
    .bool(b -> b
        .must(byName)
        .must(byPrice)
    )
);

SearchRequest request = SearchRequest.of(s -> s
    .index("products")
    .query(combined)
);
~~~

`_toQuery()` converts a concrete query into the union type `Query`. This is a framework helper method, not a field name in Elasticsearch JSON.

### 6.2. Checking variants before reading

Variants provide methods such as `isMatch()`, `isTerm()`, and `isRange()` to check the held type. Getters like `match()` or `term()` are only valid when the variant matches that kind.

~~~java
if (query.isTerm()) {
    TermQuery term = query.term();
    System.out.println(term.field());
} else if (query.isMatch()) {
    MatchQuery match = query.match();
    System.out.println(match.field());
}
~~~

Calling a getter for a non-matching variant throws `IllegalStateException`. Therefore, check `is...()` or `_kind()` before accessing a concrete variant.

~~~java
switch (query._kind()) {
    case Term -> System.out.println(query.term().field());
    case Match -> System.out.println(query.match().field());
    default -> System.out.println("Other variant: " + query._kind());
}
~~~

### 6.3. Using the IDE to explore the API

When you type `query -> query.` and trigger autocomplete, the IDE displays the available variants. When you select `match`, the IDE continues showing the properties of `MatchQuery.Builder`, such as `field`, `query`, `operator`, and `fuzziness`.

This is a more effective way to explore the API than guessing class names. Still, cross-check with the API documentation for your exact client version when a method does not appear or has a different parameter type.

## 7. Lists and Maps in Builders

Many request properties have `List` or `Map` types. Builders provide additive setters:

- Calling a list method multiple times appends elements.
- Calling a map method with a key/value adds an entry or replaces an existing entry with the same key.
- You can pass an existing collection or individual elements.

Example adding multiple indices and sorts:

~~~java
SearchRequest request = SearchRequest.of(s -> s
    .index("products")
    .index("products-archive")
    .sort(sort -> sort.field(f -> f
        .field("price")
        .order(SortOrder.Asc)
    ))
    .sort(sort -> sort.field(f -> f
        .field("name.keyword")
        .order(SortOrder.Asc)
    ))
);
~~~

Example adding aggregations to a map:

~~~java
SearchRequest request = SearchRequest.of(s -> s
    .index("products")
    .aggregations("by_status", a -> a
        .terms(t -> t.field("status"))
    )
    .aggregations("average_price", a -> a
        .avg(avg -> avg.field("price"))
    )
);
~~~

Do not assume a subsequent setter call clears values added earlier. For lists and maps, setters are additive. If you need to replace an entire collection, create a new collection and pass that collection into the builder.

### 7.1. Non-null response collections

Scalar properties may be `null` if the server does not return them or if the property is undefined. By contrast, `List` and `Map` properties in API objects return an empty collection when there is no data, never `null`.

~~~java
List<Hit<Product>> hits = response.hits().hits();

if (hits.isEmpty()) {
    System.out.println("No results");
}

Map<String, Aggregate> aggregations = response.aggregations();
if (aggregations.isEmpty()) {
    System.out.println("No aggregations");
}
~~~

If you need to distinguish an undefined collection from a returned-but-empty collection, use `ApiTypeHelper.isDefined(...)`. In normal handling, checking `isEmpty()` is usually sufficient.

## 8. Response Types and Generic Documents

APIs returning documents typically use a generic type so the client knows which Java class to deserialize `_source` into.

~~~java
public record Product(
    String sku,
    String name,
    double price
) {}
~~~

Indexing a document:

~~~java
Product product = new Product("bk-1", "City bike", 123.0);

IndexResponse indexResponse = esClient.index(i -> i
    .index("products")
    .id(product.sku())
    .document(product)
);

System.out.println("Version: " + indexResponse.version());
~~~

Fetching a document by ID:

~~~java
GetResponse<Product> getResponse = esClient.get(g -> g
    .index("products")
    .id("bk-1"),
    Product.class
);

if (getResponse.found()) {
    Product found = getResponse.source();
    if (found != null) {
        System.out.println(found.name());
    }
}
~~~

Searching and reading hits:

~~~java
SearchResponse<Product> response = esClient.search(s -> s
    .index("products")
    .query(q -> q.match(m -> m
        .field("name")
        .query("bike")
    )),
    Product.class
);

for (Hit<Product> hit : response.hits().hits()) {
    Product source = hit.source();
    if (source != null) {
        System.out.println(source.sku() + " - " + source.name());
    }
}
~~~

The `Product.class` argument tells the client how to convert `_source` into `Product`. It does not create the mapping in Elasticsearch, nor does it prove the current mapping has all matching fields.

### 8.1. Response metadata and total hits

`SearchResponse<TDocument>` contains multiple parts: `hits`, `aggregations`, `took`, `timedOut`, shard statistics, and other metadata.

~~~java
TotalHits total = response.hits().total();

if (total != null) {
    if (total.relation() == TotalHitsRelation.Eq) {
        System.out.println("Exact total: " + total.value());
    } else {
        System.out.println("At least: " + total.value());
    }
}

System.out.println("Took: " + response.took() + " ms");
System.out.println("Timed out: " + response.timedOut());
~~~

`TotalHitsRelation.Eq` indicates an exact hit count; `Gte` indicates the value is a lower bound. If a request does not ask to count all matching results accurately, do not interpret a lower bound as an exact total.

### 8.2. Only aggregations needed, no documents

If a request only computes aggregations and does not need search hits, use `Void.class`:

~~~java
SearchResponse<Void> response = esClient.search(s -> s
    .index("products")
    .size(0)
    .aggregations("average_price", a -> a
        .avg(avg -> avg.field("price"))
    ),
    Void.class
);

Aggregate average = response.aggregations().get("average_price");
~~~

`size(0)` prevents Elasticsearch from returning document hits. `Void.class` tells the client the application does not need to deserialize `_source` into a document class.

### 8.3. When dynamic JSON data is needed

If documents do not have a fixed structure, you can use `JsonData` or a JSON tree type supported by the object mapper. For example:

~~~java
GetResponse<JsonData> response = esClient.get(g -> g
    .index("events")
    .id("evt-100"),
    JsonData.class
);

if (response.found() && response.source() != null) {
    JsonData source = response.source();
    System.out.println(source.toJson());
}
~~~

Dynamic types are more flexible but trade away part of the benefit of concrete Java types. If document structures are stable, DTOs/records are usually easier to test and refactor.

## 9. Object Mapper and Boundaries of Type Safety

The Java API Client uses `JsonpMapper` to serialize requests and deserialize responses. The default mapper in common setups uses Jackson. Application classes can integrate via constructors/getters/setters or records depending on the mapper's capabilities.

Example application class:

~~~java
public record Order(
    String orderId,
    String customerId,
    String status,
    double amount
) {}
~~~

When JSON document fields match Java properties, the mapper maps them automatically. If names differ, use the corresponding Jackson annotations or mapper configuration to define JSON names.

### 9.1. What the compiler can check

The compiler can verify:

- Whether an API method exists in the dependency version in use.
- Whether a setter receives the correct Java type.
- Whether a lambda builder operates on the correct builder type.
- Whether a generic response is compatible with the receiving variable type.
- Whether an enum or variant class exists in the client version.
- Whether imports and packages are correct.

### 9.2. What the compiler cannot check

The compiler does not connect to the cluster to verify:

- Whether an index exists.
- Whether a field name matches the mapping.
- Whether a field has type `keyword`, `text`, `date`, or `long` as expected by the query.
- Whether the user/API key has the required privileges.
- Whether the query is accepted by Elasticsearch.
- Whether an alias points to the right index.
- Whether a document satisfies the mapping, analyzer, or ingest pipeline.

For example, `.field("prcie")` still compiles because field names are passed as `String`. If the mapping only has field `price`, the request may fail on the server or return unexpected results depending on the query type. Detecting this class of errors requires checking mappings, running integration tests, and observing Elasticsearch responses.

## 10. Distinguishing Compile Errors, Build Errors, and Request Errors

Not every error occurring before a response is received is a compiler error. The Java API Client has multiple validation layers:

| Stage | Example error | How it is caught |
|---|---|---|
| Compile time | Passing a `String` to a setter expecting `Integer`; using a class absent from dependencies | `javac`, Maven/Gradle compile, IDE |
| Builder/build time | Missing a required property before creating the request | `MissingRequiredPropertyException` |
| Serialize/deserialize | JSON type mismatch or response does not fit the data model | Exceptions from the JSON mapper/deserializer |
| Server execution | Missing index, mapping/query validation failure, missing permissions | `ElasticsearchException` |
| Transport/network | DNS, TLS, timeout, connection refused, or unreachable server | `TransportException` and underlying cause |
| Async completion | Future completes exceptionally | Callback or `CompletionException` |

Understanding the right error layer prevents trying to fix cluster configuration errors by changing generic types, or trying to fix compiler errors by retrying requests.

## 11. Compiler Error Examples and Fixes

### 11.1. Passing the wrong type to a setter

The following does not compile because `size` expects an integer:

~~~java
SearchRequest request = SearchRequest.of(s -> s
    .index("products")
    .size("20")
);
~~~

Fix:

~~~java
SearchRequest request = SearchRequest.of(s -> s
    .index("products")
    .size(20)
);
~~~

The compiler catches this error even without an Elasticsearch server running.

### 11.2. Generic response mismatch

If `Product.class` is passed, the return type is `SearchResponse<Product>`. It cannot be assigned to a `SearchResponse<Order>` variable:

~~~java
// Does not compile: incompatible generic types
SearchResponse<Order> response = esClient.search(
    s -> s.index("products"),
    Product.class
);
~~~

Align the variable type or target class:

~~~java
SearchResponse<Product> response = esClient.search(
    s -> s.index("products"),
    Product.class
);
~~~

### 11.3. Using the wrong class or method for a version

If a blog snippet uses a class or setter absent from your current dependency, the IDE may report `cannot find symbol` or `method ... cannot be applied`. Check:

1. Which `elasticsearch-java` artifact is actually being compiled.
2. Whether the client version supports the API being used.
3. Whether imports point to `co.elastic.clients...`.
4. Whether older or transitive dependencies are causing conflicts.

Do not work around it by creating fake classes with the same name or casting to bypass the compiler. Select the right API version and use the actual method signatures.

## 12. Required Properties and MissingRequiredPropertyException

The Java API Client marks required and optional properties in its models. When creating an API object, if a required property is missing, the client throws `MissingRequiredPropertyException`.

Illustrative example:

~~~java
// CreateIndexRequest requires index
CreateIndexRequest request = CreateIndexRequest.of(b -> b);
~~~

This compiles because the lambda and builder types are valid, but executing `build()` detects the missing `index` and throws an exception.

Fix:

~~~java
CreateIndexRequest request = CreateIndexRequest.of(b -> b
    .index("products")
);
~~~

Required property checks are also applied when deserializing responses. If the API specification marks a response field as required but the server actually omits it, the client may throw `MissingRequiredPropertyException`. First, update to the latest client release to pick up API specification fixes. Only use the mechanism to disable required property checks as a temporary, controlled workaround once a bug is confirmed, because it forfeits the guarantee that non-nullable properties will be populated.

Do not treat `MissingRequiredPropertyException` as a network error. It indicates an object failed to satisfy the data contract expected by the client.

## 13. Checking Variants and IllegalStateException

Variant getters are declared for all variants, so the compiler permits calling the method even though the object currently holds a different variant. For example:

~~~java
Query query = Query.of(q -> q
    .match(m -> m.field("name").query("bike"))
);

// Wrong variant state: query currently holds a MatchQuery
TermQuery term = query.term();
~~~

This compiles but throws `IllegalStateException` at runtime because the active variant is not `term`.

Fix by checking first:

~~~java
if (query.isTerm()) {
    TermQuery term = query.term();
    System.out.println(term.field());
}
~~~

This shows that a type-safe API does not eliminate all runtime errors. The compiler checks method types, while the concrete variant state must be checked at runtime.

## 14. Handling Errors from Elasticsearch and Transport

The client distinguishes two main error categories:

- `ElasticsearchException`: the request reached the server, but the server rejected it or could not process it—for instance, validation errors, internal timeouts, or API errors.
- `TransportException`: the request could not reach the server—for example, network errors, unavailable servers, or underlying transport failures.

Synchronous handling example:

~~~java
try {
    SearchResponse<Product> response = esClient.search(s -> s
        .index("products")
        .query(q -> q.match(m -> m
            .field("name")
            .query("bike")
        )),
        Product.class
    );

    System.out.println("Hits: " + response.hits().hits().size());

} catch (ElasticsearchException e) {
    System.err.println("Elasticsearch rejected request");
    System.err.println(e.error().type());
    System.err.println(e.error().reason());

} catch (TransportException e) {
    System.err.println("Transport failed: " + e.getMessage());

} catch (IOException e) {
    System.err.println("I/O failed: " + e.getMessage());
}
~~~

In practice, catch order must respect the exception inheritance hierarchy of the client version in use. `TransportException` is a form of I/O error; if only generic handling is needed, you can catch `IOException`. Do not retry every `ElasticsearchException`: mapping, query validation, or permission errors typically require fixing the request or permissions. Retries are only appropriate for transient errors after evaluating idempotency and backoff policies.

### 14.1. Reading server errors

`ElasticsearchException` contains error details returned by Elasticsearch. Log:

- Error type and reason.
- HTTP status or endpoint if available.
- Related index and operation.
- Request correlation ID if the system uses tracing.
- Non-sensitive parameters needed to reproduce the error.

Do not log API keys, passwords, tokens, or entire sensitive documents.

### 14.2. Distinguishing mapping errors from deserialization errors

There are two different situations:

1. Elasticsearch rejects indexing a document because of mapping or ingest pipeline rules. The client receives `ElasticsearchException`.
2. Elasticsearch returns a response, but the JSON cannot be mapped into the target Java class. The client may throw a JSON mapper exception, such as `JsonpMappingException`.

The first case requires fixing the data/mapping or request. The second case requires checking the response structure, object mapper, property names, and Java types.

## 15. Blocking and Asynchronous Clients

The Java API Client has two client classes:

- `ElasticsearchClient`: blocking calls; methods return the response directly.
- `ElasticsearchAsyncClient`: methods return `CompletableFuture`.

Both clients can share the same transport:

~~~java
ElasticsearchClient client = new ElasticsearchClient(transport);
ElasticsearchAsyncClient asyncClient =
    new ElasticsearchAsyncClient(transport);
~~~

Async search example:

~~~java
CompletableFuture<SearchResponse<Product>> future =
    asyncClient.search(s -> s
        .index("products")
        .query(q -> q.match(m -> m
            .field("name")
            .query("bike")
        )),
        Product.class
    );

future.whenComplete((response, error) -> {
    if (error != null) {
        Throwable cause = error.getCause() != null
            ? error.getCause()
            : error;
        System.err.println("Search failed: " + cause.getMessage());
        return;
    }

    System.out.println(
        "Found " + response.hits().hits().size() + " hits"
    );
});
~~~

Do not omit the exception branch of `CompletableFuture`. If you only write a success callback without handling errors, failed requests may go unreported in the application.

### 15.1. Choosing blocking or async

| Scenario | Call style |
|---|---|
| Sequential batch jobs, simple flows | Blocking client |
| HTTP services needing to avoid blocking request-handling threads | Async client or appropriate reactive integration |
| Many independent requests needing concurrent execution | Async with bounded concurrency |
| Need strict ordering and sequential processing | Blocking or ordered async coordination |

Async does not automatically make queries faster, nor does it automatically bound concurrent requests. The application must still enforce backpressure, timeouts, and concurrency limits.

## 16. Loading Requests from JSON with withJson()

During query development, you might test JSON in the Kibana Developer Console first. Once the query works, you can load that JSON into a builder using `withJson()`.

~~~java
String queryJson = """
{
  "query": {
    "range": {
      "price": {
        "gte": 100,
        "lte": 500
      }
    }
  }
}
""";

SearchRequest request = SearchRequest.of(s -> s
    .withJson(new StringReader(queryJson))
    .index("products")
    .size(20)
);
~~~

`withJson()` invokes the deserializer of the target type, so the JSON must have the right structure and data types. It still preserves the Java API Client's typed request model; malformed JSON can throw errors during parse/build.

### 16.1. Loading partial JSON

`withJson()` is a partial deserializer. It sets only the properties present in the JSON and does not reset properties that are absent. If the same property is set multiple times, later values overwrite earlier ones.

~~~java
SearchRequest request = SearchRequest.of(s -> s
    .withJson(queryReader)
    .withJson(aggregationReader)
    .size(0)
);
~~~

The order of loading JSON matters. If two JSON payloads both specify `size`, the later one can overwrite the earlier value. Inspect JSON contents and merge order to avoid accidentally overwriting request settings.

### 16.2. When to use builders vs. withJson

| Construction approach | Best when | Benefits | Limitations |
|---|---|---|---|
| Fluent builder | Request structure is stable, code is reviewed | Compiler and IDE type support, easy refactoring | Very large queries can have many nested lambdas |
| `withJson` | Query already tested in Kibana or loaded from resources | Easy to move verified JSON into Java | Structural errors caught at deserialization; does not validate field names against mapping |
| Combining both | Partially dynamic query with fixed sections | Flexible while retaining a typed request | Must control property overwrite order |

Do not accept arbitrary raw Query DSL strings from end users and pass them straight into `withJson()`. Validate inputs, restrict allowed fields/queries, and enforce authorization at the application layer.

## 17. Object Lifecycles and Thread Safety

Objects have different lifecycles:

| Object | Characteristics | How to use |
|---|---|---|
| JSON mapper | Stateless, thread-safe, expensive to initialize | Typically created once at application startup |
| Transport | Thread-safe, holds network resources | Tied to cluster and must be closed on shutdown |
| Client | Immutable, stateless, thread-safe | Can be shared across multiple threads |
| Builder | Mutable, not thread-safe | Temporary use within a single request construction |
| Request/response | Immutable, thread-safe | Can be reused when appropriate |

Example creating a client with an endpoint and API key:

~~~java
ElasticsearchClient esClient = ElasticsearchClient.of(b -> b
    .host("https://localhost:9200")
    .apiKey(System.getenv("ES_API_KEY"))
);
~~~

This is the concise initialization pattern in current APIs. For clusters using internal CAs or requiring custom HTTP client settings, configure trust and transport according to the corresponding connection guide. Do not disable TLS verification to handle certificate errors.

Do not create and close a client for each HTTP request in the application. Create a shared client for the application lifecycle, such as a singleton bean in a Spring container. On application shutdown, close the client/transport exactly once to release connection pools and background threads.

If creating both blocking and async clients on the same transport, manage their lifecycle together. Closing a client closes the underlying transport; do not close the transport while another client is still using it.

## 18. Checking Compile Errors in a Project

When the compiler reports an error on Java API Client code, follow this order:

1. Read the method signature shown by the IDE at the setter or API method.
2. Check argument types, generic types, and lambda target types.
3. Use autocomplete to pick the right variant builder.
4. Verify imports come from `co.elastic.clients` rather than accidentally importing server classes or old REST client classes.
5. Inspect the dependency tree to confirm the actual library version.
6. Clear IDE caches if dependencies were just upgraded and the index is stale.
7. Run the compile task to confirm compiler errors rather than relying solely on red underlines in the IDE.

With Maven:

~~~bash
mvn -q -DskipTests compile
~~~

With Gradle:

~~~bash
./gradlew compileJava
~~~

These are verification commands for application projects. When working through this lesson, run them in an actual Java project with appropriate dependencies and build configuration.

### 18.1. Classifying common messages

| Message | Error layer | Action required |
|---|---|---|
| `cannot find symbol` | Compile | Check dependencies, imports, class, or method names |
| `incompatible types` | Compile | Align argument types, generic responses, and variable types |
| `method ... cannot be applied` | Compile | Check overloads and lambda/setter signatures |
| `MissingRequiredPropertyException` | Build/deserialization | Supply required property or check response/API specification |
| `IllegalStateException` from variant getter | Runtime object access | Check `is...()` or `_kind()` before calling the getter |
| `JsonpMappingException` | Deserialize | Check JSON, mapper, and DTO |
| `ElasticsearchException` | Server | Read error type/reason; fix request, mapping, or permissions |
| `TransportException` | Network | Check DNS, TLS, endpoint, timeout, and server health |
| `NoSuchMethodError` | Runtime classpath | Resolve dependency conflicts or version mismatches |

## 19. Testing Typed Requests and Responses

The compiler only checks the Java layer. To ensure requests work with the cluster, add tests at multiple levels:

- **Unit test:** verify request construction logic, index selection, filters, and parameters.
- **Serialization test:** serialize requests or deserialize sample responses to verify the mapper and DTOs.
- **Integration test:** send requests to an Elasticsearch instance with the corresponding mapping.
- **Contract test:** verify field names, data types, aliases, and response structures expected by the application.
- **Error-path test:** simulate missing index, bad mapping, missing permissions, timeouts, and unreachable server.

Do not rely on unit tests to assume cluster mappings are always right. An integration test with an index and mapping close to production catches errors the compiler cannot see.

### 19.1. Testing document types

For the `Product` DTO, create test data covering all fields and serialize/deserialize it using the exact object mapper used by the transport. If using a custom mapper, test that exact mapper; avoid testing with a Jackson configuration different from production.

### 19.2. Testing query variants

If the application builds queries conditionally, test query branches independently:

- `match` for full-text.
- `term` for exact values.
- `range` for numbers and dates.
- `bool` for combining `must`/`filter`/`should`/`must_not`.
- Specialized variants such as `nested` or `knn` if used by the application.

Inspect the generated JSON or run integration tests to verify that queries have the right semantics for the mapping.

## 20. Lab: Building a Product Search Request

### Objective

Build a request using fluent builders, use query variants, receive a generically typed response, and intentionally introduce several errors to distinguish compile-time errors from runtime errors.

### Preparation

- Java 17 or higher.
- A Java API Client compatible with the Elasticsearch server.
- A `products` index with `name` as `text`, `price` as numeric, and `status` as `keyword`.
- An account with read permission on the index.
- A `Product` DTO with properties `sku`, `name`, `price`.

### Step 1: Build child queries

~~~java
Query nameQuery = MatchQuery.of(m -> m
    .field("name")
    .query("city bike")
)._toQuery();

Query priceQuery = RangeQuery.of(r -> r
    .number(n -> n
        .field("price")
        .gte(100.0)
        .lte(500.0)
    )
)._toQuery();
~~~

### Step 2: Assemble the request

~~~java
SearchRequest request = SearchRequest.of(s -> s
    .index("products")
    .query(q -> q
        .bool(b -> b
            .must(nameQuery)
            .filter(priceQuery)
        )
    )
    .sort(sort -> sort.field(f -> f
        .field("price")
        .order(SortOrder.Asc)
    ))
    .size(20)
);
~~~

### Step 3: Call the API and read the response

~~~java
SearchResponse<Product> response =
    esClient.search(request, Product.class);

for (Hit<Product> hit : response.hits().hits()) {
    Product product = hit.source();
    if (product != null) {
        System.out.println(product.name() + ": " + product.price());
    }
}
~~~

### Step 4: Introduce intentional errors

Try each in turn:

1. Change `size(20)` to `size("20")` and observe the compiler error.
2. Pass `Order.class` while assigning the result to `SearchResponse<Product>` and observe the generic type mismatch.
3. Use field `prcie` instead of `price`; verify the code still compiles while integration tests or the server reflect an error or wrong semantics.
4. Build a request missing a required property; observe `MissingRequiredPropertyException` at build time.
5. Call a getter for the wrong variant; observe `IllegalStateException`, then fix using `is...()`.
6. Use a non-existent index to distinguish `ElasticsearchException` from compiler errors.

### Expected outcomes

- Requests are built with nested builders without manually constructing JSON.
- The IDE infers builder types and suggests valid setters.
- The compiler catches type errors and incompatible generics.
- Responses are deserialized into `Product`.
- Build, variant, server, and transport errors are identified at their proper layers.

## 21. Design Mistakes to Avoid

**Sharing builders across threads.** Builders are mutable and not thread-safe. Create a separate builder for each request.

**Reusing a builder after build().** Builders are temporary objects. Create a new builder when another request is needed.

**Calling a variant getter without checking the kind.** Check `is...()` or `_kind()` before reading a variant.

**Assuming the compiler verifies mappings.** Index and field names are usually strings. Use integration tests and inspect mappings.

**Assigning the wrong generic response type.** Pass the right document class to the API and declare the matching generic type.

**Assuming every response property is non-null.** Null-check optional scalars; collections typically return empty collections.

**Ignoring exceptions in CompletableFuture.** Always handle the exceptional completion branch.

**Catching every exception and retrying.** Mapping or permission errors will not resolve on retry. Classify errors and retry only transient failures.

**Upgrading the client without checking dependencies.** HTTP client or mapper version mismatches can cause runtime errors even when source code compiles.

**Using withJson() on untrusted input.** Dynamic JSON must be validated and constrained before sending.

## 22. Code Review Checklist for Java API Client Code

- [ ] `elasticsearch-java` dependency is on a branch compatible with the server.
- [ ] Java version meets the client's requirements.
- [ ] Client/transport is created and closed according to the application lifecycle.
- [ ] Requests are built using typed builders or lambdas.
- [ ] Builders are never reused after `build()`.
- [ ] Query/aggregation variants are chosen properly and getters check the variant kind.
- [ ] List/map setters are understood to be additive.
- [ ] Generic responses and document classes match.
- [ ] Optional scalars are null-checked; collections are checked with `isEmpty()`.
- [ ] Required properties are provided before building.
- [ ] Index/field names are verified against actual mappings.
- [ ] Server and transport exceptions are distinguished.
- [ ] Async futures include error handling.
- [ ] Serialization/deserialization tests and integration tests exist.
- [ ] The compile task succeeds against actual dependencies.

## 23. References

- [Java API Client overview](https://www.elastic.co/docs/reference/elasticsearch/clients/java) — client features, type safety, and compatibility policy.
- [Getting started](https://www.elastic.co/docs/reference/elasticsearch/clients/java/getting-started) — Java requirements, dependencies, and basic operations.
- [API conventions](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions) — request/response conventions, builders, variants, and lifecycles.
- [Building API objects](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions/building-objects) — builder objects and lambda expressions.
- [Package structure and namespace clients](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions/package-structure) — namespace clients and how to access APIs.
- [Variant types](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions/variant-types) — tagged unions, query variants, and reading variants.
- [Lists and maps](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions/lists-maps) — additive setters and non-null collections.
- [Object lifecycles and thread safety](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions/object-lifecycles) — mapper, transport, client, builder, and request lifecycles.
- [Exceptions](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions/exception-conventions) — `ElasticsearchException` and `TransportException`.
- [Missing required property](https://www.elastic.co/docs/reference/elasticsearch/clients/java/troubleshooting/missing-required-property) — required properties and handling deserialization errors.
- [Creating API objects from JSON data](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions/loading-json) — loading JSON with `withJson`.
- [Blocking and asynchronous clients](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions/blocking-async) — `ElasticsearchClient` and `ElasticsearchAsyncClient`.
- [Searching for documents](https://www.elastic.co/docs/reference/elasticsearch/clients/java/usage/searching) — `SearchRequest`, `SearchResponse`, and generic documents.

Class names, setters, and dependencies may change between major/minor versions. When the compiler reports an error, consult the Javadoc and documentation matching the exact artifact version in your project.
