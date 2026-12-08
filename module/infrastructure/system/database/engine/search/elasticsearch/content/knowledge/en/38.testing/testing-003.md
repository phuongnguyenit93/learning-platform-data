# Testing CRUD, Mapping, Pipelines, and Optimistic Concurrency

An Elasticsearch write flow can return a successful HTTP status yet still create a document with the wrong mapping, execute an ingest pipeline in the wrong order, lose concurrent updates, or fail to make results visible in search. Therefore, testing must verify the request, document state, mapping, pipeline output, and conflict-handling behavior.

This lesson builds a testing strategy for four core areas:

1. **CRUD:** create, read, overwrite, partial update, delete, and bulk handling.
2. **Mapping:** field types, dynamic mapping, strict mapping, analyzers, and invalid data errors.
3. **Ingest pipelines:** processors, processing order, error branches, simulation, and real indexing results.
4. **Optimistic concurrency control (OCC):** checking `if_seq_no`/`if_primary_term`, stale-write conflicts, and races between two writers.

The examples use the Elasticsearch REST API to illustrate server-side behavior. The final sections cover running integration tests with Testcontainers, JUnit, and Spring Data Elasticsearch. Choose an Elasticsearch server version compatible with the Java client/Spring Data version you are using.

## 1. Testing objectives and scope

A valuable test must verify the observable outcome from Elasticsearch, not merely confirm that an application method was invoked. For example, a `saveProduct()` test should confirm the document is actually stored with the right `_id` and fields; a mapping test should verify a document with an invalid type is rejected; an OCC test should prove a writer using an old token receives `409`.

| Group | What to prove | Test evidence |
| --- | --- | --- |
| CRUD | Semantics of create/index/update/delete are correct | HTTP status, `result`, `_source`, `found`, document count |
| Mapping | Elasticsearch interprets fields according to the expected schema | `GET _mapping`, valid write, invalid write |
| Pipeline | Processors run in the right order and produce the expected document | `_simulate`, index response, document read back afterward |
| OCC | Stale writer does not overwrite newer changes | `_seq_no`, `_primary_term`, `409` response |
| Bulk | Per-item failures are detected even when the request succeeds | `errors`, `items[]`, per-item status/error |
| Search visibility | Tests do not confuse real-time GET with near-real-time search | `refresh=wait_for` or explicit Refresh API |
| Isolation | Tests do not depend on another test's data or index | Dedicated index/pipeline, cleanup, deterministic fixtures |

CRUD, mapping, and pipeline tests should run against real Elasticsearch. Mocking `ElasticsearchClient` is useful for verifying how a service constructs requests or handles exceptions, but it does not simulate the server's mapping engine, ingest processors, refresh, shard routing, or OCC.

## 2. Choosing the right test layers

You do not need to start Elasticsearch for every test. Splitting tests by purpose keeps feedback fast while preserving integration evidence.

| Layer | Scope | Suitable tools | Requires real Elasticsearch? |
| --- | --- | --- | --- |
| Unit test | DTOs, mapping code, query builders, retry policies, response handling | JUnit, Mockito, AssertJ | No |
| API contract test | JSON request/response, status codes, expected errors | HTTP fixtures or test client | Not necessarily |
| Integration test | CRUD, mapping, pipeline, refresh, OCC, bulk | Testcontainers + Elasticsearch | Yes |
| Application integration | Repositories, converters, custom repositories, service wiring | `@DataElasticsearchTest` or `@SpringBootTest` + Testcontainers | Yes |
| System/acceptance test | Multi-service API flows, security, aliases, index lifecycle | Production-like integration environment | Yes |
| Performance/resilience test | Throughput, latency, bulk pressure, shards/replicas, recovery | Benchmarks and dedicated clusters | Yes, typically multi-node |

A single-node Elasticsearch container is well suited for testing document and mapping semantics. It does not prove replica behavior, shard relocation, failover, rolling upgrades, or cluster coordination; those scenarios require a separate multi-node environment.

## 3. Setting up an isolated test environment

### 3.1. Using Testcontainers

Testcontainers runs Elasticsearch from the official Docker image within the test lifecycle. Pin the image to the server version supported by the application; never use the `latest` tag because an image update can unexpectedly change test behavior.

Maven dependency for Testcontainers Elasticsearch 2.x:

```xml
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-elasticsearch</artifactId>
    <version>2.0.5</version>
    <scope>test</scope>
</dependency>
```

JUnit Jupiter requires the Testcontainers JUnit integration module from the same release train managed by the project. If the project uses the Testcontainers BOM, import the BOM and omit individual module versions to avoid version mismatches.

Example container declaration for Elasticsearch 9.x:

```java
@Testcontainers
class ProductElasticsearchIT {

static final DockerImageName ELASTICSEARCH_IMAGE = DockerImageName
    .parse("docker.elastic.co/elasticsearch/elasticsearch")
    .withTag("9.5.2");

@Container
static final ElasticsearchContainer elasticsearch =
    new ElasticsearchContainer(ELASTICSEARCH_IMAGE);
}
```

`9.5.2` is only an illustrative tag following current Testcontainers examples. Replace it with a patch version approved by your project and compatible with the client/server in dependency management. Testcontainers module 2.x uses a different package than some Testcontainers 1.x examples; verify imports for the version in use.

Starting with Elasticsearch 8, security and HTTPS are enabled by default in the official image. Tests must configure authentication and trust the container's CA, or explicitly disable security only inside an isolated test container. Never disable TLS verification in production environments to make tests pass.

### 3.2. Configuring the application connection

If using Spring Boot, provide the container's dynamic endpoint to the test context. With HTTPS, configure the client to trust the CA supplied by Testcontainers and use the credentials generated by the container. Do not hardcode passwords, fixed ports, or endpoints of a shared cluster.

With Spring Boot, `@DataElasticsearchTest` creates a test slice for `ElasticsearchTemplate`, document classes, and repositories. Boot 4.x uses the package `org.springframework.boot.data.elasticsearch.test.autoconfigure`; Boot 3.x uses `org.springframework.boot.test.autoconfigure.data.elasticsearch`. Use the annotation/imports matching your major version.

Example test slice:

```java
@DataElasticsearchTest
class ProductRepositoryIntegrationTest {

    @Autowired
    private ProductRepository repository;

    @Test
    void savesAndLoadsProduct() {
        Product product = new Product("p-100", "Wireless Mouse", "accessories");

        repository.save(product);

        assertThat(repository.findById("p-100"))
            .get()
            .extracting(Product::getName)
            .isEqualTo("Wireless Mouse");
    }
}
```

This test assumes the test endpoint is configured and the repository targets the right test index. `findById` reads the document by ID; if a test needs to prove the document is searchable via a query, verify it after a refresh as shown in section 5. Elasticsearch does not automatically roll back data after each test like some relational database test slices; you must delete indices/documents or use a dedicated index.

### 3.3. Isolating indices and pipelines

Each test suite should use a unique prefix, such as `it-products-<run-id>`. Create the index during setup and delete it during teardown. When running tests in parallel, use a distinct index name per class/test or a UUID so two tests do not delete each other's data.

Apply these principles:

- One primary shard and zero replicas are usually sufficient for single-node tests; set `number_of_replicas: 0` to avoid unrelated yellow status.
- Use explicit mappings and settings to avoid relying on leftover mappings from previous runs.
- Assign test-specific pipeline IDs; delete pipelines if created by the test.
- Do not use wildcard index deletions on a shared cluster.
- When a test fails, capture responses/logs and the index name before cleanup to aid investigation.
- Use fixed fixture data and deterministic `_id` values so tests are repeatable.

## 4. Designing fixture indices and mappings

Creating an index with an explicit mapping gives tests a stable data contract:

```http
PUT it-products
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "name": { "type": "text" },
      "category": { "type": "keyword" },
      "price": { "type": "long" },
      "active": { "type": "boolean" },
      "created_at": { "type": "date" }
    }
  }
}
```

In tests, use a dedicated index instead of production indices. `dynamic: strict` helps tests detect out-of-contract fields; if the application intentionally uses dynamic mapping, write a separate test confirming fields are inferred properly.

Verify the created mapping:

```http
GET it-products/_mapping
```

Assertions should confirm important fields have the right types. Do not check only whether the index exists, because an index can be created with the wrong mapping while simple CRUD requests still succeed.

## 5. Understanding refresh before writing assertions

GET by ID is real-time by default and can immediately see a newly written document. The Search API is near-real-time: documents appear in search only after a shard refresh.

Ways to make search tests deterministic:

| Approach | Behavior | When to use |
| --- | --- | --- |
| `refresh=wait_for` | Waits for a natural refresh to make the request's changes visible | Integration tests that write and immediately search |
| `POST /index/_refresh` | Explicitly refreshes the index's shards | Tests that need to refresh a batch or multiple operations before assertions |
| `refresh=true` | Forces an immediate refresh on the affected shards | Use only when testing specific force-refresh behavior |
| Omit `refresh` | Uses default; search may not see changes immediately | Testing production-like behavior or asynchronous tests |

Example:

```http
PUT it-products/_doc/p-100?refresh=wait_for
{
  "name": "Wireless Mouse",
  "category": "accessories",
  "price": 450000,
  "active": true,
  "created_at": "2026-11-29T09:00:00Z"
}

POST it-products/_search
{
  "query": {
    "term": {
      "category": "accessories"
    }
  }
}
```

`refresh=wait_for` waits for the next refresh instead of always forcing an immediate refresh. Avoid adding `refresh=true` to every request in a large test suite because it creates many small segments and increases indexing/search overhead. If a test uses Bulk, a single bulk request with `refresh=wait_for` waits on the shards touched by that batch.

## 6. Testing Create and Index

The two APIs have different semantics:

- `_create/{id}` creates a document only if the ID does not already exist. Writing a duplicate ID returns `409`.
- `_doc/{id}` with an index operation creates a new document or replaces the entire existing document.

### 6.1. Create inserts only once

```http
PUT it-products/_create/p-100?refresh=wait_for
{
  "name": "Wireless Mouse",
  "category": "accessories",
  "price": 450000,
  "active": true
}
```

The test should assert that the first call returns `201` with `result: created`, and the second call with the same ID returns `409` while leaving the original document intact.

### 6.2. Index replaces the entire document

```http
PUT it-products/_doc/p-100?refresh=wait_for
{
  "name": "Wireless Mouse Pro",
  "category": "accessories",
  "price": 590000,
  "active": true
}
```

After this operation, verify that `name` and `price` changed. If a previously present field is omitted from the new source, it will no longer exist in `_source`. This is an important distinction from partial updates.

## 7. Testing Read, Update, and Delete

### 7.1. Get by ID

```http
GET it-products/_doc/p-100
```

Verify `found: true`, the expected `_id`, and that `_source` contains the expected data. After deletion, GET returns `found: false`. Use GET to check document state without waiting for a refresh.

### 7.2. Partial update

```http
POST it-products/_update/p-100?refresh=wait_for
{
  "doc": {
    "price": 520000
  }
}
```

The test must verify that `price` changed while unsent fields like `name` and `category` remain intact. You can assert `result: updated`; if the update does not change any values, `_update` may return `noop` when `detect_noop` is enabled.

### 7.3. Upsert

```http
POST it-products/_update/p-200?refresh=wait_for
{
  "doc": {
    "name": "Keyboard",
    "category": "accessories",
    "price": 850000
  },
  "doc_as_upsert": true
}
```

Tests must cover both branches: if the document does not exist, it is created from `doc`; if it already exists, only the fields in `doc` are updated.

### 7.4. Delete

```http
DELETE it-products/_doc/p-100?refresh=wait_for
```

Verify the first call returns `result: deleted`, and a subsequent GET returns `found: false`. Calling delete again should verify `not_found` semantics according to the application contract. If the delete uses OCC conditions, verify that a stale token returns `409` instead of deleting a document updated by someone else.

## 8. Testing Bulk and per-item failures

The Bulk API reduces overhead when writing multiple documents, but HTTP `200` does not mean every item succeeded. The response contains an `errors` flag and an `items` array matching the order of operations.

Example batch with one valid item and one item with an invalid `price` type:

```http
POST it-products/_bulk?refresh=wait_for
Content-Type: application/x-ndjson

{ "index": { "_id": "p-201" } }
{ "name": "Monitor", "category": "display", "price": 3200000, "active": true }
{ "index": { "_id": "p-202" } }
{ "name": "Desk Lamp", "category": "lighting", "price": "unknown", "active": true }
```

Tests should verify:

1. The request response status may be `200`.
2. `errors` is `true` when an item fails.
3. Item `p-201` succeeded and can be read back.
4. Item `p-202` has a mapping/parsing error and is not treated as written.
5. The consumer/service reports errors per item rather than marking the whole batch successful solely from the HTTP status.

NDJSON must have a newline after every line, including the final line. Do not pretty-print JSON source across multiple lines inside a Bulk body. Request-builder/parser tests should verify both action/source pairs and `delete` actions that have no accompanying source line.

## 9. Testing Mapping and Dynamic Mapping

Mappings govern how Elasticsearch indexes, searches, sorts, and aggregates fields. Mapping tests must verify both the created schema and behavior when documents are written.

### 9.1. Verifying types and field behavior

With the mapping in section 4:

- `name` is `text`, suitable for full-text queries.
- `category` is `keyword`, suitable for exact matches and aggregations.
- `price` is `long`, rejecting arbitrary strings like `"unknown"`.
- `active` is `boolean`.
- `created_at` is `date`.

Call `GET it-products/_mapping` and assert each key field type. To verify analyzers, use `_analyze` or test query results with fixture data containing punctuation, mixed casing, and words requiring tokenization.

### 9.2. Testing dynamic mapping

`dynamic: true` (default) allows Elasticsearch to add new fields when indexing documents. `dynamic: false` retains new fields in `_source` without adding mappings or indexing them; `dynamic: strict` rejects documents containing undeclared fields.

Example strict mapping test:

```http
PUT it-products/_doc/p-300
{
  "name": "USB Hub",
  "category": "accessories",
  "price": 250000,
  "unexpected_field": "not-allowed"
}
```

Expect the request to fail with `strict_dynamic_mapping_exception`. Afterward, GET `p-300` must return `found: false`. This test proves the entire document is rejected when strict mapping encounters an unknown field.

### 9.3. Testing invalid data types

```http
PUT it-products/_doc/p-301
{
  "name": "USB Hub",
  "category": "accessories",
  "price": "two hundred",
  "active": true
}
```

Expect `mapper_parsing_exception` or the corresponding parse error for the `price` field. Do not simply assert that the request failed; check the error type and affected field so the test does not pass for the wrong reason.

### 9.4. Mappings cannot arbitrarily change types

Elasticsearch allows adding fields or certain mapping updates, but most existing field types cannot be changed in place once data exists. If `price` is already `long`, it cannot be changed directly to `keyword` via the Update Mapping API. Schema migration tests must create a new index with the updated mapping, reindex data, and verify alias cutover.

## 10. Testing Ingest Pipelines with the Simulate API

`_simulate` executes a pipeline against sample documents and returns the post-processor output without indexing data. This is a fast way to verify transformation logic, error branches, and processor ordering.

Create a product normalization pipeline:

```http
PUT _ingest/pipeline/it-product-normalize
{
  "description": "Normalize product fields for integration tests",
  "processors": [
    {
      "lowercase": {
        "field": "category"
      }
    },
    {
      "trim": {
        "field": "name"
      }
    },
    {
      "set": {
        "field": "pipeline_tested",
        "value": true
      }
    }
  ]
}
```

Simulate the pipeline:

```http
POST _ingest/pipeline/it-product-normalize/_simulate?verbose=true
{
  "docs": [
    {
      "_index": "it-products",
      "_id": "p-400",
      "_source": {
        "name": "  Wireless Mouse  ",
        "category": "ACCESSORIES",
        "price": 450000
      }
    }
  ]
}
```

Assertions on the response should verify that `name` was trimmed to `Wireless Mouse`, `category` became `accessories`, `pipeline_tested` is `true`, and the pipeline appears in the list of executed pipelines. With `verbose=true`, the response includes per-processor results to pinpoint which step altered data incorrectly.

The Simulate API requires `read_pipeline` when referencing a stored pipeline. It does not create documents or modify indices, so an integration test that actually indexes documents is still needed to test the pipeline together with the mapping.

## 11. Testing Pipeline Failure and `on_failure`

Pipelines need tests for valid data, invalid data, and behavior when a processor fails.

Example converting `quantity` to integer and recording errors:

```http
PUT _ingest/pipeline/it-product-quantity
{
  "processors": [
    {
      "convert": {
        "field": "quantity",
        "type": "integer"
      }
    }
  ],
  "on_failure": [
    {
      "set": {
        "field": "ingest_error",
        "value": "{{ _ingest.on_failure_message }}"
      }
    }
  ]
}
```

Simulate a document with `quantity: "not-a-number"`; verify the pipeline enters `on_failure` and populates `ingest_error` as configured. If a pipeline has no `on_failure`, tests should confirm the processor error causes ingestion to fail and the document is not written.

When testing the `on_failure` branch via real indexing into a strict mapping, declare `ingest_error` in the mapping. Otherwise, the request may fail because the mapping rejects the added error field, preventing the test from distinguishing a processor failure from a mapping failure.

Do not test a pipeline with `_simulate` alone and assume the index flow works. Verify:

- Requests specifying `?pipeline=<id>` run the intended pipeline.
- Indices with `index.default_pipeline` run the default pipeline when requests specify no other pipeline.
- `index.final_pipeline` still runs at the end per index configuration; requests cannot bypass the final pipeline by specifying `_none`.
- The mapping accepts fields produced by the pipeline.
- A `reroute` processor can change the target index; tests must verify documents arrive at the expected destination.

## 12. Testing pipelines alongside real indexing

After simulation passes, index a document through the pipeline and read it back:

```http
PUT it-products/_doc/p-401?pipeline=it-product-normalize&refresh=wait_for
{
  "name": "  Gaming Mouse  ",
  "category": "GAMING",
  "price": 990000
}

GET it-products/_doc/p-401
```

Tests should verify that the document stored in `_source` is normalized and remaining fields are preserved. If the pipeline adds `pipeline_tested` but a strict mapping has not declared that field, the request will fail; this is a useful test to prove mappings and pipelines align.

In the happy-path test, declare `pipeline_tested` in the mapping before indexing. Create an additional negative test keeping the same pipeline against a strict index lacking that field; this test must assert a mapping error. Together, the two tests separate pipeline bugs from schema bugs.

You can test default/final pipelines by creating a dedicated index with `index.default_pipeline` or `index.final_pipeline` settings, then indexing documents without passing `pipeline` in the request. Write a dedicated test for `pipeline: _none` to confirm the default pipeline is bypassed while the final pipeline still executes.

## 13. How optimistic concurrency control works

Every time a document changes, Elasticsearch assigns a sequence number coordinated by the primary shard. `_primary_term` identifies the primary shard's term. The pair `_seq_no` and `_primary_term` uniquely identifies the latest modification of a document.

When a client reads a document, it retains these two values. When writing back, the client sends `if_seq_no` and `if_primary_term`. Elasticsearch accepts the operation only if the document has not changed since that read. If the token is stale, the server returns `409 version_conflict_engine_exception`.

OCC prevents lost updates when multiple writers modify the same document concurrently. It does not automatically resolve business conflicts; the application must decide whether to re-read, merge, retry with checks, or return an error to the caller.

## 14. Testing OCC with a stale writer

Create the initial document:

```http
PUT it-products/_doc/p-500?refresh=wait_for
{
  "name": "Keyboard",
  "category": "accessories",
  "price": 850000,
  "stock": 10
}
```

Read the document and capture the token:

```http
GET it-products/_doc/p-500
```

Suppose the response returns `_seq_no: 12` and `_primary_term: 3`. These are illustrative values; tests must read the actual values from the response rather than hardcoding tokens.

Writer A updates using the captured token:

```http
POST it-products/_update/p-500?if_seq_no=12&if_primary_term=3&refresh=wait_for
{
  "doc": {
    "stock": 9
  }
}
```

Writer A succeeds and the document's sequence number advances. Writer B still holds the old token and attempts an update:

```http
POST it-products/_update/p-500?if_seq_no=12&if_primary_term=3
{
  "doc": {
    "price": 800000
  }
}
```

Expect Writer B to receive `409`. Read the document back to confirm Writer A's `stock` remains intact and `price` was not overwritten by Writer B. This test proves stale writes are rejected rather than silently overwriting newer state.

## 15. Testing two concurrent writers

A race test should set up a repeatable scenario:

1. Index an initial document.
2. Have two workers GET the document and obtain the same `_seq_no`/`_primary_term`.
3. Use a barrier/latch so both workers send conditional updates nearly simultaneously.
4. Collect the outcomes of both requests.
5. Assert that exactly one request succeeds and one receives `409`.
6. Read the final document and confirm it reflects the winning writer; do not assume in advance which writer will win.

JUnit pseudo-code:

```java
var snapshotA = getProduct("p-500");
var snapshotB = getProduct("p-500");

assertThat(snapshotA.seqNo()).isEqualTo(snapshotB.seqNo());
assertThat(snapshotA.primaryTerm()).isEqualTo(snapshotB.primaryTerm());

var start = new CountDownLatch(1);
var resultA = executor.submit(() -> {
    start.await();
    return conditionalUpdate("p-500", snapshotA, Map.of("stock", 8));
});
var resultB = executor.submit(() -> {
    start.await();
    return conditionalUpdate("p-500", snapshotB, Map.of("price", 820000));
});

start.countDown();
var outcomes = List.of(resultA.get(), resultB.get());

assertThat(outcomes).filteredOn(Result::isSuccess).hasSize(1);
assertThat(outcomes).filteredOn(Result::isConflict).hasSize(1);
```

This is a structural outline where `getProduct`, `conditionalUpdate`, and `Result` are test-suite helpers. The helper must pass the exact `if_seq_no` and `if_primary_term`, recognize HTTP `409`, and not auto-retry conflicts in this test. If the helper auto-retries, the test will no longer prove that stale writes are rejected.

### 15.1. Distinguishing OCC from `retry_on_conflict`

`retry_on_conflict` in the Update API lets Elasticsearch retry a scripted/partial update internally when a conflict occurs during execution. OCC with `if_seq_no`/`if_primary_term` is a client-enforced precondition based on the snapshot the client previously read.

These two mechanisms solve different problems. Stale-write tests must keep the old token and assert `409`; do not add automatic retries that alter the outcome. Business-retry logic tests must re-read the new state and recompute changes against invariants rather than blindly re-sending the old payload.

## 16. OCC with Delete and Bulk

OCC does not apply only to index/update; the Delete API also supports `if_seq_no` and `if_primary_term`.

Example conditional delete:

```http
DELETE it-products/_doc/p-500?if_seq_no=<latest_seq_no>&if_primary_term=<current_primary_term>
```

Replace the two placeholders with actual tokens read from GET or the most recent update response. Tests should confirm the right token deletes successfully, while an old token returns `409` and leaves the document intact. OCC is unavailable if an index is created with `index.disable_sequence_numbers: true`; test fixtures must keep sequence numbers enabled.

Bulk `index`, `create`, and `update` items can carry corresponding concurrency conditions in their metadata. Bulk responses must be inspected at the item level. A single bulk request can contain both successful items and conflicted items; never treat the request as an atomic transaction.

## 17. Testing via the Java API Client

If the application uses the Elasticsearch Java API Client, tests should invoke the same client/transport configured for production. The example below illustrates a conditional update flow; response type names may vary across client major versions, so manage dependencies via the BOM and cross-check your project version's API reference.

```java
IndexResponse created = client.index(request -> request
    .index(indexName)
    .id("p-600")
    .document(product)
);

long seqNo = created.seqNo();
long primaryTerm = created.primaryTerm();

UpdateResponse<Product> updated = client.update(request -> request
        .index(indexName)
        .id("p-600")
        .ifSeqNo(seqNo)
        .ifPrimaryTerm(primaryTerm)
        .doc(Map.of("price", 720000)),
    Product.class
);

assertThat(updated.result()).isEqualTo(Result.Updated);
```

A subsequent test can reuse the old `seqNo`/`primaryTerm` to verify the client receives an exception for status `409`. Do not compare sequence numbers against a constant; check only the returned tokens and their relative progression after each write.

With Spring Data Elasticsearch, test both `ElasticsearchRepository` and `ElasticsearchOperations` if the application uses both. Repository tests verify entity mapping and query methods; Operations tests verify custom queries, bulk operations, or index operations. If OCC is implemented directly with the Java API Client, test the adapter layer passing the tokens as well, not just manual REST API calls.

## 18. Sample test case suite for CRUD, mapping, pipeline, and OCC

| ID | Setup | Action | Expected outcome |
| --- | --- | --- | --- |
| CRUD-01 | Empty index | `_create` new ID | `201`, `created` |
| CRUD-02 | ID already exists | `_create` same ID | `409`, existing document preserved |
| CRUD-03 | ID already exists | `_doc/{id}` with new source | `updated`, source completely replaced |
| CRUD-04 | Document exists | `_update` single field | Target field changes, other fields preserved |
| CRUD-05 | Document does not exist | `_update` with `doc_as_upsert` | Document created |
| CRUD-06 | Document exists | Delete | `deleted`, GET returns `found: false` |
| CRUD-07 | One Bulk item has invalid mapping | Bulk two items | `errors: true`, valid item still persisted |
| MAP-01 | Explicit mapping | GET mapping | Field types match schema |
| MAP-02 | `dynamic: strict` | Index undeclared field | `400`, strict mapping error, no document created |
| MAP-03 | `price: long` | Write unparseable string | Mapping parse error on the right field |
| MAP-04 | Dynamic mapping enabled | Write new field | Mapping contains field per inference rules |
| PIPE-01 | Lowercase/trim pipeline | `_simulate` | Processed source matches expectation |
| PIPE-02 | Convert processor fails | `_simulate` | `on_failure` runs or error returned per contract |
| PIPE-03 | Pipeline exists | Real index via pipeline | Stored document has normalized fields |
| PIPE-04 | Default/final pipeline | Index without specifying pipeline | Intended pipelines execute per settings |
| OCC-01 | Current token held | Conditional update | Succeeds, new token issued |
| OCC-02 | Stale token held | Conditional update | `409`, newer data not overwritten |
| OCC-03 | Two writers share token | Send concurrently | One succeeds, one conflicts |
| OCC-04 | Delete with stale token | Conditional delete | `409`, document still exists |

Every test should assert the final state. Asserting only the exception or status code is insufficient if the goal is to prove data was not corrupted.

## 19. Organizing the test suite and cleanup

A suite structure can be separated by responsibility:

```text
src/test/java/
  support/
    ElasticsearchContainerConfig.java
    TestIndexManager.java
    ElasticsearchFixtures.java
  crud/
    ProductCrudIT.java
    ProductBulkIT.java
  mapping/
    ProductMappingIT.java
  pipeline/
    ProductPipelineIT.java
  concurrency/
    ProductOptimisticConcurrencyIT.java
  repository/
    ProductRepositoryIT.java
```

`TestIndexManager` should create indices/pipelines and clean up by exact name. Use `try/finally` or JUnit lifecycle hooks to delete resources even when assertions fail. Never clean up using broad wildcards like `DELETE test-*` on a shared cluster.

For tests running in parallel:

- Generate random suffixes for index/pipeline IDs.
- Do not share document IDs across test classes if they share an index.
- Do not let one test refresh or delete another test's index.
- Use a shared static container only when resources inside are isolated per test.
- When testing cluster-wide templates or aliases, use unique names and clean up afterward.

## 20. Testing Index Templates and Mapping Templates

If the application creates indices via an index template, tests must confirm the template actually applies to the expected index name. You can use the Simulate Index Template API before creating the index:

```http
POST _index_template/_simulate_index/it-products-000001
```

The response shows the resolved settings, mappings, and aliases. Afterward, create an index with that name and call `GET it-products-000001/_mapping` to verify the live configuration.

This two-layer test catches pattern, priority, or component template bugs. Testing template JSON in source control alone does not prove the template takes effect as expected when composed with other templates in the cluster.

## 21. Testing stability and boundary errors

Beyond happy paths, include tests for:

- Documents missing required fields per application validation.
- `null` fields, empty arrays, empty strings, and incorrect data types.
- Invalid dates or mismatched timestamp formats.
- Duplicate `_id`, missing routing, or mismatched routing on read/delete.
- Pipeline processor failures, missing fields, and `on_failure`.
- Closed indices, nonexistent indices, or users lacking privileges.
- Bulk partial failures, timeouts, and retries.
- Stale OCC tokens, two concurrent writers, and deletes racing with updates.
- Search before and after refresh.

Authorization error tests should use a dedicated user/API key with minimal privileges. Avoid using a superuser across the entire integration suite if production runs under a restricted service account; otherwise, tests will miss privilege configuration bugs.

## 22. Running in CI and version management

Testcontainers requires a Docker-compatible runtime in the CI environment. CI must provide access to the Docker socket or supported runtime, sufficient memory for Elasticsearch, and permission to pull images.

Guidelines:

- Pin the Elasticsearch image to the production-supported version.
- Align Java API Client major/minor versions with the project compatibility matrix.
- Run CRUD/mapping/pipeline/OCC tests on pull requests if time permits.
- Cache Docker layers/images if CI supports it to reduce pull time.
- Collect container logs on test failure; retain test reports and error responses.
- Never point CI tests at production clusters or staging clusters with shared data.
- Run compatibility matrices against supported server versions ahead of upgrades.

A single-node container suffices for most semantic tests. Tests for replicas, shard allocation, node failures, security realms, snapshot/restore, and cross-cluster operations need separate jobs with a production-like topology.

## 23. Troubleshooting failed tests

### Write succeeds in test but Search does not see the document

Check refresh behavior. GET by ID can see the document immediately because the Get API is real-time, whereas the Search API cannot see it until after a refresh. Use `refresh=wait_for` for synchronous tests or explicitly call the Refresh API after a batch.

### Mapping test fails with an unexpected error

Inspect `error.type`, `reason`, and `caused_by`. Confirm the index is using the intended mapping rather than being leftover from a prior test run or affected by an index template with a different priority. Read `GET _mapping` before digging deeper.

### Pipeline simulates cleanly but real indexing fails

Simulate does not write to a shard. Check the target mapping, default/final pipelines, aliases/reroute, ingest permissions, and processors that depend on fields supplied by the mapping or source. Run an actual index request against an isolated test index.

### Bulk returns HTTP 200 but test reports failure

Read `errors` and `items[]`. Bulk consists of independent operations; a mapping failure on one item does not roll back successful items. Assertions must inspect individual items rather than looking only at the request status.

### OCC test passes intermittently

Verify whether both workers actually read the same token before the barrier. Do not re-read the document inside the helper right before updating, as that gives each writer a different fresh token. Disable automatic retries in stale-write tests. Confirm the exception is genuinely `409` and verify the final state.

### Testcontainer starts slowly or fails readiness

Check the Docker runtime, memory, image pulls, startup logs, and health/wait strategy. Do not replace readiness checks with long fixed `Thread.sleep` calls; use bounded readiness checks and timeouts.

### Tests leave indices or pipelines behind after running

Verify that teardown executes even when assertions throw exceptions. Use unique resource names, log resource IDs in test output, and clean up by exact ID.

## 24. Completion checklist

- [ ] Elasticsearch test image is pinned to the chosen version.
- [ ] Tests use isolated indices and pipelines with safe cleanup.
- [ ] CRUD covers create, duplicate create, replace, partial update, upsert, and delete.
- [ ] Tests distinguish real-time GET from near-real-time Search.
- [ ] Mapping tests verify field types, dynamic modes, and invalid data errors.
- [ ] Pipeline tests use `_simulate` for processors and failure branches.
- [ ] Pipeline tests include at least one real index write to verify mapping/processor integration.
- [ ] Bulk tests inspect `errors` and each item response.
- [ ] OCC tests read actual tokens from responses rather than hardcoding `_seq_no`/`_primary_term`.
- [ ] Stale writes return `409` and do not overwrite newer documents.
- [ ] Race tests use two writers with the same snapshot/token and verify exactly one succeeds.
- [ ] Spring Data repositories/Operations are tested against real Elasticsearch if used by the app.
- [ ] CI captures logs on container/test failures and never touches production clusters.
- [ ] Multi-node scenarios are run separately when testing replicas or failover.

## References

- [Elastic Docs: Create a new document](https://www.elastic.co/docs/api/elasticsearch/operation/operation-create)
- [Elastic Docs: Index a document](https://www.elastic.co/docs/api/elasticsearch/operation/operation-index)
- [Elastic Docs: Update a document](https://www.elastic.co/docs/api/elasticsearch/operation/operation-update)
- [Elastic Docs: Delete a document](https://www.elastic.co/docs/api/elasticsearch/operation/operation-delete)
- [Elastic Docs: Bulk API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-bulk)
- [Elastic Docs: Mapping reference](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference)
- [Elastic Docs: Dynamic mapping](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/dynamic)
- [Elastic Docs: Simulate an ingest pipeline](https://www.elastic.co/docs/api/elasticsearch/operation/operation-ingest-simulate)
- [Elastic Docs: Simulate data ingestion](https://www.elastic.co/docs/api/elasticsearch/operation/operation-simulate-ingest)
- [Elastic Docs: Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control)
- [Elastic Docs: Refresh parameter](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/refresh-parameter)
- [Testcontainers for Java: Elasticsearch module](https://java.testcontainers.org/modules/elasticsearch/)
- [Spring Boot: Auto-configured Data Elasticsearch tests](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)

Testing CRUD, mappings, pipelines, and OCC must run against real Elasticsearch with isolated data. When tests assert the response, document state, search visibility, and conflict outcomes, they safeguard the most critical behaviors of your write and update flows.
