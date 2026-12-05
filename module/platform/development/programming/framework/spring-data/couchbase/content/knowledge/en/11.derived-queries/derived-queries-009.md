# Conditional Count, Exists, and Delete Queries

In **SPRING_DATA_COUCHBASE**, repositories are commonly used to retrieve documents, yet many business flows only need to know **whether any document matches a condition**, **how many documents match**, or need to **delete a set of documents under explicit conditions**. These are three related operations that differ in purpose, return type, cost, and risk. Using `findBy...` to load full entities just to count them, or deleting in bulk based solely on a long method name, can make the data access layer both slow and hard to control.

This lesson belongs to the **Derived Queries** chapter and focuses on the **`countBy...`**, **`existsBy...`**, and **`deleteBy...`/`removeBy...`** method groups in Spring Data grammar. With Spring Data Couchbase, it is especially important to distinguish **syntax inferred from a method name** from **execution capabilities actually supported by your Couchbase repository version**: never assume every derived delete form works identically to Spring Data JPA. When deleting multiple documents, verifying the namespace, SQL++ predicates, concurrency control policy, and actual write mechanism matters far more than method-name brevity.

The lesson connects document mapping, repositories, and `CouchbaseTemplate` with SQL++ over a bucket/scope/collection, while examining indexes, TTL, CAS, transactions, consistency, and reactive APIs to build a safe, efficient, and maintainable data access layer.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Write `countBy...` and `existsBy...` methods to query counts or existence by condition.
2. Explain the differences between `long`, `boolean`, `Optional<T>`, and `List<T>` results.
3. Understand the intended semantics of `deleteBy...` and know how to **verify support in your Spring Data Couchbase version** before using it.
4. Distinguish **ID-based deletion via key-value** from **content-filter deletion via SQL++** or query-then-delete workflows.
5. Design delete predicates with tenant, status, time cutoff, and safeguard flags to prevent accidental deletions.
6. Avoid equating a **pre-delete count** with the number of documents **actually deleted**.
7. Understand the risks of `exists → insert` or `count → delete` sequences under concurrency and index lag.
8. Choose indexes and inspect `EXPLAIN` for `COUNT`/`EXISTS`/`DELETE` queries.
9. Know when to use `@Query`, `CouchbaseTemplate`, the SDK Query API, the key-value API, or transactions.
10. Design tests covering delete conditions, `NULL`/`MISSING`, TTL, reactive flows, and partial failure scenarios.

## 2. Example Context: Cleaning Up Archived Accounts

Suppose an application uses bucket `app`, scope `crm`, and collection `customers`. A multi-tenant system stores customers, some of whom have moved to status `ARCHIVED` and may be deleted after a retention period.

A sample document:

```json
{
  "tenant_id": "tenant-a",
  "email": "an@example.test",
  "status": "ARCHIVED",
  "archived_at": "2026-08-15T00:00:00Z",
  "retention_hold": false,
  "display_name": "An Nguyen"
}
```

The document has its own Couchbase ID, such as `customer::tenant-a::C001`. In this example, `retention_hold = true` means the document **must not be deleted** even after passing the retention window; if this field is `NULL` or `MISSING`, the safe policy is **not to assume it means false**.

Java entity:

```java
package example.crm;

import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("crm")
@Collection("customers")
public class Customer {

    @Id
    private String id;

    @Field("tenant_id")
    private String tenantId;

    @Field
    private String email;

    @Field
    private String status;

    @Field("archived_at")
    private Instant archivedAt;

    @Field("retention_hold")
    private Boolean retentionHold;

    @Field("display_name")
    private String displayName;

    protected Customer() {
        // For document mapping.
    }

    // Business constructors and getters/setters omitted.
}
```

This lesson assumes Couchbase connectivity and the bucket are already configured. `@Scope`/`@Collection` mapping designates the logical namespace, while `@Field` maps Java properties to JSON keys. Verify how `Instant` is actually persisted in your application; the example shows UTC ISO 8601 strings, though converters may store timestamps differently.

## 3. `countBy...` Methods: Counting Only What You Need

A repository can declare conditional counts directly in the method name:

```java
package example.crm;

import java.time.Instant;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    long countByStatus(String status);

    long countByTenantIdAndStatus(
        String tenantId,
        String status
    );

    long countByTenantIdAndStatusAndArchivedAtBefore(
        String tenantId,
        String status,
        Instant cutoff
    );
}
```

`countByTenantIdAndStatus("tenant-a", "ARCHIVED")` reads as: return the **number of documents** whose Java property `tenantId` equals `tenant-a` **and** `status` equals `ARCHIVED`.

SQL++ expressing the counting goal:

```sql
-- Illustrative SQL++, not the verbatim query generated by the framework.
SELECT COUNT(1) AS total
FROM `app`.`crm`.`customers` AS c
WHERE c.`tenant_id` = $tenantId
  AND c.`status` = $status;
```

In practice, Spring Data Couchbase may add a type discriminator, metadata, or a different projection/query shape. What matters is that the **count predicate** and **source document set** match business rules; never infer the actual query solely from the shape of the method name.

### 3.1. `countBy...` Is Not `findBy...().size()`

Pattern to avoid on large datasets:

```java
// Do not do this when the goal is only to count.
int total = repository.findByStatus("ARCHIVED").size();
```

This can fetch and map every matching entity before computing the list size in Java. By contrast, `countByStatus` expresses **server-side counting**, avoiding transferring documents to the application just to call `size()`.

| Approach | Output | Consequence |
| --- | --- | --- |
| `findByStatus(...).size()` | Count equal to `List` size | May load all entities, wasting network/memory. |
| `countByStatus(...)` | A single integer | Expresses counting intent and minimizes returned data. |
| `Page.getTotalElements()` | Total count for pagination UI | May rely on an additional count query. |
| Inherited `count()` | Total documents in repository scope | Lacks custom filters like `countByStatus`. |

### 3.2. Count Documents, Not Field Values

In SQL++, `COUNT(1)` counts rows in the result set matching `WHERE`. `COUNT(field)` can behave differently due to `NULL`/`MISSING` handling. For "how many customers," count **documents** rather than accidentally counting only documents that happen to have an email or phone.

Counting per status is also different from a single `countByStatus` call:

```sql
SELECT c.`status` AS status, COUNT(1) AS total
FROM `app`.`crm`.`customers` AS c
GROUP BY c.`status`;
```

This is a **grouped aggregation**; do not try to express it with `countBy...` and call it repeatedly for every status when there are many values. When `GROUP BY` is needed, use explicit SQL++ via an appropriate query API.

### 3.3. Counting Right After Writes

`countBy...` typically queries through SQL++/Query Service and indexes, so results may not reflect the latest key-value writes under the default scan consistency level. If a report requires a specific consistency guarantee, configure query options supported by your Spring Data Couchbase version; do not assume `countBy...` is always an instantaneous exact count.

## 4. `existsBy...` Methods: Asking Yes or No

When the application only needs to know whether at least one document matches a condition, `existsBy...` expresses that intent better than `findBy...`.

```java
public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    boolean existsByTenantIdAndEmail(
        String tenantId,
        String email
    );

    boolean existsByTenantIdAndStatus(
        String tenantId,
        String status
    );
}
```

Example:

```java
boolean emailAlreadyUsed = repository.existsByTenantIdAndEmail(
    "tenant-a",
    "an@example.test"
);
```

This checks whether **at least one** customer in this tenant already has that email, rather than returning a list of emails or counting all documents for the UI.

Illustrative SQL++ for an existence check might look for a single record:

```sql
SELECT META(c).id AS id
FROM `app`.`crm`.`customers` AS c
WHERE c.`tenant_id` = $tenantId
  AND c.`email` = $email
LIMIT 1;
```

**Do not claim Spring Data Couchbase generates the exact `LIMIT 1` query above.** Depending on the version, `existsBy...` may be implemented via a count query or another query shape. Evaluate performance using the actual SQL++ and `EXPLAIN`, not just the method name.

### 4.1. `existsBy...` Differs from `Optional<T> findBy...`

| Purpose | Method | Result |
| --- | --- | --- |
| Only need to know if email exists | `existsByTenantIdAndEmail(...)` | `boolean` |
| Want to read customer details | `findByTenantIdAndEmail(...)` | `Optional<Customer>` if business rules ensure uniqueness |
| Want to know how many duplicates exist | `countByTenantIdAndEmail(...)` | `long` |

`existsBy...` does not prove **exactly one** document exists; it only proves at least one matching document exists. A secondary index on email likewise **does not enforce uniqueness** across the collection.

### 4.2. The `exists → insert` Trap Under Concurrency

Pseudocode:

```java
if (!repository.existsByTenantIdAndEmail(tenantId, email)) {
    repository.save(newCustomer);
}
```

does not guarantee uniqueness:

```text
Request A: exists(email) -> false
Request B: exists(email) -> false
Request A: save(customer-A) -> succeeds
Request B: save(customer-B) -> succeeds
```

Both requests can observe non-existence before writing, and the query index may also lag behind writes. This is a **race condition**; `existsBy...` is suitable for UI hints, but **cannot replace a conditional write operation**.

If uniqueness at tenant + email scope is required, consider deterministic document keys, a dedicated "reservation" document with a key-value **insert-if-absent** operation, or appropriate transactions and synchronization rules. Normalize emails and handle write conflicts; do not rely solely on a query check.

## 5. Deleting by Document ID vs. Deleting by Filter

Before discussing `deleteBy...`, separate these operations:

| Task | Access path | Characteristics |
| --- | --- | --- |
| Inherited `deleteById(id)` | Primarily key-value by document ID | Targets a single document with a known key. |
| Delete documents where `status = ARCHIVED` | Match by JSON field condition then delete | May affect many documents; involves Query Service/indexes or multiple key-value operations. |
| Delete individual document with CAS | Key-value by ID and matching CAS | Detects concurrent modifications per document. |
| SQL++ `DELETE FROM ... WHERE ...` | Conditional DML on Query Service | Requires indexes, namespace control, predicates, and mutation result checks. |

When the ID is known and the decision to delete a specific document is made, `deleteById` can be direct. In multi-tenant applications, **never rely solely on a client-supplied ID** while skipping ownership checks or authorization policies.

Conditional deletion carries higher risk than count/exists queries: a predicate missing the tenant check, with an inverted comparison sign, or targeting the wrong collection can delete far more data than intended.

## 6. `deleteBy...` and `removeBy...`: Does the Method Name Say Enough?

In general Spring Data grammar, `deleteBy...` and `removeBy...` express the intent to **delete entities matching conditions**. You might see an illustrative signature like:

```java
// INTENT EXAMPLE ONLY.
// Verify support and semantics in your Spring Data Couchbase version.
long deleteByTenantIdAndStatusAndArchivedAtBefore(
    String tenantId,
    String status,
    java.time.Instant cutoff
);
```

This reads as: delete customers matching `tenantId`, `status`, and `archivedAt < cutoff`. However, **do not put this signature into production without confirming Spring Data Couchbase supports derived deletes**; not every query-derivation form in Spring Data Commons has the same implementation across all data stores.

Clarify four questions on your exact library version:

1. Does the parser recognize `deleteBy...`/`removeBy...` as a delete query?
2. Does the library execute **a single SQL++ DELETE** or **query then delete each document individually**?
3. Which return types are permitted: `void`, `long` count, or another type? Is it genuinely the **count of deleted documents**?
4. Does it apply mapping, type discriminators, version/CAS, callbacks, auditing, transactions, and query consistency the same way single-entity deletion does?

Never infer from a method name that SQL++ `DELETE`, callbacks, or optimistic locking will behave as hoped. If the answers are unclear, use a confirmed explicit delete API, write integration tests, and inspect documents before and after deletion.

### 6.1. Do Not Name `deleteBy...` Like a Safe Auto-Delete Command

A method:

```java
deleteByStatus("ARCHIVED");
```

omits tenant and age thresholds; in a shared multi-tenant collection, it could target every ARCHIVED document. A safer API must carry protective conditions, yet **adding predicates to the method name is still not enough** without access control, data checks, or business approval.

In this scenario, do not delete customers with `retention_hold = true`, nor automatically delete documents missing the flag. Delete queries must encode the policy in their predicates or use an equivalently safe operational workflow.

## 7. Conditional SQL++ `DELETE`: Transparent and Controlled

When cleaning up archived data under an explicit policy, the SQL++ statement can be written as:

```sql
-- ILLUSTRATIVE. Do not run on live data without approval
-- and verification of namespace, predicates, write permissions, and backups.
DELETE FROM `app`.`crm`.`customers` AS c
WHERE c.`tenant_id` = $tenantId
  AND c.`status` = "ARCHIVED"
  AND c.`archived_at` < $cutoff
  AND c.`retention_hold` = false;
```

The conditions include:

- **Tenant:** delete only documents belonging to a server-verified tenant context, never arbitrary client input.
- **Status:** permit only status `ARCHIVED`.
- **Timestamp:** documents must have been archived before the cutoff. With `<`, a document equal to the cutoff is **not selected**.
- **Safeguard flag:** delete only when `retention_hold` is present and explicitly Boolean `false`. If `NULL` or `MISSING`, the condition does not evaluate to true.

If Spring Data Couchbase does not support derived deletes or lacks full semantic control, you can execute explicit DML via the Couchbase SDK Query API, `@Query` (when your version supports DML statements and handles mutations properly), or an appropriate `CouchbaseTemplate` API. Check your version's documentation for exact API names and how to read mutation metrics.

**Do not assume** a `DELETE` statement runs the same callbacks, mapping, CAS, or transactions as calling `repository.delete(entity)` per document. These are two operational paths with potentially different semantics.

### 7.1. Count Before Deleting Using the Exact Same Predicate

Before a high-impact operation, run a `SELECT COUNT` using **the exact same conditions**:

```sql
SELECT COUNT(1) AS candidates
FROM `app`.`crm`.`customers` AS c
WHERE c.`tenant_id` = $tenantId
  AND c.`status` = "ARCHIVED"
  AND c.`archived_at` < $cutoff
  AND c.`retention_hold` = false;
```

You can then inspect a sample of documents, selecting only IDs and the fields governing deletion:

```sql
SELECT META(c).id AS documentId,
       c.`tenant_id` AS tenantId,
       c.`archived_at` AS archivedAt,
       c.`retention_hold` AS retentionHold
FROM `app`.`crm`.`customers` AS c
WHERE c.`tenant_id` = $tenantId
  AND c.`status` = "ARCHIVED"
  AND c.`archived_at` < $cutoff
  AND c.`retention_hold` = false
ORDER BY c.`archived_at` ASC
LIMIT 20;
```

Sampling and counting are a **pre-flight check**; they do not guarantee the deleted count will match the counted number exactly. Between the two queries, documents may be updated or expire.

### 7.2. Want to Know How Many Were Deleted?

Distinguish:

- **Candidates:** number of documents matching at the time of the count query.
- **Requested:** number of IDs or filter scope the application intended to process.
- **Mutated/removed:** number of documents reported deleted by the backend via DML/SDK results, if the API provides it.
- **Visible afterward:** number of documents still visible to a post-delete query, depending on consistency and ongoing writes.

Do not use `countBefore - countAfter` as the sole indicator of deleted documents: new documents may arrive, others may expire via TTL, and query indexes may still be updating. For DML, inspect mutation metrics/`RETURNING` per your version; for key-value removes, record the outcome of each operation.

### 7.3. Delete in Batches Rather Than Sweeping the Whole Collection at Once

When candidate volume is large, consider:

1. Selecting a batch of IDs under deterministic conditions and ordering.
2. Bounding batch size to match system capacity.
3. Re-checking safeguard conditions before deleting if data may change.
4. Deleting with clear concurrency, retry, and monitoring policies.
5. Recording checkpoints so execution can resume without starting over.

If using SQL++ `DELETE ... LIMIT`, verify support on your Couchbase version and avoid assuming deterministic batch selection without an ordering mechanism. Another approach is paginating by ID or cutoff and deleting documents via the KV API with CAS, verifying each record. The optimal strategy depends on accuracy requirements, load, and consistency needs.

## 8. CAS, Concurrent Updates, and the `count → delete` Flaw

Consider a scenario where an administrator sets `retention_hold = true` while a cleanup job is running:

```text
T0: Job counts 100 eligible documents.
T1: Admin updates one document to retention_hold=true.
T2: Job deletes using the previously fetched ID list.
```

If the job simply fetches IDs and deletes without re-checking current status/flags, it can delete a document that was just placed on hold.

Distinguish two approaches:

- **Delete by predicate evaluated at execution time:** SQL++ DML evaluates current conditions per Query Service/transaction semantics; understand actual guarantees, especially under concurrent writes and index consistency.
- **Read then delete by ID:** use CAS or an atomic conditional operation to detect documents modified since they were read.

CAS is a version check for **a single document**. It does not turn deleting thousands of documents into an atomic operation. If multi-document atomicity or strict policy guarantees are required, design transactions/coordination workflows within Couchbase's supported scope.

### 8.1. Do Not Use `existsBy...` as a Lock

For instance, `existsById(id)` returning true right before deletion does not guarantee `deleteById(id)` will succeed: the document can be deleted or modified between the two calls. "Existed" is merely an observation at read time.

When implementing idempotent deletion, define how to handle already-missing documents, CAS conflicts, and transient errors. Never turn a system error into "deleted" without evidence the operation completed.

## 9. `NULL`, `MISSING`, and Type Checks in Delete Predicates

Couchbase allows heterogeneous document structures:

```json
{"retention_hold": false}
```

```json
{"retention_hold": true}
```

```json
{"retention_hold": null}
```

```json
{}
```

If the policy is "delete only when the safeguard flag is explicitly stored as `false`," the predicate `c.retention_hold = false` has the advantage of **not treating null or missing as false**.

However, if legacy data has `"retention_hold": "false"` (a string), it should also not be treated as Boolean false when deciding to delete. Normalize data or define migration rules before running cleanup jobs.

`archived_at` can also be `NULL`, `MISSING`, or mistyped. Date comparisons on a mistyped field may not reflect retention age. In particular, documents written by another converter might store timestamps as numbers instead of strings; never mix types and rely on `< cutoff` for safe deletion.

**Avoid overly broad conditions** such as `status != "ACTIVE"` to infer "eligible for deletion": it can match unintended statuses and has special semantics with null/missing. Always use an **allowlist of deletable statuses** and explicit safeguard conditions.

## 10. Test Dataset for Count, Exists, and Delete

Suppose the cutoff is **2026-09-01T00:00:00Z** and policy permits purging old `ARCHIVED` documents for tenant-a with `retention_hold = false`.

| ID | Tenant | Status | `archived_at` | Hold | Eligible for deletion? |
| --- | --- | --- | --- | --- | :---: |
| `c01` | tenant-a | ARCHIVED | 2026-08-15 | false | ✓ |
| `c02` | tenant-a | ARCHIVED | 2026-10-01 | false | ✗ — not yet expired |
| `c03` | tenant-a | ARCHIVED | 2026-08-01 | true | ✗ — on hold |
| `c04` | tenant-a | ACTIVE | 2026-07-01 | false | ✗ — wrong status |
| `c05` | tenant-b | ARCHIVED | 2026-08-01 | false | ✗ — different tenant |
| `c06` | tenant-a | ARCHIVED | 2026-08-30 | false | ✓ |
| `c07` | tenant-a | ARCHIVED | 2026-08-05 | MISSING | ✗ — hold unverified |
| `c08` | tenant-a | ARCHIVED | NULL | false | ✗ — archive timestamp unknown |

From this dataset:

| Logical query | Expected result |
| --- | --- |
| `countByTenantIdAndStatus("tenant-a", "ARCHIVED")` | `6`: `c01`, `c02`, `c03`, `c06`, `c07`, `c08` |
| `existsByTenantIdAndStatus("tenant-b", "ARCHIVED")` | `true` due to `c05` |
| `existsByTenantIdAndStatus("tenant-b", "ACTIVE")` | `false` |
| Count with tenant-a, status ARCHIVED, archived_at before cutoff, hold=false | `2`: `c01`, `c06` |
| Delete with **the exact same filter** and no concurrent writes | Only `c01` and `c06` are deleted |

Note that `countByTenantIdAndStatusAndArchivedAtBefore` is **not sufficient** for deciding deletion: it would also count `c03` (hold=true) and `c07` (hold missing). If using a derived query, it must express **all safety predicates** and verify keyword support; otherwise, use an explicit query.

### 10.1. Boundary Values

If an ARCHIVED document has `archived_at` **equal to the cutoff**, `< cutoff` will **not** select it. If business rules require "on or before," use `<=` and re-verify. An off-by-one-day or one-millisecond boundary bug in a delete job has far graver consequences than a display filter bug.

## 11. Indexes for Conditional Count, Exists, and Delete

Queries on content fields normally run via SQL++/Query Service and require appropriate indexes. `countBy`, `existsBy`, and `DELETE` DML may execute differently, yet all benefit from **fast access to the documents matching the predicate**.

Assuming actual queries include a type discriminator via `_class`, an illustrative composite index:

```sql
CREATE INDEX ix_customers_type_tenant_status_hold_date
ON `app`.`crm`.`customers`(
    `_class`,
    `tenant_id`,
    `status`,
    `retention_hold`,
    `archived_at`
);
```

Intent: equality fields such as tenant, status, and hold precede the range field `archived_at`. However, optimal indexing depends on selectivity, data distribution, framework-generated conditions, and Couchbase version.

- If your application does not use `_class` like the example, do not copy an index assuming that discriminator.
- If `archived_at` has many `MISSING` values, check whether the index covers the expected documents and inspect the Query Service plan.
- `existsByTenantIdAndEmail` may need its own index targeting `tenant_id + email` when called frequently.
- More indexes mean higher write cost and storage usage; avoid creating a dedicated index for every repository method signature.
- For large deletes, factor in purge load and index maintenance overhead, not just candidate-lookup speed.

### 11.1. Using `EXPLAIN` for Count and DML Queries

```sql
EXPLAIN
SELECT COUNT(1) AS candidates
FROM `app`.`crm`.`customers` AS c
WHERE c.`tenant_id` = $tenantId
  AND c.`status` = "ARCHIVED"
  AND c.`archived_at` < $cutoff
  AND c.`retention_hold` = false;
```

In real analysis, use SQL++ matching what the framework executes, including discriminator and mapped JSON field names. Check index scans, index coverage, fetches, latency, and matching document counts.

You can run `EXPLAIN` on DML if supported by your server/version, but never execute `DELETE` directly on live data just to "test the plan." Run mutating actions only inside controlled workflows; `EXPLAIN` does not replace permission and predicate verification.

## 12. TTL and the Difference Between Active Deletion and Automatic Expiration

Couchbase supports document TTL. If a retention policy simply keeps data for a fixed duration, **expiration** can sometimes replace scanning `status` and deleting manually. However, the two approaches are not identical:

| Conditional active deletion | Document TTL |
| --- | --- |
| Runs only when a job/application decides to delete | Document expires per expiration configuration |
| Can depend on ARCHIVED status, tenant, retention_hold | TTL must be designed to reflect policy; TTL cannot infer arbitrary business rules |
| Supports dry-run, audit, and approvals | Must verify how expiration affects retention goals |
| Job can return mutation outcomes | Expiration does not send a corresponding `deleteBy...` result back to the repository |

A document with `retention_hold = true` whose TTL is still set short can expire against policy if write paths and TTL are not designed carefully. TTL is not automatically "paused" by a hold field. Manage TTL, status, and policy changes together.

While a job runs, other documents may expire, causing `countBy...` results to change even before the job deletes anything.

## 13. Transactions, Consistency, and Scope of Guarantees

### 13.1. Count and Delete Do Not Normally Share a Snapshot

The sequence:

```text
T0: count candidates = 100
T1: a document is updated to retention_hold = true
T2: DELETE by predicate
T3: count candidates = 0 or a different number
```

is not automatically wrapped in an atomic transaction. Even if both queries use stronger consistency, another process can still update documents between them. Scan consistency levels such as `REQUEST_PLUS` wait for indexes to catch up with mutations per version semantics, but **do not turn multiple requests into one transaction**.

If multi-document atomicity is needed, design transactions within the actual capabilities of your Couchbase SDK and Spring Data version, respecting performance, duration, and size limits. Never assume a derived `deleteBy...` opens a transaction merely because its name starts with "delete."

### 13.2. Recently Written Data and Existence Checks

```text
save(customer)                     -> key-value write succeeds
findById(customer.id)              -> read by ID
existsByTenantIdAndEmail(...)      -> SQL++ via index
countByTenantIdAndStatus(...)      -> SQL++ via index
```

Immediately after `save`, field-based exists/count queries may not yet reflect the new write at default consistency. If read-your-own-write is required, choose an appropriate query scan consistency or use the KV path by ID; do not increase wait levels indiscriminately without evaluating load and correctness needs.

### 13.3. Namespace and Access Control

A count, exists, or delete query targets a **bucket/scope/collection** based on mapping and configuration. With explicit SQL++, the namespace may be specified directly. Ensure the target collection is right and Couchbase credentials carry only least-privilege permissions.

In multi-tenant applications, the `tenant_id` predicate must come from a **server-controlled authentication context**, not arbitrary client parameters. For cleanup jobs in particular, restrict operational privileges, log audit trails, and provide pause/kill switches.

## 14. Reactive: `Mono<Boolean>`, `Mono<Long>`, and Asynchronous Deletion

Reactive repositories use Reactor types to represent asynchronous, non-blocking results:

```java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Mono;

public interface ReactiveCustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {

    // Illustrative signatures: verify derived query forms
    // and return types in your Spring Data Couchbase version.
    Mono<Long> countByTenantIdAndStatus(
        String tenantId,
        String status
    );

    Mono<Boolean> existsByTenantIdAndEmail(
        String tenantId,
        String email
    );
}
```

`Mono<Boolean>` and `Mono<Long>` represent a single logical result upon publisher completion. `ReactiveCouchbaseRepository` also provides ID/entity delete operations, though **that does not automatically mean every conditional derived delete form is supported**.

With reactive delete APIs, treat deletion as confirmed only when the publisher emits completion or a verified operation result. Do not treat creating a `Mono` or scheduling a job as proof the document was deleted.

**A false guarantee example:** calling `existsBy...` and `flatMap`ping into `save` still does not eliminate check-then-write race conditions. Reactive is an execution and composition model, not a uniqueness constraint or transaction.

Avoid calling `block()` inside a reactive web flow unless you have an appropriate blocking-isolation design.

## 15. Designing a Safe Deletion Workflow in Production

Before running a conditional batch delete job, establish a reviewable, traceable workflow:

1. **Lock down scope:** namespace, tenant, deletable statuses, hold policy, and cutoff; designate authorized owners/components.
2. **Validate inputs:** reject future cutoffs outside policy, reject empty tenants, and disallow arbitrary statuses.
3. **Dry-run:** count candidates and sample IDs with the exact same predicate, checking for anomalous data.
4. **Approval or safeguard gates:** enforce appropriate permissions before execution based on data sensitivity and internal controls.
5. **Choose execution mechanism:** SQL++ DELETE, KV operations with CAS, or transactional workflows as required; verify SDK/version support.
6. **Batch limits:** chunk large volumes, monitor Query Service and index load, and apply rate-limiting/backpressure.
7. **Observe outcomes:** log candidate counts, mutation metrics, errors, and document IDs per audit policy; never equate candidates with success.
8. **Idempotency and retry:** handle already-deleted documents, CAS conflicts, timeouts, and partial failures; retry narrowly to avoid over-deleting.
9. **Post-operation verification:** check remaining candidates using appropriate query consistency, cross-checking mutation metrics and logs.
10. **Recoverability:** establish backups/retention or soft-delete policies before choosing hard deletes.

### 15.1. Soft Delete Instead of Hard Delete When Recovery Is Needed

Some business workflows should set `status = DELETED` or `deleted_at` rather than deleting documents immediately. This enables recovery and retains history for a window, while requiring careful design:

- Do all active display queries exclude soft-deleted documents?
- Do active-path indexes filter `deleted_at` appropriately?
- When are documents hard-deleted or expired via TTL per policy?
- Could concurrent writes "resurrect" a soft-deleted document?
- Are there security/privacy mandates requiring complete data erasure after a retention period?

Choose soft delete vs. TTL based on actual retention, audit, and legal requirements—not merely repository convenience.

## 16. When Should You Prefer `@Query` or `CouchbaseTemplate`?

| Scenario | Option to consider |
| --- | --- |
| Simple counting on a few fields | `countBy...` |
| Checking if at least one document matches | `existsBy...` |
| Deleting one document by verified ID | `deleteById`/KV API |
| Conditional delete when derived delete is unsupported or ambiguous | Explicit SQL++ DML via a supported API |
| Delete filter combining tenant, hold, cutoff, and optional predicates | `CouchbaseTemplate`/query builder/SDK Query API as appropriate |
| Grouped counts or complex projections | SQL++ `GROUP BY` via `@Query` or query API |
| Per-document CAS or retry needed | Key-value API with conflict detection |
| Multiple atomic mutations required | Transaction API suited to your version and system limits |

`@Query` expresses fixed queries clearly, though support for DML statements inside the annotation must be verified on your exact Spring Data Couchbase version. Do not assume `@Query("DELETE ...")` always behaves like an entity-returning repository method.

`CouchbaseTemplate` and the SDK Query API provide fine-grained control over condition structure and options, while still requiring parameter binding, authorization checks, and result handling. Never construct critical conditions by concatenating user input strings into query text.

## 17. Practice Exercises

Use the `c01`–`c08` table in Section 10 and cutoff `2026-09-01T00:00:00Z`.

**Exercise A — Counting:** You only want to know how many ARCHIVED documents tenant-a has (ignoring age and hold). `countByTenantIdAndStatus("tenant-a", "ARCHIVED")` is expected to return `6`. Explain why this number **must not** be used directly as the count of documents eligible for deletion.

**Exercise B — Existence:** Does tenant-b have any ARCHIVED documents? `existsByTenantIdAndStatus("tenant-b", "ARCHIVED")` is expected to return `true`, though this does not tell you whether those documents satisfy retention rules for deletion.

**Exercise C — Safe filtering:** Write a SQL++ `COUNT` query returning the number of tenant-a documents with status ARCHIVED, `archived_at` before cutoff, and `retention_hold = false`. On the table, the result must be `2`.

**Exercise D — Safe deletion:** Use **the exact same predicate** in a `DELETE` statement and confirm only `c01` and `c06` are targeted when there are no concurrent writes. Why is `c07` excluded? — Because its `retention_hold` is `MISSING`, which is not treated as equal to Boolean false.

**Exercise E — Race condition:** A and B concurrently call `existsByTenantIdAndEmail`, both receive false, and both `save` the new email. Propose a uniqueness control mechanism on the write path instead of treating `existsBy...` as a lock.

**Exercise F — Before/after counts:** Suppose before the job there are 2 candidates; while the job runs, another document expires via TTL and a new document transitions to ARCHIVED. Why does `countBefore - countAfter` not reliably prove how many documents the job deleted? — Because the dataset changes independently of the job and query indexes may not reflect changes immediately.

**Exercise G — When derived delete is unsupported:** Describe an alternative implementation enforcing tenant, cutoff, and hold predicates explicitly, using SQL++ DML or a list of document IDs with CAS verification; inspect outcomes and report completion only after the operation returns success.

### Pre-Deployment Checklist

| Question | What to verify |
| --- | --- |
| Need only `boolean` or `long`? | Choose `existsBy` or `countBy` instead of loading full entities. |
| Using count/exists to guarantee uniqueness? | Count/exists does not replace keys/transactions on the write path. |
| Is `deleteBy...` genuinely supported by Couchbase repositories? | Check version, generated SQL++, return type, and callbacks/CAS. |
| Are tenant, retention hold, and cutoff predicates present? | Prevents accidentally wiping the collection or protected documents. |
| Could fields be `NULL`/`MISSING` or mistyped? | Never treat a missing hold as false or a missing timestamp as expired. |
| Did you count and sample with the exact same predicate? | Reduces risk of broader deletion than intended. |
| Are concurrent writers possible? | Control race conditions, CAS, transactions, and partial failures. |
| Are mutation outcomes inspected? | Do not use pre-delete counts as successful deletion counts. |
| Do indexes support COUNT/EXISTS/DELETE? | Avoid full scans and inspect `EXPLAIN`. |
| Does the job enforce batch limits, rate limits, and audit logs? | Protects performance, permissions, and recoverability. |
| Are consistency and TTL accounted for? | Explains why counts shift across checks. |
| Is recovery or soft delete needed? | Hard deletes may be irreversible. |

## 18. Key Takeaways

**`countBy...`** returns the number of matching documents, **`existsBy...`** returns a yes/no existence answer, and **`deleteBy...`** expresses conditional deletion intent in Spring Data grammar—though **you must verify Spring Data Couchbase support and execution semantics for your version**. Never use `findBy...().size()` to count large sets, never use `existsBy...` as a uniqueness lock, and never treat `countBefore` as the count of deleted documents.

Conditional deletion is a **high-risk data-mutation operation**: restrict namespace/tenant, status, timestamps, safeguard flags, data normalization, and permissions. Check JSON `NULL`/`MISSING`, indexes, `EXPLAIN`, query consistency, TTL, CAS, and transactions before running in production. When derived queries cannot express conditions safely, use explicit SQL++ via `@Query`, `CouchbaseTemplate`, or supported SDK APIs, process in batches, verify mutation results, and maintain proper audit and recovery mechanisms.
