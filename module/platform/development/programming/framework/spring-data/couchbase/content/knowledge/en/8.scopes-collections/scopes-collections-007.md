# SQL++ Query Context and Full Keyspace Names in Couchbase

In **Spring Data Couchbase**, repositories and `CouchbaseTemplate` can select a bucket, scope, and collection based on mappings or application APIs. However, when writing SQL++ (formerly known as N1QL), data source resolution introduces another crucial concept: **query context**. A query context allows you to write short collection names in statements, whereas a **full keyspace** name explicitly identifies the data source without relying on any active context.

This lesson belongs to the **Scopes and Collections** chapter of the `SPRING_DATA_COUCHBASE` module. Its goal is to help you read SQL++ statements accurately, choose query paths in Query Workbench, the Java SDK, and Spring Data, and avoid pitfalls related to indexes, permissions, read-your-own-writes consistency, and migrating data between collections.

After this lesson, you will be able to:

- Distinguish a full keyspace from a shorthand collection name.
- Explain accurately that a query context holds **bucket and scope**, and how it resolves collection names.
- Write context-independent queries and context-dependent queries.
- Configure the query context in Query Workbench, `cbq`, and the Couchbase Java SDK.
- Control keyspaces in repositories/`@Query` and `CouchbaseTemplate` in Spring Data.
- Diagnose queries hitting the wrong collection, missing indexes, insufficient permissions, or scan consistency issues.

## 1. What Is a Keyspace in SQL++?

In Couchbase Server 7.0 and later, documents are organized into the following hierarchy:

```text
bucket: shop
├── scope: _default
│   └── collection: _default
├── scope: commerce
│   ├── collection: orders
│   └── collection: customers
└── scope: archive
    └── collection: orders_history
```

A **keyspace** is the data source referenced by a SQL++ statement, typically a collection. The full path consists of three parts:

```text
<bucket>.<scope>.<collection>
```

Examples:

- `shop.commerce.orders`: active orders.
- `shop.commerce.customers`: customers.
- `shop.archive.orders_history`: archived orders.
- `shop._default._default`: the default collection inside the bucket's default scope.

When placing a path inside SQL++, wrap each identifier in backticks when needed. This is especially necessary if names contain hyphens, spaces, or special characters.

```sql
SELECT META(o).id AS documentId,
       o.customerId,
       o.status
FROM `shop`.`commerce`.`orders` AS o
WHERE o.status = "CONFIRMED";
```

The statement above selects **precisely** the `orders` collection in the `commerce` scope of the `shop` bucket.

**Do not confuse with document keys:** an ID such as `order::1001` uniquely identifies a document only within *a single collection*. The same ID in `commerce.orders` and `archive.orders_history` refers to two different documents.

## 2. Full Keyspace Names vs. Shorthand Names

Couchbase SQL++ supports two common ways to reference a collection.

### 2.1. Using a Full Keyspace

```sql
SELECT o.status
FROM `shop`.`commerce`.`orders` AS o
WHERE META(o).id = "order::1001";
```

This is the easiest form to verify when SQL++ statements are executed across different tools. Because the bucket, scope, and collection appear directly in the statement, **the query context is not needed to resolve this data source**.

In Couchbase's full syntax, a namespace precedes the bucket—currently `default:` in standard setups. This namespace may be omitted:

```sql
-- With namespace
SELECT o.status
FROM default:`shop`.`commerce`.`orders` AS o;

-- Without namespace, still explicitly specifies bucket.scope.collection
SELECT o.status
FROM `shop`.`commerce`.`orders` AS o;
```

In most applications, the three-part syntax with backticks is sufficiently explicit.

### 2.2. Using a Shorthand Collection Name

If the **query context** is set to `shop.commerce`, the following statement queries `shop.commerce.orders`:

```sql
SELECT o.status
FROM `orders` AS o
WHERE META(o).id = "order::1001";
```

Here, `orders` is a **partial keyspace reference**: the collection name is resolved against the bucket and scope in the query context.

Conversely, if the context is `shop.archive`, `FROM `orders`` tries to locate a collection named `orders` inside the `archive` scope. In our sample hierarchy, that scope contains only `orders_history`, so the query may fail because the keyspace cannot be found. The system **does not automatically infer** `orders_history` from `orders`.

### Comparison Table

| `FROM` Clause | Query Context | Effective Data Source |
| --- | --- | --- |
| `FROM `shop`.`commerce`.`orders`` | Not set | `shop.commerce.orders` |
| `FROM `shop`.`commerce`.`orders`` | `shop.archive` | **Still** `shop.commerce.orders` |
| `FROM `orders`` | `shop.commerce` | `shop.commerce.orders` |
| `FROM `orders_history`` | `shop.archive` | `shop.archive.orders_history` |
| `FROM `orders`` | Not set | No bucket/scope to resolve the shorthand collection; typically fails with a keyspace error |
| `FROM `orders`` | `shop.archive` | Resolves to `shop.archive.orders`; fails if that collection does not exist |

The key point is that **query context only resolves partial keyspace references**. When a SQL++ statement already provides the full path, the query context does not alter that path.

## 3. What Components Make Up a Query Context?

A query context is metadata attached to **a single query request**, used to resolve collection names. Common format:

```text
bucket.scope

Examples:
shop.commerce
shop.archive
```

With an explicit namespace, a query context can be written as:

```text
default:shop.commerce
```

In Couchbase, the default namespace is assumed when `default:` is omitted. **A query context selects a bucket and scope, not a specific collection.** The SQL++ statement must still specify the collection name (or a full reference).

You can visualize this as:

```mermaid
flowchart TD
    A["SQL++: FROM orders"] --> B{"Query context set?"}
    B -->|Yes: shop.commerce| C["shop.commerce.orders"]
    B -->|Yes: shop.archive| D["shop.archive.orders"]
    B -->|No| E["Insufficient context to resolve"]
    F["SQL++: FROM shop.commerce.orders"] --> G["shop.commerce.orders"]
    H["Query context: shop.archive"] -. "Does not alter full path" .-> G
```

Distinguish this further from related concepts:

| Concept | What It Affects |
| --- | --- |
| **Query context** | Only helps resolve shorthand collection names in SQL++. |
| **Spring Data default scope** | Routes Spring Data operations when no higher-precedence override exists. |
| **Scope object in Java SDK** | When calling `scope.query(...)`, the SDK uses its bucket/scope as the query context. |
| **Collection object in Java SDK** | Used for direct KV operations like `collection.get(id)` and `collection.upsert(id, doc)`. |
| **Role/permission** | Governs which data an account is allowed to access; context never grants additional privileges. |

Query context does not create Couchbase resources, move documents, or alter TTL or CAS.

## 4. Setting Query Context in Query Workbench

In Couchbase Query Workbench, you can choose **Bucket** and **Scope** in the *Query Context* dropdown of the SQL++ editor.

Example:

1. Select bucket `shop`.
2. Select scope `commerce`.
3. Run the query:

```sql
SELECT META(o).id AS documentId, o.status
FROM `orders` AS o
WHERE o.status = "NEW";
```

Here, `orders` resolves to `shop.commerce.orders`.

If you switch the dropdown to `shop.archive`, use:

```sql
SELECT META(h).id AS documentId, h.status
FROM `orders_history` AS h
WHERE h.status = "ARCHIVED";
```

**Verification tip:** when you suspect Workbench has the wrong context selected, try writing the full path. For example:

```sql
SELECT META(o).id AS documentId, o.status
FROM `shop`.`commerce`.`orders` AS o
WHERE o.status = "NEW";
```

This statement hits the exact same keyspace regardless of whether the Query Context dropdown is set to `shop.commerce` or `shop.archive`.

### When You Need to Query Another Scope

Even with query context `shop.commerce`, you can still write:

```sql
SELECT META(h).id AS documentId, h.status
FROM `shop`.`archive`.`orders_history` AS h
WHERE h.status = "ARCHIVED";
```

The full path overrides shorthand resolution. The statement succeeds provided the collection exists and the account holds the required permissions.

## 5. Setting Query Context in the cbq Shell and Query Service REST API

### 5.1. cbq Shell

In `cbq`, you can set the query context parameter at the shell prompt:

```text
\SET -query_context shop.commerce;
```

Then query using the collection name:

```sql
SELECT META(o).id AS documentId, o.status
FROM `orders` AS o
WHERE o.status = "CONFIRMED";
```

When you want to clear the context to test full paths or use legacy bucket-only syntax, run the shell command:

```text
\UNSET -query_context;
```

**Note:** `\SET` and `\UNSET` here are **`cbq` shell control commands**, not SQL++ statements you can paste into drivers or repository `@Query` annotations.

### 5.2. Query Service REST API

The Query Service accepts a `query_context` request parameter. Illustrative JSON request body:

```json
{
  "statement": "SELECT META(o).id AS id, o.status FROM orders AS o WHERE o.status = $status",
  "query_context": "shop.commerce",
  "$status": "CONFIRMED"
}
```

In this case, `orders` resolves to `shop.commerce.orders`.

When constructing actual requests, use the Query Service endpoint, authentication, permissions, and parameter passing conventions matching your API. Query context is a **per-request parameter**, not a global property that automatically changes sessions in other tools.

## 6. Using the Java SDK: Scope.query and Cluster.query

The Couchbase Java SDK lets you execute SQL++ at either the **Scope** or **Cluster** level. These two APIs easily differ in query context behavior.

### 6.1. Scope.query() Carries the Bucket/Scope Context Automatically

Suppose the application is connected and holds a `Cluster cluster` instance:

```java
import com.couchbase.client.java.Bucket;
import com.couchbase.client.java.Scope;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

// cluster is an initialized and authenticated Cluster.
Bucket bucket = cluster.bucket("shop");
Scope commerce = bucket.scope("commerce");

QueryResult result = commerce.query(
    "SELECT META(o).id AS id, o.customerId, o.status " +
    "FROM `orders` AS o WHERE o.status = $status",
    queryOptions().parameters(
        JsonObject.create().put("status", "CONFIRMED")
    )
);

for (JsonObject row : result.rowsAsObject()) {
    System.out.println(row);
}
```

Because `commerce.query(...)` is called, the query's context is the `commerce` scope inside the `shop` bucket. Using the name `orders` in SQL++ is valid once the collection exists.

Similarly, to query historical records:

```java
Scope archive = bucket.scope("archive");

QueryResult history = archive.query(
    "SELECT META(h).id AS id, h.status " +
    "FROM `orders_history` AS h WHERE h.status = $status",
    queryOptions().parameters(
        JsonObject.create().put("status", "ARCHIVED")
    )
);
```

**Important:** calling `bucket.scope("commerce")` retrieves an SDK accessor object; it does not create the scope on Couchbase Server.

### 6.2. Cluster.query() with a Full Keyspace

When calling at the cluster level, the clearest approach is writing the full path:

```java
QueryResult result = cluster.query(
    "SELECT META(o).id AS id, o.status " +
    "FROM `shop`.`commerce`.`orders` AS o " +
    "WHERE o.status = $status",
    queryOptions().parameters(
        JsonObject.create().put("status", "CONFIRMED")
    )
);
```

No query context is needed to resolve `FROM` in this statement.

For queries spanning multiple collections or scopes, writing full paths at the cluster level is usually easier to understand.

### 6.3. Cluster.query() with query_context

If you need to write SQL++ with shorthand collection names when calling `cluster.query(...)`, the Java SDK can pass query context via request options in supported versions. One approach illustrated in Couchbase documentation uses `raw("query_context", ...)`:

```java
QueryResult result = cluster.query(
    "SELECT META(o).id AS id, o.status " +
    "FROM `orders` AS o WHERE o.status = $status",
    queryOptions()
        .raw("query_context", "shop.commerce")
        .parameters(JsonObject.create().put("status", "CONFIRMED"))
);
```

This is an option on the **current query call**. It does not alter the scope used by Spring Data Couchbase for repositories elsewhere.

In new applications, if you already hold a `Scope` object and only query within that scope, `scope.query(...)` is usually cleaner than passing `raw("query_context", ...)`.

### 6.4. Parameterizing the Right Parts

`$status` is a **data value**, which can be passed safely via query parameters. By contrast, bucket, scope, and collection names are **identifiers/keyspaces**; you cannot assume a collection name can be passed as a `$collection` value parameter in the `FROM` clause.

Select the keyspace from a trusted set of identifiers—such as an enum or allowlisted configuration—and use query parameters for filter values. Avoid concatenating collection names taken directly from unvalidated requests.

## 7. Querying Across Multiple Collections and Multiple Scopes

Query context is especially convenient when a business query joins **multiple collections within the same scope**.

Example with context `shop.commerce`:

```sql
SELECT META(o).id AS orderId,
       o.status,
       c.name AS customerName
FROM `orders` AS o
JOIN `customers` AS c
  ON o.customerId = META(c).id
WHERE o.status = "CONFIRMED";
```

Both `orders` and `customers` resolve against `shop.commerce`.

If you need to combine active and archived data, use full keyspaces so the boundary is explicit:

```sql
SELECT META(o).id AS orderId, o.status, h.status AS archiveStatus
FROM `shop`.`commerce`.`orders` AS o
LEFT JOIN `shop`.`archive`.`orders_history` AS h
  ON META(o).id = META(h).id
WHERE o.customerId = "customer::42";
```

Cross-collection queries may require suitable indexes and read/query permissions on both keyspaces. Never treat query context as an authorization mechanism or assume it prevents a query from accessing other scopes.

### When to Choose Which Style?

| Need | Style to Consider |
| --- | --- |
| Single query targeting one collection in a fixed scope | Context + short collection name. |
| Multiple collections within the same scope | Context + individual collection names in each `FROM`/`JOIN` clause. |
| Queries spanning multiple scopes/buckets | Full keyspace path for each source. |
| Shared SQL++ across environments with matching collection names | Query context selected per environment configuration. |
| Operational scripts requiring explicit targets and easy auditing | Full keyspace inside the SQL++ statement. |

Whichever style you choose, ensure resource names and indexes match where the data actually lives.

## 8. How Does Spring Data Couchbase Choose the Keyspace?

**Very important point:** `spring.data.couchbase.scope-name` is **Spring Data's default scope**, not a switch that automatically injects a query context into every custom `cluster.query(...)` call you write yourself.

Spring Data can select scope/collection via configuration, annotations, or APIs:

- Baseline configuration such as `spring.data.couchbase.scope-name`.
- `@Scope` and `@Collection` on entities, repositories, or methods.
- `withScope()/withCollection()` on objects supporting dynamic selection.
- `inScope()/inCollection()` on `CouchbaseTemplate` fluent operations.

Spring Data's target selection must be distinguished from **SQL++ containing hardcoded keyspaces**, because a custom query must always be checked by inspecting its own `FROM` clause.

### 8.1. Entity and Repository Mapping

Order entity example:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;

@Document
@Scope("commerce")
@Collection("orders")
public class OrderDocument {
    @Id
    private String id;

    private String customerId;
    private String status;

    // Constructors and getters/setters omitted.
}
```

Repository:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByStatus(String status);
}
```

When the bucket is `shop` and no overrides exist, the `findByStatus` finder is routed by Spring Data to **`shop.commerce.orders`**. The generated SQL++ query may include metadata and entity-type conditions alongside the `status` filter. Do not deduce the exact final SQL++ solely from the method name.

### 8.2. @Query and SpEL Instead of a Hardcoded FROM

For custom SQL++ on a repository, you can use Spring Data SpEL expressions:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.Query;

@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
       "AND status = $1")
List<OrderDocument> findByStatusCustom(String status);
```

In Spring Data Couchbase:

- `#{#n1ql.selectEntity}` builds the SELECT/FROM clause matching the entity mapping and effective keyspace.
- `#{#n1ql.filter}` generates the document-type discrimination predicate used by Spring Data metadata.
- `$1` receives the method's first positional parameter.
- `#{#n1ql.bucket}`, `#{#n1ql.scope}`, and `#{#n1ql.collection}` can be used when you need to construct the keyspace name from metadata.

Example query structure using component variables:

```java
@Query("SELECT META(o).id AS id, o.status " +
       "FROM #{#n1ql.bucket}.#{#n1ql.scope}.#{#n1ql.collection} AS o " +
       "WHERE o.status = $1")
List<OrderStatusView> findStatuses(String status);
```

`OrderStatusView` above is a hypothetical DTO/projection that must be declared and mapped properly in real code. For queries that reconstruct full entities, **prefer** `selectEntity` and `filter` so Spring Data selects all required metadata fields.

**Avoid this mistake:**

```java
@Query("SELECT o.* FROM `shop`.`commerce`.`orders` AS o " +
       "WHERE o.status = $1")
List<OrderDocument> findHardcoded(String status);
```

This statement hardcodes `shop.commerce.orders`. If you later change `@Scope` or `@Collection` on the repository, do not expect the framework to rewrite a hardcoded `FROM` string. Furthermore, `SELECT o.*` alone may omit metadata required to hydrate the full entity. Verify the final SQL++, projection, and mapping requirements.

### 8.3. CouchbaseTemplate

With `CouchbaseTemplate`, scope/collection selection can be declared directly on fluent operations:

```java
import java.util.List;
import org.springframework.data.couchbase.core.CouchbaseTemplate;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;

// couchbaseTemplate is injected, bucket is configured.
Query filter = Query.query(
    QueryCriteria.where("status").is("CONFIRMED")
);

List<OrderDocument> confirmed = couchbaseTemplate
    .findByQuery(OrderDocument.class)
    .inScope("commerce")
    .inCollection("orders")
    .matching(filter)
    .all();
```

Spring Data chooses the keyspace via the operation API. When debugging, do not assume `Query Workbench` shares the same query context as `CouchbaseTemplate`: they are separate execution paths and configuration layers.

### 8.4. Reactive Repositories and ReactiveCouchbaseTemplate

The same principles apply to reactive APIs:

```java
import org.springframework.data.couchbase.core.ReactiveCouchbaseTemplate;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;
import reactor.core.publisher.Flux;

Query filter = Query.query(
    QueryCriteria.where("status").is("CONFIRMED")
);

Flux<OrderDocument> confirmed = reactiveCouchbaseTemplate
    .findByQuery(OrderDocument.class)
    .inScope("commerce")
    .inCollection("orders")
    .matching(filter)
    .all();
```

Reactive changes how results are returned and consumed (`Flux`/`Mono`), **not SQL++ keyspace resolution rules**. Queries still need proper indexes and permissions; creating a publisher does not mean the operation has executed.

## 9. Special Case: Default Collection and Legacy Queries

In Couchbase, the default collection lives inside the default scope:

```text
shop._default._default
```

To avoid relying on context, write it explicitly:

```sql
SELECT META(d).id AS documentId, d.status
FROM `shop`.`_default`.`_default` AS d;
```

For backward compatibility with older versions, some queries use **only the bucket name** to reference the default collection:

```sql
-- Legacy syntax when query context is NOT set
SELECT META(d).id AS documentId, d.status
FROM `shop` AS d;
```

According to Couchbase documentation, this legacy bucket-only syntax requires **no query context to be set**. When Workbench or `cbq` has an active query context, use the full path instead of trying to guess how the engine resolves a bare bucket name.

**Do not assume:** `shop.commerce._default` is the default collection of the `commerce` scope. Application-created scopes do not have a system `_default` collection.

## 10. Indexes, Permissions, and Consistency by Keyspace

### 10.1. Indexes Must Reside on the Queried Collection

Suppose SQL++ queries filter by `customerId` in two collections:

```sql
CREATE INDEX ix_orders_customer
ON `shop`.`commerce`.`orders`(customerId);

CREATE INDEX ix_history_customer
ON `shop`.`archive`.`orders_history`(customerId);
```

Even if both queries share the same `WHERE customerId = ...` predicate, they **do not share indexes** across collections. Switching the query context from `shop.commerce` to `shop.archive` while keeping an old collection name can also prevent the keyspace from resolving altogether.

Use `EXPLAIN` to inspect the query plan on the exact collection:

```sql
EXPLAIN
SELECT META(o).id AS documentId, o.status
FROM `shop`.`commerce`.`orders` AS o
WHERE o.customerId = "customer::42";
```

Keep in mind that Spring Data queries may add extra document-type filter predicates; design indexes based on the final SQL++ statement rather than a simplified illustrative query.

### 10.2. Query Context Does Not Grant Permissions

The account running the query must have the necessary permissions on the Query Service and the target collection. A query using a full keyspace can read a scope outside the context if the account has permissions, whereas without permissions the query fails.

Therefore, query context is **not a security boundary**. In multi-tenant systems, enforce tenant access control in the service layer and apply least-privilege RBAC, rather than relying on dropdown selections or context strings.

### 10.3. Scan Consistency and Querying Immediately After a Write

A KV write, such as `collection.upsert(...)` or `repository.save(...)`, can succeed before the secondary index reflects the mutation. If a SQL++ query runs immediately afterward, results might temporarily omit the new document.

With the Java SDK, you can require the index to catch up before executing the query:

```java
import com.couchbase.client.java.query.QueryScanConsistency;

QueryResult result = commerce.query(
    "SELECT META(o).id AS id, o.status FROM `orders` AS o " +
    "WHERE o.status = $status",
    queryOptions()
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
        .parameters(JsonObject.create().put("status", "CONFIRMED"))
);
```

`REQUEST_PLUS` can increase latency; choose it only when business requirements demand that level of consistency. If KV `findById` finds the document while SQL++ misses it, check **query context**, **keyspace**, **indexes**, and **scan consistency** before assuming data is lost.

### 10.4. Relation to TTL, CAS, and Transactions

- **TTL/expiry:** a document lifecycle attribute or related policy; changing query context does not extend or transfer expiry.
- **CAS:** tied to a specific document version in a specific collection; two documents sharing an ID in two locations do not share CAS.
- **Transactions:** queries inside a transaction must use the corresponding Couchbase/Spring Data transaction APIs; never replace them with standalone `scope.query` calls if transactional atomicity is required.
- **Migration:** changing the context or editing `FROM` does not move old documents to a new collection. A separate copy/move and verification workflow is required.

## 11. Practical Troubleshooting

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| `FROM orders` runs in Workbench but fails in the Java SDK. | Workbench has a query context, while `cluster.query` did not receive one. | Use the full path, `scope.query`, or pass context properly on the Java call. |
| Query returns archive data instead of active data. | Query context selects `shop.archive` and the shorthand collection matches archive. | Log/print the request context and keyspace in `FROM`. |
| Changing query context still leaves SQL++ reading the old collection. | `FROM` already contains a full path. | Inspect the SQL++; context only affects shorthand references. |
| `FROM shop` fails when Workbench has a context selected. | Using legacy bucket-only syntax while a query context is set. | Clear the context or write the full `shop._default._default`. |
| `scope.query("FROM orders ...")` reports keyspace not found. | Collection `orders` does not exist inside the selected scope. | Check `Bucket.scope` and collections within that scope. |
| SQL++ query fails while `collection.get(id)` works. | Missing index or Query permission, even though key-based KV succeeds. | Inspect Query Service errors and target collection indexes/RBAC. |
| Repository has a new `@Scope`, yet `@Query` still reads the old target. | `@Query` hardcodes `FROM` or template/fluent overrides it. | Inspect the final SQL++ string and Spring Data precedence order. |
| After `save`, SQL++ does not yet see the new document. | Secondary index has not caught up with the mutation. | Verify via KV by ID, then check scan consistency. |
| Using `$collection` in `FROM` does not work. | Query parameters are generally for **values**, not arbitrary keyspace names. | Pick the keyspace from an allowlist and parameterize `WHERE` filters. |
| Cross-scope query is rejected. | Account permissions do not cover the referenced collection. | Review Query/Read permissions per actual collection. |

### Ordered Troubleshooting Process

1. **Capture the actual SQL++ statement**, not just the repository method name.
2. **Inspect `FROM`/`JOIN`:** shorthand collection name or full path?
3. **Check the query context of the execution environment:** Workbench, `cbq`, `scope.query`, `cluster.query`, Spring Data, or a custom API.
4. **Determine the final keyspace:** assemble the exact bucket, scope, and collection.
5. **Confirm resources exist:** exact names and distinction of `_default` scope/collection.
6. **Verify indexes and permissions** on the identified keyspace.
7. **Check consistency** if a write just happened and SQL++ does not see the result yet.
8. **Cross-check via KV by ID** to confirm which collection actually holds the document.

## 12. Design Scenario: Application with Active and Archive Data

An e-commerce service stores active orders in `shop.commerce.orders` and historical data in `shop.archive.orders_history`. We need an approach that makes queries easy to trace and reduces the risk of reading from the wrong place.

**Option A – full paths in investigative/operational SQL++:**

```sql
SELECT META(o).id AS documentId, o.status
FROM `shop`.`commerce`.`orders` AS o
WHERE o.customerId = "customer::42";

SELECT META(h).id AS documentId, h.status
FROM `shop`.`archive`.`orders_history` AS h
WHERE h.customerId = "customer::42";
```

Statements are self-describing, ideal for running directly across environments or audits.

**Option B – setting context in the Java SDK by business purpose:**

```java
Scope currentScope = cluster.bucket("shop").scope("commerce");
Scope historyScope = cluster.bucket("shop").scope("archive");

QueryResult current = currentScope.query(
    "SELECT META(o).id AS id, o.status FROM `orders` AS o " +
    "WHERE o.customerId = $customerId",
    queryOptions().parameters(
        JsonObject.create().put("customerId", "customer::42")
    )
);

QueryResult archived = historyScope.query(
    "SELECT META(h).id AS id, h.status FROM `orders_history` AS h " +
    "WHERE h.customerId = $customerId",
    queryOptions().parameters(
        JsonObject.create().put("customerId", "customer::42")
    )
);
```

Each call uses the scope object's context; collection names are short and domain-explicit. SDK context choices do not affect separately configured Spring Data repositories.

**Option C – Spring Data mapping:** repositories/Templates choose scope and collection via annotations or fluent APIs; custom `@Query` methods use SpEL when they need to follow mapping. This option works well when you want unified Spring Data converters, entity mapping, repository queries, and reactive APIs.

In all options, create indexes per collection, verify scoped permissions, and handle data migration between current/archive separately.

## 13. Self-Check Questions

**Question 1.** The query context is `shop.commerce`. Where does `SELECT ... FROM `orders`` read from?

**Answer:** `shop.commerce.orders`, provided that collection exists and the account has permissions.

**Question 2.** The query context is `shop.archive`. Where does `SELECT ... FROM `shop`.`commerce`.`orders`` read from?

**Answer:** Still `shop.commerce.orders`. A full keyspace is not redirected to archive by the context.

**Question 3.** The query context is `shop.archive`, and that scope only contains `orders_history`. Does `FROM `orders`` automatically find `orders_history`?

**Answer:** No. It attempts to resolve `shop.archive.orders`; you must fix the collection name or change the context.

**Question 4.** Should `FROM `shop`` be used to read the default collection while Query Workbench has an active query context?

**Answer:** No. With legacy bucket-only syntax, clear the context or write the full `shop._default._default`.

**Question 5.** Are Java SDK calls `scope.query("SELECT ... FROM orders")` and `cluster.query("SELECT ... FROM orders")` always equivalent?

**Answer:** No. `scope.query` carries the scope's query context, whereas `cluster.query` requires a full keyspace or an explicitly passed query context.

**Question 6.** Can a `customerId` index on `shop.commerce.orders` be used automatically for `shop.archive.orders_history`?

**Answer:** No. Indexes are per collection; an appropriate index is required on the history collection.

**Question 7.** Does changing the context from `shop.commerce` to `shop.archive` automatically move orders or change CAS/TTL?

**Answer:** No. Context only affects how SQL++ resolves keyspaces; data operations, expiry, and CAS are separate concerns.

## Key Takeaways

- **Full keyspace:** `bucket.scope.collection` (namespace `default:` may be written explicitly). It identifies the collection directly.
- **Query context:** specifies the bucket and scope used to resolve shorthand collection names in SQL++.
- **Full paths beat context:** changing the context does not alter an already fully qualified `FROM` clause.
- **In the SDK:** `scope.query` carries the scope's context; `cluster.query` generally uses a full keyspace or an explicitly passed `query_context`.
- **In Spring Data:** annotations, repositories, Templates, and SpEL select the keyspace via framework mechanisms; inspect custom SQL++ statements with hardcoded `FROM` clauses separately.
- **Operationally:** query context does not create resources, grant permissions, move data, or replace indexes/scan consistency.

## References

- [Couchbase SQL++ — Queries and Results](https://docs.couchbase.com/server/current/n1ql/n1ql-intro/queriesandresults.html): keyspace references, query context, and legacy syntax.
- [Couchbase — Read Data and Return Results](https://docs.couchbase.com/server/current/guides/select.html): query context resolves only partial keyspaces and does not alter full keyspaces.
- [Couchbase — Run Your First SQL++ Query](https://docs.couchbase.com/server/current/getting-started/try-a-query.html): configuring context in `cbq` and Query Workbench.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): `scope.query`, `cluster.query`, parameters, and scan consistency.
- [Spring Data Couchbase — Couchbase Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): `@Query`, SpEL, and query derivation.
- [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): scope/collection mapping and API precedence order.
