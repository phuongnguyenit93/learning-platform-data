# Distinguishing Key-Based Operations from SQL++ Operations

In the **Repository** chapter of **SPRING_DATA_COUCHBASE**, the same `CouchbaseRepository` interface can expose two groups of operations with **different execution paths**: accessing documents via **key-value (KV)** when the document key is known, and running **SQL++** queries when filtering, sorting, paginating, or aggregating by data fields.

Distinguishing these two groups helps you pick the right API, design sensible document keys, create appropriate indexes for your bucket/scope/collection, understand latency and read-after-write consistency, and know when to move to `CouchbaseTemplate`, custom queries, or reactive APIs.

## 1. Lesson Objectives

After this lesson, you can:

- Identify which repository methods use **KV lookup by document key** and which ones typically execute **SQL++ queries**.
- Distinguish `@Id`/document key from JSON fields such as `customerCode`, even when they contain similar values.
- Write Spring Data Couchbase examples accessing data via `findById` and querying via derived query methods or `@Query`.
- Explain why SQL++ queries require indexes and why a query may not immediately see newly written changes when using low scan consistency.
- Read signals from `EXPLAIN`, select secondary indexes, and avoid common performance pitfalls.
- Choose the appropriate approach considering TTL, CAS, tenant authorization, and synchronous/reactive APIs.

## 2. Document Keys and JSON Fields Are Different

Suppose the application stores customers in:

```text
Bucket:       appdata
Scope:        sales
Collection:   customers

Document key: customer::tenant-a::C102
```

Illustrative JSON value:

```json
{
  "tenantId": "tenant-a",
  "customerCode": "C102",
  "displayName": "Lan Anh",
  "status": "ACTIVE"
}
```

The document key belongs to **Couchbase identifying metadata** and is unique within a **collection**. The `tenantId`, `customerCode`, `displayName`, and `status` fields are JSON payload content. The two access paths answer different questions:

- **KV by key:** "What is the document with exact key `customer::tenant-a::C102`?"
- **SQL++ by data:** "Which customers belong to tenant A, are ACTIVE, and have names starting with 'Lan'?"

Couchbase does not automatically turn `customerCode = "C102"` into key `customer::tenant-a::C102`. Key composition rules are defined by the application and must be applied consistently.

A SQL++ query can use `META(c).id` to work with keys inside a query; that **does not convert** a `SELECT` statement into a repository KV call. The SQL++ optimizer may select a plan suited to the predicate and indexes, but the application still goes through the SQL++ query path.

## 3. Two Access Paths Seen from the Repository

```mermaid
flowchart TD
    A["Spring Data Couchbase application"] --> B{"Document key known?"}
    B -->|"Exact key available"| C["findById / existsById / deleteById"]
    B -->|"Only JSON conditions available"| D["findByTenantId / @Query / findAll"]
    C --> E["KV API to collection"]
    D --> F["SQL++ Query Service"]
    F --> G["Optimizer and index scan"]
    G --> H["Fetch document if needed"]
    E --> I["KV result"]
    H --> J["Query result rows"]
```

| Criterion | Key-based KV operation | SQL++ query |
| --- | --- | --- |
| Primary input | **Exact document key** | Predicates on JSON, metadata, expressions, or related keys |
| Repository examples | `findById(id)`, `existsById(id)`, `deleteById(id)` | `findByTenantId(...)`, `findByStatus(...)`, `findAll()`, `@Query` |
| Needs a SQL++ index to look up by key? | **No** | Usually **needs a suitable index** for the query |
| Result type | A single document, existence flag, or write/delete result | One or more rows; supports filtering, pagination, sorting, aggregation |
| Execution engine | Couchbase KV path | Query Service and optimizer |
| Read-after-write consistency | Key reads via KV use direct access semantics | Results may depend on index **scan consistency** |
| Best fit | CRUD on objects whose key is already known | Searching by attributes, listing views, reporting |
| Optimization focus | Key, payload, CAS, timeouts, connections | Indexes, predicates, ORDER BY, LIMIT, projections, execution plan |

**Note:** `save(entity)` is a key-based write operation, but choosing insert/upsert/replace and checking CAS can depend on entity state, `@Version`, and the Spring Data version. Do not infer from the name `save` that it always guarantees insert-only semantics.

## 4. Declaring Entity and Repository for Both Access Patterns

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

    @Version
    private Long version;

    public Customer() {
    }

    public Customer(String id, String tenantId, String customerCode,
                    String displayName, String status) {
        this.id = id;
        this.tenantId = tenantId;
        this.customerCode = customerCode;
        this.displayName = displayName;
        this.status = status;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String tenantId) { this.tenantId = tenantId; }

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

    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }
}
```

`@Id String id` maps to the **document key**. `@Version Long version` participates in CAS-based optimistic locking on writes; version is not a business field for searching customers.

`@Scope` and `@Collection` specify the mapping target. They do not create the scope/collection on Couchbase automatically. The application needs connection configuration, a default bucket, an existing scope/collection, and appropriate access permissions.

### 4.2. Repository Containing Both Kinds of Methods

```java
package com.example.customer;

import java.util.List;
import java.util.Optional;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    // SQL++ queries by JSON fields:
    List<Customer> findByTenantId(String tenantId);

    Optional<Customer> findByTenantIdAndCustomerCode(
            String tenantId, String customerCode);

    List<Customer> findByTenantIdAndStatus(
            String tenantId, String status);
}
```

Inherited methods like `findById` accept `String`, matching `@Id String id`. Custom-declared methods `findByTenantId`, `findByTenantIdAndCustomerCode`, and `findByTenantIdAndStatus` are **derived queries**: Spring Data parses their names to generate queries on entity fields, typically executed via SQL++.

**Being inside the same interface does not mean every method uses the same access path.**

## 5. Key-Based Operations: KV Access

### 5.1. Reading, Checking Existence, and Deleting

```java
String key = "customer::tenant-a::C102";

// Read exact document key:
Optional<Customer> customer = repository.findById(key);

// Check key existence:
boolean exists = repository.existsById(key);

// Delete exact document key (in test environment):
repository.deleteById(key);
```

This is the group of key-based operations, because the **exact identifier** is known. No SQL++ index on `tenantId` or `customerCode` is required to execute these calls.

If you call `repository.findById("C102")` when the actual key is `customer::tenant-a::C102`, the call will not find the document. Spring Data does not prepend prefixes or look up by `customerCode` automatically.

A centralized key-builder helper prevents mistakes:

```java
public final class CustomerKeys {

    private CustomerKeys() {
    }

    public static String of(String tenantId, String customerCode) {
        if (tenantId == null || tenantId.isBlank()
                || customerCode == null || customerCode.isBlank()) {
            throw new IllegalArgumentException(
                    "tenantId/customerCode must not be blank");
        }
        if (tenantId.contains("::") || customerCode.contains("::")) {
            throw new IllegalArgumentException(
                    "Key component must not contain '::'");
        }
        return "customer::" + tenantId + "::" + customerCode;
    }
}
```

With a key like the example, if the application already has both `tenantId` and `customerCode`, it **already knows the key** and should consider `findById(CustomerKeys.of(...))`. Querying by the two JSON fields is still valid, but carries additional index and scan consistency requirements.

### 5.2. Writing by Key

```java
Customer customer = new Customer(
        CustomerKeys.of("tenant-a", "C102"),
        "tenant-a",
        "C102",
        "Lan Anh",
        "ACTIVE");

Customer stored = repository.save(customer);
```

`save` writes the document identified by `@Id`. For entities with `@Version`, the write is also influenced by new/existing state and CAS. Choosing create vs. update must be decided at the business layer:

- **Insert-only:** use an atomic insert-only operation, such as `insertById` on `CouchbaseTemplate` or the KV SDK.
- **Edit a previously read version:** read the current entity, change the required fields, and save with `@Version`/CAS.
- **Allow create or overwrite:** consider explicit upsert.

Do not use `existsById(key)` followed by `save(entity)` as a duplicate-key guarantee: two requests can both see the key as absent before writing.

### 5.3. Key-Based KV Does Not Automatically Search by Prefix

Even when keys look like:

```text
customer::tenant-a::C101
customer::tenant-a::C102
customer::tenant-a::C103
```

`findById("customer::tenant-a::")` does **not** mean "return all customers of tenant A". The KV API requires a complete key. To fetch a set of documents by criteria, use SQL++ or an application-managed lookup structure.

## 6. SQL++ Queries: Searching by Data Fields

### 6.1. Derived Queries in Spring Data

```java
List<Customer> active =
        repository.findByTenantIdAndStatus("tenant-a", "ACTIVE");

Optional<Customer> byBusinessCode =
        repository.findByTenantIdAndCustomerCode(
                "tenant-a", "C102");
```

Here `tenantId`, `status`, and `customerCode` are **JSON properties**. Spring Data constructs the query predicates, and the Couchbase Query Service executes SQL++ against the corresponding collection.

A query can return **multiple documents**. When declaring `Optional<Customer>` for the `tenantId` and `customerCode` combination, business logic must ensure that combination is unique. Merely declaring `Optional` **does not create a unique constraint** on JSON fields; Couchbase enforces uniqueness for **document keys within a collection**.

### 6.2. Equivalent SQL++ in Query Workbench

Example finding customer code `C102` in tenant A:

```sql
SELECT
    META(c).id AS documentKey,
    c.tenantId,
    c.customerCode,
    c.displayName,
    c.status
FROM `appdata`.`sales`.`customers` AS c
WHERE c.tenantId = $tenantId
  AND c.customerCode = $customerCode;
```

In Query Workbench or the SDK, you need to supply parameters `tenantId` and `customerCode`. The SQL++ statement illustrates **the data filtering logic**, not necessarily the exact string generated by Spring Data. Queries generated by Spring Data Couchbase may include entity type discrimination predicates, projections, and metadata required for mapping.

Example finding ACTIVE customers whose name matches a pattern:

```sql
SELECT
    META(c).id AS documentKey,
    c.customerCode,
    c.displayName
FROM `appdata`.`sales`.`customers` AS c
WHERE c.tenantId = $tenantId
  AND c.status = "ACTIVE"
  AND c.displayName LIKE $namePattern
ORDER BY c.displayName
LIMIT 20;
```

SQL++ supports expressions, sorting, pagination, grouping, and appropriate joins. These are requirements that a single `findById` call cannot address.

### 6.3. Custom `@Query` When Method Names Are Not Enough

Spring Data Couchbase supports `@Query` with framework SpEL expressions, for example:

```java
package com.example.customer;

import java.util.List;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerSearchRepository
        extends CouchbaseRepository<Customer, String> {

    @Query(
        "#{#n1ql.selectEntity} " +
        "WHERE #{#n1ql.filter} " +
        "AND tenantId = $1 " +
        "AND displayName LIKE $2"
    )
    List<Customer> searchByTenantAndName(
            String tenantId, String namePattern);
}
```

Example:

```java
List<Customer> result =
        searchRepository.searchByTenantAndName(
                "tenant-a", "Lan%");
```

`#{#n1ql.selectEntity}` and `#{#n1ql.filter}` help construct the entity selection and mapping filter in Spring Data Couchbase versions supporting this syntax. Macro availability and parameter binding syntax must be verified per version. `$1` and `$2` are positional parameters; never concatenate user input directly into SQL++ strings.

`%` in `LIKE` is a wildcard; if business logic requires literal string matching, escape characters according to SQL++ rules.

## 7. Indexes: The Deciding Factor for SQL++

### 7.1. Why Does `findById` Work While `findByTenantId` Can Fail?

`findById` uses the key for KV access and needs no **SQL++ secondary index**. SQL++ must have a data access path that the optimizer can choose. Without a suitable index, the query may fail with "no index available" or use an inefficient plan.

Example creating an index for filtering by tenant and customer code:

```sql
CREATE INDEX ix_customers_tenant_code
ON `appdata`.`sales`.`customers`(
    tenantId,
    customerCode
);
```

For listing queries by tenant, status, and name:

```sql
CREATE INDEX ix_customers_tenant_status_name
ON `appdata`.`sales`.`customers`(
    tenantId,
    status,
    displayName
);
```

These are **two example indexes for two query patterns**, not a requirement to create both in every system. Indexes consume storage, memory, and write maintenance overhead; observe actual workloads before adding them.

### 7.2. Using `EXPLAIN` to Inspect the Plan

```sql
EXPLAIN
SELECT
    META(c).id AS documentKey,
    c.customerCode,
    c.displayName
FROM `appdata`.`sales`.`customers` AS c
WHERE c.tenantId = "tenant-a"
  AND c.status = "ACTIVE"
ORDER BY c.displayName
LIMIT 20;
```

In the plan, inspect:

- **Chosen index:** does the optimizer use the expected index or scan a wide range?
- **Predicate pushdown:** are the `tenantId`/`status` predicates pushed down into the index scan?
- **Fetch:** does it need to fetch the full document or does the index contain enough fields (*covering index*)?
- **Sort and limit:** does it have to sort many rows before limiting?
- **Actual cost:** measure latency, documents scanned/fetched, and Query Service load on representative data.

Do not guess latency from repository method names alone. A SQL++ query with a good index can be fast, whereas a query with a poorly matched index can be expensive even when returning a single document.

### 7.3. Avoid Overusing Primary Indexes

A primary index is useful for some testing scenarios, but should not be relied upon by default for production queries. When WHERE and ORDER BY patterns are known, a targeted secondary index typically reduces scan volume.

### 7.4. Indexes Belong to the Right Collection

`sales.customers` and `sales.archived` are two separate collections. An index created on one collection does not automatically serve the other. The same document key can also exist in both collections. When results differ from expectations, check **bucket, scope, and collection** first.

## 8. Consistency: KV Lookup vs. SQL++ Index Scan

Suppose the application just saved a customer with `save` and immediately reads it:

```java
Customer saved = repository.save(customer);

Optional<Customer> kv =
        repository.findById(saved.getId());

List<Customer> query =
        repository.findByTenantId("tenant-a");
```

The two reads do not necessarily observe the data identically at the exact same moment:

- **KV lookup** by key accesses document state directly via the KV path.
- **SQL++** depends on indexes and the **scan consistency** level. Indexes can update asynchronously relative to writes; with low consistency, a newly written document may not yet appear in query results.

Query consistency modes:

| Mode | Meaning | Trade-off |
| --- | --- | --- |
| `NOT_BOUNDED` | Does not wait for indexes to catch up to a specific mutation point; often the default for regular queries | Lower latency, but may temporarily miss recent writes |
| `REQUEST_PLUS` | Waits for indexes to process changes up to the request timestamp per this mode's semantics | Can increase latency and resource usage |
| `AT_PLUS` / mutation state | Waits for indexes up to a recorded mutation token/state | Suitable when read-your-own-writes is required and mutation metadata is available |

How to configure this via SDK or Spring Data depends on the version in use. Example with the Couchbase Java SDK:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;
import com.couchbase.client.java.query.QueryScanConsistency;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

// cluster is an already-configured and lifecycle-managed object.
QueryResult rows = cluster.query(
        "SELECT META(c).id AS documentKey, c.displayName " +
        "FROM `appdata`.`sales`.`customers` AS c " +
        "WHERE c.tenantId = $tenantId",
        queryOptions()
                .parameters(
                        JsonObject.create().put("tenantId", "tenant-a"))
                .scanConsistency(QueryScanConsistency.REQUEST_PLUS));
```

This snippet illustrates selecting consistency when **querying directly via the SDK**; it does not mean repository derived queries automatically use `REQUEST_PLUS`. To apply that consistency through Spring Data, configure the appropriate query path and verify on your exact version.

**Rule of thumb:** if you already know the key of a recently written document and only need to read that document, use `findById`. If you need to filter by attributes and must immediately observe recent writes, determine your scan consistency requirements and performance trade-offs.

## 9. Pagination and Result Size

When fetching multiple documents, avoid calling `findAll()` and filtering in Java. Leverage WHERE, ORDER BY, and result limits on the server.

Example repository supporting pagination:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerPageRepository
        extends CouchbaseRepository<Customer, String> {

    Page<Customer> findByTenantIdAndStatus(
            String tenantId,
            String status,
            Pageable pageable);
}
```

Usage:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

Page<Customer> page =
        customerPageRepository.findByTenantIdAndStatus(
                "tenant-a",
                "ACTIVE",
                PageRequest.of(
                        0, 20, Sort.by("displayName").ascending()));
```

For large datasets, evaluate indexes serving WHERE/ORDER BY, the count query cost of `Page`, and pagination depth. For deep browsing, cursor/keyset pagination can be more efficient than large offsets, provided a stable ordering and API contract are designed.

In multi-tenant systems, always include the appropriate tenant filter: `findByCustomerCode("C102")` risks returning another tenant's data if unchecked. A tenant prefix in the document key **does not replace authorization** in the service/controller.

## 10. SQL++ Can Look Up by Key, but It Is Not KV

You can write:

```sql
SELECT META(c).id AS documentKey, c.*
FROM `appdata`.`sales`.`customers` AS c
WHERE META(c).id = "customer::tenant-a::C102";
```

This is still **SQL++**. The optimizer may recognize the key predicate and pick a favorable plan, yet the request still passes through the Query Service, its syntax, and query permissions. If the application only needs to read one document with a known key, `repository.findById(key)` expresses the intent directly and requires no index just to locate the key.

Conversely, if you only know `status`, `tenantId`, a date range, or a partial name, you cannot "guess" the full key. SQL++ or a business lookup structure is appropriate.

## 11. TTL, CAS, Transactions, and Reactive

### 11.1. TTL Can Make a Document Disappear

A document with TTL can expire between two requests. Afterward, `findById(key)` may return `Optional.empty()`. SQL++ will also stop returning expired documents; results at a given instant may additionally be affected by index lag/consistency. "Query didn't see it" does not by itself prove the write failed.

### 11.2. CAS Controls Writes, Not Search Predicates

`@Version` mapped to CAS protects concurrent updates. Regardless of whether an entity was read via `findById` or SQL++, writing back a stale copy still requires CAS validation at **write time** to prevent lost updates. A `SELECT` by JSON fields does not automatically create optimistic locking for a subsequent `save`.

### 11.3. Multiple Documents Need Their Own Consistency Strategy

A sequence of `findById`, `save`, and derived queries does not implicitly form a transaction. When business rules require updating multiple documents atomically, evaluate Couchbase transactions, their configuration, and version limits. Whether reads used KV or SQL++ does not solve multi-document atomicity on its own.

### 11.4. Reactive Changes Execution Model, Not Access Mechanics

With `ReactiveCouchbaseRepository`:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactiveCustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {

    Flux<Customer> findByTenantId(String tenantId);
}

// Assume reactiveCustomerRepository is already injected:
Mono<Customer> one = reactiveCustomerRepository.findById(
        "customer::tenant-a::C102");

Flux<Customer> many =
        reactiveCustomerRepository.findByTenantId("tenant-a");
```

`Mono<Customer>` from `findById` represents a key-based read; `Flux<Customer>` from `findByTenantId` is a predicate-based query. Reactive does not create indexes automatically, alter scan consistency, or remove CAS/TTL requirements. Avoid calling `block()` arbitrarily inside a reactive pipeline.

## 12. Diagnosing Issues by Access Path

| Symptom | First thing to check | Resolution |
| --- | --- | --- |
| `findById("C102")` returns empty | Actual key format | Pass the full key; verify the right collection |
| `findById(key)` works but `findByTenantId(...)` fails | Does the collection have a suitable SQL++ index? | Create/adjust secondary index; inspect `EXPLAIN` |
| Derived query misses a newly created record | Scan consistency and index progress | Choose appropriate consistency or read by key |
| SQL++ is slow despite returning few rows | Index, scanned/fetched row count, ORDER BY | Optimize predicates/index/projection; measure the plan |
| Query Workbench shows data but repository query returns none | Different keyspace, type discriminator, mapping? | Compare the query generated by Spring Data with entity config |
| `save` overwrites another request's update | Is `@Version`/CAS present? | Use optimistic locking and handle conflicts |
| Two tenants see each other's data | Tenant predicate and service authorization | Enforce tenant filtering on both read paths |
| Document vanishes after some time | TTL/expiration | Check expiration policy |
| Query timeout | Query Service, index, consistency, load | Inspect plans/metrics; do not treat timeout as "no data" |
| `findAll()` consumes excessive resources | Unbounded result set | Add filters, pagination, or batch processing |

## 13. Practice Exercise

Use a test Couchbase environment with bucket `appdata`, scope `sales`, and collection `customers`. Create at least four documents:

| Document key | tenantId | customerCode | status | displayName |
| --- | --- | --- | --- | --- |
| `customer::tenant-a::C101` | tenant-a | C101 | ACTIVE | Anh |
| `customer::tenant-a::C102` | tenant-a | C102 | ACTIVE | Lan |
| `customer::tenant-a::C103` | tenant-a | C103 | INACTIVE | Minh |
| `customer::tenant-b::C102` | tenant-b | C102 | ACTIVE | Binh |

Perform:

1. Call `findById("customer::tenant-a::C102")`; verify it returns customer Lan.
2. Call `findById("C102")`; explain why the document from step 1 is not found.
3. Call `findByTenantIdAndStatus("tenant-a", "ACTIVE")`; verify only C101 and C102 of tenant A are returned.
4. Test the derived query before/after creating a suitable index; use `EXPLAIN` to observe the scan plan.
5. Write a new document, immediately read via `findById`, then search via SQL++ with default consistency; observe and explain if results differ. Try `REQUEST_PLUS` when needed.
6. Run `SELECT META(c).id ... WHERE META(c).id = ...`; compare intent and execution path with `findById`.
7. Run a query limited to 20 rows with ORDER BY; compare scanned row counts as you change the index.

Latency depends on data, topology, Couchbase version, indexes, and system load. Only draw performance conclusions after testing in a representative environment.

### Self-Assessment Questions

1. Why does `findById("customer::tenant-a::C102")` not require a SQL++ index?
2. Why does `findByTenantIdAndCustomerCode("tenant-a", "C102")` usually require an index even though it returns only one document?
3. When can a SQL++ query be replaced by `findById`?
4. Why is calling `findAll()` and filtering in Java inefficient when a collection is large?
5. What problem does `REQUEST_PLUS` solve and what are its trade-offs?
6. Does `@Version` depend on whether the read path was KV or SQL++?
7. Does `SELECT ... WHERE META(c).id = ...` become repository `findById`?

## 14. Key Takeaways

In Spring Data Couchbase, **access by document key** and **querying by JSON content** are two distinct mechanisms even though both are exposed through a repository. `findById`, `existsById`, and `deleteById` operate directly on keys; derived queries, `@Query`, and collection-wide query operations typically go through SQL++ and require appropriate indexes.

Designing stable keys keeps CRUD simple. Designing indexes for query patterns keeps SQL++ efficient. When combining both access paths, pay attention to scope/collection, asynchronous index updates, scan consistency, CAS/optimistic locking, TTL, and tenant authorization. These principles continue to apply when scaling out to `CouchbaseTemplate`, transactions, and `ReactiveCouchbaseRepository`.
