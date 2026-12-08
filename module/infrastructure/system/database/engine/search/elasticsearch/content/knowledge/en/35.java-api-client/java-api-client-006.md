# CRUD, Optimistic Concurrency, and Handling ElasticsearchException

## 1. Objectives and Scope

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, Java applications frequently need to create, read, update, and delete documents in Elasticsearch. These operations appear straightforward, yet when multiple requests modify the same document concurrently, when an application retries after a timeout, or when the cluster returns an error, data can be overwritten, duplicated, or lose another user's changes.

Elasticsearch provides the official Java API Client in the `co.elastic.clients.elasticsearch` package. The client offers typed APIs for requests/responses, supports JSON mapping to Java classes, and provides both synchronous and asynchronous APIs. This lesson focuses on CRUD, optimistic concurrency control (OCC) using `seq_no`/`primary_term`, and exception classification.

After this lesson, learners will be able to:

1. Configure the Elasticsearch Java API Client and manage connection lifecycles.
2. Map documents between Java records/classes and JSON in Elasticsearch.
3. Distinguish `index`, `create`, `get`, `update`, and `delete`.
4. Read CRUD responses, including `result`, `_version`, `_seq_no`, `_primary_term`, and shard statistics.
5. Perform conditional updates using `if_seq_no` and `if_primary_term`.
6. Identify HTTP 409 version conflicts and handle them per business rules.
7. Distinguish `ElasticsearchException`, `TransportException`, and I/O/serialization errors.
8. Design bounded retries with backoff that respect operation idempotency.
9. Inspect per-item errors in the Bulk API.
10. Build testable and production-stable Java repositories/services.

## 2. Java API Client in Application Architecture

### 2.1. Three main components

The Java API Client consists of three parts:

- **API client**: classes such as `ElasticsearchClient` providing typed methods for Elasticsearch APIs.
- **JSON mapper**: converts Java objects to JSON and back. Default configurations currently use Jackson 2.
- **Transport**: handles HTTP, manages connections, and transmits requests/responses. Java API Client 9.x uses the REST 5 client as its default transport.

Typical call flow:

```mermaid
flowchart LR
    A["Application service"] --> B["Repository"]
    B --> C["ElasticsearchClient"]
    C --> D["JSON mapper"]
    C --> E["HTTP transport"]
    E --> F["Elasticsearch REST API"]
    F --> G["Primary shard"]
    G --> H["Replica shards"]
    F --> E
    E --> C
    C --> B
    B --> A
```

The application works with Java types and client builders; the transport handles HTTP communication. This spares application code from manually constructing URLs, serializing JSON, or parsing responses.

### 2.2. Choosing the right client and version

The Java API Client is the current official client for Java applications. Do not confuse it with:

- The old **Transport Client**: removed from modern Elasticsearch versions.
- The **Java High Level REST Client**: previous-generation client, deprecated in 7.x and not an option for new code.
- **Elasticsearch server internal Java APIs**: internal server classes that external applications must not depend on.

At the time of writing, the official installation page illustrates Java API Client `9.5.0` and requires Java 17 or higher. Choose a client matching the major version compatible with your cluster; 9.x clients are for 9.x servers, and 8.x clients follow the supported 8.x server branch. Clients are forward-compatible within the same major version per Elastic policy, but new server features are only understood when the client version includes the corresponding APIs.

### 2.3. Installing the dependency

Maven example:

```xml
<dependency>
    <groupId>co.elastic.clients</groupId>
    <artifactId>elasticsearch-java</artifactId>
    <version>9.5.0</version>
</dependency>
```

Gradle example:

```groovy
dependencies {
    implementation 'co.elastic.clients:elasticsearch-java:9.5.0'
}
```

If the cluster is running 8.x, replace the dependency with the corresponding supported 8.x Java API Client version. Do not force an application to use the 9.x client just because it is the latest example.

## 3. Connecting and Managing Client Lifecycle

### 3.1. Connecting with an API key

For Elastic Cloud or endpoints with an issued API key:

```java
String endpoint = System.getenv("ES_URL");
String apiKey = System.getenv("ES_API_KEY");

if (endpoint == null || endpoint.isBlank()
        || apiKey == null || apiKey.isBlank()) {
    throw new IllegalStateException("Missing Elasticsearch connection settings");
}

ElasticsearchClient client = ElasticsearchClient.of(builder -> builder
    .host(endpoint)
    .apiKey(apiKey)
);
```

`ES_URL` is the HTTPS endpoint of the deployment; `ES_API_KEY` is fetched from a secret manager or environment variable. Do not hardcode API keys, passwords, or certificate private keys in source code, config files committed to Git, or logs.

### 3.2. Connecting to self-managed clusters with a CA fingerprint

With security enabled on a self-managed cluster, authentication and TLS certificate verification are required. You can create an `SSLContext` from the HTTP CA fingerprint:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.transport.TransportUtils;
import javax.net.ssl.SSLContext;

String endpoint = System.getenv("ES_URL"); // e.g. https://localhost:9200
String username = System.getenv("ES_USERNAME");
String password = System.getenv("ES_PASSWORD");
String fingerprint = System.getenv("ES_CA_FINGERPRINT");

SSLContext sslContext =
    TransportUtils.sslContextFromCaFingerprint(fingerprint);

ElasticsearchClient client = ElasticsearchClient.of(builder -> builder
    .host(endpoint)
    .usernameAndPassword(username, password)
    .sslContext(sslContext)
);
```

You can use `TransportUtils.sslContextFromHttpCaCrt(...)` if the application has the `http_ca.crt` file. Do not use `insecureSSLContext()` in production because it accepts untrusted certificates and introduces man-in-the-middle risk.

### 3.3. Closing the client properly

The client holds the transport and connection pool. Do not create a new client for every request or repository call. In server applications, create the client once in the application lifecycle, share it across services/repositories, and close it when the application shuts down. In small programs or labs, you can use try-with-resources:

```java
try (ElasticsearchClient client = ElasticsearchClient.of(builder -> builder
        .host(endpoint)
        .apiKey(apiKey))) {
    // Perform CRUD operations.
}
```

Closing the client closes the transport and underlying network connections. If using dependency injection, register the client as a bean with an explicit lifecycle and configure destroy/close when the context stops.

## 4. Document Models and Mappings

### 4.1. Java records representing documents

Example product:

```java
public record Product(
    String sku,
    String name,
    double price,
    String status
) {}

public record ProductStatusPatch(String status) {}
```

`Product` is the full document; `ProductStatusPatch` is a partial payload used during updates. The Java API Client uses the JSON mapper to serialize/deserialize these objects. Records fit Java 17+, but Java classes must match the actual mappings and field names in the index.

Place each public record in a Java file of the same name, or declare them as nested records inside a class if grouping examples into one file.

### 4.2. Mappings must match data types

Example mapping for the `products` index:

```http
PUT /products
{
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword"
          }
        }
      },
      "price": {
        "type": "scaled_float",
        "scaling_factor": 100
      },
      "status": {
        "type": "keyword"
      }
    }
  }
}
```

Mappings should be created before indexing production data, typically via index templates or migrations. Dynamic mapping is convenient for labs, but it can infer wrong field types if the first document sends improperly formatted values. If a Java record renames fields or changes types, evaluate corresponding mapping/data migrations.

### 4.3. IDs and routing

Document IDs can be supplied by the application, such as an SKU, or generated by Elasticsearch. The ID identifies a document within an index; if the same ID is indexed again, the default `index` operation replaces the document content.

If the mapping uses custom routing, every read, update, and delete operation must pass the same routing value used when writing. Missing routing can cause `GET` not to find the document or `DELETE`/`UPDATE` to fail if `_routing` is set to `required`.

## 5. CRUD with ElasticsearchClient

### 5.1. Creating an index

In a lab, you can create an index via the client:

```java
client.indices().create(create -> create
    .index("products-java-lab")
);
```

In real environments, create indices via templates/migrations with approved mappings and settings. The create command fails if an index with the same name already exists; do not catch and ignore the error without verifying that the existing mapping is correct.

### 5.2. Create: create only if ID does not exist

`opType(OpType.Create)` guarantees the operation succeeds only if the document ID does not yet exist:

```java
import co.elastic.clients.elasticsearch._types.OpType;
import co.elastic.clients.elasticsearch.core.IndexResponse;

Product product = new Product(
    "bk-100",
    "City Bike",
    123.0,
    "draft"
);

IndexResponse response = client.index(index -> index
    .index("products")
    .id(product.sku())
    .opType(OpType.Create)
    .document(product)
);

System.out.println("id = " + response.id());
System.out.println("result = " + response.result());
System.out.println("seq_no = " + response.seqNo());
System.out.println("primary_term = " + response.primaryTerm());
```

If the ID already exists, the server returns a `409` version conflict. This is expected behavior for create-only, not an error to retry unconditionally. You can use deterministic IDs to prevent duplicates when an application resends an event; when receiving a conflict after a timeout, read the existing document to verify whether the previous request already succeeded.

### 5.3. Index: create or replace the entire document

If `opType(Create)` is omitted, the `index` operation defaults to creating the document if absent or replacing the entire `_source` of a document with the same ID:

```java
IndexResponse response = client.index(index -> index
    .index("products")
    .id(product.sku())
    .document(product)
);

System.out.println("version = " + response.version());
System.out.println("result = " + response.result());
```

Do not use `index` to send an object containing only a few fields intending to patch. Fields omitted from that object will disappear from the document because `index` replaces the entire source.

### 5.4. Get: read a document by ID

```java
import co.elastic.clients.elasticsearch.core.GetResponse;

GetResponse<Product> response = client.get(request -> request
    .index("products")
    .id("bk-100"),
    Product.class
);

if (response.found()) {
    Product product = response.source();
    System.out.println(product);
    System.out.println("seq_no = " + response.seqNo());
    System.out.println("primary_term = " + response.primaryTerm());
} else {
    System.out.println("Product does not exist");
}
```

`GET` by ID is real-time by default and does not depend on the refresh cycle like the Search API. Therefore, a newly indexed document can be read with `GET` even before it appears in search results. When `found()` is `false`, the document does not exist in the target index; a missing index or unauthorized request still throws an exception.

### 5.5. Update: partially update a document

The Update API accepts a partial document via `doc(...)` or a script. For example, changing only the status:

```java
import co.elastic.clients.elasticsearch.core.UpdateResponse;

UpdateResponse<Product> response = client.update(update -> update
    .index("products")
    .id("bk-100")
    .doc(new ProductStatusPatch("published")),
    Product.class
);

System.out.println("result = " + response.result());
System.out.println("version = " + response.version());
```

The Update API requires `_source` to be enabled. Elasticsearch reads the document on the shard, applies the partial document or script, and reindexes the result. This avoids a round-trip between the application and server, though the document still gets rewritten in Lucene.

Common results:

- `updated`: source changed.
- `noop`: no changes needed to be written, if `detect_noop` is enabled.
- `created`: a new document was created via upsert.
- `not_found`: the script/update operation did not find the document as configured.

### 5.6. Upsert

When you want to create the document if it does not exist and patch it if it does, use `docAsUpsert(true)`:

```java
Product newProduct = new Product(
    "bk-200",
    "Touring Bike",
    899.0,
    "draft"
);

UpdateResponse<Product> response = client.update(update -> update
    .index("products")
    .id(newProduct.sku())
    .doc(newProduct)
    .docAsUpsert(true),
    Product.class
);
```

`docAsUpsert` uses the `doc` content as the full document when the ID does not yet exist. If the ID exists, `doc` is merged into the current source. Do not confuse upsert with create-only: upsert allows updating existing documents.

### 5.7. Delete

```java
import co.elastic.clients.elasticsearch.core.DeleteResponse;

DeleteResponse response = client.delete(delete -> delete
    .index("products")
    .id("bk-100")
);

System.out.println("result = " + response.result());
```

Deleting a document does not mean deleting an index. Deleting a non-existent document normally returns `not_found`; deleting from a non-existent index is a different error. Do not send the Delete API directly to a data stream: locate the backing index containing the document if you must delete a document inside a data stream.

### 5.8. Refresh and data visibility

Write APIs do not force a refresh after each operation by default. `GET` by ID is real-time, whereas Search sees documents only after a refresh. There are three common options:

| Refresh option | Behavior | When to use |
| --- | --- | --- |
| `false` (default) | Does not request a refresh | High throughput; normal search visibility delay is acceptable. |
| `wait_for` | Waits for the next refresh to make changes visible to search | Requests needing confirmation that the document is immediately searchable after writing. |
| `true` | Forces a refresh of the affected shards | Use only when truly necessary; can impact performance. |

Avoid setting immediate refresh on every write in an ingestion pipeline. If an application needs to read back immediately, consider `GET` by ID instead of forcing a refresh on entire shards.

## 6. Optimistic Concurrency Control

### 6.1. The lost update problem

Suppose two requests concurrently read a product priced at 100:

1. Request A reads price 100.
2. Request B reads price 100.
3. A changes the price to 120 and writes successfully.
4. B changes the status and sends back the old full document with price 100.

Without concurrency control, B overwrites A's price change. This is a lost update.

Optimistic concurrency control allows an application to write only if the document has not changed since the read the application is basing its update on. Elasticsearch does not lock the document while the application processes; instead, it checks a version token at write time.

### 6.2. Sequence number and primary term

Every document-modifying operation is assigned a sequence number by the primary shard. `seq_no` increases with the shard's operation history. `primary_term` increments whenever a primary shard is re-elected, distinguishing primary history before and after failover.

The pair `(seq_no, primary_term)` uniquely identifies the last modification of a document. The `GET` response returns both values. When sending index/update/delete, the application can pass that pair back via `if_seq_no` and `if_primary_term`. The server executes the write only if the current pair still matches.

```mermaid
sequenceDiagram
    participant A as Client A
    participant ES as Elasticsearch
    participant B as Client B
    A->>ES: GET document (seq=10, term=3)
    B->>ES: GET document (seq=10, term=3)
    A->>ES: UPDATE if_seq_no=10, if_primary_term=3
    ES-->>A: 200 updated (seq=11, term=3)
    B->>ES: UPDATE if_seq_no=10, if_primary_term=3
    ES-->>B: 409 version conflict
    B->>ES: GET latest document
    ES-->>B: seq=11, term=3
    B->>ES: Merge business change and retry with latest token
    ES-->>B: 200 updated (seq=12, term=3)
```

OCC relies on sequence numbers. If an index has disabled sequence numbers via `index.disable_sequence_numbers`, `if_seq_no` and `if_primary_term` will be rejected.

### 6.3. Reading tokens and conditional updates

Example of a service reading a document, retaining the token, and updating:

```java
GetResponse<Product> current = client.get(get -> get
    .index("products")
    .id("bk-100"),
    Product.class
);

if (!current.found()) {
    throw new IllegalStateException("Product not found");
}

UpdateResponse<Product> updated = client.update(update -> update
    .index("products")
    .id("bk-100")
    .doc(new ProductStatusPatch("published"))
    .ifSeqNo(current.seqNo())
    .ifPrimaryTerm(current.primaryTerm()),
    Product.class
);
```

If another client modifies the document after `GET` and before `UPDATE`, this request fails with HTTP 409. The application avoids overwriting the other client's change.

### 6.4. OCC for index and delete

OCC is not limited to the Update API. Full-replacement `index` and the Delete API also support the token pair:

```java
// Choose one of the two operations per business flow; do not run both with the same token.
IndexResponse replaced = client.index(index -> index
    .index("products")
    .id("bk-100")
    .document(replacement)
    .ifSeqNo(current.seqNo())
    .ifPrimaryTerm(current.primaryTerm())
);

DeleteResponse deleted = client.delete(delete -> delete
    .index("products")
    .id("bk-100")
    .ifSeqNo(current.seqNo())
    .ifPrimaryTerm(current.primaryTerm())
);
```

Use only one of these operations in a given processing flow. The code illustrates how to attach tokens; once a token is used for a successful write, the old token is no longer valid for subsequent writes.

### 6.5. Handling version conflicts properly

When the server returns `409`, the document has changed or the version condition no longer holds. How to handle it depends on business rules:

1. Re-read the latest document.
2. Compare the new changes against the current user/request intent.
3. Merge non-conflicting changes if possible.
4. Recompute derived values from the new state.
5. Submit a new write with the newly read `seq_no`/`primary_term`.
6. Limit the number of attempts and return a conflict to the caller if still unmergeable.

Do not resend the old request with the same token; it will keep conflicting. Likewise, do not automatically re-read and overwrite if business rules require user confirmation when data has changed.

### 6.6. How `retry_on_conflict` differs from application-layer OCC

The Update API provides a `retry_on_conflict` option. It tells Elasticsearch to internally retry the update if a conflict occurs between reading the document and writing the result within the same update operation. This is a server-side retry mechanism.

`retry_on_conflict` does not solve lost updates in the application when a client read an old snapshot, ran business calculations outside Elasticsearch, and sent an update afterward. In that case, use `if_seq_no` and `if_primary_term`, then handle 409 by re-reading and reconciling changes.

### 6.7. OCC vs. external versioning

These two approaches solve different problems:

| Mechanism | Who issues the token? | Use case |
| --- | --- | --- |
| `if_seq_no` + `if_primary_term` | Elasticsearch | Write only if the document has not changed since the last read. |
| External versioning | Source system | Accept writes according to monotonically increasing versions issued by a database/event source. |

If syncing from a source system with monotonic versions, external versioning may fit. Do not use arbitrary timestamps as external versions, and do not mix both mechanisms without defining a single source of truth.

## 7. Handling ElasticsearchException and Transport Errors

### 7.1. Two primary exception groups

The Java API Client distinguishes:

- `ElasticsearchException`: the request reached Elasticsearch, but the server rejected or could not process it. The exception carries the status code and error response returned by the server.
- `TransportException`: the request could not complete at the transport layer—for example, inability to connect to a node, network timeout, or HTTP transport error. It is an `IOException` and may hold the underlying HTTP cause/response.

Synchronous APIs typically declare `IOException` and `ElasticsearchException`. Since `TransportException` extends `IOException`, catch it before `IOException` if you want to classify it separately.

### 7.2. Reading the error response

`ElasticsearchException` provides:

- `status()`: HTTP status returned by Elasticsearch.
- `error().type()`: Elasticsearch error type.
- `error().reason()`: description of the cause.
- `endpointId()`: API endpoint that failed.
- `response()`: full error response.

Example:

```java
try {
    client.update(update -> update
        .index("products")
        .id("bk-100")
        .doc(new ProductStatusPatch("published")),
        Product.class
    );
} catch (ElasticsearchException e) {
    int status = e.status();
    String type = e.error().type();
    String reason = e.error().reason();

    System.err.println("endpoint = " + e.endpointId());
    System.err.println("status = " + status);
    System.err.println("type = " + type);
    System.err.println("reason = " + reason);
    throw e;
} catch (IOException e) {
    // TransportException also enters this IOException branch.
    throw new IllegalStateException("I/O failure calling Elasticsearch", e);
}
```

In production code, catch `TransportException` before `IOException` to record network/transport errors separately:

```java
try {
    // Call Elasticsearch API.
} catch (ElasticsearchException e) {
    log.error(
        "Elasticsearch rejected request: endpoint={}, status={}, type={}, reason={}",
        e.endpointId(),
        e.status(),
        e.error().type(),
        e.error().reason(),
        e
    );
    throw e;
} catch (TransportException e) {
    log.error(
        "Elasticsearch transport failure: endpoint={}, cause={}",
        e.endpointId(),
        e.getCause(),
        e
    );
    throw e;
} catch (IOException e) {
    log.error("I/O error while calling Elasticsearch", e);
    throw e;
}
```

Do not log API keys, passwords, requests containing PII, or full `_source` on errors. If storing requests/responses for investigation, redact secrets and personal data first.

### 7.3. Classifying common status codes

| Status | Common cause | Resolution |
| --- | --- | --- |
| 400 | Malformed JSON/query/mapping, incompatible field type, or request validation error | Fix the request/data; do not retry the same payload. |
| 401 | Missing or invalid authentication | Check API key/token, expiration, and credential source. |
| 403 | Principal lacks required index/cluster privileges | Grant least-privilege access for the exact indices and operations. |
| 404 | Index/alias does not exist or endpoint/resource not found | Check target; `GET` on a missing document typically returns `found=false`. |
| 409 | Version conflict, duplicate ID on create, or conflicting state | Re-read/reconcile; do not blindly retry with the same token. |
| 429 | Overloaded or rejected by resource limits | Backoff, reduce concurrency/batch size, and monitor the cluster. |
| 5xx | Server error, timeout, or transient cluster state | Log correlation context, inspect cluster, and retry conditionally. |

Status code is only part of diagnosis. Inspect `error.type`, `reason`, `endpointId`, `cause`, and server-side logs when needed.

### 7.4. Distinguishing non-existent documents from request errors

Not every "not found" case is an exception:

- `GET` document can return `found=false`.
- `DELETE` document can return `result=not_found`.
- `GET` on a non-existent index/resource can throw `ElasticsearchException` with 404.
- `UPDATE` on a non-existent document normally errors unless upsert is configured.

Services should translate each outcome into clear business behavior—such as returning `Optional.empty()`, an application `NotFoundException`, or an idempotent delete result.

### 7.5. Serialization/deserialization errors

If a Java object fails to serialize or a response cannot be mapped into a Java class, the error can occur in the JSON mapper before or after the server processes the request. Check field types, constructors/records, custom serializers, unknown fields, and the exception cause. This is a client-side mapping error; do not assume it is a server `ElasticsearchException`.

## 8. Retries, Idempotency, and Partial Failure Handling

### 8.1. When is it safe to retry?

Retries fit transient failures such as certain connection errors, timeouts, 429, or 5xx, provided the operation is safe to resend. Use exponential backoff with jitter, bounded attempt counts, and a total wait cap.

| Operation | Conditional retry | What to watch out for |
| --- | --- | --- |
| `GET` | Usually safe | May read a newer state on retry. |
| Create with stable ID | Can prevent duplicates | If the first response was lost after the server created the document, retry may return 409; `GET` to verify. |
| Full-replacement `index` with stable ID | Repeatable if payload is identical and independent of old state | Could overwrite newer changes; use OCC if based on an earlier read snapshot. |
| Partial update setting fixed values | May be idempotent depending on payload | Scripts incrementing counters or appending arrays are not automatically idempotent. |
| Delete with fixed ID | Usually business-idempotent | Consider OCC if you must avoid deleting a document modified after reading. |
| Update with OCC | Do not retry with same token | Re-read and recompute changes with the fresh token. |

### 8.2. Do not blindly retry after timeouts

A timeout can occur after the server already wrote successfully but before the client received the response. Therefore, the application cannot infer "the server did not execute it" merely because the client received no result.

To handle this:

- Use stable IDs for events/documents wherever possible.
- For create-only, handle 409 after a retry by reading the document and verifying content/operation ID.
- For cumulative updates, use an event ID/idempotency key or design conditional scripts to avoid double-application.
- For updates based on read data, use OCC.
- Log an operation ID/correlation ID to investigate whether the request executed.

### 8.3. Transport-level retries

The Java API Client has `RetryConfig` at the transport layer. Explicitly configure which exceptions/statuses are retried and how many backoff attempts are allowed. Do not enable retries for all errors and all requests; transport retries in `TransportOptions` are currently disabled by default unless specified.

If the transport retries a request, ensure the request is safe to repeat. With random IDs on create, scripted increments, or operations with side effects, retries can create duplicates or apply updates multiple times.

### 8.4. Bulk API can return per-item errors

A bulk request can return an HTTP success while individual items fail. After calling the Bulk API, inspect `errors()` and every item in the response; do not check only that the method did not throw an exception.

Errors like mapping errors, version conflicts, or missing privileges can appear on only a subset of items. Retry only failed items that are safe to retry; retain IDs, actions, and error causes so you do not blindly resend the entire batch.

## 9. Access Permissions and Operational Considerations

### 9.1. Index privileges

With security enabled, CRUD operations require appropriate privileges on the index or alias:

| Operation | Typical privilege required |
| --- | --- |
| Index/Create | `index` or `write` |
| Get | `read` |
| Update | `index` or `write` |
| Delete | `delete` or appropriate write privilege per API |

Do not grant `superuser` to application service accounts. Create workload-specific API keys, restricting index patterns and operations to what is strictly necessary.

### 9.2. Custom routing

If a document is written with `routing("tenant-42")`, the same routing must be passed for `get`/`update`/`delete`. Routing determines which shard holds the document. Using the wrong routing can cause the application to report a document missing even though it exists on another shard.

### 9.3. Data streams

Data streams are designed for append-oriented indexing. Indexing documents into a data stream must obey create-only semantics and the stream's timestamp/mapping rules. You cannot invoke the Delete API directly on a data stream name to delete a document; locate the backing index holding the document and follow the data stream's lifecycle/retention policies.

### 9.4. Refresh and search visibility

`GET` by ID and Search have different semantics. `GET` is real-time by default; Search sees writes only after a refresh. If testing CRUD by indexing and immediately searching, empty results may be due to refresh timing rather than an indexing failure. In integration tests, use `refresh=wait_for` when verifying search visibility, or `GET` by ID to verify writes directly.

## 10. Lab: CRUD and Optimistic Concurrency with Java API Client

The lab uses a dedicated index `products-java-lab-006`. Run it on a test cluster, never on production indices.

### Step 1 — Create index and mapping

In Kibana Dev Tools:

```http
PUT /products-java-lab-006
{
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword"
          }
        }
      },
      "price": {
        "type": "scaled_float",
        "scaling_factor": 100
      },
      "status": {
        "type": "keyword"
      }
    }
  }
}
```

### Step 2 — Declare Java models

```java
public record Product(
    String sku,
    String name,
    double price,
    String status
) {}

public record ProductStatusPatch(String status) {}
```

### Step 3 — Connect and create a document

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.OpType;
import co.elastic.clients.elasticsearch.core.GetResponse;
import co.elastic.clients.elasticsearch.core.IndexResponse;
import co.elastic.clients.elasticsearch.core.UpdateResponse;
import co.elastic.clients.elasticsearch.core.DeleteResponse;
import co.elastic.clients.elasticsearch._types.ElasticsearchException;
import co.elastic.clients.transport.TransportException;

import java.io.IOException;

public class ProductCrudLab {
    private static final String INDEX = "products-java-lab-006";

    public static void main(String[] args) throws IOException {
        String endpoint = requiredEnv("ES_URL");
        String apiKey = requiredEnv("ES_API_KEY");

        try (ElasticsearchClient client = ElasticsearchClient.of(builder -> builder
                .host(endpoint)
                .apiKey(apiKey))) {

            Product product = new Product(
                "lab-100",
                "City Bike",
                123.0,
                "draft"
            );

            IndexResponse created = client.index(index -> index
                .index(INDEX)
                .id(product.sku())
                .opType(OpType.Create)
                .document(product)
            );

            System.out.println("created = " + created.result());
            System.out.println("seq_no = " + created.seqNo());
            System.out.println("primary_term = " + created.primaryTerm());
        }
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing environment variable: " + name);
        }
        return value;
    }
}
```

Set `ES_URL` and `ES_API_KEY` in the runtime environment. The first run creates the document; re-running with the same ID triggers a conflict because the operation is create-only.

### Step 4 — Read document and retrieve concurrency token

Add inside the `try` block after creating the document:

```java
GetResponse<Product> current = client.get(get -> get
    .index(INDEX)
    .id("lab-100"),
    Product.class
);

if (!current.found()) {
    throw new IllegalStateException("Lab product was not found");
}

System.out.println("product = " + current.source());
System.out.println("read seq_no = " + current.seqNo());
System.out.println("read primary_term = " + current.primaryTerm());
```

### Step 5 — Conditional update

Use the token retrieved in the previous step:

```java
UpdateResponse<Product> updated = client.update(update -> update
    .index(INDEX)
    .id("lab-100")
    .doc(new ProductStatusPatch("published"))
    .ifSeqNo(current.seqNo())
    .ifPrimaryTerm(current.primaryTerm()),
    Product.class
);

System.out.println("update result = " + updated.result());
System.out.println("new seq_no = " + updated.seqNo());
```

### Step 6 — Reproduce a conflict

Read two snapshots before writing:

```java
GetResponse<Product> snapshotA = client.get(
    get -> get.index(INDEX).id("lab-100"),
    Product.class
);

GetResponse<Product> snapshotB = client.get(
    get -> get.index(INDEX).id("lab-100"),
    Product.class
);

client.update(update -> update
    .index(INDEX)
    .id("lab-100")
    .doc(new ProductStatusPatch("archived"))
    .ifSeqNo(snapshotA.seqNo())
    .ifPrimaryTerm(snapshotA.primaryTerm()),
    Product.class
);

try {
    client.update(update -> update
        .index(INDEX)
        .id("lab-100")
        .doc(new ProductStatusPatch("published"))
        .ifSeqNo(snapshotB.seqNo())
        .ifPrimaryTerm(snapshotB.primaryTerm()),
        Product.class
    );
} catch (ElasticsearchException e) {
    if (e.status() == 409) {
        System.out.println("Expected conflict: document changed after snapshotB");
    } else {
        throw e;
    }
}
```

The second update uses an outdated token and must be rejected. Read the latest document, decide which status should win, and issue a new update with the fresh token.

### Step 7 — Conditional delete

```java
GetResponse<Product> beforeDelete = client.get(
    get -> get.index(INDEX).id("lab-100"),
    Product.class
);

DeleteResponse deleted = client.delete(delete -> delete
    .index(INDEX)
    .id("lab-100")
    .ifSeqNo(beforeDelete.seqNo())
    .ifPrimaryTerm(beforeDelete.primaryTerm())
);

System.out.println("delete result = " + deleted.result());
```

### Step 8 — Pass criteria

- The client connects using an API key over HTTPS.
- The document is created with a stable ID and create-only semantics.
- `GET` returns `found=true`, the right source, and `seq_no`/`primary_term`.
- Partial update alters only the intended field.
- An update with a stale token is rejected with HTTP 409.
- The application detects the conflict and does not blindly retry.
- Conditional delete succeeds using the latest token.
- Re-running the lab demonstrates the create-only conflict when the ID already exists.

## 11. Troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `ElasticsearchException` 400 | Invalid mapping/type or request body | Read `error().type()` and `reason()`; fix model/mapping/request. |
| 401 | Wrong or expired API key/password | Check secret source, key expiration, and endpoint. |
| 403 | Missing index privilege | Grant least-privilege permissions for the exact index and operation. |
| 404 on `GET` | Missing index or missing resource | Distinguish missing index from `found=false` for a missing document. |
| 409 on create | ID already exists | Read current document; determine if it is a duplicate create or an earlier request succeeded. |
| 409 on update/delete with OCC | Document changed after reading | Re-read (`GET`), merge, and submit the new token. |
| `TransportException` | DNS, TLS, socket timeout, node unavailable, or transport error | Check cause, endpoint, certificate, network, and cluster availability. |
| `IOException` | I/O failure in transport/mapper | Record cause and classify by the originating layer. |
| Document not visible in Search right after write | Not refreshed yet | Use `GET` by ID or `refresh=wait_for`. |
| `GET` fails to find document with custom routing | Missing or wrong routing | Pass the exact routing value when reading/writing/deleting. |
| Update fails to run | `_source` disabled or request violates mapping | Enable `_source` on appropriate indices and inspect update payload. |
| Bulk response has `errors=true` | One or more items failed despite overall request processing | Iterate items, record IDs and errors; retry selectively. |
| Duplicates after retry | First request succeeded with lost response; random ID or non-idempotent operation | Use stable IDs/idempotency keys and verify state before repeating. |

## 12. Checklist Before Taking a CRUD Service to Production

### Client and connection

1. Is the client version major-compatible with the cluster?
2. Does the Java runtime meet the client's requirements?
3. Are HTTPS/TLS and certificate validation properly enabled?
4. Are secrets fetched from a secret manager/environment and kept out of logs?
5. Is the client created once and closed with the application lifecycle?

### CRUD and data model

1. Are mappings defined before writing production data?
2. Are IDs stable and suitable for idempotency?
3. Are create-only and full replace clearly distinguished?
4. Do partial updates send only the fields intended to change?
5. Do upserts supply a full document when the ID does not yet exist?
6. Is routing passed consistently?

### Concurrency and retries

1. Do read-modify-write flows use `seq_no`/`primary_term`?
2. Are 409 conflicts distinguished from network errors?
3. On conflict, does the application re-read and merge per business rules?
4. Are retry attempts bounded with backoff?
5. Do counter-increment or array-append scripts have idempotency keys?
6. Are transport retries enabled only for safe operations?

### Exceptions and observability

1. Do logs include endpoint, status, error type, and correlation ID?
2. Are `ElasticsearchException` and `TransportException` classified separately?
3. Are bulk responses checked per item?
4. Do logs strip credentials, PII, and raw document sources?
5. Are metrics tracked for 409, 429, 5xx, timeouts, and retry rates?

## 13. Reinforcement Exercises

1. Write a repository with `create`, `findById`, `replace`, `patchStatus`, and `delete`.
2. Replace random IDs with stable business IDs; explain the impact on retries.
3. Have two clients concurrently read the same document, issue competing updates, and observe 409.
4. Write a bounded OCC retry helper that re-reads and merges changes.
5. Compare `index` with `update(doc)` when changing only a single field.
6. Write an upsert and check `_source` when the document already exists versus when it does not.
7. Simulate 401, 403, 404, and 409; map them to application business exceptions.
8. Simulate an unreachable endpoint and handle `TransportException`.
9. Write a Bulk request containing one failing item; retry only items safe to retry.
10. Add tenant routing to documents and prove `GET` without routing fails to find the document.
11. Write an integration test verifying refresh visibility using `wait_for`.
12. Design logs/metrics to distinguish server rejections, version conflicts, and network timeouts.

**Completion criteria:** learners implement typed CRUD with the Java API Client, properly use `seq_no`/`primary_term` to prevent lost updates, explain and handle HTTP 409, distinguish server exceptions from transport exceptions, and retry only operations with a clear idempotency strategy.

## 14. Official References

- [Elastic — Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java)
- [Elastic — Getting started with the Elasticsearch Java client](https://www.elastic.co/docs/reference/elasticsearch/clients/java/getting-started)
- [Elastic — Installation](https://www.elastic.co/docs/reference/elasticsearch/clients/java/setup/installation)
- [Elastic — Connecting](https://www.elastic.co/docs/reference/elasticsearch/clients/java/setup/connecting)
- [Elastic — Exception conventions](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions/exception-conventions)
- [Elastic — Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control)
- [Elastic — Update a document API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-update)
- [Elastic — Delete a document API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-delete)
- [Elastic — Bulk API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-bulk)
- [Elastic — Java API Client 9.5.0 IndexRequest.Builder](https://artifacts.elastic.co/javadoc/co/elastic/clients/elasticsearch-java/9.5.0/co/elastic/clients/elasticsearch/core/IndexRequest.Builder.html)
- [Elastic — Java API Client 9.5.0 UpdateRequest.Builder](https://artifacts.elastic.co/javadoc/co/elastic/clients/elasticsearch-java/9.5.0/co/elastic/clients/elasticsearch/core/UpdateRequest.Builder.html)

Dependency and API examples in this lesson follow current Java API Client 9.5.0 documentation. Adjust the client dependency to match the major version of your running cluster. Before releasing, run integration tests against the exact target Elasticsearch version, security settings, mappings, and routing.
