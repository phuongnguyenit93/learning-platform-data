# Choosing Key-Based Access When the Document Identifier Is Known

## 1. When the Document ID Is Already Known, Why Do People Still Write SQL++?

An endpoint receives an order code `O-2026-001`. The actual data resides at key `order::O-2026-001` in bucket `commerce`, scope `sales`, collection `orders`. If the service already knows this exact key, the natural read path is **Key-Value (KV)**, not a query filtering by ID.

In **Spring Data Couchbase**, you can go through `CouchbaseRepository.findById`, the `CouchbaseTemplate.findById` API, or `Collection.get` from the Couchbase Java SDK. All three options are more suitable than a typical SQL++ query when the requirement is simply to fetch a document by a known identifier.

The lesson **"Choosing Key-Based Access When the Document Identifier Is Known"** belongs to the **Performance** chapter of the **SPRING_DATA_COUCHBASE** module. The module aims to build a Couchbase data access layer using document mapping, repositories, `CouchbaseTemplate`, and SQL++ queries; and to design buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs to ensure performance, consistency, and operability.

After this lesson, you will be able to:

1. Explain the cost structure of a KV lookup versus a SQL++ query.
2. Choose an ID-based read API in Spring Data and the SDK.
3. Distinguish a document ID from a business ID without mixing up keyspaces.
4. Choose `get`, `exists`, `lookupIn`, or an ID-based mutation depending on the requirement.
5. Handle multiple IDs with bounded concurrency, especially when using Reactor.
6. Preserve CAS, expiry, authorization, and converter semantics when optimizing.
7. Measure p95/p99, network bytes, and cluster load before concluding that one read path is faster.

Examples follow compatible Spring Boot 3.x, Spring Data Couchbase 5.x, and Couchbase Java SDK 3.x patterns. Details of template signatures, derived queries, and options may vary across releases; always verify against the resolved dependencies and running server.

## 2. Two Access Paths with Different Goals

~~~mermaid
flowchart LR
    A["Spring service"] --> B{"Exact key and collection known?"}
    B -- "Yes" --> C["KV: get / exists / lookupIn / replace"]
    C --> D["Data service"]
    B -- "No" --> E["SQL++ Query"]
    E --> F["Query service"]
    F --> G["Index or query plan"]
    G --> D
    D --> H["Document or result"]
~~~

This is a conceptual diagram; the Query optimizer can select a key-based access path for SQL++ when keys are provided. The main difference: **a KV request does not need to send a SQL++ statement through the Query service and does not depend on a secondary index** for a key lookup.

SQL++ is designed to find multiple documents by predicates, joins, aggregations, ordering, and projections. If all you need to do is read a known key, the parse/plan/execute overhead of the Query service can be unnecessary extra work.

### 2.1. Do Not Claim Performance with a Single Generic Number

KV is usually simpler for exact-key lookups, but there is no guarantee of being "N times faster" in every environment. Latency also depends on:

- Number of round trips and client placement relative to the cluster.
- JSON payload size and decode/conversion cost.
- Contention on the key and the Data service.
- TLS, connection reuse, and wait times.
- Query plan, index, workload, and topology.
- How p50, p95, p99, and warm-up are measured.

**Start with KV by ID, then benchmark on the real workload.**

## 3. Rules for Choosing an API from Business Requirements

| Requirement | Preferred API to Evaluate | Reason |
| --- | --- | --- |
| Read an order by document ID | `repository.findById` or SDK `get` | KV lookup by key |
| Get mapped entity with converters | Repository/template find-by-ID | Preserves Spring Data mapping |
| Only need to know if key exists | SDK `exists` | Avoids fetching content |
| Read only a few fields of a large document | SDK `lookupIn` | Subdocument lookup by key |
| Replace JSON with CAS | SDK `replace` or mapper optimistic locking | Mutation by key/version |
| Delete by ID | SDK `remove` or repository `deleteById` | No filter query needed |
| List of 100 IDs | Multiple KV reads with bounded concurrency | No need to search IDs via index |
| Customer orders by status | SQL++/derived query | Document IDs not yet known |
| Top orders by amount | SQL++ and index | Involves predicate, sort, and limit |
| Revenue aggregation | SQL++ or Analytics as needed | Not a single-document lookup |
| Read session and refresh TTL | `getAndTouch` when policy **allows renewal** | Has side effect on expiry |

The first question is not "is repository or SDK faster", but **"are the document key and collection already known, or only an attribute?"**

## 4. A Document ID Only Has Meaning in the Right Keyspace

Example:

~~~text
Bucket: commerce
├── Scope: sales
│   ├── Collection: orders
│   │   └── order::O-2026-001
│   └── Collection: invoices
│       └── invoice::I-2026-001
└── Scope: checkout
    ├── Collection: carts
    │   └── cart::u-42
    └── Collection: sessions
        └── session::opaque-id
~~~

The same ID string can exist in multiple collections. Therefore, an exact lookup requires **bucket + scope + collection + document ID**.

If a client calls `commerce.checkout.carts.get("order::O-2026-001")`, a not-found result does not prove the order was deleted or its TTL expired. It may simply be reading the wrong collection.

### 4.1. A Business ID Is Not Necessarily the Document ID

JSON:

~~~json
{
  "orderId": "O-2026-001",
  "customerId": "u-42",
  "status": "PAID",
  "total": 150000
}
~~~

The document key might be `order::O-2026-001` or a different UUID. If using a stable prefix, construct the key via an explicit function:

~~~java
public final class OrderKeys {
    private OrderKeys() { }

    public static String fromBusinessId(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Order ID is required");
        }
        return "order::" + id;
    }
}
~~~

In production, you must validate ID format, tenant, and normalization. If the entity uses `@GeneratedValue`, a custom converter, or special key mapping, do not guess the key solely from the `orderId` field.

## 5. Designing Keys for Primary Access Patterns

| Design | Benefit | Caveats |
| --- | --- | --- |
| `order::<orderId>` | Direct order lookup | Unique ID, validate permissions |
| `cart::<userId>` | One active cart per user | Multi-tenant, concurrent updates |
| `session::<randomId>` | Token/ID lookup | High entropy, protect bearer token |
| Independent UUID | Does not expose business ID | Needs mapping/index to search by business ID |
| `tenant::<tenantId>::order::<orderId>` | Explicit tenant-bound key | Does not replace authorization |

If most requests search by `customerId` while the document key only contains `orderId`, an index on `customerId` is needed. Do not force every field into a key and turn it into a hard-to-maintain string.

A document ID serves identification; **it does not grant access permission**. An endpoint that knows an order ID must still verify that the caller has permission to read the order or belongs to the right tenant.

## 6. Mapping an Entity to a Specific Keyspace

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("sales")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    private String customerId;
    private String status;
    private long total;

    protected OrderDocument() { }

    public OrderDocument(
            String id, String customerId,
            String status, long total) {
        this.id = id;
        this.customerId = customerId;
        this.status = status;
        this.total = total;
    }

    public String getId() { return id; }
    public String getCustomerId() { return customerId; }
    public String getStatus() { return status; }
    public long getTotal() { return total; }
}
~~~

`@Id` is the property mapped to the **document key**. `@Scope` and `@Collection` select the namespace within the default bucket; they do not automatically create the keyspace on the server.

Spring Boot example:

~~~yaml
spring:
  couchbase:
    connection-string: "couchbases://cb.example.internal"
    username: "application-user"
    password: "inject-secret-in-real-deployment"
  data:
    couchbase:
      bucket-name: commerce
~~~

This configuration only illustrates connectivity. Production requires secret injection, proper cluster TLS/trust, and least-privilege RBAC.

## 7. `CouchbaseRepository.findById`: Default Choice When You Need the Entity

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
~~~

Service:

~~~java
import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
public final class OrderReadService {

    private final OrderRepository orders;

    public OrderReadService(OrderRepository orders) {
        this.orders = orders;
    }

    public Optional<OrderDocument> byBusinessId(String businessId) {
        String documentId = OrderKeys.fromBusinessId(businessId);
        return orders.findById(documentId);
    }
}
~~~

For lookups by document ID, Spring Data Couchbase `findById` normally goes through **key-based access**. It is advantageous when you need entity mapping, converters, and the repository abstraction.

**Mistake:** calling `findById(customerId)` when `customerId` is a JSON field rather than the document key. `Optional.empty()` only indicates that nothing was found for the passed key; it does not prove the customer has no orders.

### 7.1. Do Not Confuse "Empty" with Infrastructure Errors

`Optional.empty()` can happen because the key does not exist, was deleted, expired, or used the wrong namespace. However, timeouts, authentication failures, and mapping errors are **different situations**. Do not catch every exception and return empty to produce fake 404s during a cluster outage.

## 8. `existsById` and `deleteById`

Repositories support ID-based operations:

~~~java
boolean exists = orders.existsById(
        "order::O-2026-001"
);

orders.deleteById(
        "order::O-2026-001"
);
~~~

They generally use key-based execution paths in compatible versions, though you should verify exact behavior if the application uses custom mapping.

**Do not call EXISTS before GET just to fetch content**:

~~~java
// Unnecessary if the ultimate goal is to retrieve the entity.
if (orders.existsById(key)) {
    return orders.findById(key);
}
~~~

Two operations add a network round trip and introduce a race condition: the document could expire or be deleted between EXISTS and GET. If you need the entity, call `findById` directly. If you only need a boolean, EXISTS is the appropriate output.

Delete by ID also does not automatically verify ownership or business state; authorization must be handled separately.

## 9. `CouchbaseTemplate.findById`

When using the template instead of a repository, an ID-based entity read API is still available in compatible Spring Data versions:

~~~java
import org.springframework.data.couchbase.core.CouchbaseTemplate;

public final class OrderTemplateReader {

    private final CouchbaseTemplate template;

    public OrderTemplateReader(CouchbaseTemplate template) {
        this.template = template;
    }

    public OrderDocument load(String documentId) {
        return template.findById(OrderDocument.class)
                .one(documentId);
    }
}
~~~

This example follows the fluent `findById(...).one(...)` API in the Spring Data Couchbase 5.x line. If the version you are using has a different signature or return type, consult the Javadoc of the resolved dependency and adjust accordingly.

**Do not switch to SQL++ just because you chose the template.** The template provides both ID-based operations and condition-based query operations, serving two different purposes.

## 10. SDK `Collection.get`: Direct KV Read

Spring Data can expose SDK handles through `CouchbaseClientFactory`:

~~~java
import com.couchbase.client.java.Collection;
import org.springframework.data.couchbase.core.CouchbaseClientFactory;

public final class OrderKvGateway {

    private final Collection orders;

    public OrderKvGateway(CouchbaseClientFactory factory) {
        this.orders = factory.getBucket()
                .scope("sales")
                .collection("orders");
    }
}
~~~

Reading by key:

~~~java
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.json.JsonObject;

GetResult result = orders.get("order::O-2026-001");
JsonObject json = result.contentAsObject();

String status = json.getString("status");
Long total = json.getLong("total");
~~~

`Collection.get` is a **KV lookup**—it does not execute SQL++ and does not need a secondary index on `status` or `orderId` when the key is already known.

### 10.1. Caveats When Refactoring from Repository to SDK

Using SDK `JsonObject` directly does not automatically run Spring Data converters, `@Id`, `@Field`, `@Version`, or `@Document(expiry)`. An SDK update can drop type metadata, reset expiry, or cause schema drift if the code writes only partial JSON.

Therefore, optimizing a hot path with the SDK requires **cross-testing**: the repository creates the entity, SDK GET reads the expected content, SDK updates preserve critical metadata, and the repository can still decode the entity afterward.

## 11. Not-Found Case: `DocumentNotFoundException`

~~~java
import com.couchbase.client.core.error.DocumentNotFoundException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import java.util.Optional;

public Optional<JsonObject> findJson(
        Collection collection, String documentId) {
    try {
        return Optional.of(
                collection.get(documentId).contentAsObject());
    } catch (DocumentNotFoundException ignored) {
        return Optional.empty();
    }
}
~~~

This is one way to translate not-found into an optional. **Do not catch generic `Exception`** and return empty, because that can turn timeouts, RBAC errors, network outages, or corrupted data into "does not exist."

Not-found alone does not distinguish between a document that never existed, one that was `remove`d, one whose TTL expired, or a lookup against the wrong collection.

## 12. SDK `exists` When Only a Boolean Is Needed

~~~java
var result = orders.exists("order::O-2026-001");
boolean present = result.exists();
~~~

EXISTS can avoid transferring and decoding the entire JSON payload if the business output is just a boolean. However, it does not lock the document: immediately after the call, the key can still be modified or deleted.

If you must check that the status is `PAID` and then modify the order, EXISTS is **not enough**. You need to read the content and use CAS/transactions appropriate for the business logic.

## 13. `lookupIn` When Only a Few Fields of a Large JSON Document Are Needed

The Couchbase Java SDK supports subdocument lookups by key and JSON path:

~~~java
import java.util.List;
import com.couchbase.client.java.kv.LookupInSpec;
import com.couchbase.client.java.kv.LookupInResult;

LookupInResult read = orders.lookupIn(
        "order::O-2026-001",
        List.of(
                LookupInSpec.get("status"),
                LookupInSpec.get("total")
        )
);

String status = read.contentAs(0, String.class);
Long total = read.contentAs(1, Long.class);
~~~

This can reduce bandwidth compared to fetching a large order just to extract status/total. However, missing fields or invalid paths can produce errors; check the schema and handle results according to your SDK version.

**Do not overuse subdocument operations** for small documents or when most fields are needed. Subdocument operations also have overhead; benchmark with realistic sizes.

### 13.1. Difference from SQL++ Projection

- `lookupIn`: knows one document ID and a few paths.
- SQL++ projection: can find multiple documents by predicate and select a subset of fields.

Both reduce returned payload size in different ways, but they do not take the same Query/Index path.

## 14. SQL++ by `META().id`: Possible, Not Always Necessary

SQL++ example:

~~~sql
SELECT o.*
FROM `commerce`.`sales`.`orders` AS o
WHERE META(o).id = "order::O-2026-001";
~~~

The Query optimizer can recognize the ID predicate and use an efficient key-reading plan, avoiding a full scan. Still, the request goes through the Query service and SQL++ execution. If you only need a document whose key is already known, KV GET is typically simpler.

### 14.1. SQL++ `USE KEYS`

~~~sql
SELECT o.*
FROM `commerce`.`sales`.`orders` AS o
USE KEYS ["order::O-2026-001", "order::O-2026-002"];
~~~

`USE KEYS` allows specifying keys directly in a query, usually avoiding key lookup via a secondary index. Even so, this is **still SQL++**. It is appropriate if you also need projections or query constructs; do not confuse it with an SDK KV GET.

## 15. When SQL++ Is the Right Choice

| Requirement | Why a Single GET Does Not Solve It |
| --- | --- |
| Find orders by customerId and status | Individual order keys are unknown |
| Get the 20 latest orders | Filter, sort, and limit across many records |
| Monthly revenue statistics | Aggregation |
| Join order and shipment | Combine multiple documents |
| Multi-attribute search query | Requires predicates and indexes |
| Full-text or vector search | Requires specialized search capabilities |
| Large dataset reporting | Consider Query/Analytics/batch processing |

Example:

~~~sql
SELECT META(o).id AS id, o.status, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
  AND o.status = $status
ORDER BY o.total DESC
LIMIT 20;
~~~

This query needs an index matching the predicate/sort. It cannot be replaced by KV GET when the caller does not yet have the list of document IDs.

### 15.1. Derived Methods Other Than `findById`

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderSearchRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByCustomerIdAndStatus(
            String customerId, String status);
}
~~~

Field-based finder methods typically use SQL++/indexes; `findById` accesses by document key. Even on the same repository, these are two different access paths, so you cannot infer the response time of one method from the other.

## 16. Multiple Document IDs: Avoid Sequential GETs When Costly

A blocking loop performing GET on 100 keys creates many sequential operations:

~~~java
for (String id : orderIds) {
    var result = orders.get(id);
    process(result);
}
~~~

If network latency makes up a significant share, total duration can be high. One option is to run **multiple concurrent KV operations with a bound**.

### 16.1. `findAllById` via Repository

~~~java
Iterable<OrderDocument> found =
        repository.findAllById(orderIds);
~~~

Spring Data provides this abstraction, but **do not assume a single network round trip**. Measure the actual implementation version and typical batch sizes.

### 16.2. Reactor with Controlled Concurrency

~~~java
import java.util.List;
import com.couchbase.client.core.error.DocumentNotFoundException;
import com.couchbase.client.java.json.JsonObject;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

List<String> ids = List.of(
        "order::O-2026-001",
        "order::O-2026-002",
        "order::O-2026-003"
);

Flux<JsonObject> documents =
        Flux.fromIterable(ids)
                .flatMap(
                        id -> orders.reactive()
                                .get(id)
                                .map(r -> r.contentAsObject())
                                .onErrorResume(
                                        DocumentNotFoundException.class,
                                        ex -> Mono.empty()
                                ),
                        16
                );
~~~

`flatMap(..., 16)` is an example limiting the number of active inner publishers, not a universally optimal threshold for every cluster.

If input order must be preserved, `flatMap` does not guarantee ordering; consider `flatMapSequential` or attaching the ID to the result. Do not swallow timeouts into `Mono.empty()` and make a batch look complete despite failures.

### 16.3. Do Not Flood the Data Service

Concurrency of 16 per request does not mean 1,000 concurrent requests can each fan out 16 extra operations without impacting the cluster. Consider **total concurrency across all instances**, timeouts, CPU, rate limits, and node load.

## 17. Reactive Repository by ID

~~~java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactiveOrderRepository
        extends ReactiveCouchbaseRepository<OrderDocument, String> {
}
~~~

Service:

~~~java
import reactor.core.publisher.Mono;

Mono<OrderDocument> load(
        ReactiveOrderRepository repository, String orderId) {
    return repository.findById(
            OrderKeys.fromBusinessId(orderId));
}
~~~

A `Mono` represents an asynchronous pipeline; before subscription, the operation does not necessarily execute. Reactive does not automatically make the server process a single key faster, but it can help manage I/O and concurrency under suitable workloads.

Do not call `block()` on a WebFlux event loop. In synchronous Spring MVC, blocking access can still be appropriate if thread budgets and latencies are properly measured.

## 18. CAS: Read by Key Then Conditionally Write

~~~java
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.ReplaceOptions;

String key = "order::O-2026-001";
GetResult existing = orders.get(key);

var updated = existing.contentAsObject();
updated.put("status", "SHIPPED");

orders.replace(
        key,
        updated,
        ReplaceOptions.replaceOptions()
                .cas(existing.cas())
);
~~~

CAS prevents overwriting data based on a stale version. If another writer has modified the document, `replace` can report a conflict.

**Two caveats:**

1. `replace` sends back the **entire JSON**; preserve all fields, mapping metadata, and type information.
2. If the document has a TTL, a `replace` without specifying expiry may alter the expiry depending on server/operation semantics. Use `preserveExpiry(true)` or the appropriate option when business rules require keeping the expiration.

Spring Data `@Version` can handle optimistic locking through the mapper, whereas raw SDK JSON does not automatically inspect that Java annotation.

## 19. A GET Does Not Create a Multi-Document Transaction

A business workflow might need to update simultaneously:

~~~text
order::O-2026-001
inventory::SKU-001
payment::P-001
~~~

Knowing all three keys does not mean three KV mutations automatically form a transaction. Evaluate Couchbase transactions, outbox, or saga patterns based on consistency requirements and side effects.

Do not choose SQL++ just because you want "transactions," and do not choose KV just because it is "fast." Atomicity and consistency are separate requirements from the lookup path.

## 20. TTL, Not-Found, and GET-AND-TOUCH

KV GET does not ignore expiry metadata. When a document has logically expired, the result can be `DocumentNotFoundException`. A missing key is not necessarily due to TTL: it could be uncreated, `remove`d, or queried in the wrong collection.

Do not replace `get` with `getAndTouch` if you only intend to optimize reads:

~~~java
var cart = carts.getAndTouch(
        "cart::u-42",
        java.time.Duration.ofMinutes(30)
);
~~~

GET-AND-TOUCH both reads and **resets expiry**, which can unintentionally extend document lifetime. For OTPs, sessions, or reservations with fixed deadlines, this can become a security or business-logic bug.

Bucket/collection `maxTTL` still applies even when data is read via KV instead of SQL++.

## 21. KV Does Not Wait for Secondary Indexes

A lookup by document key runs through the KV/Data service and does not need GSI to reflect recent mutations. This is an important distinction when comparing with a field-based SQL++ query, especially right after an upsert.

SQL++ provides scan consistency options such as `NOT_BOUNDED` and `REQUEST_PLUS` to control index visibility requirements, which can increase query latency. **There is no need to apply SQL++ scan consistency to an SDK KV GET**, because it does not go through the same index path.

However, you still need to consider exact read contracts if the system uses replica reads, transactions, failover, or result caches. Do not claim that every read path always observes the exact same state at the same millisecond.

## 22. When You Do Use SQL++, Inspect the Query Plan

~~~sql
EXPLAIN
SELECT META(o).id AS id, o.status
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = "u-42";
~~~

Check:

- Which index is used?
- Is there an unintended primary/full scan?
- Can the predicate use the index?
- Does it fetch document content after the index scan?
- How are sorting and LIMIT executed?
- Are joins/aggregations increasing intermediate data volume?

Do not create a secondary index solely to support a use case that can be solved with a KV key lookup.

## 23. Large Documents: KV GET Still Pays Transfer Costs

A KV GET of a 1 MB document still costs network bandwidth and deserialization, even without going through the Query service.

Possible optimizations:

- Use `lookupIn` if only `status` or a single path is needed.
- Split frequently read metadata from large, rarely read payloads.
- Avoid storing entire transaction histories inside a single oversized document.
- Avoid repeatedly calling GET on the same document unnecessarily within a single request.
- Consider safe caching if reads repeat and data rarely changes.

Do not apply subdocument optimization blindly to 200-byte documents; benchmark first.

## 24. Hot Keys: Fast KV Path, Yet High Contention

A key such as:

~~~text
counter::global-checkouts
~~~

if updated concurrently by thousands of writers can become a hotspot, causing CAS conflicts and tail latency even though access is purely KV.

Solutions to consider based on consistency requirements:

1. Shard counters/aggregates by key or time bucket.
2. Reduce the number of mutations to the same document.
3. Use counter operations or an appropriate event model.
4. Batch results when eventual consistency is acceptable.
5. Monitor CAS retries and load distribution.

Do not design a single global giant document just because "reading by one key is very simple."

## 25. Reuse Connections and Collection Handles

Do not call `Cluster.connect()` per request and `disconnect()` right after GET. Creating a new client incurs connection, TLS, and resource management overhead and can degrade throughput.

In Spring Boot, use the Spring-managed client/factory, obtain a `Collection` handle once for reuse, and let `ApplicationContext` manage resource lifecycles.

Tuning KV timeouts, retry strategies, and SDK environments must be driven by metrics and SDK version—do not simply set huge timeouts to mask an overloaded cluster.

## 26. Caching by ID: Speed Up Without Returning Stale or Wrong Data

Rarely changing product data can be cached; order status or session state requires attention to consistency, revocation, and deadlines.

A cache key based solely on `orderId` can be wrong if order IDs are not unique across tenants or if the response depends on caller permissions. Include appropriate tenant/authorization context and design invalidation.

A cache hit is not a fresh KV GET. A cached session that has expired or been revoked in Couchbase can still be served if the cache TTL exceeds the business deadline. Optimizing hit rate never replaces access control and correctness.

## 27. Measure Before and After Optimization

| Metric | Key-Based Read | SQL++ |
| --- | --- | --- |
| p50/p95/p99 latency | Per KV operation | Per query and consistency |
| Throughput | KV req/s | Query req/s, plus involved services |
| Bytes transferred | Per JSON/subdocument | Per projection/result |
| App CPU | Decode and mapping | Parse result and mapping |
| Server load | Data service | Query/Index/Data depending on plan |
| Error rate | Not-found, KV timeout | Query timeout, index errors |
| Concurrency | In-flight KV operations | Query concurrency, queueing |
| Index dependency | None for key-based GET | May be required for predicates |

Benchmark scenarios should be separated:

~~~text
A. KV GET of a 2 KB document
B. KV GET of a 100 KB document
C. KV LOOKUP_IN of two fields in a 100 KB document
D. SQL++ WHERE META().id = single key
E. SQL++ USE KEYS with a list of 20 keys
F. 20 KV GETs with concurrency 4/16/32
G. SQL++ search by customerId with index
~~~

Test with the same dataset, topology, TLS, client count, warm-up, and realistic request volume. Do not compare a query returning 1,000 rows against a GET returning one document and claim the difference ratio comes from the framework.

### 27.1. Why Are p95/p99 Needed?

A low average can hide high tail latency when the server is under load, the network fluctuates, or a hot key is contended. For hot endpoints, p95/p99, timeout rate, and throughput under load are more useful metrics than a single local run.

## 28. Testing After Switching from Repository to SDK

An integration test should:

1. Generate a unique document key in the test collection.
2. Save the entity via the repository, going through real converters.
3. Verify `repository.findById(key)` reads back the exact entity.
4. Verify SDK `Collection.get(key)` reads the expected JSON in the same keyspace.
5. If using SDK updates, ensure the repository can still deserialize the entity.
6. Verify CAS/`@Version` if the entity uses optimistic locking.
7. Verify TTL/`@Document(expiry)` if the document has an expiry.
8. Clean up only the test's own keys.

Do not create raw JSON with the SDK and assume every entity mapper can read it: Spring Data may require type information and field conversions that hand-written JSON does not include.

### 28.1. Unit Testing the Key Factory

~~~java
import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.assertThat;

class OrderKeysTest {

    @Test
    void createsExpectedDocumentKey() {
        assertThat(OrderKeys.fromBusinessId("O-2026-001"))
                .isEqualTo("order::O-2026-001");
    }
}
~~~

Simple yet effective: a wrong key prefix causes lookups to fail rather than being a performance bug.

### 28.2. Test SQL++ Separately from KV

Testing repository `findById` does not prove derived queries work. If `findByCustomerIdAndStatus` is needed, you must provision an appropriate index, choose scan consistency per requirements, and verify the query plan independently.

## 29. Common Troubleshooting Matrix

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Have ID but query is slow | Unnecessary use of SQL++ | Try KV GET by key |
| `findById` returns empty | Passed business ID instead of document key | Verify key factory |
| SDK GET reports not-found | Wrong bucket/scope/collection or key gone | Check namespace, expiry, and deletes |
| EXISTS is true but immediate GET fails | Race condition between two operations | Remove redundant check, handle not-found |
| SDK reads OK but repository decode fails | Missing type metadata/field mapping | Align converter/schema |
| SDK update loses TTL | Not preserved or wrong options | Check expiry metadata |
| Derived query misses newly written data | Index consistency | Check Query plan, REQUEST_PLUS where appropriate |
| Query by customerId is very slow | Missing index or poor plan | Run EXPLAIN and add proper index |
| Reading 100 keys sequentially is slow | Cumulative network latency | Bounded concurrency |
| Reactive GET never runs | Not subscribed | Check pipeline and signals |
| Read-only API refreshes TTL | Used getAndTouch | Switch to plain GET |
| Update loses data | Replaced JSON missing fields or no CAS | Full content + CAS |
| Only one key has high latency | Hot key/CAS conflict | Review data model and mutation rate |
| Good p50 but users complain of slowness | High tail latency | Measure p95/p99, timeouts, load |
| Cache returns wrong user's data | Cache key/authorization lacks tenant | Isolate cache and verify permissions |
| Cluster outage reported as 404 | Caught all exceptions as empty | Distinguish not-found from timeouts |

## 30. Practice Scenario

A checkout application has:

~~~text
GET /orders/{orderId}
GET /customers/{customerId}/orders?status=PAID
GET /orders/{orderId}/status
POST /orders/{orderId}/ship
GET /carts/{userId}
GET /reports/revenue?month=2026-11
~~~

Keyspaces:

~~~text
commerce.sales.orders
commerce.checkout.carts
commerce.reporting.daily_totals
~~~

**Questions:**

1. For getting a single order, when should you use repository `findById` and when should you use SDK `get`?
2. If the `orderId` field differs from the document ID, why might `findById(orderId)` return empty?
3. What kind of SQL++/index does listing orders by `customerId` require?
4. Can reading only `status` from a large document use `lookupIn`?
5. When updating `status` concurrently across two requests, what does CAS solve?
6. Why should you not use `exists` followed by `get` to reduce errors?
7. If there are 50 keys, how should `flatMap` concurrency be bounded?
8. Is a `USE KEYS` query considered an SDK KV GET?
9. Why is `REQUEST_PLUS` unnecessary for a direct GET by key?
10. When switching from repository to SDK, what converter, expiry, and `@Version` aspects must be checked?
11. If order IDs are predictable, does key-based optimization reduce the need for authorization checks?
12. Propose a benchmark measuring p95/p99 latency, CPU, network bytes, and index dependency.

**Guidance:** when the keyspace + document ID are known, prefer KV; use SQL++ for predicates/joins/aggregations. Optimizations must preserve mapping, CAS, TTL, authorization, and concurrency, and be validated with benchmarks.

## 31. Production Checklist

- [ ] Distinguish document ID from business ID/JSON fields.
- [ ] Identify exact bucket/scope/collection.
- [ ] Choose ID-based `findById`/template when entity mapping is wanted.
- [ ] Use SDK `get` when direct KV JSON/options are needed.
- [ ] Use `exists` only when a boolean is genuinely all that is required.
- [ ] Never call EXISTS then GET if the end goal is retrieving content.
- [ ] Evaluate `lookupIn` when documents are large and only a few fields are needed.
- [ ] Do not use SQL++ solely to look up a single known key when KV suffices.
- [ ] Use SQL++ where appropriate: predicates, sorting, joins, aggregations.
- [ ] Check Query indexes/EXPLAIN when using derived queries.
- [ ] Read multiple keys with bounded concurrency.
- [ ] Reactive pipelines do not block the event loop.
- [ ] Handle CAS/`@Version` properly during updates.
- [ ] Mapping/type metadata is not lost when using raw SDK JSON.
- [ ] Do not alter TTL/`maxTTL` outside business policy.
- [ ] Read-only getters do not call `getAndTouch` unintentionally.
- [ ] Distinguish document-not-found from timeout/outage/RBAC errors.
- [ ] Enforce tenant/authorization checks even when the caller already knows the ID.
- [ ] Reuse Spring-managed client and collection handles.
- [ ] Key-based caches have proper invalidation and isolation.
- [ ] Measure p95/p99, throughput, bytes, and server load on realistic workloads.
- [ ] Regression-test the relevant repository, SDK, and SQL++ paths.

## 32. Summary

When the **exact document key and collection** are already known, the **Key-Value** path is the preferred choice for single-document operations: `CouchbaseRepository.findById`, `CouchbaseTemplate.findById`, or SDK `Collection.get`, `exists`, or `lookupIn`. There is no need to route a simple lookup through the Query service or a secondary index when KV fulfills it completely.

SQL++ remains the right tool when the caller only knows **search criteria**, needs to read multiple documents, filter/sort, join, or aggregate. Performance optimization is not just picking an API: it also involves key design, preserving converters, CAS/TTL, enforcing permissions, bounding reactive concurrency, and avoiding hot keys.

By measuring real access flows and testing after refactoring, the Spring Data Couchbase layer can leverage the advantages of ID-based KV access while maintaining system consistency, performance, and operability.
