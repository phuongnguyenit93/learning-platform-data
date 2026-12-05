# `exists`, `count`, and the Cost of Aggregation Operations

In the **Repository** chapter of **SPRING_DATA_COUCHBASE**, applications do not always need to fetch entire documents. Many requests only ask **whether something exists** or **how many documents match criteria**: whether a customer has been created yet, how many active customers a tenant has, or how many orders are in each status.

Spring Data Couchbase supports these requests through `existsById`, `count`, and derived query methods such as `countByTenantIdAndStatus`. However, seemingly simple method names can lead to **two different execution paths**: checking a single document via **KV (key-value)** or running a **SQL++ query** through the Query Service and indexes. Choosing the wrong approach can turn an inexpensive existence check into a resource-heavy scan, or cause counts not to reflect a newly written document immediately.

This lesson explains the semantics, performance, and consistency limits of existence checks, counts, and aggregations in a Couchbase system with buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs.

## 1. Learning Objectives

After this lesson, you can:

- Use `existsById(id)` to check an **exact document key** and explain how it differs from querying by JSON fields.
- Use `count()` and `countBy...` to count documents, without assuming every count operation has constant cost.
- Distinguish the question "is there at least one?" from "how many exactly?" and choose the right API.
- Write SQL++ using `COUNT(*)`, `COUNT(field)`, `COUNT(DISTINCT ...)`, and `GROUP BY`; understand semantic differences.
- Choose appropriate indexes, read `EXPLAIN`, and recognize costs of index scan, fetch, group, sort, and consistency.
- Handle `0` or `false` results properly, without conflating them with system errors, stale indexes, or missing permissions.
- Identify race conditions when using `exists`/`count` as a pre-check before writes, and choose insert-only, CAS, or transactions instead.
- Understand when approximate statistics, pagination, or maintaining a dedicated summary document is better than counting directly over large sets.

## 2. Context: Document Keys and Business Data

Suppose the application is configured with bucket `appdata`, scope `sales`, collection `customers`.

```text
Bucket       appdata
Scope        sales
Collection   customers

Document key: customer::tenant-a::C102
```

JSON content:

```json
{
  "tenantId": "tenant-a",
  "customerCode": "C102",
  "displayName": "Lan Anh",
  "status": "ACTIVE",
  "points": 120
}
```

From that same document, the application can ask three questions:

1. **Is there a document with key `customer::tenant-a::C102`?** This is a key-based KV problem.
2. **Is there any customer with `tenantId = "tenant-a"` and `customerCode = "C102"`?** This is a predicate on JSON content; if the key cannot be derived directly, SQL++ is usually needed.
3. **How many customers in tenant A have `status = "ACTIVE"`?** This is a count over a document set and usually requires SQL++ with an appropriate index.

Couchbase manages the document key independently from JSON fields. `@Id` in the entity maps to the key. The `customerCode` value does not automatically become a key or gain a uniqueness constraint unless the application designs and enforces that rule.

A document key is unique **within a collection**, so the same key string can exist in `sales.customers` and `sales.archived` without being the same document.

## 3. Distinguishing `exists`, `count`, and Data-Fetching Queries

| Requirement | Spring Data Couchbase example | Result | Typical mechanism |
| --- | --- | --- | --- |
| Check a **specific key** | `repository.existsById(id)` | `boolean` | KV by key |
| Read document with a specific key | `repository.findById(id)` | `Optional<Customer>` | KV by key |
| Count documents in the repository | `repository.count()` | `long` | Query/aggregation executed by the repository, typically via SQL++ |
| Count by JSON fields | `repository.countByTenantIdAndStatus(...)` | `long` | Derived SQL++ query |
| Check if at least one document matches JSON fields | `repository.existsByTenantIdAndCustomerCode(...)` if supported by version | `boolean` | Derived SQL++ query, not `existsById` |
| Fetch list by JSON fields | `repository.findByTenantIdAndStatus(...)` | `List<Customer>` | SQL++ query |

The word `exists` does not imply one fixed algorithm. For **`existsById`**, a key is already provided for KV checking. For **`existsBy...` by attributes**, Spring Data must express search predicates; SQL++ may need to scan an index to determine if any row matches. Depending on version/implementation, an existence query may be optimized to stop early, but never assume every case does so.

Similarly, `count()` looks simple at the Java layer, yet its cost on Couchbase depends on counting scope, filter predicates, indexes, and the query plan.

## 4. Declaring Entity and Repository

### 4.1. The `Customer` Entity

```java
package com.example.customer;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("sales")
@Collection("customers")
public class Customer {

    @Id
    private String id;

    @Field
    private String tenantId;

    @Field
    private String customerCode;

    @Field
    private String displayName;

    @Field
    private String status;

    @Field
    private int points;

    @Version
    private Long version;

    public Customer() {
    }

    public Customer(
            String id,
            String tenantId,
            String customerCode,
            String displayName,
            String status,
            int points) {
        this.id = id;
        this.tenantId = tenantId;
        this.customerCode = customerCode;
        this.displayName = displayName;
        this.status = status;
        this.points = points;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String tenantId) {
        this.tenantId = tenantId;
    }

    public String getCustomerCode() { return customerCode; }
    public void setCustomerCode(String customerCode) {
        this.customerCode = customerCode;
    }

    public String getDisplayName() { return displayName; }
    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public int getPoints() { return points; }
    public void setPoints(int points) { this.points = points; }

    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }
}
```

`@Id String id` defines the document key. `@Version Long version` provides CAS-based concurrent update checking on writes through supported Spring Data APIs, **not** a field used for counting. Bucket, scope, collection, and access permissions are runtime environment prerequisites; annotations do not create them automatically.

### 4.2. Repository

```java
package com.example.customer;

import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    long countByTenantIdAndStatus(
            String tenantId, String status);

    long countByTenantId(String tenantId);

    boolean existsByTenantIdAndCustomerCode(
            String tenantId, String customerCode);

    List<Customer> findByTenantIdAndStatus(
            String tenantId, String status);
}
```

`count()` and `existsById(String)` are inherited from the repository contract. `countBy...` and `existsBy...` are *derived query* methods. Verify and run integration tests on your specific Spring Data Couchbase version because support for query variants and generated SQL++ can differ.

`countByTenantIdAndStatus(...)` returns `long` because record counts can exceed the `int` range. A result of `0L` means **no records matched the condition at the query's point in time/consistency level**, not proof that the entire tenant does not exist.

## 5. `existsById`: Checking One Document by Key

### 5.1. Usage

```java
String key = "customer::tenant-a::C102";

boolean exists = repository.existsById(key);

if (exists) {
    System.out.println("A document with the given key exists");
} else {
    System.out.println("No document found with the given key");
}
```

This call targets **the exact key** in the entity's collection; it does not search by `customerCode`. With the example above:

```java
repository.existsById("C102"); // Not the full key.
```

cannot be used to conclude whether customer C102 exists in business data, because the real key has the `customer::tenant-a::` prefix.

### 5.2. Why Are Key-Based Checks Usually Cheaper?

Couchbase's KV API is designed to locate a document by key. When the complete key is known, the system needs no SQL++ secondary index to locate the document. An existence check also does not need to transfer the entire JSON payload to the application if the underlying API only checks key existence.

Still, do not assign `existsById` a fixed latency number or mathematical guarantee that it is always faster than every SQL++ query. Actual latency also depends on connections, load, vBucket distribution, cluster state, and timeouts. The important distinction is **not scanning a set of documents by JSON predicates**.

### 5.3. When Should You Use `findById`?

If the application **is about to need the document content itself**, it is usually better to call `findById` once:

```java
Customer customer = repository.findById(key)
        .orElseThrow(() ->
                new IllegalArgumentException(
                        "Customer does not exist"));
System.out.println(customer.getDisplayName());
```

Do not always call `existsById(key)` followed by `findById(key)` to fetch data without a specific reason: that incurs an extra round trip, and the document can be modified or deleted **between the two calls**.

`existsById` fits when the application **only needs a yes/no answer**, such as verifying an auxiliary record was created. However, returning `true` does not lock the document; it can still be deleted immediately after the check.

## 6. `existsBy...` by Attribute Is Not `existsById`

Another request:

```java
boolean hasCustomer =
        repository.existsByTenantIdAndCustomerCode(
                "tenant-a", "C102");
```

Here the condition involves **two JSON fields**, so it normally uses SQL++ and an index. An existence query of this kind can be optimized to find only **one matching result**, rather than counting every match. Still, inspect the generated SQL++ and `EXPLAIN` before drawing conclusions about real cost.

An illustrative SQL++ query for the question "is there at least one matching row?" is:

```sql
SELECT RAW 1
FROM `appdata`.`sales`.`customers` AS c
WHERE c.tenantId = $tenantId
  AND c.customerCode = $customerCode
LIMIT 1;
```

If the query returns one row `1`, at least one result exists; returning an empty list means no match at the query's consistency level. The statement above is **an example of a direct query in Query Workbench/SDK**, not a guarantee that Spring Data generates this exact syntax for every `existsBy...` method.

### 6.1. Can the Key Be Computed?

If the application's identifier convention is:

```text
customer::<tenant-id>::<customer-code>
```

then from `tenant-a` and `C102` you can derive `customer::tenant-a::C102`. When business rules guarantee customers are always stored under that convention, `existsById(fullKey)` is typically the more direct way to check existence.

If business codes do not determine the document key, or you need to check by email, status, or creation time, JSON-based queries are appropriate.

### 6.2. `exists` Is Not a Unique Constraint

Two documents with **different keys** can still share `tenantId = "tenant-a"` and `customerCode = "C102"`. `existsByTenantIdAndCustomerCode` only answers "is there at least one?"; it does not detect or prevent duplicate business values.

Even if `existsBy...` returns false, another request can insert a matching document right afterward. Never use an existence check as a substitute for atomic write constraints.

## 7. `count()` and `countBy...`: Counting Document Sets

### 7.1. Counting by Criteria

```java
long activeCustomers =
        repository.countByTenantIdAndStatus(
                "tenant-a", "ACTIVE");

long allCustomersInTenant =
        repository.countByTenantId("tenant-a");
```

The result is the number of documents matching the query criteria. Conceptually equivalent SQL++:

```sql
SELECT RAW COUNT(1)
FROM `appdata`.`sales`.`customers` AS c
WHERE c.tenantId = $tenantId
  AND c.status = $status;
```

With `tenantId = "tenant-a"` and `status = "ACTIVE"`, the statement returns a numeric value, including `0` if no rows match.

SQL++ generated by Spring Data may differ from the example above: the framework can add entity type discrimination filters, aliases, or mapping metadata. Therefore, `repository.count()` for one entity type should not be assumed to equal **every document in the collection** if the collection stores multiple entity types or uses mapping filters.

### 7.2. What Scope Does `count()` Count?

```java
long total = repository.count();
```

`count()` is an aggregation operation over the entity scope managed by the repository. To see the exact SQL++ executed, inspect logs and query plans in your exact version. Do not assume it counts the entire bucket, all scopes, or all collections: entity mapping and repository configuration determine the keyspace and filters applied.

If you need the count of **all documents in a collection regardless of entity type**, an explicit SQL++ query may be more appropriate, provided the account has permissions and suitable indexes exist. Distinguish operational collection counts from counting a specific business entity set.

### 7.3. A Result of `0` Is Not an Error

| Situation | Result shape | Meaning |
| --- | --- | --- |
| No ACTIVE customer in tenant A | `countByTenantIdAndStatus(...) == 0L` | No matching rows within scope/consistency |
| Document key C999 does not exist | `existsById(key) == false` | Key not found in the selected collection |
| At least one ACTIVE customer exists | `countByTenantIdAndStatus(...) > 0L` | One or more rows match |
| SQL++ query missing index, timeout, insufficient permissions | Exception | **Must not** be converted into `0L` |
| Reading JSON encounters mapping error | Exception or data access error | Must handle as error, not empty set |

Returning `0` when an exception occurs corrupts reports and can cause the system to create duplicate data or exceed quotas.

## 8. `COUNT(*)`, `COUNT(1)`, `COUNT(field)`, and `COUNT(DISTINCT ...)`

In SQL++, the choice of count expression directly affects **statistical meaning**.

### 8.1. Counting Input Rows

```sql
SELECT RAW COUNT(*)
FROM `appdata`.`sales`.`customers` AS c
WHERE c.tenantId = "tenant-a";
```

`COUNT(*)` counts rows produced after the corresponding `FROM`/`WHERE` steps. `COUNT(1)` with a non-`NULL`/non-`MISSING` constant generally yields the same row count in this example. Avoid claiming mechanically that `COUNT(1)` is always faster than `COUNT(*)`; the optimizer can optimize them equivalently.

### 8.2. Counting Present Values in a Field

```sql
SELECT RAW COUNT(c.displayName)
FROM `appdata`.`sales`.`customers` AS c
WHERE c.tenantId = "tenant-a";
```

`COUNT(c.displayName)` excludes `NULL` or `MISSING` values of the expression. Consequently, the result can be **smaller than** `COUNT(*)` if some documents omit the name or have `NULL`. Choose the expression matching your goal: counting customers vs. counting customers **that have a name**.

### 8.3. Counting Distinct Values

```sql
SELECT RAW COUNT(DISTINCT c.customerCode)
FROM `appdata`.`sales`.`customers` AS c
WHERE c.tenantId = "tenant-a";
```

`COUNT(DISTINCT ...)` counts distinct values of the expression after excluding invalid values per aggregate rules. It can require more work than plain row counting: tracking a set of distinct values or executing corresponding aggregation stages. Having two documents with the same `customerCode` does not make them the same document; only the **document key** is constrained unique within a collection.

### 8.4. Joins, `UNNEST`, and Double-Counting Risks

When SQL++ multiplies rows via `JOIN` or `UNNEST`, `COUNT(*)` counts **intermediate result rows**, not necessarily distinct source documents.

For instance, if each customer has a `tags` array, `UNNEST` turns one customer with three tags into three rows. To count unique customers in such a query, consider `COUNT(DISTINCT META(c).id)` or an alternative query design. Never take a post-join count and assume it equals the document count.

## 9. `GROUP BY`: Grouping Aggregations

Requirement: "In tenant A, how many customers are there in each status?"

```sql
SELECT
    c.status AS customerStatus,
    COUNT(*) AS totalCustomers
FROM `appdata`.`sales`.`customers` AS c
WHERE c.tenantId = $tenantId
GROUP BY c.status
ORDER BY totalCustomers DESC;
```

Illustrative result:

| customerStatus | totalCustomers |
| --- | ---: |
| ACTIVE | 1200 |
| INACTIVE | 210 |
| SUSPENDED | 35 |

This is **sample data to illustrate structure**, not real system metrics.

For `GROUP BY`:

- Each group requires maintaining aggregate state. Cost depends on input row count and **number of distinct groups**.
- `ORDER BY totalCustomers DESC` can add a sorting stage.
- Selecting non-grouped/non-aggregated fields must follow SQL++ rules and define aggregation semantics clearly.
- Handle documents missing `status` according to business data rules; do not silently bucket them as ACTIVE.
- Continuously refreshed charts must decide whether slight lag relative to new writes is acceptable or whether stronger scan consistency is needed.

If you only need a single count for `status = "ACTIVE"`, `countByTenantIdAndStatus(...)` is simpler than a `GROUP BY` across all statuses.

## 10. Cost: Returning a Single Value Can Still Require Substantial Work

A `COUNT(*)` returns **one number**, yet the Query Service still has to determine **how many rows qualify**. Few bytes sent to the client does not mean server-side work is cheap.

```mermaid
flowchart LR
    A["Repository countBy..."] --> B["SQL++ Query Service"]
    B --> C["Optimizer chooses index"]
    C --> D["Index scan / index aggregation"]
    D --> E{"Index covers data?"}
    E -->|Yes| F["Aggregate from index"]
    E -->|No| G["Fetch document if needed"]
    G --> F
    F --> H["Return a long value"]
```

The diagram shows steps that **may** appear in a query plan, not a fixed shape for every query. The optimizer can apply index-level aggregation optimizations when eligible, or it may have to scan many index entries and fetch documents.

| Approach | Data transferred to app | Couchbase-side cost to watch |
| --- | --- | --- |
| `existsById(key)` | `boolean` | Single-key lookup, no SQL++ index required |
| `findById(key)` | One entity if present | KV lookup and JSON transfer/mapping |
| Derived `existsBy...` | `boolean` | SQL++ by predicates; may short-circuit if plan is optimal |
| `countBy...` | One `long` | Must determine matching rows; index scan/aggregation cost |
| `findBy...` then `list.size()` | All matching entities | Fetches and transfers every document; often far costlier than count |
| `findAll()` then `stream().filter(...).count()` | Potentially the entire entity set | Very expensive in memory, network, and query load; avoid when only counting |
| Multi-field `GROUP BY` | Multiple summary rows | Scan, grouping, and potentially large sort/hash cost |
| `COUNT(DISTINCT field)` | One number | Deduplication and value-cardinality cost |

**Key rule:** when you only need **at least one** match, avoid counting all rows just to test `count > 0` if a key lookup or existence query is more efficient. When you need the **exact count**, avoid loading all entities into the application just to call `size()`.

### 10.1. Do Not Claim `COUNT(*)` Always Scans Every Document

With a suitable index, the Query Service can count from **index entries**, and even apply aggregation pushdown, without fetching full JSON documents. Therefore, the accurate statement is: the cost of `count` depends on **entries inspected, indexes, and the execution plan**, rather than always reading every document.

Conversely, a count query on a huge collection with low-selectivity predicates or an unsuitable index can still be expensive even though the result is a single number.

### 10.2. Cardinality and Selectivity

- **Cardinality:** number of distinct values or number of rows in a dataset.
- **Selectivity:** how narrowly the WHERE predicate filters the dataset.

The filter `tenantId = "tenant-a"` in a system with thousands of tenants can be highly selective. However, if tenant A accounts for 90% of all data, counting all customers of tenant A still processes a large range. Cost estimates must be based on actual data distribution, not just field names.

### 10.3. High-Frequency Repeated Counts

A dashboard with 100 metric tiles, each running its own `countBy...` every second, can place heavy load on the Query Service even if each query is fairly fast. Consider consolidating metrics into one grouped query, short-lived caching where permitted, or maintaining a dedicated aggregated read model when read frequency is very high.

## 11. Choosing Indexes for `countBy...`

Suppose the frequent query is:

```sql
SELECT RAW COUNT(1)
FROM `appdata`.`sales`.`customers` AS c
WHERE c.tenantId = $tenantId
  AND c.status = $status;
```

An illustrative index:

```sql
CREATE INDEX ix_customers_tenant_status
ON `appdata`.`sales`.`customers`(
    tenantId,
    status
);
```

With predicates on `tenantId` and `status`, an index containing these fields helps the Query Service narrow the scan range. If the workload filters by tenant first and then status, this field order is typically a reasonable starting point; measure and inspect plans on real data.

For existence checks by tenant and customer code:

```sql
CREATE INDEX ix_customers_tenant_code
ON `appdata`.`sales`.`customers`(
    tenantId,
    customerCode
);
```

You do not have to create both indexes in every application. Every index adds storage and write-maintenance cost on inserts, updates, and deletes. When there are many query patterns, design the index set around the overall workload rather than adding one index per repository method.

### 11.1. Using `EXPLAIN` to Verify

```sql
EXPLAIN
SELECT RAW COUNT(1)
FROM `appdata`.`sales`.`customers` AS c
WHERE c.tenantId = "tenant-a"
  AND c.status = "ACTIVE";
```

Questions to answer from the execution plan:

1. Which index does the query use? Is it the right index for the predicates?
2. Is it scanning nearly the whole index or falling back to a primary index?
3. Does it need a `Fetch` step to read document bodies, or can the index cover the count?
4. Are there expensive aggregate, group, exchange, or sort operators?
5. How do latency, scanned index entries, and system load scale as data grows?

**Do not look only at a single run's timing** over a few hundred documents; test with production-like volume, tenant/status distribution, load, and topology.

### 11.2. Do Not Overuse Primary Indexes

A primary index allows some queries to run without attribute-specific secondary indexes, but it is not a default performance solution. For count operations with stable predicates, a targeted secondary index usually reduces inspected entries.

### 11.3. Right Keyspace

An index created on `appdata.sales.customers` does not directly serve `appdata.sales.archived`. If `countBy...` returns surprising numbers or SQL++ reports a missing index, verify the bucket/scope/collection mapped by Spring Data, not just the repository name.

## 12. Consistency: Right After Writing, Is `count` Updated Yet?

### 12.1. KV and Indexes Have Different Update Paths

Example:

```java
Customer customer = new Customer(
        "customer::tenant-a::C105",
        "tenant-a", "C105",
        "Hanh", "ACTIVE", 0);

Customer saved = repository.save(customer);

boolean foundByKey = repository.existsById(saved.getId());
long activeCount = repository.countByTenantIdAndStatus(
        "tenant-a", "ACTIVE");
```

`existsById` uses the key-based KV path. `countByTenantIdAndStatus` typically executes SQL++ over an index. Couchbase can update indexes **asynchronously** relative to mutations. Therefore, under low scan consistency, a count query may not yet reflect the newly written document even though KV already sees the key.

### 12.2. Important Scan Consistency Levels

| Level | General meaning | Cost / trade-off |
| --- | --- | --- |
| `NOT_BOUNDED` | Query does not wait for indexes to catch up to a specific mutation point; typically the default | May temporarily miss recent writes |
| `REQUEST_PLUS` | Waits for indexes to catch up to changes before the request per mode semantics | Can increase latency, especially when index lag is high |
| Mutation-state consistency, e.g., `AT_PLUS` | Waits for indexes up to recorded mutations | Requires mutation metadata and supporting APIs |

Example requesting `REQUEST_PLUS` via the Couchbase Java SDK (illustrated independently of repositories):

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;
import com.couchbase.client.java.query.QueryScanConsistency;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

// cluster was initialized/configured beforehand:
QueryResult queryResult = cluster.query(
        "SELECT RAW COUNT(1) " +
        "FROM `appdata`.`sales`.`customers` AS c " +
        "WHERE c.tenantId = $tenantId " +
        "AND c.status = $status",
        queryOptions()
                .parameters(
                        JsonObject.create()
                                .put("tenantId", "tenant-a")
                                .put("status", "ACTIVE"))
                .scanConsistency(QueryScanConsistency.REQUEST_PLUS));
```

This snippet shows how to configure consistency in the **SDK**; it does not mean all derived `countBy...` methods automatically inherit `REQUEST_PLUS`. How consistency is configured in Spring Data must be checked against your specific version.

**`REQUEST_PLUS` does not turn COUNT into a transaction** and does not guarantee that the document set stays frozen while the application processes the result. It addresses index lag according to scan consistency semantics, not multi-step read–write races or system-wide isolation.

## 13. TTL, Soft Deletes, and Defining "Existing"

A Couchbase document may have a TTL assigned. Upon expiration, `existsById(key)` can return false; SQL++ queries will also stop including expired documents in results depending on index/consistency state. Thus, a decreasing `count` does not necessarily mean the application called `deleteById`.

Applications may also use **soft deletes**, e.g., storing a field:

```json
{
  "tenantId": "tenant-a",
  "customerCode": "C102",
  "status": "DELETED"
}
```

The document still exists by key, so `existsById(key)` remains true. Yet if "active customer" is defined as `status = "ACTIVE"`, `countByTenantIdAndStatus("tenant-a", "ACTIVE")` will not count it.

| Question | How to define it |
| --- | --- |
| Does the document with that key exist in storage? | `existsById(fullKey)` |
| Is there an active business customer? | Query filtering `status = "ACTIVE"` and tenant |
| How many non-soft-deleted customers exist? | Query filtering status per business rules |
| How many documents ever existed historically? | Cannot be inferred directly from current documents; requires audit/event history or historical metrics |

When designing statistics, explicitly state tenant, status, time, TTL, and collection conditions; avoid generic variable names like `total` without knowing which set is being summed.

## 14. Race Conditions: Why `exists`/`count` Cannot Guard Write Operations

### 14.1. `existsById` Followed by `save` Can Be Interleaved

Error-prone pattern:

```java
String key = "customer::tenant-a::C102";

if (!repository.existsById(key)) {
    repository.save(customer);
}
```

Two requests A and B can both read "does not exist", then both write. If the `save` path permits upsert or mapping does not enforce insert-only, data can be overwritten. Checking existence and writing are **two separate steps**.

For "create only if the key does not exist", use an atomic insert-only operation supported by Couchbase, for example:

```java
import org.springframework.data.couchbase.core.CouchbaseTemplate;

public Customer createOnly(
        CouchbaseTemplate template, Customer entity) {
    return template.insertById(Customer.class).one(entity);
}
```

Fluent API availability and signatures should be verified on your Spring Data Couchbase version; the core principle is that **key non-existence is checked atomically at write time**, not in a separate pre-check query. The SDK's `insert` can also be used.

### 14.2. `count < limit` Followed by Creating a Document Does Not Enforce Quotas

Suppose a tenant is allowed at most 100 ACTIVE customers:

```java
long count = repository.countByTenantIdAndStatus(
        tenantId, "ACTIVE");

if (count < 100) {
    repository.save(newCustomer);
}
```

This is **not** a safe quota enforcement mechanism under concurrency:

- Two requests can both read `count = 99` and both create a new customer, resulting in 101.
- If the query uses an index that lags behind, the count can already be stale even before concurrent requests arrive.
- Another request can activate, delete, or change customer status between counting and writing.

If the quota is a **strict invariant**, design synchronization at write time: transactions covering the related operations, a quota-tracking document with CAS combined with proper commit/recovery mechanics, or an explicit slot-allocation/idempotency workflow. Using CAS only on a quota document while writing the customer in an independent mutation can still leave partial state without a transaction or compensating recovery.

### 14.3. Never Use `count() + 1` as an ID

`count() + 1` is not a safe ID generator. Documents can be deleted, TTLs can expire, or concurrent requests can read the same count. Resulting IDs can collide or drop below previously issued IDs.

Choose immutable document keys derived from genuinely unique business IDs, UUIDs, or a contention-safe ID allocation mechanism. Never use current document count as an identifier source.

## 15. Multi-Group Statistics: Direct Queries or Read Models?

For dashboards displaying many tenant metrics, running queries on every page load can become inefficient at high document counts or high read traffic.

There are three main approaches:

| Approach | Best suited when | Trade-offs |
| --- | --- | --- |
| Direct `countBy...`/SQL++ | Moderate query frequency, flexible ad-hoc filters needed | Depends on indexes, Query Service, consistency |
| Single SQL++ `GROUP BY` query | Multiple breakdown groups needed together | Can incur scan/aggregate cost, but reduces separate query calls |
| Dedicated summary document (*materialized counter/read model*) | Fixed metrics read very frequently | Must maintain synchronization, handle duplicate events, retries, and drift |

### 15.1. Read Model Example

You can store a summary document:

```text
Key: customer-stats::tenant-a
```

```json
{
  "tenantId": "tenant-a",
  "active": 1200,
  "inactive": 210,
  "lastUpdated": "2026-11-25T02:00:00Z"
}
```

Reading a summary document via KV can be much cheaper than running multiple SQL++ COUNT queries over large datasets. However, **count accuracy must be designed intentionally**: status changes, TTLs, deletions, retries, and concurrent writes can all cause counters to drift.

- **Eventual consistency acceptable:** update the read model asynchronously, record `lastUpdated`, and run periodic reconciliation.
- **Exact count required at commit time:** use transactions or a consistency design that updates the business document and statistics as one unit.
- **Atomic increment/decrement on a counter key:** resolves contention on the counter itself only; it does not automatically make the customer mutation and counter update commit together.
- **TTL and soft deletes:** establish a policy to decrement/adjust counts when documents leave the active business set; never compute current totals solely from creation counts.

Do not cache counts indefinitely when numbers drive critical decisions. Define acceptable staleness per use case: dashboard display, audit reporting, billing, or quota enforcement.

### 15.2. Choosing Precision by Question

- **Overview UI:** counts lagging by a few seconds may be acceptable if the product clearly communicates this behavior.
- **Periodic operational reports:** can run batch queries, store snapshot timestamps, and record filter parameters.
- **Auditing, billing, or strict quotas:** require invariants and transactional/reconciliation models; never use a point-in-time COUNT as a concurrency lock.
- **Pagination totals:** total counts can shift as data changes; choosing `Page` vs. `Slice` depends on whether an exact total is truly needed.

## 16. `Page` and Hidden Count Costs in Pagination

Example:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerPageRepository
        extends CouchbaseRepository<Customer, String> {

    Page<Customer> findByTenantIdAndStatus(
            String tenantId, String status, Pageable pageable);
}
```

When returning `Page<Customer>`, the application may need both **the current page's data** and **the total result count**. Depending on the repository/implementation, the total count can trigger an additional aggregation query. On large tables, computing the total can contribute substantially to latency even when a page only returns 20 rows.

```java
import org.springframework.data.domain.PageRequest;

Page<Customer> page =
        pageRepository.findByTenantIdAndStatus(
                "tenant-a", "ACTIVE",
                PageRequest.of(0, 20));

long total = page.getTotalElements();
```

`PageRequest.of(0, 20)` limits **the page payload size**, not the number of documents examined for the total count. If you only need to know whether a next page exists, consider `Slice<T>` in supported repository versions, or a cursor/keyset design, to avoid requesting total counts on every read.

Do not assume `Page` is a consistent snapshot between page items and total count under concurrent writes/deletes. If business logic requires a point-in-time snapshot, evaluate another consistency strategy.

## 17. Reactive: `Mono`/`Flux` Do Not Make Counting Free

In reactive applications, `ReactiveCouchbaseRepository` typically represents single results with `Mono<T>` and result streams with `Flux<T>`.

Example:

```java
package com.example.customer;

import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public interface ReactiveCustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {

    Mono<Long> countByTenantIdAndStatus(
            String tenantId, String status);

    Flux<Customer> findByTenantIdAndStatus(
            String tenantId, String status);
}
```

Usage:

```java
Mono<Boolean> existsByKey =
        reactiveRepository.existsById(
                "customer::tenant-a::C102");

Mono<Long> activeCount =
        reactiveRepository.countByTenantIdAndStatus(
                "tenant-a", "ACTIVE");

Flux<Customer> activeCustomers =
        reactiveRepository.findByTenantIdAndStatus(
                "tenant-a", "ACTIVE");
```

`Mono<Boolean>` can emit `false` and `Mono<Long>` can emit `0L`: those are still **valid values**, not `Mono.empty()`. If the query fails to execute, the publisher emits an `onError` signal; never turn every error into `0L`/`false`.

Reactive helps coordinate asynchronous operations and utilize threads efficiently, yet SQL++ counts still require indexes/aggregation and remain subject to scan consistency. Avoid firing unbounded parallel aggregation queries merely because APIs return `Mono`.

If statistics are needed right after a mutation in a reactive flow, clarify mutation completion points, the subsequent query's scan consistency, and business requirements. Never call `block()` arbitrarily inside a reactive request pipeline.

## 18. Practice: Measuring the Right Access Path and Latency

Create test data in `appdata.sales.customers`:

| Document key | tenantId | customerCode | status |
| --- | --- | --- | --- |
| `customer::tenant-a::C101` | tenant-a | C101 | ACTIVE |
| `customer::tenant-a::C102` | tenant-a | C102 | ACTIVE |
| `customer::tenant-a::C103` | tenant-a | C103 | INACTIVE |
| `customer::tenant-b::C102` | tenant-b | C102 | ACTIVE |

Perform the steps:

1. **Key existence:** call `existsById("customer::tenant-a::C102")`, `existsById("customer::tenant-a::C999")`, and `existsById("C102")`; explain each outcome.
2. **Count by JSON:** call `countByTenantIdAndStatus("tenant-a", "ACTIVE")`; with sample data, expect `2L`. Also call with `"SUSPENDED"` to observe `0L`.
3. **Count the right scope:** compare `count()`, `countByTenantId("tenant-a")`, and `SELECT RAW COUNT(*) FROM ...`. If another entity type exists in the collection, analyze the effect of mapping/discriminators.
4. **Indexes:** before and after creating `ix_customers_tenant_status`, inspect the count query with `EXPLAIN`. Record the chosen index, scanned/fetched entries, and latency on representative data.
5. **Consistency:** insert C104 ACTIVE and then call `existsById` and `countByTenantIdAndStatus` closely together; test `REQUEST_PLUS` when immediate visibility of recent writes is needed.
6. **`COUNT(field)`:** add a document without `displayName` and compare `COUNT(*)` with `COUNT(c.displayName)`.
7. **`GROUP BY`:** count customers by `status` and reconcile the sum of groups against `COUNT(*)` when groups cover all rows.
8. **Race condition:** simulate two requests both seeing `count = 2` and both creating a customer under a limit of 3; explain why a pre-check counter does not enforce the limit.
9. **Pagination:** fetch a page of 2–3 items and observe the cost of computing `totalElements` when `Page` triggers a count query.
10. **Reactive:** test `Mono<Long>` count when no rows match; confirm it emits `0L` rather than completing empty.

Use test data and collections only. Latency and plans depend on Couchbase version, data distribution, topology, indexes, and real load; do not draw performance conclusions from four sample documents.

## 19. Common Errors and How to Handle Them

| Symptom | Common cause | What to check / how to handle |
| --- | --- | --- |
| `existsById("C102")` returns false even though customer C102 exists | Business code passed instead of document key | Pass the full key; verify collection |
| `existsById(key)` is true but `countBy...` has not incremented | SQL++ index lags behind mutation or filter differs | Check scan consistency, tenant/status, and mapping |
| `count()` differs from manual count query | Different keyspace, type discriminator, or query filter | Compare actual generated SQL++; do not assume identical scope |
| `countBy...` runs slowly | Low-selectivity predicate or unsuitable index | Inspect `EXPLAIN`, measure index scan, design index |
| Count query reports "no index available" | Missing SQL++ index | Create/adjust index on the right collection |
| Query returns `0` when data should exist | Wrong keyspace, wrong filter, stale index | Check each hypothesis; distinguish from errors |
| `COUNT(field)` is smaller than `COUNT(*)` | `NULL`/`MISSING` values present | Choose count expression matching the goal |
| `GROUP BY` sum exceeds document count | `JOIN`/`UNNEST` multiplied rows | Re-examine intermediate rows and `DISTINCT` |
| Quota exceeded despite `count < limit` | Concurrent requests, stale count query | Enforce invariant at write/transaction time |
| Duplicate IDs when using `count() + 1` | Deletions, TTL, race conditions | Use a stable/unique ID generation strategy |
| Dashboard overloads Query Service | Too many continuous count queries | Consolidate queries, cache with TTL, or use a read model |
| Reactive count emits an error | Query/infrastructure failure | Handle `onError`; do not silently return `0L` |

## 20. Self-Check Questions

1. How do `existsById(id)` and `existsByTenantIdAndCustomerCode(...)` differ in input and execution path?
2. Why does `COUNT(*)` return a single number yet still potentially scan a large number of index entries?
3. When you only need to know whether any ACTIVE customer exists, why is counting all ACTIVE customers not always necessary?
4. Under what condition can `COUNT(c.displayName)` be smaller than `COUNT(*)`?
5. How does `COUNT(DISTINCT c.customerCode)` answer a different question from `COUNT(*)`?
6. Why should you not use `existsById` then `save` to guarantee a new key?
7. Why is `countByTenantIdAndStatus(...) < limit` insufficient to enforce a quota?
8. Why can `REQUEST_PLUS` make a count reflect recent writes without turning a sequence of operations into a transaction?
9. Does `Page<Customer>` returning 20 documents mean only 20 documents are examined when computing `getTotalElements()`?
10. Why can a document with `status = "DELETED"` still cause `existsById(key)` to return true?
11. When is a summary read model better than direct SQL++ COUNT, and what consistency problems must it solve?
12. How does a `Mono<Long>` emitting `0L` differ from `Mono.empty()` and `onError`?

## 21. Key Takeaways

**`existsById` checks by document key; `count` and `existsBy...` over JSON fields typically use SQL++ and indexes.** The cost of an aggregation depends on inspected entries, filter selectivity, indexes, fetch/group/sort stages, and scan consistency—**not on the fact that the output is a single number or boolean**.

Use `exists` when only a yes/no answer is needed, `count` when an exact count over a well-defined scope is required, and `GROUP BY` when breaking down multiple groups. Never turn `exists`/`count` into a concurrency lock for writes: use insert-only, CAS, transactions, or idempotency aligned with business invariants. When moving to `CouchbaseTemplate` and `ReactiveCouchbaseRepository`, these distinctions between KV, SQL++, TTL, and consistency still apply.
