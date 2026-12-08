# Creating Indices, Mappings, and Aliases from a Java Application

This lesson belongs to the **Java API Client** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module teaches how to use Elasticsearch for indexing, full-text search, and document data analysis, from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search. It also covers practical shard administration, query optimization, security, backups, and Java or Spring Data Elasticsearch integration.

In a Java application, creating indices, declaring mappings, and managing aliases should be performed using the Elasticsearch Java API Client. The client provides typed APIs, builders, and request/response models corresponding to the Elasticsearch REST API. As a result, applications can manage data structures directly in startup, deployment, or migration workflows without assembling raw JSON and URLs for every request.

This lesson builds a complete workflow: connecting the Java API Client, creating an index with settings and mappings, attaching aliases on creation, adding fields, migrating mappings via a new index version, and swapping aliases atomically so the application continues using stable logical names.

## Objectives

After this lesson, you will be able to:

- Initialize and manage the lifecycle of the Elasticsearch Java API Client.
- Choose client dependencies and versions compatible with the cluster.
- Create an index in Java with shard settings, analyzers, and mappings.
- Declare `keyword`, `text`, multi-field, numeric, and `date` fields.
- Create read aliases and write aliases inside the index creation request.
- Check if an index exists and handle conflicts when multiple instances start up.
- Update mappings in a backward-compatible way.
- Use reindex and alias swaps to change field types safely.
- Verify results with the Java API Client and operate via Spring.
- Apply least privilege, manage secrets, and handle API errors.

## 1. Roles of Indices, Mappings, and Aliases

### 1.1. Index

An index is where Elasticsearch stores structured documents and their associated settings. When creating an index, an application typically specifies:

- Number of primary shards and replicas.
- Analyzers used for text analysis.
- Mappings for each field.
- Dynamic mapping rules.
- Aliases for accessing the index by logical name.
- Settings for refresh, lifecycle, or specific workloads.

An index created with an appropriate structure enables stable querying, aggregations, and storage. Creating an index arbitrarily and letting dynamic mapping decide every field can produce data types unsuitable for business requirements.

### 1.2. Mapping

A mapping describes how Elasticsearch stores and processes each field. Common types include:

| Type | Purpose | Example |
|---|---|---|
| `keyword` | Exact matching, filtering, sorting, aggregations | `product_id`, `status`, `category` |
| `text` | Tokenization for full-text search | `title`, `description` |
| `date` | Storing and querying timestamps | `created_at`, `published_at` |
| `integer`, `long` | Integer numbers | `quantity`, `view_count` |
| `float`, `double` | Floating-point numbers | `rating`, `score` |
| `scaled_float` | Decimal numbers with a scale factor | `price` |
| `boolean` | True/false values | `active` |
| `object` | Group of structured fields | `manufacturer` |
| `nested` | Array of objects preserving element-level relationships during queries | `variants`, `attributes` |

Choose mappings based on how the application queries each field. For example, a product name typically needs `text` for searching and a `keyword` multi-field for accurate sorting or aggregations.

### 1.3. Alias

An alias is a logical name pointing to one or more indices. Applications can use aliases instead of physical index names:

- A read alias for search queries.
- A write alias for document indexing operations.
- A shared alias spanning a group of time-based or versioned indices.
- An alias used to switch indices after reindexing.

Aliases free the application from knowing the current physical index name. When creating a new index version, operators can switch the alias to the new index without renaming indices or editing configuration across every service.

```mermaid
flowchart LR
    APP["Java application"] --> READ["products-read"]
    APP --> WRITE["products-write"]
    READ --> V1["products-v1"]
    WRITE --> V1
    V2["products-v2"] -.->|"alias switch"| READ
    V2 -.->|"alias switch"| WRITE
```

Aliases do not replace security permissions. Alias filters can restrict which documents are visible in searches, but an alias filter must not be used as an authorization boundary between tenants. Configure index privileges, document-level security, or appropriate authorization mechanisms.

## 2. Adding the Elasticsearch Java API Client to a Project

### 2.1. Choosing a version

The Elasticsearch Java API Client is the official typed client for Java. The Maven artifact is:

```xml
<dependency>
    <groupId>co.elastic.clients</groupId>
    <artifactId>elasticsearch-java</artifactId>
    <version>${elasticsearch.client.version}</version>
</dependency>
```

If using Jackson for JSON mapping, add the Jackson dependency matching your Spring Boot or application version:

```xml
<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
</dependency>
```

Examples in this lesson use Elasticsearch Java API Client 8.x-style APIs with the Apache low-level `RestClient` and `RestClientTransport`. When deploying, choose a client version compatible with the cluster per the official support matrix. Do not upgrade the client major version independently of cluster and transport upgrade plans.

Manage versions via a Maven property or dependency management so all modules share one version. Avoid declaring multiple differing Elasticsearch client versions in the same application.

### 2.2. Creating a client for development

Minimal example connecting to a local Elasticsearch instance without TLS enabled:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.json.jackson.JacksonJsonpMapper;
import co.elastic.clients.transport.ElasticsearchTransport;
import co.elastic.clients.transport.rest_client.RestClientTransport;
import org.apache.http.HttpHost;
import org.elasticsearch.client.RestClient;

public final class ElasticsearchClients {

    private ElasticsearchClients() {
    }

    public static void main(String[] args) throws Exception {
        RestClient restClient = RestClient.builder(
            new HttpHost("localhost", 9200, "http")
        ).build();

        ElasticsearchTransport transport =
            new RestClientTransport(
                restClient,
                new JacksonJsonpMapper()
            );

        ElasticsearchClient client =
            new ElasticsearchClient(transport);

        try {
            boolean exists = client.indices()
                .exists(request -> request.index("products-v1"))
                .value();

            System.out.println("products-v1 exists: " + exists);
        } finally {
            // Close the low-level client to release the connection pool.
            restClient.close();
        }
    }
}
```

`RestClientTransport` converts typed Java API Client requests into HTTP requests and maps JSON responses back into Java models. `JacksonJsonpMapper` uses Jackson to handle JSON.

The client and transport should be reused throughout the application lifecycle. Do not create a new `RestClient` per business request, as this multiplies connection pools and initialization overhead.

### 2.3. Production connections

In production, Elasticsearch typically uses HTTPS and authentication. Applications must:

- Trust the cluster's CA certificate or organization-managed certificate chain.
- Verify hostnames and certificates.
- Use an API key or service account suited to the workload.
- Retrieve secrets from a secret manager or protected environment variables.
- Scope account privileges strictly to the indices and APIs the service needs.
- Configure appropriate connect timeouts, socket timeouts, and retries.

Do not disable certificate validation or use a trust-all SSL context to bypass TLS errors. Do not hardcode API keys, passwords, or private keys in source code, Docker images, or committed configuration files.

How TLS and authentication are configured depends on the low-level REST transport version. Use connection examples matching your exact installed client version; the index, mapping, and alias creation sections below use `ElasticsearchClient` and remain consistent.

## 3. Organizing the Client in a Spring Application

A Spring application should instantiate the client as a singleton bean and close the low-level `RestClient` when the application context stops.

Minimal configuration example for local development:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.json.jackson.JacksonJsonpMapper;
import co.elastic.clients.transport.rest_client.RestClientTransport;
import org.apache.http.HttpHost;
import org.elasticsearch.client.RestClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ElasticsearchConfiguration {

    @Bean(destroyMethod = "close")
    RestClient elasticsearchRestClient() {
        return RestClient.builder(
            new HttpHost("localhost", 9200, "http")
        ).build();
    }

    @Bean
    ElasticsearchClient elasticsearchClient(
        RestClient elasticsearchRestClient
    ) {
        var transport = new RestClientTransport(
            elasticsearchRestClient,
            new JacksonJsonpMapper()
        );

        return new ElasticsearchClient(transport);
    }
}
```

The `RestClient` bean is closed by Spring when the context stops. Business services receive `ElasticsearchClient` via constructor injection:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import org.springframework.stereotype.Service;

@Service
public class ProductIndexService {

    private final ElasticsearchClient client;

    public ProductIndexService(ElasticsearchClient client) {
        this.client = client;
    }
}
```

Do not instantiate the client inside individual service methods. If the application uses Spring Boot's Elasticsearch starter or Spring Data Elasticsearch, check whether the framework already auto-configures a client/transport to avoid creating two unnecessary connection pools.

## 4. Creating an Index with Settings and Mappings

### 4.1. Designing a product mapping

Suppose the application manages products with the following fields:

| Field | Mapping | Reason |
|---|---|---|
| `product_id` | `keyword` | Exact identifier and exact filtering |
| `name` | `text` | Full-text search |
| `name.raw` | `keyword` | Sorting or aggregations by name |
| `category` | `keyword` | Filtering and aggregations |
| `price` | `scaled_float` | Price with two decimal places |
| `active` | `boolean` | Filtering active products |
| `created_at` | `date` | Filtering and sorting by timestamp |

The product name uses a multi-field: the primary field is `text`, and the `raw` subfield is `keyword`. A document can be searched by tokens on `name` and sorted on `name.raw`.

### 4.2. Creating an index with typed builders

Example creating the `products-v1` index with three primary shards, one replica, and an explicit mapping:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.mapping.DynamicMapping;
import co.elastic.clients.elasticsearch.indices.CreateIndexResponse;

import java.io.IOException;

public class ProductIndexCreator {

    private final ElasticsearchClient client;

    public ProductIndexCreator(ElasticsearchClient client) {
        this.client = client;
    }

    public CreateIndexResponse createProductsIndex()
        throws IOException {

        return client.indices().create(create -> create
            .index("products-v1")
            .settings(settings -> settings
                .numberOfShards("3")
                .numberOfReplicas("1")
                .refreshInterval("1s")
            )
            .mappings(mapping -> mapping
                .dynamic(DynamicMapping.Strict)
                .properties("product_id", property ->
                    property.keyword(keyword -> keyword)
                )
                .properties("name", property ->
                    property.text(text -> text
                        .analyzer("standard")
                        .fields("raw", field ->
                            field.keyword(keyword -> keyword)
                        )
                    )
                )
                .properties("category", property ->
                    property.keyword(keyword -> keyword)
                )
                .properties("price", property ->
                    property.scaledFloat(number ->
                        number.scalingFactor(100.0)
                    )
                )
                .properties("active", property ->
                    property.boolean_(booleanType -> booleanType)
                )
                .properties("created_at", property ->
                    property.date(date -> date
                        .format("strict_date_optional_time||epoch_millis")
                    )
                )
            )
        );
    }
}
```

In the example:

- `numberOfShards("3")` sets three primary shards. This is an architectural choice based on data volume and workload, not a universal default for every index.
- `numberOfReplicas("1")` creates one replica per primary shard.
- `refreshInterval("1s")` sets an illustrative refresh interval for an index needing near-real-time search.
- `DynamicMapping.Strict` rejects documents containing fields not declared in the mapping.
- `scaledFloat` stores numbers using a scaling factor; with a factor of 100, `125.50` is represented to two decimal places of precision.

For currency, explicitly define the unit and rounding rules in the domain model. Do not use `float`/`double` for financial calculations if business rules require exact decimal precision; you can store amounts in the smallest currency unit as `long` or use `scaled_float` per a tested design.

### 4.3. Why use dynamic strict?

Default dynamic mapping automatically creates fields when new documents contain previously unseen properties. This is convenient when ingesting flexible data, but can create unintended mappings.

`strict` causes Elasticsearch to reject documents with undeclared fields. This is useful for stable business schemas because errors are caught early at write time.

If you want to allow certain extension attributes, you can use an `object` field with an appropriate dynamic policy or declare dynamic templates. Choose based on your data contract instead of leaving dynamic mapping enabled indiscriminately.

### 4.4. Creating an index with aliases in one request

Aliases can be declared right when creating the index:

```java
client.indices().create(create -> create
    .index("products-v1")
    .mappings(mapping -> mapping
        .properties("product_id", p -> p.keyword(k -> k))
        .properties("name", p -> p.text(t -> t
            .fields("raw", f -> f.keyword(k -> k))
        ))
    )
    .aliases("products-read", alias -> alias
        .isWriteIndex(false)
    )
    .aliases("products-write", alias -> alias
        .isWriteIndex(true)
    )
);
```

Creating the index and aliases in the same request avoids a window where the index exists without its aliases attached. If an application uses only one alias pointing to a single index for both reads and writes, you can explicitly set `isWriteIndex(true)` to state the intent.

When an alias points to multiple indices, a write index must be designated. Without an explicit write index, write operations via the alias may be rejected because Elasticsearch does not know which index to write to.

### 4.5. Verifying the result

Use typed APIs to confirm the index exists:

```java
boolean exists = client.indices()
    .exists(request -> request.index("products-v1"))
    .value();

if (!exists) {
    throw new IllegalStateException(
        "Index products-v1 was not created"
    );
}
```

You can inspect mappings or aliases using the corresponding APIs:

```java
var mappings = client.indices()
    .getMapping(request -> request.index("products-v1"));

var aliases = client.indices()
    .getAlias(request -> request.name("products-read"));
```

Read the responses and verify fields, analyzers, settings, alias names, and the write-index flag. Do not rely solely on `acknowledged` from the create API; verify the exact structure the application expects.

## 5. Creating Indices Idempotently

Multiple instances of an application may start simultaneously. If every instance runs index creation, one instance succeeds while others may receive an index-already-exists error.

### 5.1. Checking existence before creating

A simple approach:

```java
boolean exists = client.indices()
    .exists(request -> request.index("products-v1"))
    .value();

if (!exists) {
    client.indices().create(request -> request
        .index("products-v1")
        .mappings(mapping -> mapping
            .properties("product_id", p -> p.keyword(k -> k))
            .properties("name", p -> p.text(t -> t))
        )
    );
}
```

However, checking `exists` and then calling `create` is not a transaction. Two instances can both see that the index does not exist and then both send `create`. The later instance can still receive `resource_already_exists_exception`.

Therefore, race conditions must be handled intentionally. You can have a single migration job responsible for creating indices, or catch the conflict error and re-read mappings/settings to verify the existing index matches the expected structure.

### 5.2. Do not treat create failure as proof of a valid schema

An existing index does not mean the current mapping is compatible with a new application version. When encountering `resource_already_exists_exception`:

1. Read the current mappings and settings.
2. Compare them against the desired schema.
3. Determine whether differences can be added via `putMapping` or require a new index version.
4. Never automatically delete an index containing data.
5. Clearly log the index, operation, and reason.

For production, schema migration should be a controlled deployment step rather than an unchecked side effect across every application instance.

## 6. Adding Mappings to an Existing Index

Elasticsearch allows adding new fields to an existing index mapping. For example, adding a `keyword` field `brand`:

```java
client.indices().putMapping(request -> request
    .index("products-v1")
    .properties("brand", property ->
        property.keyword(keyword -> keyword)
    )
);
```

After updating, new documents can write the `brand` field. Older documents will not automatically gain a `brand` value; if backfilling is needed, use update-by-query, reindex, or a data update workflow from the source system of record.

### 6.1. Mapping changes that cannot be modified in place

You cannot safely change the type of an existing field using `putMapping`. For instance, if `price` is currently `keyword`, it cannot be changed directly to `scaled_float` through a mapping update.

Changes that normally require creating a new index:

- Changing a field type.
- Changing the analyzer of an already indexed field.
- Changing `nested`/`object` structure in an incompatible way.
- Changing normalization of already indexed data.

In these cases, create a new index version with the desired mapping, reindex the data, verify it, and switch the alias.

### 6.2. Updating mappings does not re-analyze old documents

Adding a multi-field or new field applies only to documents indexed after the mapping change. Existing documents must be reindexed or updated appropriately so the new field has entries in the inverted index/doc values.

This is why backfilling must be planned when adding subfields used for sorting or aggregations.

## 7. Using Aliases to Decouple Applications from Physical Index Names

### 7.1. Attaching aliases after index creation

Aliases can be added using the Update Aliases API:

```java
import co.elastic.clients.elasticsearch.indices.AliasAction;

import java.util.List;

List<AliasAction> actions = List.of(
    AliasAction.of(action -> action.add(add -> add
        .index("products-v1")
        .alias("products-read")
    )),
    AliasAction.of(action -> action.add(add -> add
        .index("products-v1")
        .alias("products-write")
        .isWriteIndex(true)
    ))
);

client.indices().updateAliases(request ->
    request.actions(actions)
);
```

The update aliases operation is applied by Elasticsearch as an atomic metadata update. With multiple actions in one request, the application avoids creating aliases in separate requests and exposing intermediate states.

### 7.2. Using aliases in read and write operations

Applications can use aliases wherever an index name is expected in search and index APIs:

In the example, `product` is an application domain/DTO object and `ProductDocument` is the Java type used to deserialize `_source`.

```java
// Write through the write alias.
client.index(request -> request
    .index("products-write")
    .id("P-1001")
    .document(product)
);

// Read through the read alias.
var response = client.search(request -> request
        .index("products-read")
        .query(query -> query
            .term(term -> term
                .field("product_id")
                .value(value -> value.stringValue("P-1001"))
            )
        ),
    ProductDocument.class
);
```

Aliases let you swap physical indices without changing names in services. However, make sure the write alias has exactly one write index and that mappings across indices targeted by a read alias are compatible with the document type expected by the application.

### 7.3. Alias filters and routing

Aliases can attach a filter or routing to scope queries over a subset of documents. For example, an alias for active items can apply a `term` filter on the `active` field.

An alias filter applies only to searches via that alias. It is not a security mechanism replacing index privileges or document-level security. Users with direct index access can still query data outside the alias filter.

If using routing, ensure the application writes and reads with the same routing value. Mismatched routing can cause written documents not to appear in queries routed through the alias.

## 8. Replacing an Index via Alias Swap

This is a critical workflow when the old mapping is no longer suitable.

Suppose the application currently uses:

- Physical index: `products-v1`.
- Read alias: `products-read`.
- Write alias: `products-write`.

We need to migrate to `products-v2` with a new mapping.

### 8.1. Creating the new index version

Create the new index with tested mappings and settings. Attach aliases to the new index once data is verified, or prepare alias cutover as the final step.

```java
client.indices().create(request -> request
    .index("products-v2")
    .settings(settings -> settings
        .numberOfShards("3")
        .numberOfReplicas("1")
    )
    .mappings(mapping -> mapping
        .dynamic(DynamicMapping.Strict)
        .properties("product_id", p -> p.keyword(k -> k))
        .properties("name", p -> p.text(t -> t
            .fields("raw", f -> f.keyword(k -> k))
        ))
        .properties("price", p -> p.scaledFloat(s ->
            s.scalingFactor(100.0)
        ))
        .properties("brand", p -> p.keyword(k -> k))
    )
);
```

### 8.2. Reindexing data

Reindex copies documents from source to destination. The destination must be created beforehand with the desired mapping and settings.

Example:

```java
var reindexResponse = client.reindex(request -> request
    .source(source -> source.index("products-v1"))
    .dest(destination -> destination.index("products-v2"))
    .waitForCompletion(true)
);

System.out.println(
    "Reindexed: " + reindexResponse.created()
);
System.out.println(
    "Updated: " + reindexResponse.updated()
);
System.out.println(
    "Failures: " + reindexResponse.failures().size()
);
```

For large datasets, reindexing can run for a long time and generate search/indexing load. You can run it as an asynchronous task, monitor progress, and stage the migration. If the source continues receiving writes during reindexing, have a strategy to sync changes occurring after the start time—such as controlled dual-write, pausing writers during cutover, or a CDC/reconciliation pipeline.

Reindex does not automatically copy index settings, mappings, templates, or aliases. Create the destination with the right configuration before reindexing and inspect per-document failures in the response.

### 8.3. Verifying before swapping aliases

Minimum checks:

- Document counts and key data segments.
- Mappings and settings of the new index.
- A representative set of business queries.
- Sorting, aggregations, and analyzer behavior.
- Failed or skipped documents during reindex.
- Changes that arrived during migration.

Do not swap aliases merely because the reindex request finished. Verify the destination data satisfies business requirements.

### 8.4. Atomic alias swap

Use a single Update Aliases request to remove aliases from the old index and add them to the new index:

```java
List<AliasAction> swapActions = List.of(
    AliasAction.of(action -> action.remove(remove -> remove
        .index("products-v1")
        .alias("products-read")
    )),
    AliasAction.of(action -> action.remove(remove -> remove
        .index("products-v1")
        .alias("products-write")
    )),
    AliasAction.of(action -> action.add(add -> add
        .index("products-v2")
        .alias("products-read")
    )),
    AliasAction.of(action -> action.add(add -> add
        .index("products-v2")
        .alias("products-write")
        .isWriteIndex(true)
    ))
);

client.indices().updateAliases(request ->
    request.actions(swapActions)
);
```

All alias changes in the request are applied atomically at the cluster metadata level. Consumers using the aliases see either the old index or the new index after cutover, never a half-applied intermediate state.

After the swap, read alias metadata and run read/write smoke tests. Keep the old index for an approved rollback window; do not delete it immediately before confirming the application is stable.

## 9. Time-Based Indices and Rollover

For continuously growing data such as logs, events, or transactions, you can use versioned or time-based indices with aliases to rotate the write index.

For example, an alias `events-write` points to the current index. On rollover, Elasticsearch creates a new index and switches the write index when configured conditions are met.

The Java API Client provides the Rollover API:

```java
var rolloverResponse = client.indices().rollover(request ->
    request.alias("events-write")
        .conditions(condition -> condition
            .maxPrimaryShardSize("40gb")
            .maxAge("1d")
        )
);
```

Condition names and support depend on the Elasticsearch version. Before calling rollover, a write alias and appropriate naming/rollover configuration must be in place. You can manage lifecycles with index templates and ILM instead of implementing manual index creation logic inside every application.

For systems where multiple services write the same data type, let a single lifecycle management component handle rollover. Producers simply write through the stable alias.

## 10. Error Handling and Idempotency in Java

### 10.1. Common errors

| Error | Cause | Resolution |
|---|---|---|
| `resource_already_exists_exception` | Index already exists | Re-read mappings/settings; do not delete the index automatically |
| `mapper_parsing_exception` | Document does not match mapping | Check field types, dynamic strict mode, and data |
| `illegal_argument_exception` | Invalid settings, mapping, or alias | Read the error reason and fix the request |
| `security_exception` | Missing cluster/index privilege | Grant the minimum required permissions |
| Connection timeout | Network or cluster unresponsive | Check endpoint, TLS, pool, and timeouts |
| Version incompatibility | Client/cluster mismatch | Use a supported client version |
| `alias_missing_exception` | Alias or index does not exist | Check alias state before the operation |

### 10.2. Distinguishing retryable and non-retryable errors

Transient connection errors, timeouts, or HTTP 429 may warrant bounded retries with exponential backoff. Mapping, alias, or permission errors generally will not self-heal when resending the exact same request.

Do not infinitely retry `create` index operations when receiving `resource_already_exists_exception`. Verify the current state and decide whether to proceed or fail the migration.

### 10.3. Do not let every instance run migrations

A reliable pattern separates migration from the request lifecycle:

1. Deployment pipelines run a migration job with index administration privileges.
2. The migration job checks the schema version and applies changes.
3. Runtime applications only use read/write privileges through aliases.
4. After migration, smoke tests verify mappings and aliases.
5. If migration fails, the pipeline halts deployment and preserves the current state.

This reduces race conditions between instances and limits index administration privileges inside runtime applications.

## 11. Inspecting Mappings, Settings, and Aliases via API

Equivalent REST APIs help cross-check Java requests against cluster state.

Check mappings:

```http
GET /products-v1/_mapping
```

Check settings:

```http
GET /products-v1/_settings
```

Check aliases:

```http
GET /_alias/products-read
GET /_alias/products-write
```

Check shards and health:

```http
GET /_cat/indices/products-*?v
GET /_cat/shards/products-*?v
GET /_cluster/health/products-v1
```

Compare these responses with the declared Java configuration. If an index is yellow, check replica allocation and node count. If the mapping is wrong, determine whether fields can be added or a new index version is required.

## 12. Hands-On Lab

Build a Java service that manages indices for a product catalog.

### Sample data

Product document:

```json
{
  "product_id": "P-1001",
  "name": "Mechanical Keyboard",
  "category": "accessories",
  "price": 1250000,
  "active": true,
  "created_at": "2026-11-29T10:30:00Z"
}
```

### Tasks

1. Add the Elasticsearch Java API Client dependency to the project.
2. Create a singleton `ElasticsearchClient` and configure closing the transport on application shutdown.
3. Create index `products-v1` with mappings for `product_id`, `name`, `category`, `price`, `active`, and `created_at`.
4. Create read alias `products-read` and write alias `products-write` inside the create request.
5. Use the Java API Client to index a document via the write alias.
6. Query the document via the read alias.
7. Add the `brand` field using `putMapping`.
8. Verify mappings and aliases after each change.
9. Create `products-v2` with a mapping change that cannot be updated in place.
10. Reindex data and inspect failures, document counts, and queries.
11. Swap aliases in a single Update Aliases request.
12. Run read/write smoke tests via the aliases and record the results.

### Discussion questions

- Why should applications use aliases instead of physical index names?
- When can `putMapping` be used, and when must a new index be created?
- Why is creating an index and attaching aliases in the same request beneficial?
- If two instances start simultaneously and create an index, how should the race condition be handled?
- What does the alias `isWriteIndex` flag mean when an alias points to multiple indices?
- Why does reindex not automatically copy mappings and settings?
- What happens if the source continues receiving writes during reindex?
- Why should the old index be retained after an alias swap?
- Can an alias filter replace index privileges or document-level security?
- Why should a migration job have broader permissions than the runtime application?

## 13. Production Checklist

- [ ] Selected a Java API Client version compatible with the Elasticsearch cluster.
- [ ] Managed dependency versions centrally.
- [ ] Used a singleton client/transport for the application lifecycle.
- [ ] Configured HTTPS, CA trust, and secure authentication.
- [ ] Stored secrets outside source code.
- [ ] Sized primary shards, replicas, and refresh settings for the workload.
- [ ] Declared mappings for key business fields.
- [ ] Chose an appropriate dynamic mapping policy.
- [ ] Checked multi-fields for text fields requiring sorting or aggregations.
- [ ] Created read/write aliases with a clear write index.
- [ ] Checked index existence and handled race conditions on creation.
- [ ] Distinguished additive mapping updates from changes requiring reindexing.
- [ ] Created the destination index before reindexing.
- [ ] Planned how to sync changes arriving during migration.
- [ ] Swapped aliases in a single atomic request.
- [ ] Verified mappings, settings, aliases, and queries after cutover.
- [ ] Established a rollback plan and retention period for the old index.
- [ ] Separated and scoped permissions for runtime applications and migration jobs.

Creating indices, mappings, and aliases from the Java API Client allows data structures to be managed in code and validated in deployment pipelines. Define mappings clearly, create aliases alongside indices when appropriate, and use alias swaps to transition index versions safely. For incompatible changes, create a new index, reindex, verify, and only then switch traffic; never alter existing field types or delete old indices without a rollback plan.
