# Fluent API: Choosing Operations, Entities, Options, and Result Retrieval

## Learning Objectives

After this lesson, you will be able to:

1. Read and construct **fluent API** call chains on `CouchbaseOperations`: select operation → select entity type → configure options → execute and retrieve results.
2. Choose appropriately between key-value (KV) operations and SQL++ queries, and among `insert`, `upsert`, `replace`, `save`, `find`, and `remove` based on business semantics.
3. Specify document ID, bucket/scope/collection, TTL, durability, and scan consistency options without confusing them with data inside the entity.
4. Understand the difference between `one(…)`, `all()`, and imperative/reactive return types; handle not-found, multiple results, and write conflict scenarios.
5. Organize readable service code, and know where to place logging, indexes, and tests to avoid performance or consistency issues.

**Module context.** In `SPRING_DATA_COUCHBASE`, Spring Data handles document mapping, repositories, `CouchbaseTemplate`, and SQL++. This lesson in the **Template** chapter goes deeper into using fluent operations when designing a Couchbase data access layer with buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive API choices. The content assumes you already have a Spring Boot application connected to Couchbase and understand the concept of a document ID.

## 1. What Is the Fluent API and What Problem Does It Solve?

A *Fluent API* is a design style that allows chaining consecutive configuration steps into a single expression, instead of passing every parameter into one long method. In Spring Data Couchbase, a call chain typically takes this form:

```java
CartDocument cart = operations
        .findById(CartDocument.class)  // 1. Choose operation and entity
        .inScope("commerce")           // 2. Select scope if overriding
        .inCollection("carts")         // 3. Select collection if overriding
        .one("cart::1001");            // 4. Execute by ID, receive result
```

In this example:

- `operations` is a bean of type `CouchbaseOperations`; `CouchbaseTemplate` is the implementation normally provided by Spring.
- `findById(CartDocument.class)` specifies **reading a document by key**, while telling Spring which `CartDocument` type to map the JSON into.
- `inScope("commerce")` and `inCollection("carts")` are **options for the current operation**; they are only valid when data administrators have created the corresponding scope/collection.
- `one("cart::1001")` is the **terminal operation**: the data access command is executed and the result is returned. If the document does not exist, a lookup by ID may return `null` in the imperative API.

Read a fluent chain by answering four questions: **What to do?** → **With which document type?** → **Where and under what policy?** → **Retrieve one or many results?**

```mermaid
flowchart LR
    A["CouchbaseOperations"] --> B["Select operation and entity"]
    B --> C["Options: scope / collection / expiry / durability / query"]
    C --> D["Terminal call: one(...) / all()"]
    D --> E["Java result or Mono / Flux"]
```

> **Principle:** A fluent chain is not a free-form DSL. Each operation type only supports the set of options and terminals appropriate to it. For example, `withExpiry` is for write operations that support expiry; `matching(Query)` is for queries; you cannot arbitrarily mix any methods from the API reference.

## 2. Step 1 — Choose the Operation Based on Business Requirements

Even though they all "write a document", their semantic differences matter more than line count:

| Goal | Common Fluent Call | Main Semantics | Secondary Index Needed? |
| --- | --- | --- | --- |
| Read by ID | `findById(T.class).one(id)` | Retrieve the exact document key | No |
| Check existence by ID | `existsById(T.class).one(id)` | Check whether a key exists in the collection | No |
| Create new and detect duplicate ID | `insertById(T.class).one(entity)` | Fails if ID already exists | No |
| Write with create-new **or** replace semantics | `upsertById(T.class).one(entity)` | May overwrite document with the same ID | No |
| Replace only an existing document | `replaceById(T.class).one(entity)` | Fails if document does not exist | No |
| Delete by ID | `removeById(T.class).one(id)` | Delete the specified key | No |
| Find by attributes | `findByQuery(T.class).matching(query).all()` | Query Service runs SQL++ | Usually yes |
| Save entity according to mapping state | `save(entity)` | Convenience method; behavior depends on version and context | No for ID-based operations |

For example, a service creating a new shopping cart should use `insert` to reject duplicate IDs. A data synchronization service allowed to overwrite may use `upsert`. When updating a document without accidentally creating a new one, consider `replace` along with CAS control.

### Key Differences Between KV and SQL++

Couchbase has multiple data access services. Given an exact key, a KV operation goes directly to the document in the collection. With a filter such as "all open carts for customer A", a SQL++ query is needed:

```java
Query query = Query.query(
        QueryCriteria.where("customerId").is("customer::42")
                .and("state").is("OPEN"));

List<CartDocument> carts = operations
        .findByQuery(CartDocument.class)
        .matching(query)
        .all();
```

The SQL++ query path has different planning, execution, and indexing costs compared to KV. Do not turn a "known ID" problem into a query to fetch a single document if no extra conditions are required.

## 3. Step 2 — Choose the Entity and Understand What Is Mapped

Calls like `findById(CartDocument.class)` and `findByQuery(CartDocument.class)` require a `Class<T>`, helping Spring Data know:

- Which Java properties the JSON maps to.
- Which field holds the Document ID.
- What the entity's default scope/collection is, if declared.
- Whether `@Version` is used to track CAS and optimistic locking.
- What data type the caller expects in the result.

Illustrative entity example:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("commerce")
@Collection("carts")
public class CartDocument {

    @Id
    private String id;

    @Field
    private String customerId;

    @Field
    private String state;

    @Field
    private long totalVnd;

    @Version
    private Long version;

    public CartDocument() {}

    public CartDocument(
            String id, String customerId, String state, long totalVnd) {
        this.id = id;
        this.customerId = customerId;
        this.state = state;
        this.totalVnd = totalVnd;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getCustomerId() { return customerId; }
    public void setCustomerId(String customerId) {
        this.customerId = customerId;
    }

    public String getState() { return state; }
    public void setState(String state) { this.state = state; }

    public long getTotalVnd() { return totalVnd; }
    public void setTotalVnd(long totalVnd) { this.totalVnd = totalVnd; }

    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }
}
```

Assuming the application configures bucket `appdata`, this entity points by default to `appdata.commerce.carts`. `@Id` maps the document key; `@Field` maps a JSON property; `@Version` holds Couchbase's **CAS** value to detect concurrent writes. CAS is not an incrementing version counter manually modified by the developer.

**Distinguishing type from instance:**

```java
// Read: select type when starting the operation, provide ID at execution.
CartDocument loaded = operations
        .findById(CartDocument.class)
        .one("cart::1001");

// Create: select type, provide the full entity at execution.
CartDocument created = operations
        .insertById(CartDocument.class)
        .one(new CartDocument(
                "cart::1002", "customer::42", "OPEN", 250_000L));
```

Do not pass `CartDocument.class` into `one(…)`, because `one(…)` in the operations above expects a **document ID** or an **entity instance**, respectively. Depending on the fluent branch, the Java compiler helps catch wrong argument types; however, the compiler cannot know whether an ID already exists in Couchbase.

### If Using `@Field("...")` or Selecting a Different Collection

A Java property name may differ from the JSON field name. With manual queries, pay attention to how Spring Data handles field name mapping and inspect the actual SQL++ query, especially with nested fields or aliases. Bucket, scope, and collection are document containers; they are not regular JSON attributes.

You can override the collection location for **a single** operation using `inScope` and `inCollection`. Do not let clients pass unchecked scope/collection name strings: that is a data partitioning and access control decision.

## 4. Step 3 — Attach Options Per Operation

The fluent API keeps the primary operation clear, then adds configuration only if business logic genuinely needs it. Options are expressed on a specific builder branch, not as global parameters applying to all queries.

### 4.1. Selecting Scope and Collection

```java
CartDocument cart = operations
        .findById(CartDocument.class)
        .inScope("commerce")
        .inCollection("carts")
        .one("cart::1001");
```

These override values apply only to the currently executing command. When the entity already has `@Scope("commerce")`, `@Collection("carts")` as in the example, you can normally omit those two calls for cleaner code. The scope/collection must exist and the account must have appropriate permissions.

### 4.2. TTL: How Long Does the Document Live?

For a temporary cart, you can request expiry at creation time:

```java
import java.time.Duration;

CartDocument shortLivedCart = operations
        .insertById(CartDocument.class)
        .withExpiry(Duration.ofHours(2))
        .one(new CartDocument(
                "cart::temp-19", "customer::42", "OPEN", 250_000L));
```

TTL is a document expiration policy, not an `expiresAt` field manually written into the JSON by the example. If expiry is also configured on `@Document` or the bucket, determine the precedence rules and how expiry is handled on updates. Do not apply TTL to records that require long-term retention without an explicit data lifecycle requirement.

### 4.3. Durability: Write Acknowledgment Level

```java
import com.couchbase.client.core.msg.kv.DurabilityLevel;

CartDocument durable = operations
        .insertById(CartDocument.class)
        .withDurability(DurabilityLevel.MAJORITY)
        .one(new CartDocument(
                "cart::1003", "customer::99", "OPEN", 149_000L));
```

`MAJORITY` specifies the durability acknowledgment level of the Couchbase cluster. This is a write policy and does not increase query filter accuracy. Higher durability may increase latency; choose only a level aligned with business requirements and actual topology.

### 4.4. Query Criteria, Limits, and Ordering

To fetch multiple documents by attributes, build a `Query` first and pass it into `matching(…)`:

```java
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;

Query query = Query.query(
        QueryCriteria.where("customerId").is("customer::42")
                .and("state").is("OPEN"))
        .limit(20);

List<CartDocument> result = operations
        .findByQuery(CartDocument.class)
        .matching(query)
        .all();
```

`limit(20)` caps the number of returned documents, but **does not guarantee ordering**. If stable pagination is needed, design a sort with deterministic tie-breakers, and consider the pagination strategy and corresponding index. Never concatenate user-supplied strings directly into SQL++ to avoid syntax errors and injection.

Example secondary index for the query above:

```sql
CREATE INDEX `idx_carts_customer_state`
ON `appdata`.`commerce`.`carts`(customerId, state);
```

Bucket `appdata`, scope `commerce`, and collection `carts` must be created before running this. This is an illustrative index; effectiveness must be verified using `EXPLAIN`/query plans, index status, and real data. Some queries generated by Spring Data also include entity-type metadata conditions, so inspect the actual SQL++.

### 4.5. Query Scan Consistency: Seeing Newly Written Data

KV reads by ID and SQL++ reads via indexes have different consistency characteristics. After a KV write succeeds, SQL++ using a secondary index may temporarily not see the change because indexes update asynchronously. When business logic needs the Query Service to wait for the index to catch up with relevant mutations before running, consider a scan consistency level such as `REQUEST_PLUS` on the query API supported by your Spring Data version.

`REQUEST_PLUS` typically increases latency and **does not automatically turn multiple independent operations into a transaction**. When you only need a single known ID, first evaluate whether a KV `findById` call already satisfies the requirement.

## 5. Step 4 — Terminal Operation and Return Types

In a fluent chain, the final call transitions from **describing the operation** to **executing it**. This is often the most confusing part because the same name `one` takes different arguments.

| Chain | Terminal Input | Expected Imperative Result |
| --- | --- | --- |
| `findById(CartDocument.class).one(id)` | ID, e.g., `"cart::1001"` | `CartDocument` or `null` if not found |
| `existsById(CartDocument.class).one(id)` | ID | Boolean indicating exists / does not exist |
| `insertById(CartDocument.class).one(cart)` | Entity with ID | Saved entity or exception |
| `upsertById(CartDocument.class).one(cart)` | Entity with ID | Saved entity or exception |
| `replaceById(CartDocument.class).one(cart)` | Entity with ID | Replaced entity or exception |
| `removeById(CartDocument.class).one(id)` | ID | Executes deletion; verify return contract per API version |
| `findByQuery(CartDocument.class).matching(query).all()` | Query passed to `matching` | `List<CartDocument>`; may be empty |

**Note:** Not every branch has `all()`. Some query branches have other terminals such as counting or retrieving a single record depending on the version/operation. Check the **return type on the operation interface** rather than inferring from the terminal name. In particular, do not assume a query's `one()` has the same logic and arguments as KV's `one(id)`.

### Empty Result vs. Exception

- ID not found when reading: the caller must handle `null` in the imperative API or `Mono.empty()` in the reactive API.
- Querying multiple documents with no matches: returns an empty list (or a `Flux` emitting no items), which can be a valid result.
- `insert` with an existing ID, `replace` with a non-existent ID, timeout, connection loss, missing permissions, or stale CAS: these are error conditions that need dedicated handling and should not be coerced into "no data".
- When a terminal requires a single query result, define behavior if multiple records actually exist; do not use it in place of a uniqueness constraint design.

Avoid catching broad `Exception` and returning `null`, as that loses information needed to distinguish business errors from infrastructure failures.

## 6. Complete Service Example: Each Method Expresses Clear Semantics

The following pattern places fluent calls in the data access layer. The `CartDocument` entity was declared in section 3; the service receives `CouchbaseOperations` via constructor injection.

```java
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Optional;

import org.springframework.data.couchbase.core.CouchbaseOperations;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;
import org.springframework.stereotype.Service;

@Service
public class CartStore {

    private final CouchbaseOperations operations;

    public CartStore(CouchbaseOperations operations) {
        this.operations = operations;
    }

    // Create new: duplicate ID must fail, not silently replace an old cart.
    public CartDocument create(CartDocument cart) {
        return operations.insertById(CartDocument.class).one(cart);
    }

    // Read via KV by ID, does not execute SQL++.
    public Optional<CartDocument> find(String id) {
        return Optional.ofNullable(
                operations.findById(CartDocument.class).one(id));
    }

    // Uses @Version (CAS) to detect concurrent updates.
    public CartDocument changeState(String id, String newState) {
        CartDocument cart = find(id)
                .orElseThrow(() -> new NoSuchElementException(
                        "Cart not found: " + id));

        cart.setState(newState);
        return operations.save(cart);
    }

    // Query by attributes, requires a corresponding index.
    public List<CartDocument> findOpenByCustomer(String customerId) {
        Query query = Query.query(
                QueryCriteria.where("customerId").is(customerId)
                        .and("state").is("OPEN"))
                .limit(20);

        return operations.findByQuery(CartDocument.class)
                .matching(query)
                .all();
    }

    public boolean exists(String id) {
        return operations.existsById(CartDocument.class).one(id);
    }

    public void delete(String id) {
        operations.removeById(CartDocument.class).one(id);
    }
}
```

Illustrative application flow:

```java
CartDocument newCart = new CartDocument(
        "cart::1001", "customer::42", "OPEN", 500_000L);

CartDocument saved = cartStore.create(newCart);

Optional<CartDocument> found = cartStore.find(saved.getId());

CartDocument checkedOut = cartStore.changeState(
        saved.getId(), "CHECKED_OUT");

List<CartDocument> openCarts =
        cartStore.findOpenByCustomer("customer::42");
```

In the snippet above, if `findOpenByCustomer` is called immediately after changing state, the index-based query might not yet reflect the latest mutation. If a stronger read-after-write contract is needed, choosing KV or scan consistency should be decided based on actual requirements.

### Decisions the Service Must Make Beyond Fluent Syntax

- **ID:** standardize key generation rules such as `cart::1001`; avoid putting fields used in important queries solely inside the key if a JSON index is needed.
- **Validity:** validate business state transitions before writing; `save` itself does not know whether `OPEN → CHECKED_OUT` is allowed.
- **Concurrency:** `@Version` stores CAS from the read. If data changes before `save`, `OptimisticLockingFailureException` may occur. Retry only after re-reading and recomputing the change.
- **Deletion:** define idempotency policy and how "no longer exists" is reported per the application contract.
- **Result size:** keep `limit` reasonable and grounded in index design, especially when serving public APIs.

## 7. Comparing Imperative and Reactive Directly at the Terminal

Spring Data Couchbase has two API families. The idea of choosing operations and entities is similar, but **how results are received differs**.

| Imperative `CouchbaseOperations` | Reactive `ReactiveCouchbaseOperations` |
| --- | --- |
| `findById(T.class).one(id)` → entity or `null` | `findById(T.class).one(id)` → `Mono<T>` |
| `findByQuery(T.class).matching(query).all()` → `List<T>` | `findByQuery(T.class).matching(query).all()` → `Flux<T>` |
| Method completes then returns a value / throws an error | Publisher emits items, completion signal, or error upon subscription |
| Suitable for standard synchronous processing | Suitable for non-blocking I/O pipelines, WebFlux, and Reactor |

Example:

```java
import org.springframework.data.couchbase.core.ReactiveCouchbaseOperations;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public class ReactiveCartReader {

    private final ReactiveCouchbaseOperations operations;

    public ReactiveCartReader(ReactiveCouchbaseOperations operations) {
        this.operations = operations;
    }

    public Mono<CartDocument> find(String id) {
        return operations.findById(CartDocument.class).one(id);
    }

    public Flux<CartDocument> findOpenByCustomer(String customerId) {
        Query query = Query.query(
                QueryCriteria.where("customerId").is(customerId)
                        .and("state").is("OPEN"))
                .limit(20);

        return operations.findByQuery(CartDocument.class)
                .matching(query)
                .all();
    }
}
```

In the reactive API, an expression returning `Mono`/`Flux` only describes the pipeline; data access takes place when there is a subscription. Do not call `block()` on a WebFlux processing thread to force it into imperative style. If you need to combine multiple operations, use operators like `flatMap`/`then` and plan for errors, backpressure, and retries; composing multiple publishers does not automatically guarantee a multi-document transaction.

## 8. Common Misconceptions When Writing Fluent Chains

### "Calling `one` means it is guaranteed to return exactly one document"

Incorrect. `findById`'s `one(id)` may find nothing. `insert` or `replace`'s `one(entity)` may fail due to ID, CAS, permissions, or timeout. Always read the contract of each operation.

### "`findById` and `findByQuery` are just two ways of writing CRUD"

They go through two different access paths. KV by ID does not need a secondary index; SQL++ by condition depends on indexes and has different latency/scan consistency characteristics.

### "If `@Scope`/`@Collection` are present, you must still call `inScope`/`inCollection`"

No. Annotations are how you specify the default location. Fluent overrides are useful when an operation genuinely needs a different collection; arbitrary overrides easily cause bugs accessing the wrong dataset.

### "`upsert` is the safest choice for all write operations"

`upsert` can overwrite a document with the same ID. Creating data requiring uniqueness should use `insert`. Modifying data under concurrency should consider `@Version`/CAS with `save` or an appropriate mechanism per API.

### "`limit(20)` means the first page has a stable order"

No. Queries without an explicit order do not commit to a stable list across runs. Pagination design requires consistent sort criteria, indexes, and pagination strategy.

### "With high durability, queries immediately see changes"

Durability handles write acknowledgment policy; scan consistency addresses waiting for indexes to update for SQL++. These two are independent.

### "Chaining two fluent calls creates a transaction"

No. Two `operations.insertById(...).one(...)` calls are two separate operations. If business logic requires atomicity across multiple documents, you must use the corresponding Couchbase transaction mechanism, with appropriate configuration and retry handling.

## 9. Operational Errors: Reading the Fluent Chain to Find the Failing Layer

| Symptom | Where to Check in the Chain | Diagnostic Action |
| --- | --- | --- |
| Document not found by ID | `findById`, `inScope`, `inCollection`, `id` value | Verify the exact key and collection location |
| New write reports duplicate ID | `insertById`, key generation rules | Distinguish valid ID conflict from an unintended overwrite attempt |
| Replace or save fails | `replaceById`/`save`, `@Version`/CAS | Re-read entity; check for concurrent mutations |
| Query reports missing index or is too slow | `findByQuery`, `matching(query)` | Check actual query text, ONLINE indexes, `EXPLAIN` |
| Just wrote but query does not see it | SQL++ scan consistency | Evaluate `REQUEST_PLUS` or KV read by ID |
| Document disappears after a while | `withExpiry`, `@Document`, bucket expiry | Check actual TTL and expiry update policy on writes |
| Writes slower than expected | `withDurability`, cluster/SDK | Measure p95/p99, timeouts, topology, durability, and node load |
| Reactive does not run or runs repeatedly | Unsubscribed publisher or multiple subscriptions | Inspect pipeline and subscription points, avoid `block()` |

For real production systems, monitor KV and Query Service latencies separately, CAS conflict counts, timeouts, result counts, index wait times, and retry rates. Do not log entire documents if they contain sensitive data.

## 10. Guided Hands-On Exercise

Assuming Couchbase already has bucket `appdata`, scope `commerce`, collection `carts`, and access permissions, perform the following:

1. Create three carts with different IDs using `insertById`. Try creating one of the IDs again to observe the error compared to `upsertById`.
2. Use `findById` and `existsById` on an existing ID and a non-existent ID. Record the exact return types.
3. Use `withExpiry(Duration.ofMinutes(5))` when creating a test cart. Observe the expiration time and confirm other carts are unaffected.
4. Create a secondary index for `customerId, state`, then run `findByQuery(...).matching(...).all()` with `limit(20)`. Inspect `EXPLAIN`.
5. Use `@Version` to have two threads read the same document, then both change `state`. Identify which operation gets a CAS conflict, and try designing a proper retry.
6. Port the read-by-ID method to `ReactiveCouchbaseOperations`; observe `Mono.empty()` when the key is missing and how a controller subscribes to the publisher.
7. Write a function choosing the appropriate operation for three business cases: **creating a new cart**, **sync allowed to overwrite**, **filtering carts by customer**. Explain each choice by existence conditions, index requirements, and terminal type.

**Self-check questions:**

- Looking at `operations.findByQuery(CartDocument.class).matching(query).all()`, which parts are the operation, entity, options, and terminal?
- Why can't you replace `findById(...).one(id)` with `findByQuery(...).matching(query).all()` while ignoring cost/query consistency?
- For data at risk of contention, why must you care about CAS before deciding on `replace` or `save`?
- Why can't `Mono<CartDocument>` be used like `CartDocument` in imperative code?

## References

- [Spring Data Couchbase — Template & direct operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html)
- [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html)
- [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html)
- [Spring Data Couchbase — API `CouchbaseOperations`](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/CouchbaseOperations.html)
- [Couchbase Server — Indexes and SQL++](https://docs.couchbase.com/server/current/learn/services-and-indexes/indexes/indexes.html)

> **On versions:** Method names and specific options may change across Spring Data Couchbase branches. In actual implementation, check against your exact dependency version, especially builder options for durability, expiry, scope/collection, and scan consistency. This lesson explains semantics and provides common fluent patterns; it does not replace integration testing against your Couchbase cluster.
