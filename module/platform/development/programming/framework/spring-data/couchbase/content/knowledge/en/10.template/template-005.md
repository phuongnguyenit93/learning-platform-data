# Querying and Deleting by Condition with findByQuery and removeByQuery

## Learning Objectives

After this lesson, you will be able to:

1. Understand why `findByQuery` and `removeByQuery` belong to the group of operations by **query condition**, distinct from key-value operations by document ID.
2. Write a `Query` using `QueryCriteria`, pass it into the `CouchbaseOperations` fluent API, and choose the right terminal operation.
3. Distinguish the results of `findByQuery(...).all()` and `removeByQuery(...).all()`; know how to use `count()`, `exists()`, `first()`, and `one()` when needed.
4. Design SQL++ indexes, specify bucket/scope/collection, and choose scan consistency suited to newly written data.
5. Delete temporary data by condition within a safe scope, evaluating risks of accidental deletion, partial failures, concurrency, and operational impact.
6. Recognize the correspondence between imperative and reactive APIs, the role of CAS, TTL, transactions, and alternatives for bulk deletion.

**Context:** The `SPRING_DATA_COUCHBASE` module builds the Couchbase data access layer with Spring Data: document mapping, repositories, `CouchbaseTemplate`, SQL++ queries, bucket/scope/collection design, indexes, TTL, CAS, transactions, and reactive APIs. This lesson in the **Template** chapter focuses on reading/deleting a set of documents by *predicate* rather than knowing each document ID in advance.

> **Distinction to make right away:** `findByQuery` only reads; `removeByQuery` modifies data and can affect multiple documents. Both require evaluating filter criteria, indexes, and Query Service consistency. A conditional delete operation is not implicitly an atomic transaction across the entire result set.

## 1. Real-World Problem: Temporary Data Needing Search and Cleanup by Condition

Suppose a system receives temporary data from import batches across multiple customers. Each event is stored in Couchbase and has these fields:

| Field | Example | Role |
| --- | --- | --- |
| Document ID | `tmp-event::b17` | Unique KV key in the collection |
| `tenantId` | `tenant-42` | Customer boundary that must be preserved when querying |
| `state` | `PROCESSED`, `PENDING` | Processing state |
| `createdAtEpoch` | `1760000000` | Creation timestamp (Unix seconds) |
| `sourceId` | `batch-7` | Import source trace |

The data lives in bucket `appdata`, scope `ingestion`, collection `temporary_events`. The problem has two business steps:

- Find up to 50 records belonging to `tenant-42`, with state `PROCESSED`, created before a cutoff timestamp for staff review.
- Only after approval, purge records matching the **exact same condition group**.

If `tmp-event::b17` is known precisely, using `findById` or `removeById` via KV is usually simpler and requires no secondary index. When the condition is `tenantId + state + createdAtEpoch`, we need the Query Service and a corresponding index.

```mermaid
flowchart TD
    A["Spring Boot Application"] --> B["CouchbaseOperations"]
    B --> C{"ID already known?"}
    C -- "Yes" --> D["findById / removeById<br/>KV Service"]
    C -- "No, predicate needed" --> E["findByQuery / removeByQuery"]
    E --> F["Query Service + secondary index"]
    F --> G["Bucket appdata<br/>Scope ingestion<br/>Collection temporary_events"]
```

## 2. Entity, Collection, and Minimal Configuration

### 2.1. Document Mapping

Example using an entity with a no-arg constructor for Spring Data data conversion:

```java
package com.example.ingestion;

import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("ingestion")
@Collection("temporary_events")
public class TemporaryEventDocument {

    @Id
    private String id;

    @Field
    private String tenantId;

    @Field
    private String state;

    @Field
    private long createdAtEpoch;

    @Field
    private String sourceId;

    public TemporaryEventDocument() {}

    public TemporaryEventDocument(
            String id,
            String tenantId,
            String state,
            long createdAtEpoch,
            String sourceId) {
        this.id = id;
        this.tenantId = tenantId;
        this.state = state;
        this.createdAtEpoch = createdAtEpoch;
        this.sourceId = sourceId;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String tenantId) {
        this.tenantId = tenantId;
    }

    public String getState() { return state; }
    public void setState(String state) { this.state = state; }

    public long getCreatedAtEpoch() { return createdAtEpoch; }
    public void setCreatedAtEpoch(long createdAtEpoch) {
        this.createdAtEpoch = createdAtEpoch;
    }

    public String getSourceId() { return sourceId; }
    public void setSourceId(String sourceId) {
        this.sourceId = sourceId;
    }
}
```

With bucket `appdata` configured, the annotations default to `appdata.ingestion.temporary_events`. `@Id` is the document key managed by Couchbase in metadata. Properties annotated with `@Field` are mapped to JSON. `createdAtEpoch` uses **Unix seconds**; never mix milliseconds and seconds in the same collection.

An example Spring Boot configuration with the password read from an environment variable:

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

Pre-create the bucket, scope, collection, and grant proper environment permissions. If the scope/collection already exist, do not re-run their creation statements:

```sql
CREATE SCOPE `appdata`.`ingestion`;
CREATE COLLECTION `appdata`.`ingestion`.`temporary_events`;

CREATE INDEX `idx_temp_event_cleanup`
ON `appdata`.`ingestion`.`temporary_events`
    (tenantId, state, createdAtEpoch);
```

The index above prioritizes equality conditions on `tenantId` and `state`, followed by the time range on `createdAtEpoch`. This is a learning starting point; actual indexes should be evaluated using query plans, cardinality, and workload. Production environments should manage DDL through migration workflows and monitor index status.

### 2.2. Injecting CouchbaseOperations

```java
import org.springframework.data.couchbase.core.CouchbaseOperations;
import org.springframework.stereotype.Service;

@Service
public class TemporaryEventReader {

    private final CouchbaseOperations operations;

    public TemporaryEventReader(CouchbaseOperations operations) {
        this.operations = operations;
    }
}
```

`CouchbaseTemplate` is a common implementation of `CouchbaseOperations`, used by Spring Data for data access and entity mapping. Services depending on the interface express contracts more cleanly and can use fluent operations with clear intent.

## 3. findByQuery: Describing the Predicate and Reading Results

### 3.1. QueryCriteria and Query

Use `QueryCriteria` to build conditions by property name and value, then wrap them in a `Query`:

```java
import java.util.List;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;

public List<TemporaryEventDocument> previewProcessed(
        String tenantId,
        long olderThanEpoch) {

    QueryCriteria criteria = QueryCriteria
            .where("tenantId").is(tenantId)
            .and("state").is("PROCESSED")
            .and("createdAtEpoch").lt(olderThanEpoch);

    Query query = Query.query(criteria).limit(50);

    return operations
            .findByQuery(TemporaryEventDocument.class)
            .matching(query)
            .all();
}
```

Read the fluent chain in order:

1. `findByQuery(TemporaryEventDocument.class)` chooses **a SQL++ query by entity type**.
2. `matching(query)` passes the filter conditions and query options represented by `Query`.
3. `all()` executes and returns `List<TemporaryEventDocument>`; if there are no matching records, the list is empty.

You do not need to manually concatenate SQL++ strings for user values when using `QueryCriteria`. Still, verify how property names map to JSON field names when using `@Field("other_name")` or nested mapping, especially for complex queries.

### 3.2. Conceptual SQL++ Equivalent

To visualize what the database is searching for, the condition above corresponds roughly to:

```sql
SELECT META(e).id AS documentId,
       e.tenantId, e.state, e.createdAtEpoch, e.sourceId
FROM `appdata`.`ingestion`.`temporary_events` AS e
WHERE e.tenantId = $tenantId
  AND e.state = "PROCESSED"
  AND e.createdAtEpoch < $cutoffEpoch
LIMIT 50;
```

`$tenantId` and `$cutoffEpoch` in the SQL++ example are **query parameters**, not Java string-interpolation syntax. When executing SQL++ directly via the SDK, pass values as parameters rather than concatenating raw input into query strings.

The SQL++ query generated by Spring Data may differ from the example because it retrieves document ID/CAS, maps fields, adds entity-type metadata such as `_class`, or optimizes projections. To see the real execution plan, observe the query emitted by the application and run `EXPLAIN` on that exact query.

### 3.3. Terminals When Querying

You do not always need to load full entities:

| Terminal | Imperative Return Type | When to Use |
| --- | --- | --- |
| `all()` | `List<T>` | Retrieve all matches within the `Query` limit |
| `count()` | `long` | Count matches, useful for reporting or estimation |
| `exists()` | `boolean` | Only need to know if any matching record exists |
| `first()` | `Optional<T>` | Retrieve the first result if present; does not assert uniqueness |
| `one()` | `Optional<T>` | Require **at most one** result; multiple results trigger a size error |
| `stream()` | `Stream<T>` | Iterate results via Java Stream API; requires proper resource management |

Example checking whether processed temporary data exists before a time threshold:

```java
boolean hasOldProcessed = operations
        .findByQuery(TemporaryEventDocument.class)
        .matching(Query.query(
                QueryCriteria.where("tenantId").is("tenant-42")
                        .and("state").is("PROCESSED")
                        .and("createdAtEpoch").lt(cutoffEpoch)))
        .exists();
```

In this example `cutoffEpoch` is assumed to be a `long` variable provided by the caller. If there are no matches, `exists()` returns `false`. Use `one()` only when the data has a business uniqueness constraint; `limit(1)` can mask duplicate-data issues and does not replace a uniqueness contract.

### 3.4. Limit, Sort, and Pagination

`limit(50)` only caps the result at **at most 50** records. If the query has no corresponding `ORDER BY`, do not assume "the first 50 records" will be stable across runs.

For production pagination, use a stable sort order with a unique tie-breaker, create an appropriate index, and evaluate offset pagination versus keyset pagination. If inserts/deletes happen concurrently with reads, results across pages can duplicate or skip items; choose a strategy compatible with business consistency needs.

## 4. removeByQuery: Deleting Documents Matching a Condition

### 4.1. Fluent Syntax and Actual Return Type

With the **same predicate**, we can execute a conditional delete:

```java
import java.util.List;
import com.couchbase.client.java.kv.RemoveResult;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;

public List<RemoveResult> removeOldProcessed(
        String tenantId,
        long olderThanEpoch) {

    QueryCriteria criteria = QueryCriteria
            .where("tenantId").is(tenantId)
            .and("state").is("PROCESSED")
            .and("createdAtEpoch").lt(olderThanEpoch);

    return operations
            .removeByQuery(TemporaryEventDocument.class)
            .matching(Query.query(criteria))
            .all();
}
```

**Differences that are easy to get wrong:**

- `findByQuery(...).matching(query).all()` returns `List<TemporaryEventDocument>`.
- `removeByQuery(...).matching(query).all()` returns **`List<RemoveResult>`**, containing the API result for each deleted document. This is not `List<TemporaryEventDocument>`, not `long`, and not `void`.
- `removeByQuery` has the `all()` terminal to delete matches. It does not have a `one(id)` equivalent to `removeById`; if you know the key, use `removeById(TemporaryEventDocument.class).one(id)`.
- `RemoveResult` reflects the Couchbase SDK's delete result (such as mutation metadata). Do not assume it contains the full JSON document or original ID. If ID-level auditing is required, record the ID list separately.

The return type above is documented in Spring Data Couchbase's Javadoc under `ExecutableRemoveByQueryOperation.TerminatingRemoveByQuery`. APIs and exceptions can vary across library branches, so always check your exact dependency version.

### 4.2. Query-Based Delete vs. Single-Key Delete

| Criterion | `removeById` | `removeByQuery` |
| --- | --- | --- |
| Document selection | Known document ID | Predicate that may match many documents |
| Access path | KV | Uses Query Service to identify targets by condition |
| Secondary index | Not needed | Usually requires an appropriate index |
| Typical output type | `RemoveResult` for one ID | `List<RemoveResult>` for the matched set |
| Scope of change | One key | Potentially very many keys |
| Operational risk | Wrong key | Wrong predicate, missing tenant constraint, deletion set too large |

Do not assume `removeByQuery` simply emits a plain SQL++ `DELETE`, nor use a hand-written SQL++ `DELETE` to describe the exact implementation across all Spring Data versions. The public contract to rely on is selecting by query, executing the delete, and receiving a list of `RemoveResult`.

### 4.3. Delete Conditions Must Be Narrow and Verifiable

A solid predicate for cleaning up temporary data covers all three axes:

- **Scope:** `tenantId = ...`, avoiding impact on other tenants' data.
- **State:** `state = PROCESSED`; never delete records still pending processing.
- **Time:** `createdAtEpoch < cutoff`, protecting recent data.

Specifying the right entity type and collection is necessary, but not sufficient. If a query has a bug or imported data has the wrong state, a delete operation can still affect a large dataset. There is no simple "undo" for an executed delete without backups or a recovery mechanism.

## 5. Safe Deletion Workflow: Preview → Check → Execute → Reconcile

A data cleanup program needs a clearer business workflow than a raw `all()` call.

```mermaid
flowchart TD
    A["Receive tenant + time threshold"] --> B{"Check parameters, permissions, retention policy"}
    B -- "Invalid" --> X["Reject execution"]
    B -- "Valid" --> C["findByQuery: inspect sample and count"]
    C --> D["Evaluate index, data volume, scope"]
    D --> E{"Approved to delete?"}
    E -- "Not yet" --> Y["Report only, do not delete"]
    E -- "Yes" --> F["removeByQuery with standard predicate"]
    F --> G["Record result count / errors / latency"]
    G --> H["Reconcile outcomes, handle errors and late-arriving data"]
```

### 5.1. Never Default to an Empty Delete Condition

The snippet below has **no filter** and is dangerous if executed:

```java
// Anti-pattern example: DO NOT execute!
operations.removeByQuery(TemporaryEventDocument.class).all();
```

A query without a predicate can target all documents matching the entity type in the collection. Never build logic like "if tenant is missing, omit the tenant filter" in a delete task.

### 5.2. Pre-Checks Do Not Lock the Record Set

Counting or sampling before deleting is useful for catching mistaken conditions:

```java
QueryCriteria criteria = QueryCriteria
        .where("tenantId").is("tenant-42")
        .and("state").is("PROCESSED")
        .and("createdAtEpoch").lt(cutoffEpoch);

long estimatedMatches = operations
        .findByQuery(TemporaryEventDocument.class)
        .matching(Query.query(criteria))
        .count();

List<TemporaryEventDocument> sample = operations
        .findByQuery(TemporaryEventDocument.class)
        .matching(Query.query(criteria).limit(20))
        .all();
```

However, **preview and delete are separate operations**; between them, new writes, status changes, TTL expirations, or deletes from another worker can happen. A pre-delete count is not a guarantee of the final deleted count. If you must enforce "delete at most N documents" or "delete only approved CAS versions", use a strategy that locks down the set of IDs/CAS values and operates per key/batch appropriately; do not treat `count() < N` as a hard limit.

### 5.3. LIMIT on Preview Does Not Turn Delete into a Safe Batch

A common mistake is writing `findByQuery` with `limit(100)` to preview, then calling `removeByQuery` with an unlimited predicate thinking only 100 records will be deleted. In reality, the two operations use **two different queries**: one for previewing, and one for deleting the entire matching set.

For large volumes, design explicit batches: select a bounded, ordered set of IDs, reconcile, then delete by key with CAS conditions if needed. Batch limits and retries must be designed consistently; do not assume `Query.limit` on the remove branch is supported as a guaranteed hard cap across all versions.

### 5.4. Do Not Assume the Entire Delete Set Is a Transaction

The public contract of `removeByQuery(...).all()` specifies a list of `RemoveResult`; it does not promise an atomic transaction for all documents. Between finding matches and modifying data, another worker can update or delete the same document. On partial failures or timeouts, reconcile which records were deleted and which remain.

**If multi-document invariants are required**, evaluate Couchbase Transactions or design controlled freeze states/time cutoffs. For compliance or financial workflows, consider soft-delete and a recovery window before physical deletion.

## 6. Practical Service: Enforcing Tenant and Retention Controls

The following example isolates the predicate into one method to reduce the risk of preview and delete using two different filters. It also validates `tenantId` and enforces a policy of deleting only data at least 30 days old.

```java
package com.example.ingestion;

import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.List;

import com.couchbase.client.java.kv.RemoveResult;
import com.couchbase.client.java.query.QueryScanConsistency;
import org.springframework.data.couchbase.core.CouchbaseOperations;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;
import org.springframework.stereotype.Service;

@Service
public class TemporaryEventCleanupService {

    private final CouchbaseOperations operations;

    public TemporaryEventCleanupService(CouchbaseOperations operations) {
        this.operations = operations;
    }

    // Preview up to 50 records without modifying data.
    public List<TemporaryEventDocument> preview(
            String tenantId, long cutoffEpoch) {

        QueryCriteria criteria = cleanupCriteria(
                tenantId, cutoffEpoch);

        return operations
                .findByQuery(TemporaryEventDocument.class)
                .withConsistency(QueryScanConsistency.REQUEST_PLUS)
                .matching(Query.query(criteria).limit(50))
                .all();
    }

    // Count candidates; this is not a lock or a deletion cap.
    public long countCandidates(
            String tenantId, long cutoffEpoch) {

        return operations
                .findByQuery(TemporaryEventDocument.class)
                .matching(Query.query(
                        cleanupCriteria(tenantId, cutoffEpoch)))
                .count();
    }

    // Only invoke through a workflow that has verified permissions and delete approval.
    public List<RemoveResult> purgeApproved(
            String tenantId,
            long cutoffEpoch,
            boolean approved) {

        if (!approved) {
            throw new IllegalStateException(
                    "Delete task has not been approved");
        }

        QueryCriteria criteria = cleanupCriteria(
                tenantId, cutoffEpoch);

        return operations
                .removeByQuery(TemporaryEventDocument.class)
                .withConsistency(QueryScanConsistency.REQUEST_PLUS)
                .matching(Query.query(criteria))
                .all();
    }

    private QueryCriteria cleanupCriteria(
            String tenantId, long cutoffEpoch) {

        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException(
                    "tenantId must have a value");
        }

        long oldestAllowed = Instant.now()
                .minus(30, ChronoUnit.DAYS)
                .getEpochSecond();

        if (cutoffEpoch <= 0 || cutoffEpoch > oldestAllowed) {
            throw new IllegalArgumentException(
                    "Only records at least 30 days old may be purged");
        }

        return QueryCriteria.where("tenantId").is(tenantId)
                .and("state").is("PROCESSED")
                .and("createdAtEpoch").lt(cutoffEpoch);
    }
}
```

**Read the limitation details carefully:**

- The `approved` parameter here merely simulates an approval step for illustration; a real system must perform **server-side authorization checks** and audit who approved it, never trusting a client-supplied Boolean.
- `cutoffEpoch` is compared against server time, blocking deletion of fresh data under 30 days old, though determining the exact retention start date also depends on legal and business policies.
- `REQUEST_PLUS` waits for the index to catch up with relevant mutations before querying. It can increase latency, does not guarantee preview and delete see the exact same document set, and does not replace CAS/transactions.
- `countCandidates` is suitable for observation, not for preventing the actual deleted count from increasing afterward. If a hard quota is required, adjust the algorithm and check each key in batches.
- Applications with large data volumes should batch work, cap resources, configure timeouts, and monitor rather than holding the results of deleting millions of documents in memory.

### Why Wasn't `limit(50)` Passed to the Delete Call in the Example?

Because the goal of `purgeApproved` is to **clean up all documents matching the retention policy**, whereas `preview` is only responsible for sampling. The count and sample results may differ from the final deleted set depending on execution timing. When the number of deleted documents must be capped, select a specific batch of IDs and perform key-based deletion with appropriate concurrency controls; do not rely on a sample.

## 7. Scan Consistency, CAS, and Indexes

### 7.1. Why Might a Query Not See a Newly Written Document?

KV writes documents directly in the Data Service. SQL++ uses the Query Service and secondary indexes, while indexes may update asynchronously. Therefore, a `findById` by key can read the new document, while an immediate `findByQuery` on `tenantId/state` may not see it yet.

The fluent API has a scan consistency option:

```java
import com.couchbase.client.java.query.QueryScanConsistency;

List<TemporaryEventDocument> currentView = operations
        .findByQuery(TemporaryEventDocument.class)
        .withConsistency(QueryScanConsistency.REQUEST_PLUS)
        .matching(Query.query(
                QueryCriteria.where("tenantId").is("tenant-42")))
        .all();
```

`REQUEST_PLUS` instructs the Query Service to wait for relevant changes to be indexed to the required level before executing the query. It can slow down queries, especially when the index backlog is large. For query-based deletes, the data observed by the filter is also affected by scan consistency; modern APIs provide `withConsistency` on both branches.

In some older examples/documentation you will see `consistentWith(QueryScanConsistency.REQUEST_PLUS)`. In newer versions, this API has been marked deprecated; check and prefer `withConsistency` when supported.

### 7.2. What Does CAS Protect and What Is Still Missing?

CAS (*compare-and-swap*) indicates the mutation version of **a single** document. Entities with `@Version` can map CAS to detect concurrent updates, such as reading an entity, editing it, and calling `save` under Spring Data's optimistic locking contract.

`removeByQuery` takes a **predicate**, and does not ask you to pass each document's specific CAS in a standard call. Therefore, do not infer that reading a list via `findByQuery` has locked those documents for a subsequent delete.

If business logic requires "delete only documents unchanged since an administrator confirmed", consider:

1. Querying and storing **ID + CAS** of candidates from a well-defined snapshot.
2. Checking or requiring CAS when deleting with the appropriate KV API.
3. Handling conflicts by skipping/reconciling or returning items to the review queue.
4. When a transaction across multiple documents is needed, applying Couchbase Transactions per your SDK/Spring Data version.

Do not use `REQUEST_PLUS` as a substitute for CAS. Scan consistency handles query visibility into the index; CAS handles the version condition of an individual document.

### 7.3. Indexes Determine Query Cost

Example SQL++ to inspect the query plan:

```sql
EXPLAIN
SELECT META(e).id, e.state, e.createdAtEpoch
FROM `appdata`.`ingestion`.`temporary_events` AS e
WHERE e.tenantId = "tenant-42"
  AND e.state = "PROCESSED"
  AND e.createdAtEpoch < 1760000000;
```

Check the selected index, number of documents scanned, filter predicates, and actual duration. The composite index `(tenantId, state, createdAtEpoch)` narrows equality conditions first and then the range condition, though workloads may require different indexes or entity-type metadata fields. Compare actual query plans against real data and field distributions.

Note: having an index for the delete query does not mean delete duration will equal read duration. Bulk deletion also consumes mutation resources, replication/durability overhead, and index update work.

## 8. Results and Errors: Designing a Clear Contract for Callers

| Case | `findByQuery` | `removeByQuery` |
| --- | --- | --- |
| No matches | `all()` returns an empty list | `all()` may return an empty result list |
| Multiple matches | `all()` returns multiple entities | `all()` may delete multiple documents, returning a result list per document |
| Missing/offline index | Query Service may fail or query becomes infeasible | Cannot assume deletion completed; inspect errors and state |
| Timeout | Query may not have returned all results | Deletion status may be uncertain; reconciliation required |
| Concurrent mutations | Match set may vary by scan consistency | Documents may change/be deleted between selection and processing |
| Wrong tenant scope or predicate | May expose another tenant's data | Risks deleting another tenant's data; must be blocked by validation and authorization |

Do not collapse all errors into `Collections.emptyList()`; otherwise callers cannot distinguish "not found" from "unable to query" or "delete failed". For bulk deletion, handle uncertain states: re-query, classify error types, and define an idempotent per-key retry strategy when needed.

If the system must audit deletions, record the targeted document identifiers along with tenant, timestamp, approving user/task, query version, count, and execution duration. A raw `RemoveResult` list alone does not replace a business audit log.

## 9. Reactive API: Same Query, Different Way of Receiving Results

In WebFlux applications or Reactor pipelines, use `ReactiveCouchbaseOperations`. The terminals do not return Java lists directly:

- `findByQuery(...).matching(query).all()` → `Flux<TemporaryEventDocument>`.
- `removeByQuery(...).matching(query).all()` → `Flux<RemoveResult>`.
- `findByQuery(...).matching(query).count()` → `Mono<Long>` (check the API of your version).

Example:

```java
import com.couchbase.client.java.kv.RemoveResult;
import org.springframework.data.couchbase.core.ReactiveCouchbaseOperations;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;
import reactor.core.publisher.Flux;

public class ReactiveTemporaryEventCleaner {

    private final ReactiveCouchbaseOperations operations;

    public ReactiveTemporaryEventCleaner(
            ReactiveCouchbaseOperations operations) {
        this.operations = operations;
    }

    public Flux<TemporaryEventDocument> preview(
            String tenantId, long cutoffEpoch) {

        Query query = Query.query(
                QueryCriteria.where("tenantId").is(tenantId)
                        .and("state").is("PROCESSED")
                        .and("createdAtEpoch").lt(cutoffEpoch))
                .limit(50);

        return operations.findByQuery(TemporaryEventDocument.class)
                .matching(query)
                .all();
    }

    public Flux<RemoveResult> purgeApproved(
            String tenantId, long cutoffEpoch) {

        // Caller must have completed authentication/approval.
        Query query = Query.query(
                QueryCriteria.where("tenantId").is(tenantId)
                        .and("state").is("PROCESSED")
                        .and("createdAtEpoch").lt(cutoffEpoch));

        return operations.removeByQuery(TemporaryEventDocument.class)
                .matching(query)
                .all();
    }
}
```

The reactive example only illustrates return types and syntax; for real usage, apply full validation/authorization and retention policies just like the imperative service. Publishers execute upon subscription; if subscribed repeatedly, the delete command may run repeatedly. Do not call `block()` on a WebFlux event loop, and do not assume having a `Flux` automatically provides a multi-document transaction.

## 10. Relationship with TTL, Repositories, and Choosing the Right API

### Can TTL Replace Scheduled Cleanup Tasks?

If the requirement is simply "each temporary record expires after X hours", **TTL at write time** or an appropriate expiry configuration is usually simpler than querying and deleting. TTL is managed per document by Couchbase; it is not an arbitrary SQL++ predicate.

If the condition is more complex—such as "`PROCESSED`, belongs to tenant A, older than 30 days, reconciliation completed"—then TTL alone cannot express it. In that case, a query + cleanup job or state-transition model is worth considering.

| Need | Suitable API | Why |
| --- | --- | --- |
| Document ID already known | `findById`/`removeById` | Fast KV, no index needed |
| Reading many documents by filter | `findByQuery` | Explicit criteria, limit, consistency |
| Deleting documents matching a predicate | `removeByQuery` | Expresses conditional deletion |
| Automatic expiration after a period | TTL/expiry on write | Avoids simple query-and-scan jobs |
| Deleting an approved list of IDs with CAS | KV API with appropriate CAS condition | Controls exact list and version |
| Business logic requiring multi-document atomicity | Couchbase Transactions | Protects cross-document invariants |
| Repository-style CRUD and fixed queries | `CouchbaseRepository` | Clean business interface, Spring Data manages implementation |

**Repositories and Template** can coexist in the same application. Template is suitable when building dynamic queries or needing specific options; it does not have to replace all repositories. For complex SQL++ APIs or SDK features not covered by Template, you can use the Couchbase Java SDK directly after evaluating mapping and connection-management costs.

## 11. Common Design Mistakes

**Mistake 1 — Confusing `removeByQuery` with `removeById`.** If the ID is known, no query is needed; predicate-based deletion has a much broader blast radius.

**Mistake 2 — Forgetting the tenant filter.** A condition with only `state = PROCESSED` can delete every customer's data in the collection. Apply tenant from an authenticated context.

**Mistake 3 — Calling `removeByQuery(...).all()` without passing `matching`.** Risks targeting all data matching the entity. Design service APIs to require non-empty criteria.

**Mistake 4 — Thinking `List<RemoveResult>` is a list of deleted entities.** The results belong to SDK mutations, not entity payloads or a complete ID log.

**Mistake 5 — Using `limit(50)` on preview and concluding only 50 records will be deleted.** Preview does not lock or constrain the subsequent delete task.

**Mistake 6 — Treating `REQUEST_PLUS` like a transaction.** Consistency waits for indexes; it does not prevent CAS conflicts or provide multi-document atomicity.

**Mistake 7 — Missing indexes or wrong field order in indexes.** Queries can be slow or fail. Measure with real data, check `EXPLAIN`, and inspect index status.

**Mistake 8 — Retrying indefinitely after timeouts.** Deletion may have partially executed; retries need idempotency and reconciliation.

**Mistake 9 — Loading all candidates into RAM before deleting.** A large set can exhaust memory and cause timeouts. Batch by ID and set proper operational limits.

**Mistake 10 — Failing to distinguish soft-delete from hard-delete.** If recovery, auditing, or manual review is required, updating a status/timestamp before physical deletion is usually more appropriate.

## 12. Hands-On Practice

Prepare bucket `appdata`, scope `ingestion`, collection `temporary_events`, and secondary index `idx_temp_event_cleanup`. Use test data only.

1. **Seed data:** Create at least 8 documents with two `tenantId` values, two `state` values, and three `createdAtEpoch` timestamps. Give each record a distinguishable document ID.
2. **Conditional query:** Write `findByQuery` to find `PROCESSED` documents for tenant A before a cutoff timestamp; use `limit(3)` to inspect a sample. Confirm the collection and match count.
3. **Terminals:** Compare `all()`, `count()`, `exists()`, and `first()`. Try `one()` when there are actually two matches to see the result-size error.
4. **Indexes:** Run `EXPLAIN` and observe which index the Query Service uses. Try adding a time condition and compare query plans.
5. **Safe cleanup:** Call `removeByQuery` only for tenant A, `PROCESSED`, and old enough. Count the `RemoveResult` items; verify tenant B data and `PENDING` records are untouched.
6. **Consistency:** Write a new document via KV and immediately query with SQL++; compare default scan consistency with `REQUEST_PLUS`, recording latency.
7. **Contention:** In one thread, change `state` from `PROCESSED` to `PENDING`; in another thread, run cleanup. Observe that an earlier preview does not protect against the race. Propose a solution if business rules require deleting only unchanged records.
8. **Reactive:** Return `Flux<TemporaryEventDocument>` for preview and `Flux<RemoveResult>` for cleanup in a test environment; observe when subscription actually executes the operation.

### Self-Check Questions

1. Why do `findByQuery(...).all()` and `removeByQuery(...).all()` have different return types?
2. Which conditions in the predicate ensure `PENDING` documents and other tenants' data are not deleted?
3. Why is `count()` before deletion not a guarantee of the final number of documents deleted?
4. When a document ID is already known, why should KV be chosen over a query?
5. What problem does `REQUEST_PLUS` solve and what does it not solve?
6. When recovery or review before cleanup is required, should you prefer soft-delete, TTL, or query-based deletion?

## References

- [Spring Data Couchbase — Template & direct operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html).
- [Javadoc — CouchbaseOperations](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/CouchbaseOperations.html).
- [Javadoc — ExecutableFindByQueryOperation](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/ExecutableFindByQueryOperation.html).
- [Javadoc — TerminatingFindByQuery (return types)](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/ExecutableFindByQueryOperation.TerminatingFindByQuery.html).
- [Javadoc — ExecutableRemoveByQueryOperation](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/ExecutableRemoveByQueryOperation.html).
- [Javadoc — TerminatingRemoveByQuery (List<RemoveResult>)](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/ExecutableRemoveByQueryOperation.TerminatingRemoveByQuery.html).
- [Javadoc — ReactiveRemoveByQueryOperation](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/ReactiveRemoveByQueryOperation.html).
- [Couchbase Server — Indexes](https://docs.couchbase.com/server/current/learn/services-and-indexes/indexes/indexes.html).

> **Note on versions and operations:** Examples reflect the modern Spring Data Couchbase fluent API style, but always verify against your actual dependency version before applying. This lesson is technical learning material; before deploying bulk deletion to production, you must have integration tests, authorization checks, retention policies, reconciliation/recovery plans, and proper operational limits.
