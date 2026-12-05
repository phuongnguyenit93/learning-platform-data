# Primary Indexes and Secondary Indexes in Spring Data Couchbase

In Couchbase, reading a document by key and finding documents via SQL++ conditions are two different data access mechanisms. An application using **Spring Data Couchbase** might execute `findById(...)` very quickly yet encounter a missing-index error, or take a long time, when calling `findByEmail(...)`. A common cause is not clearly distinguishing between a **primary index** and a **secondary index**.

This lesson belongs to the **Indexes** chapter of the **SPRING_DATA_COUCHBASE** module, focusing on how both index types serve the Query Service, their relationship with repositories and `CouchbaseTemplate`, and the decisions to consider when designing buckets/scopes/collections and operating the system. This knowledge provides the foundation for choosing indexes based on SQL++ queries, optimizing performance, and handling consistency requirements in applications using TTL, CAS, transactions, or reactive APIs.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **document ID**, **primary index**, and **secondary index**; understand why an index in SQL++ is not the same as a primary key constraint in a relational database.
2. Create primary indexes and secondary indexes for a collection using SQL++, and understand the meaning of each statement.
3. Choose single-field secondary indexes, composite indexes, or conditional indexes based on repository query patterns.
4. Use `EXPLAIN` to determine whether a query is scanning a primary index or a secondary index and whether it needs to fetch original documents.
5. Explain the impact of indexes on write costs, asynchronous updates, consistency, and scalability.

## 2. Context: Documents, Keys, and the Query Service

Suppose customer data is stored in:

| Organization Level | Example Value | Meaning |
| --- | --- | --- |
| Bucket | `app` | Logical data area and storage configuration |
| Scope | `identity` | Group of identity-related collections |
| Collection | `customers` | Where customer documents are stored |
| Document ID | `customer::1001` | Unique key of the document within the collection |

A document with ID `customer::1001` might contain:

```json
{
  "_class": "com.example.identity.Customer",
  "tenantId": "TENANT-A",
  "email": "linh@example.com",
  "status": "ACTIVE",
  "registeredAt": "2026-11-01T08:30:00Z",
  "loyaltyPoints": 120
}
```

`_class` illustrates type metadata that Spring Data Couchbase may use for entity mapping; the actual field name and value depend on configuration and `@TypeAlias` usage. In the examples, `registeredAt` is an ISO-8601 timestamp normalized to UTC; if using strings for range filtering or sorting, all documents must store the format consistently.

Three concepts that are easily confused:

- **Document ID:** the key identifying a document; uniqueness of the ID within a collection is managed by the KV system. KV operations looking up by ID **do not need** a SQL++ primary index.
- **Primary index:** an index for the **Query Service** to retrieve the set of document keys in a collection, even when a SQL++ query has no condition matching a secondary index.
- **Secondary index:** an index for the **Query Service**, organized by the values of one or more expressions on documents (such as `email`, `tenantId`, `status`).

In Couchbase, a primary index is a type of index in the Index Service that serves SQL++, not an operation that creates a relational SQL `PRIMARY KEY` constraint. Dropping or omitting a primary index **does not break document ID uniqueness** and does not prevent KV operations by ID.

```mermaid
flowchart TD
    A["Spring Data Couchbase Application"] --> B{"Access pattern"}
    B -->|"Document ID known"| C["KV: Data Service"]
    B -->|"Filter by property / SQL++"| D["Query Service"]
    D --> E{"Execution plan"}
    E -->|"Matching secondary index exists"| F["Scan secondary index"]
    E -->|"No matching secondary index; primary index exists"| G["May scan primary index"]
    E -->|"No valid index or access path"| H["Unable to generate a suitable plan"]
    F --> I["Fetch additional documents if needed, filter, and return results"]
    G --> I
```

The flow above only describes common cases. SQL++ also has other access paths, such as `USE KEYS` when keys are already known. The optimizer decides the plan based on the query, available indexes, and cost/statistics factors.

## 3. Primary Index: Scanning a Collection's Document Set

### 3.1. Creating a Primary Index

SQL++ example:

```sql
CREATE PRIMARY INDEX ix_customers_primary
ON `app`.`identity`.`customers`;
```

The index name `ix_customers_primary` is chosen by the development team. This statement creates a primary index on the **collection** `app.identity.customers`; it does not automatically create a primary index for every other collection in the bucket.

If you need to browse data for exploration, you can run:

```sql
SELECT META(c).id AS id, c.email, c.status
FROM `app`.`identity`.`customers` AS c
LIMIT 10;
```

A primary index gives the Query Service a way to reach documents even if the query specifies no fields to filter on. This is convenient for exploring data structures, quick spot checks, or initial prototyping.

### 3.2. Why Is a Primary Index Usually Unsuitable for Large Data Queries?

Consider the query:

```sql
SELECT META(c).id AS id, c.email
FROM `app`.`identity`.`customers` AS c
WHERE c.email = "linh@example.com";
```

When **only a primary index exists**, the Query Service may have to iterate through a huge number of IDs and fetch document contents to check `email`. A primary index has no lookup structure organized by `email`, so it cannot narrow directly to the email address using the primary index keys.

If the collection has only a few hundred documents, the difference may be hard to notice. With millions of documents and repeated queries, scanning a wide range and then filtering drives up CPU, I/O, and response latency. `LIMIT 10` restricts the number of returned results but **does not guarantee** the Query Service only needs to examine 10 documents to satisfy the condition.

Key points to remember:

- A primary index generally allows general SQL++ queries to run, but that does not mean those queries are optimized.
- Without a primary index and without a matching access path/index, the Query Service may report an error saying no index was found for the keyspace.
- A primary index **does not** replace the key ordering of a composite index and provides no lookup mechanism by JSON field values.
- In production, creating primary indexes indiscriminately can mask query patterns that are missing secondary indexes.

**Important note:** When a repository calls `findById("customer::1001")`, the SDK normally uses a KV operation against the Data Service. This call **does not scan a primary index**. The word "primary" often misleads learners into thinking it serves all primary-key operations; in reality, its meaning is tied to SQL++ queries.

## 4. Secondary Index: Searching by Document Properties

### 4.1. Single-Field Secondary Index

If the API frequently looks up customers by email, create an index on `email`:

```sql
CREATE INDEX ix_customers_email
ON `app`.`identity`.`customers`(`email`);
```

Query:

```sql
SELECT META(c).id AS id, c.email, c.status
FROM `app`.`identity`.`customers` AS c
WHERE c.email = "linh@example.com";
```

This index lets the optimizer locate the range of index entries whose `email` matches the requested value. If the plan selects this index, the number of documents examined can be dramatically smaller than scanning a primary index.

Some accurate data notes:

- A secondary index is commonly called a **Global Secondary Index (GSI)** in Couchbase; an index stores entries for the values of selected expressions.
- A single-field secondary index **does not enforce uniqueness** of the `email` value. Two documents can still have the same email unless the application enforces it separately.
- With standard GSI, documents without a value (**`MISSING`**) for the leading index key may be omitted from the index. Do not assume queries looking for missing fields are served the same way as `email = ...`; how `MISSING` is handled also depends on the index definition and Couchbase version.
- The Query Service is not forced to choose a newly created index if it evaluates another plan as better. Always verify with `EXPLAIN`.

### 4.2. Composite Index: Multiple Ordered Fields

Suppose the customer management UI frequently filters by `tenantId` and `status`, then displays the most recently registered customers.

```sql
SELECT META(c).id AS id, c.email, c.registeredAt
FROM `app`.`identity`.`customers` AS c
WHERE c.tenantId = "TENANT-A"
  AND c.status = "ACTIVE"
ORDER BY c.registeredAt DESC
LIMIT 20;
```

Candidate index:

```sql
CREATE INDEX ix_customers_tenant_status_registered
ON `app`.`identity`.`customers`(
  `tenantId`,
  `status`,
  `registeredAt` DESC
);
```

Here:

1. `tenantId` is the leading key: well suited for queries that are always scoped to a single tenant.
2. `status` comes next: helps narrow entries within that tenant.
3. `registeredAt DESC` supports finding recent customers and can satisfy the `ORDER BY` ordering when other conditions are compatible.

An index `(tenantId, status, registeredAt)` is **not equivalent** to `(status, tenantId, registeredAt)` for every query. For example, a query filtering only on `status = "ACTIVE"` is unlikely to efficiently leverage an index whose leading key is `tenantId`.

To pick key order, evaluate **equality conditions**, **range conditions**, **sort order**, **data selectivity**, and **query pattern frequency**. Which order is best must be evaluated using representative data, `EXPLAIN`, and metrics; there is no single simple rule that applies to every workload.

### 4.3. Partial Index: Indexing Only a Document Subset

If operational tasks frequently view active customers, you can create a **partial index**:

```sql
CREATE INDEX ix_customers_active_tenant_registered
ON `app`.`identity`.`customers`(
  `tenantId`,
  `registeredAt` DESC
)
WHERE `status` = "ACTIVE";
```

This index contains entries for documents matching the predicate `status = "ACTIVE"`. It can hold fewer entries than an index covering the entire collection, saving resources and helping matching queries scan less data.

```sql
SELECT c.tenantId, c.registeredAt, c.email
FROM `app`.`identity`.`customers` AS c
WHERE c.status = "ACTIVE"
  AND c.tenantId = "TENANT-A"
ORDER BY c.registeredAt DESC;
```

The query must have conditions that **imply** the partial index predicate so the optimizer has a basis to select it. If `status` is a dynamic parameter in a prepared query, planning and partial index eligibility depend on the actual query; run `EXPLAIN` on your deployment case rather than assuming the index applies to all status values.

### 4.4. Covering Index: Reading Data Directly from the Index

An index is considered **covering** for a specific query when it contains enough information to execute the query without having to `Fetch` the original document JSON from the Data Service.

For example, a UI view that only needs `tenantId`, `status`, `registeredAt`, and `email`:

```sql
CREATE INDEX ix_customers_list_cover
ON `app`.`identity`.`customers`(
  `tenantId`,
  `status`,
  `registeredAt` DESC,
  `email`
);

SELECT c.tenantId, c.status, c.registeredAt, c.email
FROM `app`.`identity`.`customers` AS c
WHERE c.tenantId = "TENANT-A"
  AND c.status = "ACTIVE"
ORDER BY c.registeredAt DESC
LIMIT 20;
```

With a projection like this, the optimizer **may** generate a covering plan using this index. However, if a repository needs to return the entire entity or adds a `_class` filter, some required properties might not be in the index, in which case `Fetch` can still appear. Confirm through the actual plan before calling it a covering index.

Adding fields to an index also enlarges index entries and increases update costs. Only design covering indexes for frequently read queries that truly benefit from reducing `Fetch` operations.

## 5. Comparing Primary Indexes and Secondary Indexes

| Criterion | Primary Index | Secondary Index |
| --- | --- | --- |
| Main lookup data | Document keys for iterating over a collection's documents | Values of one or more expressions on documents |
| Creation example | `CREATE PRIMARY INDEX ... ON collection` | `CREATE INDEX ... ON collection(field1, field2)` |
| Suitable queries | Data exploration or general SQL++ queries without a specific index | Filtering, sorting, and projection for known query patterns |
| Ability to narrow by `email = ?` | Usually has to inspect many documents | Can locate the index range by `email` |
| Supports KV access by ID? | KV **does not need** a primary index | KV **does not need** a secondary index |
| Number/type of keys | Specific to document keys | Single-field, multi-field, expression, partial/array index |
| Maintenance cost | Yes; index must be updated when data changes | Yes; depends on index count, field count, and write volume |
| Production recommendation | Avoid relying on it as a general solution for business queries | Design around actual `WHERE`, `ORDER BY`, and `SELECT` patterns |

**Do not assume "a primary index is faster than a secondary index because it is primary."** The index name describes the access path, not a priority level or speed guarantee. For queries with selective conditions on JSON fields, a pattern-matched secondary index is usually much more efficient.

## 6. Direct Connection to Spring Data Couchbase

### 6.1. Repositories Can Use Two Different Access Paths

Illustrative entity:

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("identity")
@Collection("customers")
public class Customer {
    @Id
    private String id;
    private String tenantId;
    private String email;
    private String status;
    private Instant registeredAt;
    // Constructors, getters/setters omitted.
}
```

Repository:

```java
import java.util.List;
import java.util.Optional;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    Optional<Customer> findByEmail(String email);

    List<Customer> findByTenantIdAndStatusOrderByRegisteredAtDesc(
        String tenantId, String status
    );
}
```

When calling the repository:

```java
repository.findById("customer::1001");
repository.findByEmail("linh@example.com");
repository.findByTenantIdAndStatusOrderByRegisteredAtDesc(
    "TENANT-A", "ACTIVE"
);
```

- `findById`: ID is known, usually uses the KV path; **does not need** a SQL++ index.
- `findByEmail`: property-based derived query, usually executed as SQL++; secondary index `(email)` is a candidate.
- `findByTenantIdAndStatusOrderByRegisteredAtDesc`: derived query with multiple predicates and ordering; composite index `(tenantId, status, registeredAt DESC)` is a candidate.

Application configuration defines the `app` bucket; scope/collection annotations define where the entity is mapped. If the repository queries the wrong collection, an index created with the right structure on a **different collection** will not help.

### 6.2. `@Query` and `CouchbaseTemplate` Do Not Automatically Create Indexes

You can control SQL++ conditions in a repository using `@Query`:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.Query;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
           "AND tenantId = $1 AND status = $2 " +
           "ORDER BY registeredAt DESC LIMIT 20")
    List<Customer> findRecentCustomers(String tenantId, String status);
}
```

The two expressions `#{#n1ql.selectEntity}` and `#{#n1ql.filter}` are Spring Data Couchbase SQL++ utilities that help align the query with entity mapping. Positional parameters `$1`, `$2` pass values safely, avoiding concatenating external input strings into SQL++.

If you use `CouchbaseTemplate` to build and execute conditional queries, the SQL++ is still planned by the Query Service based on existing indexes. **Which API emits the SQL++ does not decide which index is used; the query content and index structure are the deciding factors.**

Spring Data Couchbase may add an entity type discriminator condition using `_class` or a configured type alias name. Therefore, when evaluating a secondary index, inspect the **actual SQL++** sent by the application, including projection and extra conditions; a hand-written SQL++ query is not always equivalent to a derived query.

### 6.3. Reactive Repositories Follow the Same Principles

```java
import reactor.core.publisher.Flux;
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactiveCustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {

    Flux<Customer> findByTenantIdAndStatus(
        String tenantId, String status
    );
}
```

Reactive APIs help the application coordinate I/O and returned data asynchronously. They **do not eliminate** index scanning work at the Query/Index Service. A derived query with the wrong index can still consume heavy resources even when the return type is `Flux<Customer>`. Choose indexes for the queries first, then evaluate the benefits of reactive APIs for concurrent load and stream processing.

## 7. Inspecting with `EXPLAIN`: Which Index Does the Query Service Actually Use?

After creating an index, analyze the plan of the SQL++ equivalent of the repository query:

```sql
EXPLAIN
SELECT c.email, c.status, c.registeredAt
FROM `app`.`identity`.`customers` AS c
WHERE c.tenantId = "TENANT-A"
  AND c.status = "ACTIVE"
ORDER BY c.registeredAt DESC
LIMIT 20;
```

In the plan JSON, operator names may differ across Couchbase versions. Read it using these questions:

| Indicator | What to Investigate |
| --- | --- |
| `PrimaryScan` / `PrimaryScan3` | Is it relying on a primary index to iterate over a broad set of documents? |
| `IndexScan` / `IndexScan3` | Which secondary index is selected? Does it match the expected index? |
| `spans` or scan conditions | Is the index narrowed by `tenantId` and `status`? |
| `Fetch` | Is the Query Service fetching original documents because the index does not cover the query? |
| `Filter` | How many conditions remain to be applied after the index scan? |
| `Order` | Does extra sorting happen even though the index includes `registeredAt`? |
| `Limit` | Where in the plan is the result limit enforced? |

To view declared indexes and their states:

```sql
SELECT name, state, is_primary, index_key, condition
FROM system:indexes
WHERE bucket_id = "app"
  AND scope_id = "identity"
  AND keyspace_id = "customers";
```

An index must be built and in an available state (typically `online`) before use. After `CREATE INDEX`, building and synchronizing the index can take time; therefore, do not equate the acceptance of the index creation statement with the index being immediately ready to serve queries.

To evaluate effectiveness, also measure Query Profile or metrics: execution time, number of index entries scanned, number of documents fetched, amount of data returned, and Index Service resources. Benchmark on representative data volumes; on a 10-document dataset, a primary scan and a secondary index can show nearly identical times while diverging sharply as data grows.

### Distinguishing Missing-Index Errors from Suboptimal Indexes

- **No usable index:** the Query Service may fail to plan the query. Create an index matching the predicate, then check build status.
- **Primary index exists, no suitable secondary index:** the query may run, but it has to scan a very wide range. Do not stop optimizing just because "the query runs."
- **Secondary index exists but is not chosen:** key order, expressions, `MISSING`, partial predicates, `_class` mapping, index state, or optimizer estimates could all be causes. Inspect `EXPLAIN` and the actual SQL++ before adding another index.

## 8. Operations: How Do Indexes Affect Writes, TTL, and Consistency?

### 8.1. Index Maintenance Cost

Every time a document is inserted, updated, deleted, or expires via TTL, affected indexes must reflect that change. Consequently, more secondary indexes mean more maintenance work, higher storage demand, more Index Service resources, and potential impact on write throughput.

Do not create a new index for **every single SQL++ query** if queries can share a composite index; nor should you lump every field into one giant unfocused index. Decisions should be based on read latency, read/write ratio, selectivity, index size, and query evolution needs.

Production index changes should be managed as part of the deployment pipeline: create them in the appropriate order, monitor builds, verify query plans, measure before/after, and only then consider dropping redundant indexes. Building large indexes can consume substantial resources while the system is under load.

### 8.2. SQL++ Consistency and Indexes

KV writes and GSI updates are not always observed simultaneously in SQL++ queries. After `save(customer)` succeeds, a SQL++ query filtering `status = "ACTIVE"` might not yet see the newly written document when using a performance-prioritizing scan consistency level.

Two common choices:

| Scan Consistency | Practical Meaning | Trade-off |
| --- | --- | --- |
| `NOT_BOUNDED` | Does not wait for the index to catch up with mutations before querying | Usually lower wait time, but may temporarily read stale state |
| `REQUEST_PLUS` | Waits for the index to catch up with relevant mutations at query time | Fresher results, may increase latency |

If you need to read back the exact customer you just updated and already know its ID, a KV operation is the direct choice. If you need conditional searching across multiple documents, configure the appropriate consistency level in Spring Data Couchbase/SDK and measure actual latency. Having the right secondary index **does not** automatically guarantee "read your writes" for every SQL++ query.

**CAS** controls concurrent document updates; **transactions** serve groups of operations requiring atomicity; **TTL** determines document lifetime. They are not index types and do not replace choosing scan consistency when using SQL++. For queries inside transactions, consistency behavior must also follow the specific transaction mechanism and API being used.

## 9. Common Misconceptions

| Common Claim | Accurate Analysis |
| --- | --- |
| "`findById` needs a primary index." | `findById` by document ID typically goes through KV and does not depend on GSI. |
| "Having a primary index makes all SQL++ queries fast." | A primary index may let queries run, yet still require scanning a very large set of documents. |
| "A secondary index is like a unique constraint." | An index on `email` does not automatically prevent duplicate emails. |
| "An index `(tenantId, status)` also optimizes queries filtering only by `status`." | Indexes have key order; conditions missing the leading key may not exploit that index well. |
| "Once an index is created, it can be used immediately." | The index must finish building and reach an available state. |
| "Adding every field to an index is always better." | Large indexes increase storage and update costs and may not improve actual queries. |
| "Repository, `@Query`, and `CouchbaseTemplate` use different indexes." | If all run SQL++, the same Query Service/optimizer decides the access path based on the query. |
| "Reactive repositories fix missing indexes." | Reactive changes how the application handles I/O, not how much scanning the Query Service does. |
| "A good index guarantees newly written data appears immediately in SQL++." | Asynchronous GSI updates and scan consistency must be taken into account. |

## 10. Practice: Choosing Primary or Secondary Indexes for Four Scenarios

Suppose the `app.identity.customers` collection has several million documents across multiple tenants, with frequent updates.

**Scenario A — Fetch profile by ID.** The API receives `customer::1001`. Choose the KV operation `findById`; do not create a primary/secondary index solely for this requirement.

**Scenario B — Find email within a tenant.** The API uses `tenantId = ? AND email = ?`. Try an index `(tenantId, email)`, or consider `(email, tenantId)` depending on overall query patterns and selectivity. Illustrative statements:

```sql
CREATE INDEX ix_customers_tenant_email
ON `app`.`identity`.`customers`(`tenantId`, `email`);

EXPLAIN
SELECT META(c).id, c.email
FROM `app`.`identity`.`customers` AS c
WHERE c.tenantId = "TENANT-A"
  AND c.email = "linh@example.com";
```

**Scenario C — List newly registered ACTIVE customers.** The API uses `tenantId = ? AND status = "ACTIVE" ORDER BY registeredAt DESC LIMIT 20`. Try `(tenantId, status, registeredAt DESC)` or a partial index for `ACTIVE`; choose based on query frequency, proportion of `ACTIVE` documents, and predicate eligibility in the plan.

**Scenario D — Explore data in a development environment.** The team needs to inspect a few arbitrary documents to check structure. A primary index can support general exploratory queries. When turning this into a frequently called business endpoint in production, re-evaluate and design a suitable secondary index.

For each scenario, follow this workflow:

1. Write down the **actual SQL++ query** sent by the application, including `_class`, `WHERE`, `ORDER BY`, `SELECT`, and `LIMIT` if present.
2. Determine whether the query is by document ID or by properties; if by properties, propose index keys from the predicates.
3. Create the index in a test environment and wait for the `online` state.
4. Run `EXPLAIN`, inspect the selected index, scan ranges, and `Fetch`/`Order` operators.
5. Measure execution time, scanned item count, and write impact on representative data before deciding to keep the index.

### Self-Check Questions

1. Why is a primary index not a prerequisite for `findById` to work?
2. When only a primary index exists, what extra work must the Query Service do to filter `email = "linh@example.com"`?
3. Why is the secondary index `(tenantId, status, registeredAt DESC)` useful for per-tenant customer lists, yet potentially a poor fit when filtering only by `status`?
4. Which index could be a covering index for a query selecting only `tenantId`, `status`, and `email`? Why must you check `EXPLAIN` to confirm?
5. Why can a SQL++ query using a secondary index still temporarily return stale data after `save(...)` succeeds?

**Conclusion:** A primary index provides a general SQL++ access path over document keys; a secondary index organizes data by fields and expressions to serve selective business queries. In **Spring Data Couchbase**, use KV when the document ID is known, design secondary indexes from the actual SQL++ of repositories or `CouchbaseTemplate`, and then verify with `EXPLAIN` and measurements on representative data. Properly distinguishing the two index types prevents both missing-index errors and the operational costs of unfocused indexing.
