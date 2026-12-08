# Integrating Optimistic Locking and Handling Update Conflicts

In applications where multiple users or services edit the same document concurrently, two requests may read the same state and then sequentially write data back. If the later write uses stale data, the change just saved by the earlier request can be overwritten. This is the lost update problem.

Spring Data Elasticsearch supports optimistic locking to detect this situation. The application reads a document along with its version metadata, applies changes, and sends the version condition back when writing. Elasticsearch accepts the update only if the document is still in the exact state the application read. If another request has already modified the document, the operation is rejected and Spring Data can throw `OptimisticLockingFailureException`.

This lesson covers two common metadata types in Spring Data Elasticsearch: the **@Version** property mapping Elasticsearch's internal version and **SeqNoPrimaryTerm** carrying the **_seq_no**/**_primary_term** pair used for Elasticsearch's optimistic concurrency control. These two metadata types have different meanings; choose the approach fitting your write flow and preserve the token from read time to save time.

## 1. How does a lost update happen?

Suppose a product document has an inventory count of 10. Two staff members open the edit screen at the same time:

1. Staff A reads quantity 10.
2. Staff B also reads quantity 10.
3. A sells 2 items and writes quantity 8.
4. B sells 3 items and writes quantity 7 based on the stale read.

The final result is 7. The system lost A's decrement of 2 items; the correct value after both transactions should be 5.

If the application simply calls `save()` with the full document without sending a version condition, Elasticsearch cannot know that B is writing from a stale read. Optimistic locking adds a condition so B's operation is rejected after A has updated.

## 2. Optimistic locking vs pessimistic locking

Optimistic locking assumes conflicts happen infrequently. Multiple requests can read the same document without acquiring a prior lock. When writing, each request checks whether the document is still at the version that was read.

Pessimistic locking holds a lock before reading or modifying to prevent other requests from changing the data concurrently. Elasticsearch does not provide relational-database-style transaction locks for arbitrary read-modify-write flows. For Elasticsearch documents, optimistic concurrency control is usually the more suitable approach.

| Criterion | Optimistic locking | Pessimistic locking |
|---|---|---|
| Check timing | At write time | Before or during modification |
| Resource locking | Holds no application lock during read-modify | Requires a separate locking or coordination mechanism |
| On conflict | One operation is rejected; the application handles recovery | Other requests must wait or fail to acquire the lock |
| Best suited for | High reads, low writes, short processing time | High contention with a suitable locking system |
| Limitations | Application must handle conflicts | Increases coordination, risk of contention or deadlocks at the lock layer |

Optimistic locking only protects a single document within a single conditional operation. It does not create multi-document transactions and does not guarantee updates across multiple indices succeed or roll back together.

## 3. Elasticsearch version metadata

Elasticsearch returns several pieces of metadata after reading or writing a document:

| Metadata | Meaning |
|---|---|
| **_version** | Internal version counter of the document |
| **_seq_no** | Sequence number of the most recent operation on the document |
| **_primary_term** | Primary term of the primary shard that executed the operation |

`_version` and the `_seq_no`/`_primary_term` pair are not the same value and cannot substitute for each other.

Elasticsearch assigns a sequence number to each operation on the primary shard. Sequence numbers increase in operation order; primary terms distinguish generations of the primary shard. The sequence number and primary term pair uniquely identifies the exact change the application read.

To update only when the document has not changed since it was read, the request sends **if_seq_no** and **if_primary_term**. If either value does not match, Elasticsearch returns HTTP 409 with a version conflict error.

Optimistic concurrency control requires the index to maintain sequence numbers. If an index is created with sequence numbers disabled, Elasticsearch cannot enforce `if_seq_no`/`if_primary_term` conditions on that index. This is not the default configuration; verify index settings before designing conditional write flows.

Example response when reading a document:

~~~http
GET products/_doc/P-100
~~~

~~~json
{
  "_index": "products",
  "_id": "P-100",
  "_version": 4,
  "_seq_no": 27,
  "_primary_term": 3,
  "found": true,
  "_source": {
    "name": "Mechanical Keyboard",
    "stock": 10
  }
}
~~~

In this example, the application needs to keep the pair `27` and `3` if it wants to update against the exact state just read. Do not take `_version` equal to `4` and mistakenly pass it into `if_seq_no`.

## 4. Approach 1: using the @Version property

Spring Data Elasticsearch recognizes a property annotated with **org.springframework.data.annotation.Version**. This property maps Elasticsearch's **_version** metadata; it is not a regular business field in `_source`.

With current Spring Data Elasticsearch, use type **Long** for the version property. The mapping converter handles Elasticsearch version metadata as a `long`. Do not manually increment the version value before calling `save()`, and do not let users edit this property as a business field.

Example entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.elasticsearch.annotations.Document;

@Document(indexName = "products")
public class Product {

    @Id
    private String id;

    private String name;

    private int stock;

    @Version
    private Long version;

    public Product() {
    }

    public Product(String id, String name, int stock) {
        this.id = id;
        this.name = name;
        this.stock = stock;
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public int getStock() {
        return stock;
    }

    public void setStock(int stock) {
        this.stock = stock;
    }

    public Long getVersion() {
        return version;
    }
}
~~~

Spring Data reads version metadata from Elasticsearch and populates the entity property. When saving an entity that already has a version, Spring Data sends the appropriate version condition. Elasticsearch accepts the operation only if the version still matches; if the document was updated elsewhere, the operation fails.

`@Version` also participates in new-entity detection. An uninitialized version property can be used to detect a new entity rather than relying solely on the ID. Therefore, let Spring Data manage this property and inspect its state after insert/save.

## 5. Demonstrating conflicts with @Version

Suppose two flows read the same product concurrently:

~~~java
Product firstRead = repository.findById("P-100").orElseThrow();
Product secondRead = repository.findById("P-100").orElseThrow();

firstRead.setStock(8);
Product saved = repository.save(firstRead);

secondRead.setStock(7);
repository.save(secondRead); // OptimisticLockingFailureException
~~~

The first flow saves successfully and Elasticsearch increments the version metadata. The second flow still holds the old version, so its write is rejected. Spring Data translates the conflict error into `OptimisticLockingFailureException`.

The key point is that two entity instances were read before either wrote, sharing the same initial version. Once the first write modifies the document, the second entity becomes stale. Spring Data does not automatically merge two business changes.

## 6. Approach 2: using SeqNoPrimaryTerm

Elasticsearch provides optimistic concurrency control based on **_seq_no** and **_primary_term**. Spring Data Elasticsearch represents this pair with:

**org.springframework.data.elasticsearch.core.query.SeqNoPrimaryTerm**

When an entity has a property of type `SeqNoPrimaryTerm`, Spring Data automatically populates this value when reading documents via operations like `get` or `search`. When the property holds a valid value and the entity is re-indexed, the metadata pair is sent to Elasticsearch as a write condition.

This property is implicitly treated as transient by Spring Data; it is not written to the mapping or `_source`. There is no need to add `@Field` to create a field in the index.

Example:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.core.query.SeqNoPrimaryTerm;

@Document(indexName = "products")
public class Product {

    @Id
    private String id;

    private String name;

    private int stock;

    private SeqNoPrimaryTerm seqNoPrimaryTerm;

    public Product() {
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public int getStock() {
        return stock;
    }

    public void setStock(int stock) {
        this.stock = stock;
    }

    public SeqNoPrimaryTerm getSeqNoPrimaryTerm() {
        return seqNoPrimaryTerm;
    }
}
~~~

Reading, modifying, and saving with `ElasticsearchOperations`:

~~~java
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;
import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ElasticsearchOperations operations;

    public ProductService(ElasticsearchOperations operations) {
        this.operations = operations;
    }

    public Product rename(String id, String newName) {
        Product product = operations.get(id, Product.class);
        if (product == null) {
            throw new IllegalArgumentException("Product not found: " + id);
        }

        product.setName(newName);

        return operations.save(product);
    }
}
~~~

When `operations.get()` reads the document, Spring Data populates `SeqNoPrimaryTerm` on the entity. `operations.save()` uses that token for the index operation. If the document has changed since it was read, the operation fails with `OptimisticLockingFailureException`.

Do not construct a new entity solely from the ID and business fields and expect Spring Data to know the old document's token. Such a new entity does not carry the sequence number/primary term pair. Keep the entity read from Elasticsearch or pass the token alongside the entity through the entire processing flow.

## 7. Comparing @Version and SeqNoPrimaryTerm

| Criterion | `@Version` | `SeqNoPrimaryTerm` |
|---|---|---|
| Elasticsearch metadata | `_version` | `_seq_no` and `_primary_term` |
| Property type | `Long` | `SeqNoPrimaryTerm` |
| Role | Document internal version | Token identifying the latest change |
| How Spring Data reads it | From version metadata in response | From sequence number and primary term in response |
| Conditional write | By version property | By sequence number/primary term pair |
| Data in `_source` | Not a business field in source | No; property is treated as transient |
| Conflict exception | `OptimisticLockingFailureException` | `OptimisticLockingFailureException` |

If the goal is directly applying optimistic concurrency control using Elasticsearch's modern mechanism, `SeqNoPrimaryTerm` explicitly represents the token pair Elasticsearch requires. `@Version` remains useful when applications and Spring Data models already use internal version metadata.

Choose one token as the primary control mechanism for a write flow. Do not manually assign, increment, or synchronize both token types. If multiple applications write to the same index, standardize the mechanism across all writers; a single writer bypassing version conditions can still overwrite data.

## 8. Using Repositories and ElasticsearchOperations

Spring Data Elasticsearch offers two common ways to operate:

- Repositories fit CRUD and domain-abstraction queries.
- `ElasticsearchOperations` fits when explicit control over indices, queries, metadata, or advanced APIs is needed.

Repository:

~~~java
import org.springframework.data.elasticsearch.repository.ElasticsearchRepository;

public interface ProductRepository
        extends ElasticsearchRepository<Product, String> {
}
~~~

Service using the repository:

~~~java
import org.springframework.stereotype.Service;

@Service
public class ProductCommandService {

    private final ProductRepository repository;

    public ProductCommandService(ProductRepository repository) {
        this.repository = repository;
    }

    public Product changeStock(String id, int newStock) {
        Product product = repository.findById(id)
            .orElseThrow(() -> new IllegalArgumentException("Product not found"));

        product.setStock(newStock);
        return repository.save(product);
    }
}
~~~

If an entity has a version/token property supported by Spring Data and was fully read from Elasticsearch, `save` can carry optimistic locking conditions. Avoid converting an entity to a DTO and reconstructing a new entity while dropping the token.

With customized repositories, inspect the update method implementation. A method using custom queries, bulk updates, or update-by-query does not automatically share the same semantics as reading an entity and calling `save()`.

## 9. Conflicts are detected at write time

Suppose a document is read with:

- `_seq_no` = 27
- `_primary_term` = 3

Both service A and service B read this token pair. A saves successfully; the document advances to sequence number 28. When B submits token 27/3, Elasticsearch rejects it because the current state no longer matches.

~~~mermaid
sequenceDiagram
    participant A as Service A
    participant ES as Elasticsearch
    participant B as Service B
    A->>ES: GET document (seq=27, term=3)
    B->>ES: GET document (seq=27, term=3)
    A->>ES: PUT if_seq_no=27, if_primary_term=3
    ES-->>A: 200 OK, seq_no=28
    B->>ES: PUT if_seq_no=27, if_primary_term=3
    ES-->>B: 409 Version conflict
    B->>ES: GET latest document
    ES-->>B: Latest data and token
    B->>B: Re-apply business intent
    B->>ES: PUT with new token
    ES-->>B: 200 OK if no new conflict
~~~

A conflict does not mean Elasticsearch is broken or disconnected. It is an intentional data-protection outcome: the system prevents a write based on stale state from overwriting newer state.

## 10. Catching and handling OptimisticLockingFailureException

Spring Data uses the exception from Spring's DAO abstraction:

**org.springframework.dao.OptimisticLockingFailureException**

Services can catch this error and translate it into an appropriate business outcome:

~~~java
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

public Product updateName(String id, String name) {
    Product product = repository.findById(id)
        .orElseThrow(() -> new IllegalArgumentException("Product not found"));

    product.setName(name);

    try {
        return repository.save(product);
    } catch (OptimisticLockingFailureException ex) {
        throw new ResponseStatusException(
            HttpStatus.CONFLICT,
            "Product was changed by another request. Reload and try again.",
            ex
        );
    }
}
~~~

For HTTP APIs, status `409 Conflict` is typically appropriate to inform clients that data has changed. The response can ask the client to reload the latest version and reconfirm the action.

Do not turn every exception into `409`. Map only optimistic locking failures; mapping errors, authorization errors, timeouts, unavailable clusters, and validation errors must be handled according to their own root causes.

## 11. Retrying properly: re-read and re-apply intent

Safe retries must re-run the entire cycle:

1. Read the latest document.
2. Re-check business invariants against the new state.
3. Re-apply the user's or event's intent.
4. Save using the new token.
5. If conflicts persist, stop after a bounded number of attempts.

For example, a user requests increasing stock by 3. After a conflict, the application must read the new stock and add 3. Never retain the stale stock value computed during the first read.

~~~java
public Product increaseStock(String id, int delta) {
    int maxAttempts = 3;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        Product current = repository.findById(id)
            .orElseThrow(() -> new IllegalArgumentException("Product not found"));

        int nextStock = current.getStock() + delta;
        if (nextStock < 0) {
            throw new IllegalStateException("Stock cannot be negative");
        }

        current.setStock(nextStock);

        try {
            return repository.save(current);
        } catch (OptimisticLockingFailureException ex) {
            if (attempt == maxAttempts) {
                throw ex;
            }
        }
    }

    throw new IllegalStateException("Unreachable retry state");
}
~~~

This illustrates a simple synchronous retry loop. In production, consider adding jittered backoff, overall timeouts, metrics, and per-command retry limits. Do not retry infinitely when a document experiences high contention.

## 12. When must you NOT retry automatically?

Not every conflict can be merged automatically.

| Situation | Appropriate handling |
|---|---|
| Incrementing/decrementing a counter by delta | Can re-read and re-apply delta if business rules allow |
| Modifying an independent field | Can merge fields if no invariants are violated |
| Two users editing the same name or address | Report conflict so the user chooses which data to keep |
| Placing an order altering stock and payment status | Re-check all invariants before retrying |
| Overwriting the entire document from a stale form | Do not retry the whole document; reload the latest version and merge |
| Out-of-order event arrival | Check event sequence/version and reject stale events |

For example, if one request transitions an order from `PENDING` to `CANCELLED` while another request has already moved it to `PAID`, do not automatically re-read the new state and still apply `CANCELLED`. Re-run state transition rules to determine whether the operation remains valid.

## 13. Using the REST API with if_seq_no and if_primary_term

The Elasticsearch Index API accepts two parameters for conditional writes:

~~~http
PUT products/_doc/P-100?if_seq_no=27&if_primary_term=3
Content-Type: application/json

{
  "name": "Mechanical Keyboard",
  "stock": 8
}
~~~

If the document is still at the exact pair 27/3, the operation succeeds and the response returns the new token. If the document has changed, Elasticsearch returns 409.

A successful response looks like:

~~~json
{
  "_index": "products",
  "_id": "P-100",
  "_version": 5,
  "_seq_no": 28,
  "_primary_term": 3,
  "result": "updated"
}
~~~

When using the Search API to read multiple documents and needing tokens for each hit, set **seq_no_primary_term=true** in the search request. For Spring Data entities with a `SeqNoPrimaryTerm` property, the framework supports reading this metadata and populating the entity.

~~~http
POST products/_search
Content-Type: application/json

{
  "seq_no_primary_term": true,
  "query": {
    "ids": {
      "values": ["P-100"]
    }
  }
}
~~~

## 14. Passing tokens explicitly with IndexQuery

In some processing flows, the application holds the object and token separately. Spring Data Elasticsearch provides **IndexQueryBuilder.withSeqNoPrimaryTerm(...)** to attach the metadata pair to an index operation.

~~~java
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;
import org.springframework.data.elasticsearch.core.mapping.IndexCoordinates;
import org.springframework.data.elasticsearch.core.query.IndexQuery;
import org.springframework.data.elasticsearch.core.query.IndexQueryBuilder;
import org.springframework.data.elasticsearch.core.query.SeqNoPrimaryTerm;

public void saveWithToken(
        ElasticsearchOperations operations,
        Product updatedProduct,
        SeqNoPrimaryTerm token) {

    IndexQuery indexQuery = new IndexQueryBuilder()
        .withId(updatedProduct.getId())
        .withObject(updatedProduct)
        .withSeqNoPrimaryTerm(token)
        .build();

    operations.index(
        indexQuery,
        IndexCoordinates.of("products")
    );
}
~~~

The token must be the pair obtained from that exact document and that exact read on which the update is based. Never construct a `SeqNoPrimaryTerm` from guessed values, from `_version`, or from another document.

`IndexQueryBuilder` also provides `withVersion(Long)` for version metadata. Use the API matching the chosen mechanism; never pass `_version` into `withSeqNoPrimaryTerm`.

## 15. Conditional updates and script updates

Indexing the entire document fits when the application read the entity, modified multiple fields, and saved it back. If only an atomic transformation on a document is needed, the Elasticsearch Update API can reduce client read-write round-trips.

Example incrementing a counter via script:

~~~http
POST products/_update/P-100
Content-Type: application/json

{
  "script": {
    "source": "ctx._source.stock += params.delta",
    "params": {
      "delta": 3
    }
  }
}
~~~

The script runs against the current document inside Elasticsearch, avoiding reading stale stock and resending the entire document. However, this does not automatically make every business rule valid. Check conditions before updating:

~~~http
POST products/_update/P-100
Content-Type: application/json

{
  "script": {
    "source": "if (ctx._source.stock + params.delta < 0) { throw new IllegalArgumentException('stock cannot be negative'); } ctx._source.stock += params.delta",
    "params": {
      "delta": -2
    }
  }
}
~~~

If the operation must be guarded against a snapshot read by the client, also pass `if_seq_no` and `if_primary_term` in the Update API. If snapshot matching is unnecessary and only an atomic transformation on current state is needed, scripts may fit better.

## 16. retry_on_conflict vs token-based optimistic locking

The Update API supports the **retry_on_conflict** parameter for certain conflict scenarios while Elasticsearch executes an update. Upon an internal conflict, Elasticsearch can re-read the document and re-run the update script up to the configured retry count.

This differs from sending a full document based on an old snapshot:

| Mechanism | Condition |
|---|---|
| `if_seq_no` + `if_primary_term` | Updates only if the document has not changed since the token was read |
| `retry_on_conflict` | Elasticsearch retries the update operation on version conflicts during execution |
| Application-level retry | Application re-reads latest state, re-evaluates business logic, and sends a new operation |

Do not use `retry_on_conflict` to replace business validation. If a script is unsafe to re-run or results depend on external data, automatic retries can produce unintended outcomes.

## 17. Conditional document deletion

Optimistic concurrency control also applies to delete operations. If a user opens an old record and requests deletion, the application can delete only if the document has not been modified:

~~~http
DELETE products/_doc/P-100?if_seq_no=27&if_primary_term=3
~~~

If the document was updated after the read, Elasticsearch returns 409. The application can reload the data and ask for delete confirmation again.

Calling delete by ID without sending a token does not check the snapshot the user viewed. Clearly distinguish unconditional delete by ID from version-conditional delete.

## 18. Bulk updates and query-based operations

The Bulk API processes multiple items in one request, but a bulk request is not a transaction. One item can succeed while another returns a version conflict.

Spring Data Elasticsearch provides `IndexQuery` and `bulkIndex` to construct multiple index operations. If individual items require optimistic locking, attach the corresponding token to each `IndexQuery` using `withSeqNoPrimaryTerm`.

~~~java
List<IndexQuery> queries = updates.stream()
    .map(update -> new IndexQueryBuilder()
        .withId(update.product().getId())
        .withObject(update.product())
        .withSeqNoPrimaryTerm(update.token())
        .build())
    .toList();

operations.bulkIndex(
    queries,
    IndexCoordinates.of("products")
);
~~~

When processing bulk results, inspect errors per item and record the ID/token of failed items. Do not retry the entire list when only a few items hit conflicts.

For `update-by-query` or `delete-by-query`, Elasticsearch has its own version conflict handling and can return conflict details in the response. These operations are not equivalent to a Spring Data entity being read, modified, and saved with its entity token. If business rules forbid overwriting concurrent changes, configure appropriate conflict handling and inspect responses rather than assuming optimistic locking applies automatically.

## 19. Reactive Repositories and asynchronous error handling

With reactive repositories, optimistic locking errors are emitted inside the reactive pipeline. Do not catch them as synchronous exceptions outside the repository call.

~~~java
public Mono<Product> updateName(String id, String name) {
    return repository.findById(id)
        .switchIfEmpty(Mono.error(
            new IllegalArgumentException("Product not found")
        ))
        .flatMap(product -> {
            product.setName(name);
            return repository.save(product);
        })
        .onErrorMap(
            OptimisticLockingFailureException.class,
            ex -> new ProductConflictException(id, ex)
        );
}
~~~

To retry in a reactive flow, only retry by re-executing the full read, check, and update cycle. Do not apply a simple `retry` operator to resubscribe only the `save` request with the stale entity/token.

For example, wrap the entire command function containing re-read and delta-reapplication logic in `retryWhen`; configure clear retry counts, backoff, and exception filters. Never retry validation, authorization, or mapping errors.

## 20. Exposing concurrency tokens through HTTP APIs

Web applications often read a document in one request and submit updates in another. If the token lives only in server-side objects, it can be lost across DTOs or sessions.

The token can be exposed to the HTTP layer as an `ETag`:

~~~http
HTTP/1.1 200 OK
ETag: "27-3"
Content-Type: application/json

{
  "id": "P-100",
  "name": "Mechanical Keyboard",
  "stock": 10
}
~~~

The client sends the token back when updating:

~~~http
PUT /api/products/P-100
If-Match: "27-3"
Content-Type: application/json

{
  "name": "Mechanical Keyboard",
  "stock": 8
}
~~~

The server reads and validates the `ETag`, then converts it into the sequence number/primary term pair for the Elasticsearch operation. If the token no longer matches, return `409 Conflict` or `412 Precondition Failed` per the chosen HTTP API contract.

Never let clients send an arbitrary version value in the JSON body and treat it as proof of authorization. The token is solely a concurrency precondition; the server must still enforce authentication, authorization, tenant scope, and document edit permissions.

## 21. Common reasons optimistic locking breaks

| Symptom | Cause | Resolution |
|---|---|---|
| Entity save reports no conflict | Entity was reconstructed without the old token | Preserve `SeqNoPrimaryTerm` or version metadata from the read |
| Token is null | Projection/DTO dropped metadata or data was not read from Elasticsearch | Re-read full entity or pass token separately |
| Search results lack metadata | Query/projection did not fetch sequence number and primary term | Check `seq_no_primary_term` and mapping/query settings |
| Write succeeds yet changes are lost | Another writer bypassed version conditions | Standardize OCC across all writers |
| Retries keep conflicting | Retrying the same stale entity or high writer contention | Re-read, re-apply command, bound retries |
| Wrong token used | Passing `_version` where `_seq_no` is expected | Distinguish metadata types and API methods |
| Bulk reports only generic failure | Not inspecting individual items | Read per-item bulk failures by document ID |
| `update-by-query` overwrites data | Expecting entity save semantics on query updates | Handle version conflicts per the `update-by-query` API |
| Modified record still gets deleted | Delete by ID without token | Use conditional delete |
| Version property never updates | Incompatible property type | With `@Version`, use `Long` |

## 22. Testing optimistic locking

The most important test is proving that two concurrent reads of the same state cannot both save successfully.

An integration test flow:

1. Create a document with a fixed ID.
2. Read the document twice into two independent objects.
3. Modify object A and save successfully.
4. Modify object B based on the stale state.
5. Assert that saving B throws `OptimisticLockingFailureException`.
6. Re-read the document and assert A's data is preserved.

JUnit test example:

~~~java
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Test
void staleEntityCannotOverwriteNewerVersion() {
    Product initial = new Product();
    initial.setId("P-100");
    initial.setName("Keyboard");
    initial.setStock(10);
    repository.save(initial);

    Product first = repository.findById("P-100").orElseThrow();
    Product stale = repository.findById("P-100").orElseThrow();

    first.setStock(8);
    repository.save(first);

    stale.setStock(7);

    assertThatThrownBy(() -> repository.save(stale))
        .isInstanceOf(OptimisticLockingFailureException.class);

    Product persisted = repository.findById("P-100").orElseThrow();
    assertThat(persisted.getStock()).isEqualTo(8);
}
~~~

Run tests against a real Elasticsearch instance or Testcontainers at a compatible version. Mocking the repository does not prove the server actually receives and enforces version/sequence tokens.

## 23. Version compatibility matrix

Spring Data Elasticsearch depends on the Spring Data release train and the Elasticsearch version that train is built and tested against.

| Spring Data release train | Spring Data Elasticsearch | Reference Elasticsearch |
|---|---|---|
| 2026.1 | 6.2.x | 9.5.6 |
| 2026.0 | 6.1.x | 9.4.2 |
| 2025.1 | 6.0.x | 9.2.2 |
| 2025.0 | 5.5.x | 8.18.1 |
| 2024.1 | 5.4.x | 8.15.5 |

The numbers above are reference versions from the Spring Data compatibility table at the time of writing. When choosing dependencies, use the Spring Data BOM or Spring Boot dependency management to keep modules aligned. Check the active release train before upgrading.

`SeqNoPrimaryTerm` has existed since Spring Data Elasticsearch 4.0. `IndexQueryBuilder.withSeqNoPrimaryTerm(...)` has existed since 4.2. If an application uses an older version or customized client/API, consult the Javadoc of your exact running dependency instead of copying examples verbatim from newer releases.

## 24. Anti-patterns to avoid

- Manually incrementing `@Version` properties in business code.
- Placing `@Version` on a type unsupported by Spring Data Elasticsearch.
- Using `_version` as an alias for `_seq_no`.
- Constructing a new entity from a DTO while dropping `SeqNoPrimaryTerm`.
- Resending the same stale document after receiving a conflict.
- Retrying infinitely on high-contention documents.
- Ignoring conflict errors under the assumption the request was authenticated.
- Allowing one writer to update documents without a concurrency policy.
- Assuming bulk requests are transactions.
- Assuming `update-by-query` automatically uses entity tokens.
- Using `deleteById` when business rules require conditional deletion against read state.
- Using optimistic locking to enforce multi-document invariants without a coordination mechanism.
- Exposing tokens to clients without checking authorization or tenant ownership.

## 25. Production conflict-handling workflow

When a service receives `OptimisticLockingFailureException`:

1. Log document ID, index, operation type, and correlation ID.
2. Never log full sensitive payloads.
3. Classify whether the command can be merged or requires user confirmation.
4. If mergeable, re-read the latest state.
5. Re-check business invariants and edit permissions.
6. Re-apply the delta/command onto the latest state.
7. Submit the operation with the new token.
8. Bound retry attempts and record retry exhaustion.
9. If unmergeable, return a conflict to the client to reload and confirm.
10. Monitor conflict rates by index, endpoint, service, and document type.

Rising conflict rates can indicate a document is being written concurrently by too many flows, APIs hold entities too long before saving, or the data model packs too many independently changing fields into a single document. You can shorten read-modify-write windows, split data into appropriate aggregates, or move simple updates to atomic scripts.

## 26. Implementation checklist

- [ ] Identified which writers can update the same document.
- [ ] Explicitly chosen `@Version` or `SeqNoPrimaryTerm` for the write flow.
- [ ] If using `@Version`, property type is `Long`.
- [ ] If using `SeqNoPrimaryTerm`, entity retains the token from the read.
- [ ] Tokens are not lost when passing entities across DTO/service boundaries.
- [ ] All critical writers adhere to the concurrency policy.
- [ ] Conflicts are mapped to appropriate business errors.
- [ ] Retries re-run the full read-and-validate cycle.
- [ ] Retries are bounded with backoff and metrics.
- [ ] Bulk results are checked per item.
- [ ] Query updates/deletes have dedicated conflict strategies.
- [ ] HTTP APIs support `ETag`/`If-Match` when clients edit based on prior reads.
- [ ] Integration tests cover two concurrent reads.
- [ ] Dashboards monitor conflict rates and retry exhaustion.

## 27. Hands-on exercises

**Exercise 1 — Simulating a lost update**

Create a `Product` entity with ID, name, and stock. Read the same document twice, update from both objects, and observe the outcome without tokens versus with `@Version`.

**Exercise 2 — Using SeqNoPrimaryTerm**

Add a `SeqNoPrimaryTerm` property to the entity. Read via `ElasticsearchOperations.get()`, modify a field, and save. Confirm the token metadata is populated automatically and does not appear in `_source`.

**Exercise 3 — Testing stale tokens**

Read two entity instances, save the first, then save the second. Confirm the second receives `OptimisticLockingFailureException`.

**Exercise 4 — Delta-based retry**

Write a method increasing stock by a delta. On conflict, re-read the document, apply the delta, and cap at three retry attempts.

**Exercise 5 — Conditional delete**

Read a document with `_seq_no` and `_primary_term`, update the document in another thread, and attempt to delete using the stale token. Confirm Elasticsearch returns 409.

**Exercise 6 — Bulk inspection**

Create multiple `IndexQuery` objects where some items hold stale tokens. Inspect detailed bulk results and reprocess only the conflicted items.

**Exercise 7 — ETag in REST APIs**

Return `ETag` from the sequence number/primary term pair. Require clients to send `If-Match` on updates and return 409 or 412 when the token is stale.

## 28. Conclusion

Optimistic locking prevents a request from overwriting a document based on stale state. Spring Data Elasticsearch supports the `@Version` property for internal version metadata and `SeqNoPrimaryTerm` for Elasticsearch's `_seq_no`/`_primary_term` pair.

When a conflict occurs, the system is protecting data integrity. The application must decide whether the update intent can be merged or requires user confirmation. Proper retries always begin by reading the latest state, re-validating business rules, and only then submitting the operation with the new token.

## Official references

- [Spring Data Elasticsearch — Object Mapping](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/object-mapping.html)
- [Spring Data Elasticsearch — SeqNoPrimaryTerm API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/query/SeqNoPrimaryTerm.html)
- [Spring Data Elasticsearch — IndexQueryBuilder API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/query/IndexQueryBuilder.html)
- [Spring Data Elasticsearch — EntityOperations.AdaptableEntity API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/EntityOperations.AdaptableEntity.html)
- [Spring Data Elasticsearch — Version compatibility](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/versions.html)
- [Spring Data Elasticsearch — Dependencies](https://docs.spring.io/spring-data/elasticsearch/reference/data-commons/dependencies.html)
- [Spring Framework — OptimisticLockingFailureException](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/OptimisticLockingFailureException.html)
- [Elasticsearch — Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control)
- [Elasticsearch — Index API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-index)
- [Elasticsearch — Update API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-update)
- [Elasticsearch — Delete API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-delete)
