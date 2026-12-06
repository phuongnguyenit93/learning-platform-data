# MongoRepository and the Appropriate Scope of Derived Query Methods

## Learning Objectives

After this lesson, you will be able to:

- Explain the role of **Spring Data MongoDB**, `MongoRepository<T, ID>`, and how Spring parses method names to generate MongoDB queries (*derived query methods*).
- Write simple, explicit methods using Java properties: lookup by business key, equality/range filters, existence checks, counts, limiting initial results, sorting, and pagination.
- Distinguish **syntactic correctness of method names** from **database query optimization**; use compound indexes and `explain` to verify.
- Identify expressiveness limits: grouped `AND/OR` conditions, aggregation pipelines, atomic updates, keyset pagination, dynamic queries, transactions, and complex business logic.
- Choose when to use `@Query`, `MongoTemplate`, custom repositories, or specialized adapters instead of stretching method names.
- Design repositories safely for **multi-tenant** systems, avoiding unauthorized cross-tenant reads/writes; handle nulls, Optionals, projections, `Page`/`Slice`, and optimistic locking.
- Test both **Spring Data's parser** and actual MongoDB behavior via integration tests, not mocks alone.

## 1. The Place of MongoRepository in NoSQL Access Architecture

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications may use MongoDB for documents, Redis for key-value/cache, Cassandra for wide-column, and Neo4j for graphs. This lesson belongs to the **Spring Data MongoDB** chapter and focuses on writing the **MongoDB** access layer using Spring Data.

An ordering application has an `orders` collection. We often ask:

1. Does an order with `tenantId + orderId` exist?
2. Which order is `SO-2026-0117` for tenant `shop-a`?
3. What are the `PAID` orders for this tenant, newest first?
4. How many orders does a customer have within a time range?
5. When two requests transition an order's status simultaneously, how do we prevent them from overwriting each other?

Questions (1)–(4) are mostly **relatively stable read queries**. Spring Data can generate queries from **method names**. However, question (5) involves **conditional updates** and concurrency: you should not try to "solve" it with a `findBy...` method name alone.

~~~mermaid
flowchart TD
    Api[Controller / Consumer] --> Service[Application service]
    Service --> Port[Order query / command port]
    Port --> Repo[Spring Data MongoRepository]
    Port --> Custom[Custom adapter / MongoTemplate]
    Repo --> Driver[MongoDB Java Driver]
    Custom --> Driver
    Driver --> DB[(MongoDB)]
~~~

`MongoRepository` reduces boilerplate for common query operations. It does **not** replace query pattern design, schema design, indexing, isolation, authorization, or cache/sync strategies with other stores.

## 2. Setting Up a Minimal Java Model and Repository

### 2.1. Dependencies

For a Spring Boot application using the **blocking/synchronous** access path, the standard starter is:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-mongodb</artifactId>
</dependency>
~~~

Library versions are managed by **Spring Boot dependency management**. Do not arbitrarily mix incompatible versions of Spring Data MongoDB, MongoDB Java Driver, and Spring Boot. If the application uses reactive access, use the appropriate reactive starter and abstraction (`ReactiveMongoRepository`); do not assume blocking `MongoRepository` will become non-blocking.

Example development connection configuration:

~~~yaml
spring:
  data:
    mongodb:
      uri: ${MONGODB_URI}
~~~

Do not hard-code production passwords/URIs in source code, logs, or deployment docs. Manage credentials with a secret manager, enforce least-privilege MongoDB roles, and configure appropriate timeouts.

### 2.2. Document Entity

An illustrative Java 17 model:

~~~java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.mapping.Document;

enum OrderStatus {
    NEW, PAID, SHIPPED, CANCELLED
}

@Document(collection = "orders")
public class OrderDocument {
    @Id
    private String id;

    private String tenantId;
    private String orderNoCanonical;
    private String customerId;
    private OrderStatus status;
    private Instant createdAt;
    private long totalAmountMinor;
    private boolean deleted;

    @Version
    private Long version;

    protected OrderDocument() {
        // For mapping mechanism.
    }

    public OrderDocument(
            String id, String tenantId,
            String orderNoCanonical, String customerId,
            OrderStatus status, Instant createdAt,
            long totalAmountMinor) {
        this.id = id;
        this.tenantId = tenantId;
        this.orderNoCanonical = orderNoCanonical;
        this.customerId = customerId;
        this.status = status;
        this.createdAt = createdAt;
        this.totalAmountMinor = totalAmountMinor;
        this.deleted = false;
    }

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getOrderNoCanonical() {
        return orderNoCanonical;
    }
    public String getCustomerId() { return customerId; }
    public OrderStatus getStatus() { return status; }
    public Instant getCreatedAt() { return createdAt; }
    public long getTotalAmountMinor() {
        return totalAmountMinor;
    }
    public boolean isDeleted() { return deleted; }
    public Long getVersion() { return version; }

    public void changeStatus(OrderStatus nextStatus) {
        this.status = nextStatus;
    }
}
~~~

The example stores `_id` as a string like `"o-117"`, `createdAt` as `Instant`, and money in **minor units** rather than `double`. For string IDs that look like 24-character hex ObjectIds, Spring Data has ID type-conversion rules; verify the mapping or use `@MongoId(FieldType.STRING)` when exact BSON string preservation is required.

`@Version` is used to support **optimistic locking** in appropriate Spring Data mapping operations. It does **not** mean every manual update command or external datastore outside MongoDB automatically checks the version.

### 2.3. Extending MongoRepository

~~~java
import org.springframework.data.mongodb.repository.MongoRepository;

public interface OrderRepository
        extends MongoRepository<OrderDocument, String> {
}
~~~

From `MongoRepository<OrderDocument, String>`, we get familiar operations such as:

| API | Purpose | Warning |
| --- | --- | --- |
| `findById(id)` | Look up by ID | Does not automatically enforce `tenantId` |
| `findAll()` | Read all documents | Dangerous for large or multi-tenant collections |
| `save(entity)` | Save new or existing entity with ID | Has entity replacement semantics; consider version and omitted fields |
| `deleteById(id)` | Delete by ID | Does not automatically verify tenant/business permissions |
| `existsById(id)` | Check existence by ID | Does not prove caller is authorized to view/edit |
| `count()` | Count entire collection | Not a per-tenant count |

**Having access to a method in code does not mean that method is safe for a multi-tenant API.** If a controller calls `repository.findById(userSuppliedId)` without checking the tenant, the application may expose another tenant's resources.

## 3. How Does Spring Data Derive Queries from Method Names?

### 3.1. Concept: Subject and Predicate

A method:

~~~java
List<OrderDocument>
findByTenantIdAndStatus(
        String tenantId, OrderStatus status);
~~~

is parsed by Spring Data as:

~~~text
findBy   TenantId   And   Status
^        ^                ^
subject  property         property
~~~

In this model, the MongoDB query means:

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  status: "PAID"
});
~~~

The fields in the method name are **Java entity properties**, not necessarily identical to the BSON field names stored in the database. If you have:

~~~java
@org.springframework.data.mongodb.core.mapping.Field("order_no")
private String orderNoCanonical;
~~~

then the method name remains `findByOrderNoCanonical(...)`. Spring Data mapping translates the **Java property** to the MongoDB field `order_no`; do not write `findByOrder_no(...)` just because the BSON name has an underscore.

### 3.2. When Are Derived Queries Built and Validated?

Spring Data creates repository proxies and parses query methods during repository initialization according to bootstrap/configuration mode. When a property name does not exist or the structure is invalid, the application typically fails during bean/query creation rather than producing a "lucky guess" query.

A **syntactically valid** name can still generate a slow query or incorrect business logic. Spring only assists with syntax mapping; it does not know that `status` must follow a state machine or that `tenantId` must come from an authenticated principal.

### 3.3. Example Methods

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface OrderRepository
        extends MongoRepository<OrderDocument, String> {

    Optional<OrderDocument> findByTenantIdAndId(
            String tenantId, String id);

    Optional<OrderDocument> findByTenantIdAndOrderNoCanonical(
            String tenantId, String orderNoCanonical);

    List<OrderDocument> findByTenantIdAndStatus(
            String tenantId, OrderStatus status);

    List<OrderDocument>
    findTop10ByTenantIdAndStatusOrderByCreatedAtDescIdAsc(
            String tenantId, OrderStatus status);

    List<OrderDocument>
    findByTenantIdAndCreatedAtGreaterThanEqualAndCreatedAtLessThan(
            String tenantId, Instant fromInclusive,
            Instant untilExclusive);

    boolean existsByTenantIdAndOrderNoCanonical(
            String tenantId, String orderNoCanonical);

    long countByTenantIdAndStatus(
            String tenantId, OrderStatus status);
}
~~~

Intended contracts:

- `findByTenantIdAndId`: looks up by both ID and tenant, avoiding direct use of `findById` from requests.
- `findByTenantIdAndOrderNoCanonical`: order by business code. **`Optional` does not guarantee uniqueness**; a unique compound index should be created in the database.
- `findTop10By...OrderBy...`: limits to at most 10, sorting newest first then by ID ascending for deterministic ordering when timestamps tie.
- `findBy...GreaterThanEqual...LessThan`: clearly expresses the time interval **`[fromInclusive, untilExclusive)`**, useful for daily/monthly boundaries.
- `existsBy...`: only a point-in-time existence check; it **does not protect** against concurrent requests racing between check and creation.
- `countBy...`: counts matching the filter, incurring query/counting cost; does not replace indexes or summary tables at large scale.

For multi-item lists, always consider bounding the size. `List<OrderDocument> findByTenantIdAndStatus(...)` above is used to **explain syntax**, and should not be used unbounded in a production endpoint with millions of orders.

## 4. Common Keywords and How to Read Method Names

### 4.1. Equality, Comparisons, and Value Sets

| Method Pattern | Expressed Condition | Notes |
| --- | --- | --- |
| `findByTenantId` | `tenantId = ?` | Equality |
| `findByTenantIdAndStatus` | Both equalities hold | Avoid omitting tenant |
| `findByStatusIn` | Status belongs to passed collection | Large sets cause large queries; bound input |
| `findByCreatedAtGreaterThan` | `createdAt > ?` | Conditional range |
| `findByCreatedAtGreaterThanEqual` | `createdAt >= ?` | Inclusive bound |
| `findByCreatedAtLessThan` | `createdAt < ?` | Exclusive bound |
| `findByTotalAmountMinorBetween` | Value lies between two bounds per parser support | For explicit boundary control, prefer explicit operators |
| `findByCustomerIdIsNull` | Matches null per mapping/query | MongoDB has null/missing semantics to consider separately |
| `findByCustomerIdIsNotNull` | Queries non-null per generated semantics | Do not assume field exists validly per schema |

You cannot deduce that a query is "business-correct" purely from keyword names. For example, `Between` or `IsNull` have specific semantics in Spring Data and MongoDB; verify the generated BSON query/fixtures, especially when the product requires strict time boundaries or distinguishing **missing fields** from **fields storing null**.

### 4.2. Booleans and Deletion State

With `boolean deleted`:

~~~java
List<OrderDocument> findByTenantIdAndDeletedFalse(
        String tenantId);

List<OrderDocument>
findByTenantIdAndDeletedFalseAndStatus(
        String tenantId, OrderStatus status);
~~~

Here `DeletedFalse` typically generates a condition where field `deleted` equals `false`. If legacy data **lacks the `deleted` field**, it will not necessarily be selected as false; you must have migration rules or an explicit query for legacy records.

Do not use `findByTenantIdAndStatus(...)` in an API meant for "active orders only" if that code omits the soft-delete filter. You can define a **dedicated query port** or view repo/adapter to reduce the risk of forgetting the predicate.

### 4.3. Sorting in Method Names

~~~java
List<OrderDocument>
findByTenantIdAndStatusOrderByCreatedAtDescIdAsc(
        String tenantId, OrderStatus status);
~~~

The `OrderByCreatedAtDescIdAsc` portion expresses a static order:

~~~javascript
{ createdAt: -1, _id: 1 }
~~~

`IdAsc` in the example points to Java property `id`, which maps to `_id`. A unique ID tie-breaker ensures stable ordering for unchanged data.

Drawback: if an API supports many different sort modes, adding a long method name for **each sort combination** becomes hard to maintain. In such cases, `Pageable`/`Sort` with an allowlist or `MongoTemplate` may be a better fit.

### 4.4. `Top`/`First` and Uniqueness

~~~java
Optional<OrderDocument>
findFirstByTenantIdAndOrderNoCanonical(
        String tenantId, String orderNoCanonical);
~~~

`First` only means at most one result; it **does not enforce uniqueness**. If two documents share the same order number, the application may silently pick one instead of detecting corrupt data. When an invariant requires order numbers to be unique per tenant, a **database unique compound index** must be the actual enforcement layer.

Similarly, `findTop10...` limits the returned results but does not guarantee a cheap query if MongoDB has to scan and sort huge numbers of documents due to a missing index.

### 4.5. Text, Contains, and Ignore Case

You may encounter methods such as:

~~~java
List<OrderDocument> findByTenantIdAndCustomerIdContaining(
        String tenantId, String fragment);
~~~

However, **substring/regex queries and case-insensitive searches** on strings may not utilize B-tree indexes efficiently, especially when the pattern lacks a fixed prefix. This illustrates why **a valid method does not equal an optimal query**.

If the requirement is free-text search, relevance ranking, synonyms, or tokenized Vietnamese search, consider a **specialized text/search index** rather than chaining multiple `ContainingIgnoreCase` clauses into one method name. Check collation, input escaping, and the query plan of the chosen solution.

## 5. When Method Names Become Misleading

### 5.1. AND/OR and Tenant Scope

Suppose the business requirement is:

> Within a tenant, find orders with status `PAID` **or** belonging to customer `c-21`.

Correct logic:

\[
tenantId = T \;\land\; (status = PAID \;\lor\; customerId = C)
\]

A seemingly reasonable but **dangerous** method:

~~~java
List<OrderDocument>
findByTenantIdAndStatusOrCustomerId(
        String tenantId,
        OrderStatus status,
        String customerId);
~~~

How the method name describes the condition can be interpreted as:

~~~text
(tenantId = T AND status = PAID)
OR
(customerId = C)
~~~

The `customerId = C` branch **is no longer constrained by tenant**. This is not merely a readability issue: in a multi-tenant system, it can leak data.

Do not stretch method names to express arbitrary parenthesization. Use `@Query`, `Criteria`, or split business cases into clearly scoped queries.

### 5.2. `@Query` for Grouped Conditional Expressions

~~~java
import java.util.List;
import org.springframework.data.mongodb.repository.MongoRepository;
import org.springframework.data.mongodb.repository.Query;

interface ScopedOrderSearchRepository
        extends MongoRepository<OrderDocument, String> {

    @Query("""
        {
          'tenantId': ?0,
          '$or': [
            { 'status': ?1 },
            { 'customerId': ?2 }
          ]
        }
        """)
    List<OrderDocument> findInTenantByStatusOrCustomer(
            String tenantId,
            OrderStatus status,
            String customerId);
}
~~~

`?0`, `?1`, `?2` are positional parameter bindings handled by Spring Data, not direct string concatenation of user input into the query. For complex queries, test both **OR branches** and verify that tenant scope cannot be escaped.

Still, `@Query` is a **static query**. If there are dozens of optional filters, each field having its own rules plus dynamic sorting, a huge JSON string can become just as hard to maintain as a long method name.

### 5.3. Why Derived Methods Cannot Express Everything

| Problem | Is a Derived Method Appropriate? | Option to Consider |
| --- | --- | --- |
| `tenantId + orderNo` equality | Very suitable | `findByTenantIdAndOrderNoCanonical` |
| A few fixed AND conditions | Suitable | Derived method + tests |
| Simple range and common sort | Usually suitable | Derived + Pageable/Sort/index |
| Nested OR inside AND, complex tenant scope | Error-prone and verbose | `@Query`, `Criteria` |
| Many optional filters | Combinatorial explosion of method names | `MongoTemplate`/query builder |
| Aggregation: group, sum, lookup, facet | Not a strength of derived queries | `@Aggregation`/MongoTemplate |
| Keyset pagination with mixed sort directions | Difficult or awkward | `Criteria` with `$or` |
| Conditional atomic `$inc`, `$set`, `$unset` | Finding data first does not replace atomic writes | `MongoTemplate.updateFirst`/driver |
| Bulk writes and update pipelines | Not suitable | `MongoTemplate`/driver |
| Multi-document transactions | Not created merely by find methods | Configured Transaction API/manager |
| Search relevance, text score, vector | Specialized queries | Dedicated search API/index, pipeline |
| Custom collation/hint/explain | Limited | Template/driver and plan measurement |

**Abstraction selection principle:** use the **simplest tool that clearly expresses the full intent, is safe, and is testable**. Do not force a use case through multiple find-then-save round trips out of "repository convenience" when the database can handle it atomically in a single command.

## 6. Projections, Pageable, Page, and Slice

### 6.1. Do Not Return the Entire Document When the Screen Needs Only a Few Fields

A document may contain shipping addresses, internal notes, or sensitive information. A list API might only need `id`, `orderNoCanonical`, `createdAt`, `totalAmountMinor`.

Spring Data supports **interface-based projections**:

~~~java
import java.time.Instant;

interface OrderSummaryView {
    String getId();
    String getOrderNoCanonical();
    Instant getCreatedAt();
    long getTotalAmountMinor();
}
~~~

The repository can declare:

~~~java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

interface OrderListRepository
        extends MongoRepository<OrderDocument, String> {

    Slice<OrderSummaryView> findByTenantIdAndDeletedFalseAndStatus(
            String tenantId, OrderStatus status, Pageable pageable);
}
~~~

Projections restrict the data that the repository **exposes through the interface** and in many situations can reduce the fields MongoDB needs to retrieve. However, how many fields the database actually fetches depends on the projection type (closed/open, nested, expressions), mapping, and framework version; inspect the actual query and `explain` before claiming a "covered query".

For public APIs, defining `OrderSummaryView` **does not replace** mapping to a response DTO and enforcing tenant/authorization checks. An open projection using expressions or nested mapping may require reading more data than anticipated.

### 6.2. Pageable for Dynamic Sort and Limit

~~~java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Sort;

Pageable requestPage = PageRequest.of(
        0, 20,
        Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.asc("id")));

Slice<OrderSummaryView> page =
        orderListRepository
            .findByTenantIdAndDeletedFalseAndStatus(
                    tenantId, OrderStatus.PAID, requestPage);
~~~

`PageRequest.of(0, 20, ...)` uses **0-based page numbering**. `Sort` uses Java property names (`id`, `createdAt`), and Spring Data maps them to BSON `_id`/corresponding fields.

Do not let callers pass arbitrary sort field strings used directly by the backend. Whitelist `createdAt`, `id`, or sort modes backed by designed indexes; avoid letting a request trigger a sort on an unindexed or restricted field.

### 6.3. `Page` or `Slice`?

| Type | Useful Features | Trade-offs |
| --- | --- | --- |
| `List<T>` | Easy to use, no pagination metadata | Doesn't know if more pages exist; risks unbounded reads if no limit is applied |
| `Page<T>` | Content, total elements/pages per paging semantics | Often requires a count query/total cost; results can change between count and content queries |
| `Slice<T>` | Content and indicator of whether a next page exists | No total page count; suited for "Load more" |
| Custom cursor/keyset query | Continues from sort key, avoids deep offsets | Must design cursor and consistency contract explicitly |

A "load more" API typically only needs `Slice`. If the UI requires page numbers and total result counts, consider `Page` and the cost of counting. Traditional `Pageable` primarily represents **offset/page number**; do not confuse it with keyset pagination just because it has a stable sort.

### 6.4. `Pageable` Does Not Guarantee Immutable Data

Between two requests:

~~~text
Page 0: A, B, C
A new order X is inserted at the top
Page 1 via offset: C, D, E
~~~

Item `C` may appear twice due to **position shifting**. Even though `Page` and `Slice` have helpful metadata, they do not automatically provide a shared MongoDB snapshot across HTTP requests.

When lists are long, change continuously, and require sequential traversal, consider **keyset pagination**. This typically goes beyond the scope of a short derived method.

## 7. Index Design: The Parser Does Not Replace the Query Planner

### 7.1. Compound Index for a Query Pattern

Query:

~~~java
Slice<OrderSummaryView>
findByTenantIdAndDeletedFalseAndStatus(
        String tenantId, OrderStatus status, Pageable pageable);
~~~

with sort `createdAt DESC, id ASC`, aligns with a candidate index:

~~~javascript
db.orders.createIndex(
  {
    tenantId: 1,
    deleted: 1,
    status: 1,
    createdAt: -1,
    _id: 1
  },
  { name: "orders_tenant_active_status_created_id" }
);
~~~

`tenantId`, `deleted`, `status` are equality filters; `createdAt` and `_id` serve ordering. The equality–sort–range heuristic is useful, but does not replace selectivity analysis and data statistics.

A clean method name does not mean the backend automatically creates the corresponding index. Without an index, the query may perform a **collection scan** or sort many documents before returning a small page.

### 7.2. Unique Index for Business Keys

If each tenant must not have two orders with the same `orderNoCanonical`:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, orderNoCanonical: 1 },
  { name: "ux_tenant_order_number", unique: true }
);
~~~

`existsByTenantIdAndOrderNoCanonical(...)` **does not replace** a unique index. Two requests can concurrently observe `exists=false` and both call `save`; the database must enforce the invariant at insert/update time.

You can also declare `@CompoundIndex` on the entity, but automatic index creation from annotations depends on configuration (auto-index creation should not be assumed to be always enabled) and deployment lifecycle. For production, manage planned index migrations/rollouts, check for duplicate data, and verify index existence before opening traffic.

### 7.3. Measure with `explain`, Do Not Guess

An equivalent query in mongosh:

~~~javascript
db.orders.find(
  {
    tenantId: "shop-a",
    deleted: false,
    status: "PAID"
  },
  {
    _id: 1,
    orderNoCanonical: 1,
    createdAt: 1,
    totalAmountMinor: 1
  }
).sort({
  createdAt: -1, _id: 1
}).limit(20).explain("executionStats");
~~~

Examine:

- `winningPlan` and the chosen index.
- `totalKeysExamined`, `totalDocsExamined`, `nReturned`.
- Whether there are unexpected sort or fetch stages.
- Results for large tenants, common statuses, and deep pages.
- **API-wide** p50/p95/p99 latency, not just `executionTimeMillis` of a single explain run.

`IXSCAN` does not automatically mean fast; an index scan examining hundreds of thousands of keys to return 20 documents is still a signal to investigate. If a query has multiple OR conditions or uses regex, measure its plan separately.

### 7.4. Indexes Do Not Handle Sharding on Their Own

In a sharded cluster, a query may still be routed to multiple shards if the filter does not target the shard key. A compound secondary index can still speed up processing **on each shard**, but does not guarantee single-shard targeting.

Choosing shard keys, indexes, and query patterns are related but distinct decisions. You must measure **routing, scanning, and merging** in distributed deployments.

## 8. When to Use `@Query`?

`@Query` fits when the query structure is **static and has expressions** that method names cannot express concisely.

### 8.1. Intentional AND/OR Grouping

~~~java
@Query("""
    {
      'tenantId': ?0,
      'deleted': false,
      '$or': [
        { 'status': ?1 },
        { 'customerId': ?2 }
      ]
    }
    """)
List<OrderDocument> findActiveInTenantMatchingStatusOrCustomer(
        String tenantId, OrderStatus status, String customerId);
~~~

Note that `@Query` can still produce a method returning an **unbounded list**. For production, add `Pageable`, a query limit, or an appropriate result-capping policy.

### 8.2. Selecting Only Specific Fields with `fields`

~~~java
@Query(
    value = "{ 'tenantId': ?0, 'status': ?1 }",
    fields = "{ '_id': 1, 'orderNoCanonical': 1, 'createdAt': 1 }"
)
List<OrderDocument> findLightweightOrders(
        String tenantId, OrderStatus status);
~~~

The **danger** in this example is that results are mapped to `OrderDocument` despite only a few fields being fetched. Unloaded fields may receive `null`/default values. If those **partially populated** objects are passed to `save`, the application risks **overwriting or losing data**.

In production code, prefer an appropriate projection DTO/interface or read via `MongoTemplate` into a dedicated type; do not reuse a partial entity as a full aggregate.

### 8.3. Do Not Turn `@Query` into SQL-Style String Concatenation

Avoid:

~~~java
// Anti-pattern: building a query by concatenating untrusted input.
String query = "{ 'tenantId': '" + userInput + "' }";
~~~

Use parameter binding and field/operator allowlists. For dynamic queries with many optional conditions, `MongoTemplate` and `Criteria` help construct structured BSON; still, restrict filterable fields and bound query cost.

### 8.4. Aggregation Is Not Just a Multi-Condition Find

A requirement like "total amount per customer each month, top 10 only" requires `$match`, `$group`, `$sort`, `$limit`, and sometimes `$lookup`. This is no longer an ordinary derived `findBy...`.

Spring Data offers options such as `@Aggregation`, `Aggregation` via `MongoTemplate`, or direct driver usage when specialized capabilities are needed. Decide based on readability, testability, and performance requirements, not on the character count of an annotation.

## 9. When to Use MongoTemplate and Custom Repositories?

### 9.1. Structured Dynamic Filters

Suppose an API has optional filters:

~~~text
tenantId: required, from security context
status: optional
customerId: optional
createdAtFrom: optional
createdAtUntil: optional
maxTotalAmountMinor: optional
sort: one of the supported modes
pageSize: hard-capped
~~~

Do not create a separate derived method for every subset of the six filters. Use `MongoTemplate`:

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.domain.Sort;

record OrderFilters(
        String tenantId,
        OrderStatus status,
        String customerId,
        Instant fromInclusive,
        Instant untilExclusive) {}

final class MongoOrderSearchAdapter {
    private final MongoTemplate mongo;

    MongoOrderSearchAdapter(MongoTemplate mongo) {
        this.mongo = mongo;
    }

    List<OrderDocument> search(OrderFilters f, int limit) {
        if (f.tenantId() == null || f.tenantId().isBlank()) {
            throw new IllegalArgumentException("Tenant required");
        }
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Limit 1..100");
        }

        Criteria c = Criteria.where("tenantId")
                .is(f.tenantId())
                .and("deleted").is(false);

        if (f.status() != null) {
            c.and("status").is(f.status());
        }
        if (f.customerId() != null) {
            c.and("customerId").is(f.customerId());
        }
        if (f.fromInclusive() != null
                || f.untilExclusive() != null) {
            Criteria range = c.and("createdAt");
            if (f.fromInclusive() != null) {
                range.gte(f.fromInclusive());
            }
            if (f.untilExclusive() != null) {
                range.lt(f.untilExclusive());
            }
        }

        Query query = Query.query(c)
                .with(Sort.by(
                        Sort.Order.desc("createdAt"),
                        Sort.Order.asc("id")))
                .limit(limit);

        return mongo.find(query, OrderDocument.class);
    }
}
~~~

In this code, `tenantId` and `deleted=false` are **always** included in the query; optional filters only narrow the results further. Never take `tenantId` from an unverified raw request, or let clients pass arbitrary property names to avoid out-of-contract queries.

### 9.2. Keyset/Seek Pagination Is Awkward with Derived Methods

With sort:

~~~javascript
{ createdAt: -1, _id: 1 }
~~~

Coming after cursor `(createdAt=T, _id=I)` means:

\[
(createdAt < T)
\;\lor\;
(createdAt = T \land \_id > I)
\]

Combining **tenant AND status AND grouped OR** is a classic case where `Criteria` is much easier to read than a method name.

~~~java
import java.time.Instant;
import org.springframework.data.domain.Sort;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;

record SeekCursor(Instant createdAt, String id) {}

static Query buildSeekQuery(
        String tenantId, OrderStatus status,
        SeekCursor after, int limit) {

    if (tenantId == null || tenantId.isBlank()
            || status == null || limit < 1 || limit > 100) {
        throw new IllegalArgumentException("Invalid query");
    }

    Criteria scope = Criteria.where("tenantId").is(tenantId)
            .and("deleted").is(false)
            .and("status").is(status);

    Criteria c = scope;
    if (after != null) {
        Criteria afterPoint = new Criteria().orOperator(
                Criteria.where("createdAt").lt(after.createdAt()),
                new Criteria().andOperator(
                        Criteria.where("createdAt").is(after.createdAt()),
                        Criteria.where("id").gt(after.id())));
        c = new Criteria().andOperator(scope, afterPoint);
    }

    return Query.query(c)
            .with(Sort.by(
                    Sort.Order.desc("createdAt"),
                    Sort.Order.asc("id")))
            .limit(limit + 1);
}
~~~

In a `Query` mapped to `OrderDocument`, Java property `id` maps to BSON `_id`. When using `MongoTemplate` with raw `Document.class`, verify actual field names and use `_id` as appropriate. Here we assume IDs are consistently stored as strings and `createdAt` as BSON Date.

The query reads **`limit+1`** items to determine if more pages exist; return at most `limit` items and build the cursor from the **last returned item**, not the sentinel element. Cursors should be bound to tenant, status, sort mode, and expiration, and signed or stored server-side to prevent tampering.

**Important note:** keyset pagination is better than deep offsets for long ordered lists, yet it **does not create a snapshot** across requests. Documents whose sort key or status changes can shift positions; the application must clearly define the expected consistency level.

### 9.3. Atomic Updates Must Put Conditions Inside the Write Command

To transition `NEW -> PAID` only when version is 7:

~~~java
import com.mongodb.client.result.UpdateResult;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

final class MongoOrderUpdateAdapter {
    private final MongoTemplate mongo;

    MongoOrderUpdateAdapter(MongoTemplate mongo) {
        this.mongo = mongo;
    }

    boolean markPaid(
            String tenantId, String orderId,
            long expectedVersion) {

        Query filter = Query.query(
                Criteria.where("id").is(orderId)
                        .and("tenantId").is(tenantId)
                        .and("status").is(OrderStatus.NEW)
                        .and("version").is(expectedVersion));

        Update update = new Update()
                .set("status", OrderStatus.PAID)
                .inc("version", 1L);

        UpdateResult result = mongo.updateFirst(
                filter, update, OrderDocument.class);
        return result.getMatchedCount() == 1;
    }
}
~~~

This is an **atomic update on a single document**. When two requests arrive with the same expectedVersion, only the request whose filter still matches performs the update.

Returning `false` is not enough to say "order does not exist": it might be wrong tenant, already transitioned, or stale version. The application service must classify it according to security and HTTP contracts. When manually constructing an `Update` and **incrementing version explicitly**, avoid accidentally incrementing it a second time; understand the mapping/version behavior of the Spring Data version in use. Also classify post-write timeouts as potentially unknown outcomes rather than blindly retrying.

### 9.4. Custom Repository Fragments

When the application wants a clean business interface while the implementation uses Template, you can split out a **repository fragment**:

~~~java
interface OrderAdvancedQueries {
    // Invoked by the application when queries exceed derived methods.
    OrderPageSlice seekPaidOrders(
            String tenantId, SeekCursor after, int pageSize);
}

interface OrderRepository extends
        MongoRepository<OrderDocument, String>,
        OrderAdvancedQueries {
    // Simple derived methods here.
}
~~~

In the implementation, follow the `OrderAdvancedQueriesImpl` convention or configure the repository fragment per the Spring Data version. Do not leak raw `Query`/`Criteria` across application services if you want to preserve domain boundaries; the port should describe the **query intent**, while the adapter handles execution details.

`OrderPageSlice` in the example is an **application-defined result type** (items, nextCursor, hasMore); it is a design interface, not a built-in Spring Data class.

## 10. `save`, `@Version`, and Repository Write Limits

### 10.1. `save` Is Not a Field-by-Field PATCH

Suppose two requests read the same `OrderDocument`:

~~~text
A reads version=7, wants to edit note.
B reads version=7, wants to change status.
A save(entity snapshot)
B save(entity snapshot)
~~~

If save replaces the document from a stale snapshot without concurrency control, one change can overwrite the other. `save` on a mapped entity **does not mean** updating only the field the UI just touched.

Spring Data MongoDB can enforce **optimistic locking** via `@Version`:

~~~java
@Version
private Long version;
~~~

When Spring Data saves an entity whose version no longer matches, it can throw `OptimisticLockingFailureException` instead of silently overwriting. Requires writes with **acknowledged write concern** to observe the outcome. Exact behavior and code paths must be verified with integration tests on the deployed Spring Data/MongoDB versions.

### 10.2. Application Code for Optimistic Conflict

~~~java
import org.springframework.dao.OptimisticLockingFailureException;

enum UpdateStatusOutcome {
    APPLIED, CONFLICT
}

UpdateStatusOutcome changeStatusWithLoadedEntity(
        OrderDocument order,
        OrderStatus nextStatus,
        OrderRepository repository) {

    order.changeStatus(nextStatus);
    try {
        repository.save(order);
        return UpdateStatusOutcome.APPLIED;
    } catch (OptimisticLockingFailureException ex) {
        return UpdateStatusOutcome.CONFLICT;
    }
}
~~~

This is a **simplified** example of handling an optimistic conflict when saving an existing entity. The application must still verify state transitions, edit permissions, ID and tenant, missing entities, timeouts, or other errors. Do not catch all `DataAccessException` instances and report `CONFLICT`: connection failures and mapping errors are not version conflicts.

**When not to use save?** When the requirement is `$inc` on a counter, `$unset` on a field, updating only a few fields, CAS on prior state, or multi-document updates, `MongoTemplate`/driver usually expresses the intent more accurately and with lower risk than read–modify–write via an entity snapshot.

### 10.3. Transactions Do Not Automatically Span Multiple Repository Calls

~~~java
repository.save(order);
otherRepository.save(payment);
~~~

Two independent calls **do not automatically** form a multi-document ACID transaction. If a use case requires both to succeed or roll back together, configure MongoDB transactions, `MongoTransactionManager`/sessions suitable for a supported topology, and define the transaction boundary properly.

Even with an internal MongoDB transaction, subsequent updates to Redis caches or Cassandra/Neo4j tables **are not inside the MongoDB transaction**. Use outbox/CDC or reconciliation workflows when synchronizing multiple stores.

### 10.4. `@Version` Does Not Replace Idempotency

Suppose a points-crediting request commits, but the response is lost; the client retries by loading the fresh entity and crediting points again. `@Version` may not detect that this is the **same business operation running twice**. Avoiding duplicate effects requires an **operation ID/idempotency key** and deduplication logic at the authoritative source.

Do not conflate guarantees:

| Guarantee | Typical Mechanism |
| --- | --- |
| Do not overwrite a stale snapshot | Version/CAS |
| Do not create duplicate business keys | Unique index |
| Do not execute the same command twice | Idempotency key/operation ledger |
| Do not read overly stale cache when deciding | Appropriate read path/consistency |
| Commit/roll back multiple documents together | Configured and supported transaction |

## 11. Nulls, Optional, Nested Properties, and Mapping

### 11.1. Optional Represents Absence of Results, Not a Query Error

~~~java
Optional<OrderDocument> result =
        repository.findByTenantIdAndId("shop-a", "o-117");
~~~

`Optional.empty()` upon a successful query means **no document matched the filter during that read**. It does not mean:

- MongoDB timed out.
- The caller is authorized to read all tenants.
- The document does not exist on any replica at any point in time.
- Redis cache necessarily holds or lacks the same data.

Query or infrastructure errors must be propagated as distinct exceptions/outcomes. Do not catch an exception and return `Optional.empty()`.

### 11.2. Null Has Specific Semantics in MongoDB

In MongoDB, an equality check against `null` typically matches both **BSON null fields and missing fields**. If the use case must distinguish between:

- `field` is absent.
- `field` exists and is BSON `null`.
- `field` exists with a concrete value.

then methods like `findBySomeFieldIsNull` may not express enough. Use explicit queries with `$exists`, `$type`, inspect schemas, and test data covering both cases.

Example:

~~~javascript
// Field does not exist.
db.orders.find({ note: { $exists: false } });

// Field exists and holds BSON null.
db.orders.find({
  note: { $exists: true, $type: "null" }
});
~~~

Note: if using a partial DTO, a Java `null` field **does not reveal** whether the BSON field was missing or stored as null; mapping can lose presence information.

### 11.3. Nested Property Paths and Method Names

Suppose:

~~~java
class DeliveryAddress {
    private String city;
}

class OrderDocument {
    private DeliveryAddress deliveryAddress;
}
~~~

A method name can express nested property queries, e.g.:

~~~java
List<OrderDocument> findByDeliveryAddressCity(String city);
~~~

When multi-level names become ambiguous due to overlapping property prefixes, Spring Data supports **underscore syntax to separate traversal points** in query methods, e.g., `findByDeliveryAddress_City(...)`. However, prefer unambiguous Java property names and test bootstrap/queries instead of relying on the parser to resolve ambiguities.

Do not query deeply across many nested objects simply because a method name can express it: evaluate document schema, multikey indexes, cardinality, and actual query cost.

### 11.4. Enum, Instant, and BSON Types

Spring Data mapping can convert enum `OrderStatus.PAID` to a BSON value according to configured converters. `Instant` usually maps to BSON Date with corresponding precision. Avoid manually constructing raw BSON queries comparing `"PAID"` strings if the system uses a different converter or inconsistent legacy data.

For `_id`, verify the mapping of `String`, `ObjectId`, and UUID/Binary. A properly derived query name **still returns 0 documents** if the filter value's BSON type does not match the stored data.

## 12. Error Handling, Performance, and Observability

### 12.1. Classifying Technical Errors Properly

| Situation | Signal | How Application Should Handle |
| --- | --- | --- |
| No document matches filter | `Optional.empty()` | Not found per scope/consistency contract |
| Duplicate business key | `DuplicateKeyException` or relevant error code | Conflict, or idempotency reconciliation |
| Stale entity save with `@Version` | `OptimisticLockingFailureException` | Conflict, re-read and re-evaluate |
| Query timeout | Relevant Spring `DataAccessException`/driver cause | Dependency timeout, do not fake empty |
| Data stored with invalid schema | Mapping/conversion error | Internal data error, not 404 |
| MongoDB write sent but ACK lost | Timeout/write concern error | Outcome unknown, reconcile before retry |
| Unbounded large result set | Memory pressure/high latency | Bound results, stream/page, and index |

Spring Data typically provides **exception translation** into the `DataAccessException` hierarchy. Do not decide purely on a broad exception name; know which operation was sent, whether the driver already retried internally, and whether the business action is idempotent.

### 12.2. `existsBy...` Before `save` Still Has a Race

~~~java
if (!repository.existsByTenantIdAndOrderNoCanonical(tenant, no)) {
    repository.save(order);
}
~~~

Two concurrent requests can both see `false` and then both create records. A **unique index** is the final safeguard; the application catches duplicates and interprets them per operation/payload. This also shows why a clean method name does not replace **transaction/constraint semantics**.

### 12.3. Metrics Worth Observing

| Metric | Purpose |
| --- | --- |
| `repository_query_duration` p50/p95/p99 | Observe latency per query pattern |
| `mongo_keys_examined_per_result` | Detect excessive index key scanning |
| `mongo_docs_examined_per_result` | Detect excessive document fetching |
| `repository_page_size` | Track how large requested pages are |
| `mongo_duplicate_key_total` | Rate of unique constraint collisions |
| `mongo_optimistic_conflict_total` | Update contention |
| `mongo_read_timeout_total` | Reads failing due to timeout |
| `mongo_write_unknown_total` | Writes requiring reconciliation |

Do not attach raw tenant IDs, user IDs, order IDs, or queries containing sensitive data to high-cardinality metric labels. Use stable operation names, backend, outcome, and query shape.

### 12.4. Choosing Methods Based on Real Cost

A repository with 5 short methods can generate 5 query shapes with different index needs. Every index increases write overhead and disk/RAM usage. So whenever adding a new method:

1. Record the filter/sort/projection/limit shape and call frequency.
2. Determine if an existing index already serves the query.
3. Run `explain` on data with production-like distribution.
4. Measure end-to-end latency and concurrent load.
5. Consider a separate read path if query characteristics differ significantly.
6. Set result size limits and timeout policies.

**Adding a method to an interface does not mean query design is complete.**

## 13. Testing Derived Query Repositories

### 13.1. Unit Tests for Services, Integration Tests for Repositories

Unit tests with a mocked repository can verify:

- Tenant is correctly taken from the security context.
- Service passes the right status, time bounds, and Pageable.
- Mapping `Optional.empty()` to not found follows the contract.
- Optimistic locking conflicts map to stable error codes.

However, mocks **do not** prove that `findByTenantIdAndStatusOrderByCreatedAtDescIdAsc` is parsed properly by Spring or that MongoDB returns the right results. To test real queries, run integration tests against real MongoDB and Spring Data repositories.

### 13.2. Integration Test Example with `@DataMongoTest`

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import java.time.Instant;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.mongo.DataMongoTest;

@DataMongoTest
class OrderRepositoryIntegrationTest {
    @Autowired
    private OrderRepository repository;

    @BeforeEach
    void clean() {
        // Only use an isolated test database/collection.
        repository.deleteAll();
    }

    @Test
    void methodNameFiltersTenantAndSortsDeterministically() {
        Instant t = Instant.parse("2026-11-29T08:00:00Z");

        repository.save(new OrderDocument(
                "o-b", "shop-a", "SO-B", "c-1",
                OrderStatus.PAID, t, 5000L));
        repository.save(new OrderDocument(
                "o-a", "shop-a", "SO-A", "c-1",
                OrderStatus.PAID, t, 4000L));
        repository.save(new OrderDocument(
                "o-c", "shop-b", "SO-C", "c-1",
                OrderStatus.PAID, t, 9000L));

        var results = repository
                .findTop10ByTenantIdAndStatusOrderByCreatedAtDescIdAsc(
                        "shop-a", OrderStatus.PAID);

        assertThat(results)
                .extracting(OrderDocument::getId)
                .containsExactly("o-a", "o-b");
    }
}
~~~

`@DataMongoTest` configures a Spring Data MongoDB test slice, but by itself **does not guarantee a MongoDB server exists**. Tests need an explicitly provisioned independent MongoDB environment (e.g., Testcontainers or a dedicated test database with a clear lifecycle). Never run `deleteAll` on a real database or share one with other workers' data.

For tests requiring transactions, failover, or replica lag, the test topology must match MongoDB's requirements; mocks or standalone MongoDB are insufficient to validate cluster capabilities.

### 13.3. Mandatory Test Suite

| Scenario | Expectation |
| --- | --- |
| Two orders with same timestamp, different IDs | Sort uses deterministic tie-breaker |
| Two tenants with same `orderNoCanonical` | Tenant-scoped lookup returns correct record, no data leak |
| Unique index on `(tenantId, orderNoCanonical)` | Duplicate inserts in the same tenant are rejected |
| `DeletedFalse` with missing legacy field | Behavior verified, migration planned if needed |
| One null field and one missing field | `IsNull` query tested against contract |
| `PAID` and `SHIPPED` statuses | Method filters enum accurately |
| Range `[from, until)` | Start bound included, end bound excluded |
| Small Pageable page size | Page bounded, order accurate |
| Projection DTO | Internal fields not leaked |
| Multiple OR filters | Does not escape tenant scope |
| Stale entity `save` with `@Version` | Appropriate optimistic conflict |
| Stale version `MongoTemplate.updateFirst` | MatchedCount=0, no overwrite |
| MongoDB timeout | Not converted into not found |
| Keyset query with many identical timestamps | No skipped/duplicated items on static data |
| Heavy load, common status | Query uses suitable index, latency controlled |

### 13.4. Query Plan and Schema Tests Are Not Unit Tests

A repository method might pass in a test with 20 documents yet become **very slow** for a tenant with a million records. Therefore you need to:

- Verify indexes exist in the deployment environment.
- Inspect query shapes and `explain`.
- Seed representative data, including large tenants and skewed status distributions.
- Test with matching MongoDB, driver, and Spring Data versions.
- Verify ID/Instant/enum mappings and legacy schemas, not just data created by new code.

Do not infer performance from `@DataMongoTest` passing on a tiny collection.

## 14. Synthesis Scenario: Equipment Management Service

A Java application manages equipment across multiple factories. MongoDB stores:

~~~json
{
  "_id": "pump-07",
  "tenantId": "factory-a",
  "siteId": "site-2",
  "status": "ACTIVE",
  "installedAt": "2026-09-15T09:00:00Z",
  "critical": true,
  "deleted": false,
  "version": 5
}
~~~

Requirements:

1. Look up a device by `tenantId + id`.
2. List 30 `ACTIVE` devices for a tenant, ordered by `installedAt DESC, id ASC`.
3. Check if any `ACTIVE` device exists at a site.
4. Find devices matching `(status=ACTIVE OR critical=true)` while **strictly** belonging to the current tenant and not deleted.
5. An administrator transitions status from `ACTIVE` to `MAINTENANCE` only if version is unchanged.
6. Support dynamic filters including site, status, installedAt range, critical flag, and multiple sort modes.
7. Paginate across more than a million devices, avoiding deep scans/offsets.

### 14.1. Categorizing the Right Tools

| Requirement | Recommended Tool | Why |
| --- | --- | --- |
| (1) Lookup by tenant + ID | Derived `findByTenantIdAndId` | Simple equality, clear scope |
| (2) List single status/static sort | Derived + `Pageable`/`Slice` or `Top` | Readable, needs compound index |
| (3) Existence check | Derived `existsByTenantIdAndSiteIdAndStatus` | Simple existence query |
| (4) OR group inside tenant/deleted AND | `@Query` or `Criteria` | Prevents scope escape from precedence |
| (5) Versioned update | `MongoTemplate.updateFirst` or entity `@Version` per business need | Protects condition atomically |
| (6) Dynamic filters and sort modes | `MongoTemplate`/custom adapter | Avoids method name explosion |
| (7) Deep pagination | Keyset via Criteria + stable cursor | Avoids deep offsets; bounds limit and uses index |

### 14.2. Illustrative Derived Methods

~~~java
interface DeviceRepository
        extends MongoRepository<DeviceDocument, String> {

    Optional<DeviceDocument> findByTenantIdAndId(
            String tenantId, String deviceId);

    Slice<DeviceSummary> findByTenantIdAndDeletedFalseAndStatus(
            String tenantId, DeviceStatus status, Pageable pageable);

    boolean existsByTenantIdAndSiteIdAndStatus(
            String tenantId, String siteId, DeviceStatus status);
}
~~~

`DeviceDocument`, `DeviceStatus`, and `DeviceSummary` in this snippet are **hypothetical domain types for the exercise** that need to be defined according to the device schema if implemented. Do not copy this snippet directly as a complete program without declaring those types.

### 14.3. Suggested Index Design

For (2):

~~~javascript
db.devices.createIndex(
  { tenantId: 1, deleted: 1, status: 1,
    installedAt: -1, _id: 1 },
  { name: "devices_tenant_status_install_id" }
);
~~~

For ID lookup, `_id` already has a default unique index; the tenant filter is still required for security. If `deviceId` is a separate business key from `_id`, consider a compound index on `(tenantId, deviceId)`. For `siteId + status` filtering, evaluate whether a separate index is needed based on the call frequency of query (3).

### 14.4. Self-Assessment Questions

1. Why is `findById(id)` from a controller not a safe default in a multi-tenant system?
2. Does `findTop30By...` guarantee a fast query on one million documents?
3. Why can `findByTenantIdAndStatusOrCriticalTrue` be dangerous?
4. When is `Page` less suitable than `Slice`?
5. What problem can occur if a `@Query` selects only a few fields, returns a full entity, and then calls `save`?
6. Why do `@Version` and a unique index solve **two** different problems?
7. Should an endpoint updating devices with dynamic filters create 32 derived methods for every combination?
8. Does keyset pagination guarantee a snapshot list if a user modifies `status` between pages?

### 14.5. Suggested Answers

- **Q1:** `findById` does not enforce tenant scoping and can leak another tenant's data if the service omits authorization checks.
- **Q2:** No; MongoDB still needs an index matching the filter/sort and limit, along with execution plan measurement.
- **Q3:** The `critical=true` branch may escape tenant constraints if the method name evaluates as `(tenant AND status) OR critical`. Use explicit OR grouping in a query.
- **Q4:** When the UI only needs "load more" without total page counts; `Slice` can avoid full count work.
- **Q5:** Unloaded fields may be null/default; saving the partial entity risks overwriting/losing data.
- **Q6:** `@Version` detects stale snapshots during compatible updates; unique indexes prevent creating multiple documents with the same business key.
- **Q7:** No; use a structured builder with allowlisted filters/sorts.
- **Q8:** No; keyset only identifies a relative position by sort keys and does not lock a snapshot across requests.

## 15. Checklist Before Adding a Derived Query Method

1. **Is the query truly simple?** A few AND conditions, equality/range, and static sort are good candidates.
2. **Is the method name quick to read?** If you have to count multiple AND/OR groups, stop and write an explicit query.
3. **Is tenant scoping enforced?** Never let an OR branch escape the tenant condition.
4. **Are names Java properties?** Verify mapping via `@Field` and `_id`.
5. **Are null/missing, soft delete, and legacy schemas handled correctly?**
6. **Are results bounded?** For large lists, use `Top`, `Pageable`, `Slice`, or a cursor.
7. **Does sorting have a unique tie-breaker?** Especially when paginating.
8. **Is there an index serving the filter and sort?** Measure the plan; do not guess from method names.
9. **Are `Optional` and exceptions kept distinct?** Never turn timeouts into empty.
10. **Is an appropriate projection/DTO used?** Do not expose raw entities containing sensitive info.
11. **Is saving partial entities avoided?** Use query projections for reading, not as aggregate sources.
12. **Are conditional writes protected atomically?** Do not replace with unconditional find-then-save.
13. **Is a unique constraint present in MongoDB?** `existsBy` does not prevent races.
14. **Are `Page`, `Slice`, keyset, and total count distinguished?** Choose based on the API contract.
15. **Are both unit and integration tests sufficient?** Mocks only test the service, not the query parser/index/driver.
16. **Are Spring Data/MongoDB versions checked?** Some advanced features and mappings vary by version.
17. **Are latency, scans, conflicts, and retries observed?** A new method introduces a new load path on the cluster.

## Conclusion

`MongoRepository` and **derived query methods** are best suited for **simple, stable, clearly filtered, and testable** MongoDB read paths—such as lookups by tenant/ID, business keys, a few AND conditions, ranges, sorting, and bounded results. Short method names reduce boilerplate, yet they **do not create indexes automatically, do not guarantee uniqueness, do not enforce tenant authorization, and do not replace atomic updates**. When requirements involve `AND/OR` groupings, multiple optional filters, keyset pagination, aggregations, or conditional writes, proactively switch to `@Query`, `MongoTemplate`, or custom repositories. Regardless of the abstraction, Java applications still need to understand BSON mapping, consistency, versioning/idempotency, query cost, and error behavior; only then does a repository serve as a clean, safe data-access boundary in real-world NoSQL systems.
