# findById, existsById, and removeById

## Learning Objectives

By the end of this lesson, you will be able to:

1. Use `CouchbaseOperations` (implemented by `CouchbaseTemplate`) to **read**, **check existence**, and **delete** documents by ID.
2. Understand when to use `findById` instead of `existsById`, as well as how to handle not-found results and data access errors.
3. Specify the correct bucket, scope, and collection in key-value (KV) operations; distinguish reading by ID from conditional SQL++ queries.
4. Recognize race conditions among `existsById`, `findById`, and `removeById`; choose CAS, transactions, or idempotency policies where appropriate.
5. Write imperative and reactive services, applying TTL, durability, authorization, and operational observability.

**Module context:** `SPRING_DATA_COUCHBASE` helps build the Couchbase data access layer with Spring Data via document mapping, repositories, `CouchbaseTemplate`, and SQL++. This lesson belongs to the **Template** chapter, focusing on the three ID-based operations and their relationship to bucket/scope/collection design, indexes, TTL, CAS, transactions, reactive APIs, and consistency.

## 1. Overview of the Three Operations by Document ID

Couchbase stores JSON documents in collections; each document has a **unique key within that collection**. When the caller already knows the key, Spring Data Couchbase allows calling KV directly:

```java
// Select operation -> entity type -> execute with ID.
OrderDocument order = operations
        .findById(OrderDocument.class)
        .one("order::1001");

boolean exists = operations
        .existsById(OrderDocument.class)
        .one("order::1001");

operations
        .removeById(OrderDocument.class)
        .one("order::1001");
```

Here `operations` has type `CouchbaseOperations` injected into the service; `CouchbaseTemplate` is an implementation typically configured by Spring Data. These are fluent operations: select the type of work to perform, select the entity type, add valid options, then call the terminal `one(id)`.

| Operation | Question / Effect | Imperative Return Value | Data Retrieved |
| --- | --- | --- | --- |
| `findById(T.class).one(id)` | Fetch this document to work with it? | Entity or `null` when absent | JSON content to map the entity |
| `existsById(T.class).one(id)` | Does this key currently exist? | `boolean` | No need to return the whole entity |
| `removeById(T.class).one(id)` | Delete this document | Sends delete command; handle result/error per API version | No need to read the entity first |

**Rule of thumb:** If you need the document content, use `findById` right away. If you only need a yes/no answer, `existsById` is suitable. If business logic allows deletion by key, use `removeById`, while also defining the policy when the key no longer exists.

These three KV commands **do not require a secondary index**; this differs from SQL++ queries that search multiple documents by attributes. However, they still incur network I/O and can experience timeouts or permission errors.

```mermaid
flowchart LR
    A["Service has document ID"] --> B{"What is needed?"}
    B -- "Content" --> C["findById"]
    B -- "Yes or no" --> D["existsById"]
    B -- "Delete" --> E["removeById"]
    C --> F["KV Service"]
    D --> F
    E --> F
    F --> G["Bucket / Scope / Collection"]
    G --> H["Document key"]
```

## 2. Preparing the Entity, Bucket, Scope, and Collection

Suppose an e-commerce application uses the storage location:

- Bucket: `appdata`
- Scope: `commerce`
- Collection: `orders`
- Document ID: `order::1001`, `order::1002`, ...
- JSON fields: `customerId`, `status`, `totalVnd`

Minimal Spring Boot configuration example:

```yaml
spring:
  couchbase:
    connection-string: couchbase://localhost
    username: app_user
    password: ${COUCHBASE_PASSWORD}
  data:
    couchbase:
      bucket-name: appdata
```

The bucket/scope/collection must be created before running the examples, with proper permissions granted to `app_user`. The password is read from an environment variable; production environments also require TLS, timeout, and secret management configuration.

### Document Mapping Entity

```java
package com.example.orders;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("commerce")
@Collection("orders")
public class OrderDocument {
    @Id
    private String id;

    @Field
    private String customerId;

    @Field
    private String status;

    @Field
    private long totalVnd;

    @Version
    private Long version;

    public OrderDocument() {}

    public OrderDocument(
            String id, String customerId, String status, long totalVnd) {
        this.id = id;
        this.customerId = customerId;
        this.status = status;
        this.totalVnd = totalVnd;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getCustomerId() { return customerId; }
    public void setCustomerId(String customerId) {
        this.customerId = customerId;
    }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public long getTotalVnd() { return totalVnd; }
    public void setTotalVnd(long totalVnd) { this.totalVnd = totalVnd; }

    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }
}
```

Role of the annotations:

- `@Id` is the document key managed by Couchbase in metadata, not required to be a JSON field.
- `@Scope` and `@Collection` specify the entity's default access location within the configured bucket.
- `@Field` maps Java properties to JSON properties.
- `@Version` stores the document's CAS (*compare-and-swap*) when read, supporting optimistic locking for write operations that apply the version; this value is **not** a monotonically incremented version number managed by the application.

Create a sample document for testing:

```java
OrderDocument created = operations
        .insertById(OrderDocument.class)
        .one(new OrderDocument(
                "order::lab-1", "customer::42", "NEW", 350_000L));
```

`insertById` rejects duplicate IDs, so it only succeeds for keys that do not yet exist. In real projects, IDs and create/delete permissions must be validated in the business layer.

## 3. findById: Reading a Document Directly by Key

### Syntax and Handling Not-Found Results

```java
OrderDocument order = operations
        .findById(OrderDocument.class)
        .one("order::lab-1");

if (order == null) {
    System.out.println("No document found with this key");
} else {
    System.out.println(order.getStatus());
}
```

With the imperative API, the result can be an entity or `null` if the key does not exist. This differs from timeouts, connection failures, access permissions, or mapping errors; do not catch all exceptions and return `null`, as that masks infrastructure errors.

A service often converts `null` into `Optional.empty()` to clearly express the possibility of not finding a document:

```java
import java.util.Optional;
import org.springframework.data.couchbase.core.CouchbaseOperations;

public class OrderReader {
    private final CouchbaseOperations operations;

    public OrderReader(CouchbaseOperations operations) {
        this.operations = operations;
    }

    public Optional<OrderDocument> find(String id) {
        OrderDocument result = operations
                .findById(OrderDocument.class)
                .one(id);

        return Optional.ofNullable(result);
    }
}
```

For HTTP GET, the controller layer can translate `Optional.empty()` into 404. The 404 status code is an application API contract, not a default Java value returned by `findById`.

### Why Not Call existsById Before findById?

The following pattern is usually redundant:

```java
if (operations.existsById(OrderDocument.class).one(id)) {
    return operations.findById(OrderDocument.class).one(id);
}
return null;
```

It generates **two KV I/O round-trips**. Furthermore, after `existsById` returns true, the document could still be deleted or expire via TTL before `findById` runs. The final result still has to handle not-found. Call `findById` once when you actually need the entity.

### Comparison with findByQuery

```java
// Key known -> KV; no secondary index needed.
OrderDocument direct = operations
        .findById(OrderDocument.class)
        .one("order::lab-1");

// Conditions inside JSON -> SQL++, requires an appropriate index.
Query query = Query.query(
        QueryCriteria.where("customerId").is("customer::42")
                .and("status").is("NEW"));

java.util.List<OrderDocument> matching = operations
        .findByQuery(OrderDocument.class)
        .matching(query)
        .all();
```

Imports for the SQL++ example:

```java
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;
```

Couchbase Query Service typically uses secondary indexes to filter documents by attributes. Because indexes update asynchronously, SQL++ results immediately after a mutation may differ from KV results by key at the exact same moment. If you only need one known ID, KV is the right access path.

## 4. existsById: Checking Only Whether a Key Still Exists

```java
boolean exists = operations
        .existsById(OrderDocument.class)
        .one("order::lab-1");
```

Returning a boolean is useful for admin screens or logic that only needs to know whether a key exists. No mapped entity is returned, avoiding transferring document contents unnecessarily.

**What must NOT be inferred from a `true` result:** that the document will keep existing, that its contents haven't changed, or that the caller is authorized to perform other actions. This operation does not lock the document and does not guarantee a snapshot across multiple requests.

### Race Condition When Checking Then Creating

```java
// Do NOT use to guarantee the ID does not exist at write time.
if (!operations.existsById(OrderDocument.class).one(order.getId())) {
    operations.upsertById(OrderDocument.class).one(order);
}
```

If two requests both see `false`, both can `upsert` and the later request overwrites the earlier one. To **create only**, use a single `insertById(OrderDocument.class).one(order)` call, because Couchbase evaluates existence at write time.

### Race Condition When Checking Then Deleting

```text
T1: existsById("order::lab-1") → true
T2: removeById("order::lab-1") → delete succeeds
T1: removeById("order::lab-1") → key is already gone
```

`existsById` cannot be used as a "reservation" for a subsequent delete command. If business logic requires deleting the exact observed version of the document, use CAS or a transaction as needed, not just an existence boolean.

## 5. removeById: Directly Deleting a Document

### Basic Syntax

```java
operations
        .removeById(OrderDocument.class)
        .one("order::lab-1");
```

This means deleting the document with the specific key in the exact collection. It does not automatically:

- Delete all documents sharing the same `customerId`.
- Delete related documents in other collections or call external services.
- Check `status == "CANCELLED"` before deleting.
- Create an atomic transaction across multiple documents.

Verify how non-existent keys report errors in your Spring Data and SDK version. A delete can fail due to a missing key, insufficient permissions, CAS when constrained, timeouts, or cluster issues. Do not assume calling delete a second time will definitely succeed without verifying actual behavior.

### Idempotency in DELETE APIs

Suppose an endpoint `DELETE /orders/{id}` requires the resource to no longer exist after a successful request. A common scenario:

```text
Attempt 1: Client sends DELETE order::lab-1
           Couchbase deleted it, but the HTTP response was lost.

Attempt 2: Client retries the same ID
           Document no longer exists.
```

HTTP DELETE has idempotent semantics regarding the post-operation resource state, though it does not mandate that every call returns the exact same HTTP status code. Depending on the API contract, it may return 204 for the document-no-longer-present state, or 404 when the key is absent on this call.

In the service, only translate the **exact not-found exception type** into an acceptable outcome; do not catch all exceptions, because timeouts and permission errors do not mean "already deleted".

### Hard Delete, Soft Delete, and TTL

For orders, invoices, financial data, or audit history, physical deletion usually requires evaluating retention rules. You can replace it with a *soft delete* (setting `deletedAt`, `archived`, or a hidden status), and then enforce retention per policy.

TTL also removes a document after its lifetime expires; however, TTL expiration is a lifecycle management policy, not an explicit user delete command. Distinguish them by event source if the system requires auditing.

## 6. Overriding Location with inScope and inCollection

Fluent operations can override the entity's default scope/collection:

```java
OrderDocument current = operations
        .findById(OrderDocument.class)
        .inScope("commerce")
        .inCollection("orders")
        .one("order::1001");

boolean inArchive = operations
        .existsById(OrderDocument.class)
        .inScope("archive")
        .inCollection("orders")
        .one("order::1001");

operations
        .removeById(OrderDocument.class)
        .inScope("commerce")
        .inCollection("orders")
        .one("order::demo-to-delete");
```

The `archive` scope and `orders` collection in the second example must actually exist, and the account must have appropriate permissions. Two documents with the same key in `commerce.orders` and `archive.orders` are **two different documents**.

When `@Scope`/`@Collection` are already configured properly, you do not need to repeat overrides every time. If the application serves multiple tenants, mapping a tenant to a storage location must be controlled in a trusted layer. Never allow clients to arbitrarily choose which collection gets deleted.

**Note on not-found errors:** before concluding a key is lost, verify the full document ID, configured bucket, scope, collection, and expiry timestamp. Accidentally reading `_default._default` instead of `commerce.orders` can look just like a not-found error.

## 7. Read Then Delete: Controlling CAS to Avoid Deleting a Newer Version

A service might want to "only delete an order if its current status is CANCELLED":

```java
OrderDocument current = operations
        .findById(OrderDocument.class)
        .one(id);

if (current != null && "CANCELLED".equals(current.getStatus())) {
    operations.removeById(OrderDocument.class).one(id);
}
```

These are two separate operations, so the following can occur:

```text
T1 reads order::1001, status=CANCELLED, CAS=A
T2 updates order::1001, status=PAID, CAS=B
T1 deletes by ID, without CAS
Result: the version T2 just updated can be deleted.
```

**CAS** determines whether the document has changed since the read. If deletion depends on the observed state, you need a **CAS-conditioned** delete operation or an appropriate transaction. The `@Version` value on the read entity is not automatically passed to `removeById(...).one(id)` because that terminal accepts a key, not an entity.

Example using the Couchbase Java SDK to make the CAS condition explicit:

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.RemoveOptions;

// collection is an SDK Collection pointing to the right bucket/scope/collection.
GetResult observed = collection.get("order::1001");

if ("CANCELLED".equals(
        observed.contentAsObject().getString("status"))) {

    collection.remove(
            "order::1001",
            RemoveOptions.removeOptions().cas(observed.cas()));
}
```

If T2 modifies the document between get and remove, the old CAS is no longer valid and the conditional remove fails. This is a **direct SDK** illustration, not a call through `CouchbaseOperations`. When integrating in a Spring Data project, handle exceptions per the SDK, select the right collection, and evaluate transactions if the business rule spans multiple documents.

A document can be deleted and recreated with the **same ID**; CAS changes with each mutation. Deleting by ID alone risks deleting the newly created record. For orders, never allow "accidental deletion" simply because keys share the same string.

### Do Not Use CAS in Place of Multi-Document Transactions

CAS protects the version condition for a single mutation. It does not turn edits/deletes across multiple keys into a transaction. If you need to atomically update an order and an inventory document, use Couchbase Transactions and design appropriate retry/commit handling.

## 8. TTL, Durability, and Consistency of ID-Based Commands

### TTL Affects All Three Operations

After TTL expires, a document can be considered absent: `findById` finds nothing, `existsById` returns `false`, and `removeById` encounters a missing-key state. Even if `existsById` just returned `true`, you cannot assume the document will still exist moments later if its TTL is about to expire.

Do not set `withExpiry` on find or remove commands: TTL is configured at write time or via corresponding Couchbase features. If data must be kept beyond a certain point, an explicit retention policy is required.

### Durability for Mutations

Couchbase supports durability levels on writes/deletes; on fluent branches where supported by your version, you can set:

```java
import com.couchbase.client.core.msg.kv.DurabilityLevel;

operations
        .removeById(OrderDocument.class)
        .withDurability(DurabilityLevel.MAJORITY)
        .one("order::demo-to-delete");
```

`MAJORITY` makes the mutation wait for the corresponding cluster acknowledgment level; latency may increase. Durability does **not** replace CAS when version-conditioned deletion is needed and does not create a transaction across multiple independent commands.

### SQL++ Can Lag Behind KV After Deletion

Once a KV mutation completes, secondary indexes used by SQL++ may still be updating asynchronously. If an attribute query must see the latest index state at request time, evaluate `REQUEST_PLUS` scan consistency and its wait cost. If the key is already known, reading/checking directly via KV is more appropriate.

| Mechanism | What Does It Solve? | What Does It Not Solve? |
| --- | --- | --- |
| KV by ID | Direct document access by key | Filtering conditions across multiple documents |
| CAS | Conditional write/delete based on version | Atomicity across multiple keys |
| Durability | Mutation acknowledgment level | SQL++ queries seeing index changes immediately |
| Scan consistency | Query Service waiting for index updates | CAS conditions or transactions |
| Transaction | Coordinating multiple operations atomically per contract | Replacing all indexing/query design needs |

## 9. Complete Service Example

The example uses the entity from section 2, injecting `CouchbaseOperations` rather than directly depending on the implementation class. Start with methods that have clear contracts and do not automatically reinterpret delete not-found errors.

```java
package com.example.orders;

import java.util.Optional;

import org.springframework.data.couchbase.core.CouchbaseOperations;
import org.springframework.stereotype.Service;

@Service
public class OrderDocumentStore {

    private final CouchbaseOperations operations;

    public OrderDocumentStore(CouchbaseOperations operations) {
        this.operations = operations;
    }

    public Optional<OrderDocument> find(String id) {
        validateId(id);
        OrderDocument result = operations
                .findById(OrderDocument.class)
                .one(id);
        return Optional.ofNullable(result);
    }

    public boolean exists(String id) {
        validateId(id);
        return operations
                .existsById(OrderDocument.class)
                .one(id);
    }

    public void delete(String id) {
        validateId(id);
        operations
                .removeById(OrderDocument.class)
                .one(id);
    }

    private void validateId(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException(
                    "Document ID must not be empty");
        }
    }
}
```

`validateId` only rejects meaningless keys. It does **not** replace authorization: a user must not be allowed to delete another tenant's order even if they know the ID. Permission checks must tie to the actor, the document/tenant, and the corresponding operation.

At the controller layer, you can choose contracts such as:

- GET by key: entity → 200; not found → 404; infrastructure error → appropriate error rather than faking 404.
- HEAD or existence-check endpoint: return boolean or 200/404 per API design.
- DELETE by key: success may return 204; missing key returns 204/404 depending on policy; distinguish timeout errors from missing keys.

If idempotent deletion is desired, map only the exact not-found exception type to an acceptable status. Never "swallow" every `RuntimeException` to fake success.

## 10. ReactiveCouchbaseOperations

In Reactor/WebFlux applications, the equivalent operations return publishers:

```java
import org.springframework.data.couchbase.core.ReactiveCouchbaseOperations;
import reactor.core.publisher.Mono;

public class ReactiveOrderStore {
    private final ReactiveCouchbaseOperations operations;

    public ReactiveOrderStore(
            ReactiveCouchbaseOperations operations) {
        this.operations = operations;
    }

    public Mono<OrderDocument> find(String id) {
        return operations.findById(OrderDocument.class).one(id);
    }

    public Mono<Boolean> exists(String id) {
        return operations.existsById(OrderDocument.class).one(id);
    }

    public Mono<Void> delete(String id) {
        return operations
                .removeById(OrderDocument.class)
                .one(id)
                .then();
    }
}
```

With `find`, if the document is absent, the publisher completes empty rather than emitting `null`; you can use `switchIfEmpty(...)` to turn it into a business error signal. With `exists`, the publisher emits a boolean. With `delete`, the example uses `then()` to return `Mono<Void>` when the caller only needs to know completion or error.

Reactive pipelines typically execute when subscribed to. Do not call `block()` on a WebFlux event loop. If a subscriber runs multiple times, the KV operation can run multiple times; for deletes, decide on idempotency and handle not-found accordingly.

## 11. Common Errors and How to Diagnose Them

| Symptom | Causes to Check | Resolution |
| --- | --- | --- |
| `findById` returns `null` even though you think the document exists | Wrong ID, bucket/scope/collection, or TTL | Compare exact key and location, check expiry |
| `existsById` returns true, then `findById` finds nothing | Race with delete/update or expiration | Do not use exists as a lock, handle null |
| `removeById` reports not found | Key already deleted/expired by TTL or wrong location accessed | Classify not-found per API contract |
| Just deleted via KV but SQL++ still sees the record | Asynchronous index updates | Check scan consistency, consider `REQUEST_PLUS` |
| Accidentally deleted a newly updated version | Deleted by ID alone, ignoring CAS | Use CAS-checked delete or transactions when needed |
| Delete fails due to insufficient permissions | RBAC or business check failed | Verify bucket/scope/collection permissions and authorization |
| Timeout during delete | Server result may have succeeded but response was lost | Verify state before retrying, cap retry attempts |
| Service does not execute reactive query | Publisher not subscribed | Check framework subscription, do not call `block()` |

In production, monitor get/exists/remove latencies, not-found errors, CAS conflicts, timeouts, retries, and access permissions. Never log entire sensitive documents; log only identifiers protected according to system requirements.

## 12. Hands-On Practice

Use a test Couchbase instance with `appdata.commerce.orders`, and avoid running delete operations on production data.

1. Create `order::lab-a` and `order::lab-b`; leave `order::lab-missing` uncreated.
2. Use `findById` to read all three IDs, comparing the returned entity and the absent case.
3. Use `existsById` on all three IDs and record the booleans. Explain when to use exists instead of find.
4. Use `removeById` to delete `order::lab-b`, then re-check with `findById` and `existsById`.
5. Try deleting the same key a second time; verify the exact behavior/exception on your Spring Data version. Design an appropriate HTTP DELETE policy.
6. Create a race between a thread calling `existsById` and another thread deleting the same key. Observe why the existence result does not protect the subsequent operation.
7. In a test environment, read the document's CAS with the SDK, modify the document in another task, then try deleting with the old CAS to trigger a conflict.
8. Create a document with a short TTL and observe when `findById`/`existsById` transition to absent.
9. With WebFlux, write a `Mono<OrderDocument>` version for lookup by ID and test how `Mono.empty()` is handled.

**Self-assessment questions:**

- What do type and key determine in `findById(OrderDocument.class).one(id)`?
- Why does calling `existsById` before `findById` usually only add I/O?
- Why is `existsById` insufficient to guarantee deleting the exact document version you read?
- When can an HTTP DELETE still be valid even if the document is already gone?
- Why do these three operations not require a secondary index while `findByQuery` usually does?
- What are the differences among CAS, durability, and scan consistency in a document deletion scenario?

## References

- [Spring Data Couchbase — Template & Direct Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html)
- [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html)
- [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html)
- [Spring Data Couchbase — CouchbaseOperations Javadoc](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/CouchbaseOperations.html)
- [Couchbase Java SDK — Key-Value Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html)

> Fluent methods, options, and error mapping can vary across Spring Data Couchbase and Java SDK versions. When integrating into a project, consult the Javadoc for your exact dependency version and test against a real Couchbase Server; this lesson is learning content from STEP 4 and does not replace dedicated Content QA in a subsequent step.
