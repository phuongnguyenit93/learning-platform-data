# Building Indexes, Waiting for Readiness, and Controlled Change Rollout in Spring Data Couchbase

A seemingly simple change—adding an index for an order list query—can cause an outage if the application starts issuing the new query **before the index finishes building**. A `CREATE INDEX` statement accepted by the Query Service does not mean all data has been indexed, the index is ready in the optimizer, or Spring Data Couchbase queries will automatically pick it.

In production, index management should be treated as **a data infrastructure change with its own lifecycle**: prepare DDL, verify permissions and resources, create/build the index, wait for a servable state, verify `EXPLAIN`, deploy or enable the new read path, monitor load, and only then drop the old index when truly safe. In particular, avoid letting multiple application instances manage DDL at startup if your organization has a centralized deployment pipeline.

This lesson belongs to the **Indexes** chapter of the **SPRING_DATA_COUCHBASE** module. Examples connect SQL++, document mapping, repositories, `CouchbaseTemplate`, buckets/scopes/collections, composite and covering indexes, TTL, CAS, transactions, consistency, and reactive APIs. The goal is to help learners master **both the technical mechanics and operational sequencing** to evolve indexes without disrupting APIs.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the states **creation requested**, **definition created**, **building**, **`online`**, and **effectively used by the optimizer**.
2. Create secondary indexes on the exact keyspace, using `WITH {"defer_build": true}` and `BUILD INDEX` when separating declaration from building.
3. Design a readiness check over `system:indexes` with a **deadline, error handling, and definition verification**, rather than sleeping a fixed number of seconds.
4. Plan **expand → verify → switch → observe → contract** rollouts to replace old indexes or prepare for new queries.
5. Verify new indexes against actual SQL++ from Spring Data repositories/`@Query`/`CouchbaseTemplate`, `EXPLAIN`, and Query Profile.
6. Recognize the limits of `autoIndexCreation()`, deployment privileges, scan consistency, and rollback scenarios.

## 2. Real-World Context: A New Endpoint Needs a New Index

Suppose an e-commerce application uses:

| Component | Illustrative Value |
| --- | --- |
| Bucket | `commerce` |
| Scope | `sales` |
| Collection | `orders` |
| Document ID | `order::1042` |

A document:

```json
{
  "_class": "salesOrder",
  "tenantId": "TENANT-A",
  "customerId": "C-42",
  "status": "PAID",
  "createdAt": "2026-11-20T08:15:00Z",
  "total": 1500000,
  "currency": "VND",
  "deleted": false
}
```

In this example, `_class` is a discriminator that the mapping layer may use; actual values depend on `@TypeAlias` configuration or Java class name. `createdAt` is represented as a consistent UTC ISO-8601 string. If your project stores `Instant` differently, verify against the real JSON when designing indexes.

The new endpoint needs to return **the 20 newest orders for a tenant by status**:

```sql
SELECT META(o).id AS orderId,
       o.tenantId, o.status, o.createdAt, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

The old index only has `tenantId`:

```sql
CREATE INDEX ix_orders_tenant_v1
ON `commerce`.`sales`.`orders`(`tenantId`);
```

It assists tenant filtering, yet still has to evaluate `status` and sort by `createdAt`. When a tenant has hundreds of thousands of orders, the Query Service may scan many entries and incur `Fetch`/`Order`. The team wants to roll out index `v2`:

```sql
CREATE INDEX ix_orders_tenant_status_created_v2
ON `commerce`.`sales`.`orders`(
    `tenantId`,
    `status`,
    `createdAt` DESC
);
```

This proposal fits the query pattern: two equality conditions first, timestamp ordering next. **It remains only a candidate** until built, plan-checked, and benchmarked. If the repository returns full `SalesOrder` entities, `Fetch` may still occur to read attributes absent from the index.

## 3. Which States Does an Index Transition Through?

Separate the lifecycle stages clearly:

| Stage | Meaning | Action Needed |
| --- | --- | --- |
| **Proposed** | DDL design and business rationale exist | Review keys, conditions, keyspace, cost |
| **DDL submitted** | `CREATE INDEX` request has been issued | Check returned errors; do not treat as online |
| **Definition exists** | Index metadata exists | Verify name, `index_key`, and `condition` |
| **Deferred/building** | Build deferred or index data currently building | Run `BUILD INDEX` if deferred; monitor progress |
| **Online** | Index is in a state capable of serving queries | Check `system:indexes` on the right keyspace |
| **Selected by optimizer** | `EXPLAIN` shows the Query Service uses the index | Compare against the endpoint's real SQL++ |
| **Effective and stable** | Meets SLA under workload at acceptable cost | Monitor latency, scans, write load |

`online` is a critical prerequisite for an index to be considered ready for queries, yet it **does not guarantee the Query Service will select it**, nor does it replace scan consistency configuration when recently written data must be read.

### 3.1. Change Lifecycle Diagram

```mermaid
flowchart TD
    A["Design v2, identify dependent queries"] --> B["Create index definition"]
    B --> C{"defer_build enabled?"}
    C -->|"Yes"| D["State: deferred"]
    D --> E["BUILD INDEX"]
    C -->|"No"| F["Index builds via default mechanism"]
    E --> G["Monitor state"]
    F --> G
    G --> H{"Index online and definition correct?"}
    H -->|"Not yet: monitor / handle errors"| G
    H -->|"Yes"| I["EXPLAIN + test on real data"]
    I --> J{"Meets criteria?"}
    J -->|"No"| K["Adjust query / index"]
    J -->|"Yes"| L["Canary / enable new feature"]
    L --> M["Monitor"]
    M --> N["Retire v1 when no dependencies remain"]
```

The diagram describes decision points, not an infinite wait loop: the monitoring step must have a **timeout and error-handling path**.

## 4. Creating Secondary Indexes on the Exact Scope and Collection

### 4.1. Specify the Keyspace Explicitly in DDL

A `CREATE INDEX` statement on the target collection:

```sql
CREATE INDEX ix_orders_tenant_status_created_v2
ON `commerce`.`sales`.`orders`(
    `tenantId`, `status`, `createdAt` DESC
);
```

Collection `commerce.archive.orders` is a **different keyspace**, even though its collection name is also `orders`. An index on `sales.orders` does not automatically index documents in `archive.orders`. In migrations, use the three-part path `bucket.scope.collection` to avoid query context mistakes.

For looking up a document by ID `order::1042`, `repository.findById(id)` usually uses KV; no GSI is needed for that operation. The index being created serves SQL++ queries filtering by properties or sorting across many documents.

### 4.2. Verify Existing Indexes and Avoid Blind Duplicates

Before creating, inspect the catalog:

```sql
SELECT name, state, index_key, condition,
       bucket_id, scope_id, keyspace_id
FROM system:indexes
WHERE bucket_id = "commerce"
  AND scope_id = "sales"
  AND keyspace_id = "orders";
```

Check whether an equivalent index already exists and whether queries are using it. If you plan to use `CREATE INDEX IF NOT EXISTS` in a supporting version, remember: **"exists" does not mean "matches the new definition."** An existing index with the same name but different key order or predicate may still fail requirements. Migrations must check `index_key`, `condition`, and actual state rather than ignoring differences.

### 4.3. Why Shouldn't You Use a Primary Index as a General Fallback?

A primary index may allow some SQL++ queries lacking dedicated secondary indexes to execute, yet primary index scans typically fail performance requirements on large datasets. If a new endpoint depends on `v2`, never silently turn on the feature while `v2` is unready just because the query still runs via a primary index in test.

The success criterion must be **queries running on the right index, meeting latency SLAs without excessive load**, not merely "SQL++ returned results."

## 5. `defer_build`: Separating Index Declaration from Building

### 5.1. Purpose

In Couchbase SQL++, depending on supported versions/configs, the `WITH {"defer_build": true}` option creates the **index definition** without starting data building right away. This is useful when you want to:

- Prepare multiple indexes and choose when to build them.
- Batch build requests per keyspace if your Couchbase version supports `BUILD INDEX` with multiple index names.
- Avoid starting a heavy build job right during sensitive code deployment moments.
- Separate DDL review/registration from allocating resources to build indexes.

Example:

```sql
CREATE INDEX ix_orders_tenant_status_created_v2
ON `commerce`.`sales`.`orders`(
    `tenantId`, `status`, `createdAt` DESC
)
WITH {"defer_build": true};
```

After this statement, check the index metadata. **If an index is in the deferred state, it is not yet ready for the new endpoint.**

### 5.2. Triggering Builds by Index Name

Once you decide when to build:

```sql
BUILD INDEX ON `commerce`.`sales`.`orders`(
    `ix_orders_tenant_status_created_v2`
);
```

This builds an index created in deferred mode. With multiple deferred indexes on the same collection, `BUILD INDEX` syntax can accept a list of names; verify version support and cluster load before grouping builds.

Example with two indexes serving two different endpoints:

```sql
CREATE INDEX ix_orders_by_customer_v2
ON `commerce`.`sales`.`orders`(
    `customerId`, `createdAt` DESC
)
WITH {"defer_build": true};

CREATE INDEX ix_orders_by_status_v2
ON `commerce`.`sales`.`orders`(
    `status`, `createdAt` DESC
)
WITH {"defer_build": true};

-- Trigger build when resource window permits.
BUILD INDEX ON `commerce`.`sales`.`orders`(
    `ix_orders_by_customer_v2`,
    `ix_orders_by_status_v2`
);
```

You do not always need `defer_build`. For a small index at a quiet time in a monitored pipeline, immediate default creation/build can be simpler. What matters is that **the pipeline knows to wait for index readiness before switching read paths**.

### 5.3. Build Trade-offs

Building an index consumes CPU, memory, I/O, and Index Service resources. On large collections, duration and impact depend on:

- Actual document count, number of indexed fields/expressions, and entry size.
- Insert/update/delete rate during the build.
- Number of concurrent builds and Index Service distribution.
- Available resources, topology, and replicas/partitioning if configured and supported.
- Concurrent Query Service/KV workload.

There is no fixed build time valid for every cluster. **Measure and monitor state**, rather than treating "sleep 30 seconds" as a guarantee.

## 6. Waiting for Readiness by State, Not by Guessing Time

### 6.1. Reading the Target Index State

```sql
SELECT name, state, index_key, condition,
       bucket_id, scope_id, keyspace_id
FROM system:indexes
WHERE bucket_id = "commerce"
  AND scope_id = "sales"
  AND keyspace_id = "orders"
  AND name = "ix_orders_tenant_status_created_v2";
```

Possible states depending on version/deployment include:

| Example State | Operational Interpretation |
| --- | --- |
| No row returned | DDL may not have run, wrong keyspace, creation error, or account cannot see metadata |
| `deferred` | Definition created with build deferred; trigger `BUILD INDEX` if planned |
| `building` or equivalent intermediate state | Build in progress; do not enable dependent features yet |
| `online` | Index can be considered by the Query Service; proceed to verify definition and `EXPLAIN` |
| Other error/invalid state | Check logs, permissions, configuration, resources, and version; do not assume self-recovery |

Exact state names vary across Couchbase versions. The rollout gate rule stays identical: **consider readiness met only when the catalog returns the exact index, exact keyspace, exact definition, and a usable state**.

### 6.2. Readiness Algorithm with a Deadline

A migration or deployment check script can use this algorithm:

```text
DEADLINE = configured timeout per deployment policy

1. Query system:indexes for target name + bucket/scope/collection.
2. If no row returned:
   - Distinguish DDL error, wrong keyspace, permissions, and metadata not yet visible.
   - Retry with limit if the error is classified as transient.
3. If row returned:
   - Match index_key order, condition, and index name.
   - If definition differs from expected: STOP, report drift.
   - If state = online: PASS readiness.
   - If state = deferred: run BUILD only when orchestration expects it.
   - If building: wait with bounded polling interval.
   - If other state/error: investigate, do not auto-report PASS.
4. If DEADLINE exceeded: FAIL deployment step, DO NOT enable new endpoint.
5. After PASS: run EXPLAIN, then test correctness and performance.
```

Never use an infinite loop, and never retry every error indefinitely. Permission errors or unexpected index keys will **not** fix themselves by waiting longer. Checks can poll with reasonable intervals/backoff, yet need a deadline and clear error messages for operators.

### 6.3. Right State Is Not Enough: Verify the Definition

Verify at a minimum:

- Bucket: `commerce`; scope: `sales`; collection: `orders`.
- Index name: `ix_orders_tenant_status_created_v2`.
- `index_key`: `tenantId`, `status`, `createdAt DESC` in that exact order, not swapped.
- `condition`: no unexpected predicate, unless the migration intentionally creates a partial index.
- `state`: eligible for use, typically `online`.

If an existing index has the same name yet puts `status` before `tenantId`, a check inspecting only `name` and `online` will miss structural drift. If the index is a partial index `WHERE status = "OPEN"` while the endpoint queries all statuses, it lacks the data required by the query.

## 7. After `online`, Verify `EXPLAIN` on Actual SQL++

### 7.1. Expected Plan

For the new endpoint:

```sql
EXPLAIN
SELECT META(o).id AS orderId, o.tenantId,
       o.status, o.createdAt, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

Indicators to inspect:

| Operator or Property | Question |
| --- | --- |
| `IndexScan`/`IndexScan3` | Which index is actually chosen, and on which keyspace? |
| `spans` | Does it restrict the scan range by `tenantId` and `status`? |
| `Fetch` | Does the query have to fetch original JSON for `total` or other conditions? |
| `Filter` | Which predicates still run after the scan? |
| `Order` | Is `createdAt DESC` satisfied by index order, or must it still sort? |
| `covers` / `filter_covers` | Does the index contain enough data for projection and predicates? |
| `Limit` | Where is the 20-row limit enforced efficiently? |

An `online` index missing from `EXPLAIN` may be due to query mismatch, the optimizer picking a lower-cost access path, mismatched entity conditions, or another index already serving better. That is **not necessarily** a build failure.

### 7.2. Examine `Fetch` and Covering Indexes Separately

`(tenantId,status,createdAt DESC)` supports filtering and sorting but does not contain `total`. A query returning `total` may need `Fetch`:

```sql
CREATE INDEX ix_orders_list_cover_v2
ON `commerce`.`sales`.`orders`(
    `tenantId`,
    `status`,
    `createdAt` DESC,
    `total`
);
```

This index can cover a small list projection, at the cost of larger footprint and maintenance overhead. Skipping `Fetch` does not always outweigh write costs. Measure latency and Index Service load with real queries before keeping both a covering index and a short index.

### 7.3. Test Across Representative Parameter Values

Do not run `EXPLAIN` only with `TENANT-A` if it is a tiny tenant. Test large/small tenants and common/rare statuses because data distribution affects scanned entry counts and cost.

If the application uses a prepared query with `status = $status`, do not assume a partial index `WHERE status = "PAID"` will always be chosen. The Query Service may not be able to prove the parameter is always `PAID` at plan time. Verify the exact SQL++ and prepared statement behavior on **your running Couchbase version**.

## 8. Connecting to Spring Data Couchbase

### 8.1. Entity Mapping and Namespace

Illustrative entity:

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@TypeAlias("salesOrder")
@Scope("sales")
@Collection("orders")
public class SalesOrder {
    @Id
    private String id;
    private String tenantId;
    private String customerId;
    private String status;
    private Instant createdAt;
    private long total;
    private String currency;
    private boolean deleted;

    // Constructors, getters and setters omitted.
}
```

In this example configuration, bucket `commerce` is specified by the application; `@Scope` and `@Collection` define entity placement in the supported mapping model. Never assume a repository reads `commerce.sales.orders` without verifying runtime bucket and operations mapping.

### 8.2. Derived Repository Queries

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface SalesOrderRepository
        extends CouchbaseRepository<SalesOrder, String> {

    List<SalesOrder> findByTenantIdAndStatusOrderByCreatedAtDesc(
        String tenantId, String status
    );
}
```

Property-based finder methods can be translated into SQL++ by Spring Data. The actual statement may add a discriminator filter like `_class` and select all fields needed to map **the full entity**. Therefore, `EXPLAIN` on a Workbench `SELECT` returning only IDs **cannot replace** checking the plan of a repository method returning full `SalesOrder` objects.

If the new endpoint depends on index `v2`, code deployment must wait until `v2` is ready and tested with the real repository query. "Application started cleanly" alone does not guarantee first requests will use the new index.

### 8.3. `@Query` and Parameters

```java
import java.util.List;
import org.springframework.data.couchbase.repository.Query;

public interface SalesOrderRepository
        extends CouchbaseRepository<SalesOrder, String> {

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
           "AND tenantId = $1 AND status = $2 " +
           "ORDER BY createdAt DESC LIMIT 20")
    List<SalesOrder> findLatestByTenantAndStatus(
        String tenantId, String status
    );
}
```

`#{#n1ql.selectEntity}` and `#{#n1ql.filter}` support entity mapping, including metadata/type filtering in supported models. They do not guarantee an index exists or is `online`. `$1` and `$2` are positional parameters, avoiding concatenating user values into SQL++.

During canary rollouts, capture the SQL++ generated by your application via version-appropriate logging/observation. Compare both projection and predicates with `EXPLAIN`; do not check method names alone.

### 8.4. `CouchbaseTemplate` and Reactive APIs

`CouchbaseTemplate` can build flexible queries or map projections. When it sends SQL++ to the Query Service, index readiness requirements are identical to repositories. Dynamically constructed queries require special attention to JSON fields, `ORDER BY`, query context, and tenant conditions.

`ReactiveCouchbaseRepository` or reactive template/SDK APIs help coordinate asynchronous I/O, yet do not eliminate the Query Service waiting on an unbuilt index or scanning excessive entries. In high-concurrency reactive systems, an index readiness mistake during rollout can trigger widespread simultaneous timeouts. Place a **readiness gate in the deployment process** instead of relying on increased per-request retries.

### 8.5. Automatic Index Creation Does Not Replace Production Migrations

In supported Spring Data Couchbase versions, entities have `@QueryIndexed`, `@CompositeQueryIndex`, and `autoIndexCreation()`. Auto-creation is disabled by default in typical configuration models; it is useful for local/test.

In production, consider **disabling auto-create at runtime** and executing DDL via a dedicated deployment pipeline/account. Otherwise, multiple Spring Boot replicas starting simultaneously can issue duplicate index creation requests and introduce build load right while taking live traffic. Never grant index management rights to every service instance just to perform a task belonging to release management.

## 9. Zero-Downtime Rollout Strategy: expand → verify → switch → observe → contract

Suppose `ix_orders_tenant_v1` still serves the old endpoint and a new query needs `ix_orders_tenant_status_created_v2`.

### 9.1. Expand — Create v2 in Parallel, Do Not Drop v1

First deploy `v2` DDL; you can use `defer_build` to schedule build timing. Keep `v1` intact. Desired state:

```text
Old endpoint query ------> v1 is online
New index v2 ------------> created / deferred / building
New endpoint ------------> not yet enabled
```

This preserves the old access path while the new index builds. **Never modify old DDL destructively** while running code still relies on it.

### 9.2. Verify — Wait for Online, Check Plan and Results

The readiness gate must verify:

1. `v2` exists on **the exact `commerce.sales.orders`**.
2. `index_key`/`condition` match the migration.
3. State is eligible to serve queries (`online` per catalog).
4. `EXPLAIN` on actual SQL++ picks an acceptable access path.
5. Query results are accurate (tenant, status, pagination) and test metrics meet targets.

If any condition fails, **do not shift traffic**. An online index is not enough if real queries skip it or latency still breaches SLA.

### 9.3. Switch — Deploy or Enable the Feature Under Control

After verification:

- Deploy the new application version or enable a feature flag for a fraction of traffic.
- During canarying, monitor error/timeout rates and latency specifically for the affected endpoint.
- Check whether queries also switch collections or use a modified `@Query` during release.
- Keep fast code/feature-flag rollback independent of dropping indexes.

If the Query Service selects indexes automatically, do not assume the application "switched to v2" merely because `v2` exists. Re-verify `EXPLAIN` after query or statistics changes. `USE INDEX` hints are diagnostic tools for comparisons, not something to hardcode in production code without strong justification and an upgrade plan.

### 9.4. Observe — Measure After Serving Live Traffic

Monitor:

| Metric | Why It Matters |
| --- | --- |
| Latency p50/p95/p99 | Confirms endpoint improves under live load |
| Query timeouts and index errors | Detects unavailable indexes/queries or resource pressure |
| Index entries scanned / documents fetched | Confirms index reduces scans and `Fetch` as intended |
| `Order`/sort cost | Detects when the index cannot reuse sort order |
| Index Service CPU/memory/I/O | Ensures build and new index do not overload the cluster |
| KV write latency/throughput | Confirms index maintenance cost causes no write regressions |
| Scan consistency wait | Separates freshness wait time from scan time |

If the new index misses goals, roll back the **feature/query** to the old path. Dropping the new index is a separate decision after checking whether anything else depends on it.

### 9.5. Contract — Retire v1 Only When Definitely Unused

Only consider dropping `v1` when:

- Old application versions have been replaced or no longer depend on `v1`.
- Batch jobs, reports, and non-repository queries have also been audited.
- Plans/metrics no longer show essential usage of `v1`.
- Change approval and a recovery plan are in place if needed.

Example removal syntax, **never execute in production without approval**:

```sql
DROP INDEX `commerce`.`sales`.`orders`.`ix_orders_tenant_v1`;
```

Note that in some cases `v1` remains helpful for queries filtering only by tenant even though `v2` adds `status`. Replacing an index is never just "v2 has more keys": audit **the entire query set** before dropping.

## 10. Error, Timeout, and Rollback Management

### 10.1. DDL Fails Before Creating the Definition

Causes can include insufficient privileges, non-existent keyspace, duplicate index name, or version-incompatible syntax/options. The pipeline must log specific errors, halt dependent steps, and **block enabling the new application**.

Do not infinitely retry permission errors. Verify the deployment account holds index management privileges on the required scope; runtime accounts should carry only minimal permissions needed for reads/writes/queries.

### 10.2. Slow Build or Failure to Reach `online`

Distinguish a **build actively making progress** from a **stalled/resource-starved build**. Monitor state, cluster resources, and logs. If the deadline expires:

1. Mark the rollout step as failed.
2. Keep the new endpoint disabled or keep the old read path active.
3. Investigate Index Service load, topology, permissions, and data.
4. Retry building only after understanding real state and supported recovery steps.

Never enable a feature assuming "the index is probably almost done." If queries temporarily fall back to a primary index, load can get worse than delaying the rollout.

### 10.3. v2 Is Online Yet the Optimizer Skips It

Check in order:

- Is it targeting the right bucket/scope/collection?
- Does Spring Data SQL++ add `_class`, `deleted`, or other conditions?
- Does `WHERE` use the index's leading key?
- Does the query sort in matching key order and `ASC/DESC` direction?
- Do partial predicates, `MISSING`/`NULL` data, or dynamic parameters disqualify the index?
- Does the optimizer have another more efficient index?

Here, **waiting longer will not fix an index design flaw**. Fix the SQL++ or index choice based on evidence from `EXPLAIN` and metrics.

### 10.4. Code Rollback Does Not Mean Deleting v2

A safe rollback may just toggle off a feature or revert app code. Index `v2` can remain temporarily if its cost is acceptable; removing it should be a separate decision. Accidentally dropping an index serving batch jobs or another service turns a rollback into a second incident.

**Data lifecycle, code lifecycle, and index lifecycle must be coordinated without being conflated.**

## 11. Readiness, Scan Consistency, and Post-Update Correctness

### 11.1. Online Means Ready to Scan, Not Guaranteed Latest Data

Global Secondary Indexes update asynchronously from KV mutations. After a repository saves a new document:

```text
KV save(order) completes
    -> mutation is processed to update GSI
    -> SQL++ can see the mutation under matching consistency level
```

An `online` index may still temporarily omit a just-written mutation if the query uses a non-waiting scan consistency level. Thus, pre-deploy readiness checks and endpoint **read-after-write** guarantees are two distinct problems.

| SQL++ Scan Consistency | Consequence |
| --- | --- |
| `NOT_BOUNDED` | Does not require waiting for indexes to catch up with mutations before querying; lower wait time, though results can be temporarily stale |
| `REQUEST_PLUS` | Waits for indexes to catch up with relevant mutations at query time; fresher data, though latency can increase |

Choose scan consistency for business correctness—never use `REQUEST_PLUS` as a "workaround" for an unbuilt index. If the app only needs to read back one document with a known ID, KV `findById` is often more suitable than a SQL++ query.

### 11.2. TTL Changes the Indexed Document Set

TTL expires documents by policy; affected indexes must reflect document removals. When designing or migrating indexes on collections with short TTLs and heavy mutation rates, also measure update costs. Yet **TTL does not signal an index is online** and does not make builds finish immediately.

### 11.3. CAS and Transactions Are Independent Write Concerns

CAS detects document update conflicts. Transactions provide atomicity across operation scopes supported by Couchbase. Neither creates indexes automatically, nor is `CREATE INDEX` part of an application business transaction.

When updating `status` in a document, indexes keyed on `status` must update. If a service manages concurrency using CAS/transactions, SQL++ still needs suitable scan consistency to observe recent changes. Do not confuse write atomicity with **index freshness at query time**.

## 12. When Collection, Schema, or Application Changes Happen Together

Changing indexes can accompany JSON schema changes or moving where documents live. In such cases, apply *expand-and-contract* across **both data and queries**.

### 12.1. Field Renaming

Suppose the old version stored `createdAt` and the new version stores `created_at`. Index `v2` on `created_at` only serves queries using that field; legacy documents lacking the new field may not be indexed as expected.

The workflow should include:

1. Define the coexistence window for both schemas.
2. Write compatible application reads or perform controlled backfills.
3. Create indexes on the actual queried keys in each phase.
4. Reconcile old/new data, `NULL`/`MISSING`, and pagination output.
5. Remove old fields/indexes only after old reader versions are retired.

**Indexes do not migrate documents automatically.** Putting `@Field("created_at")` on a Java entity also does not rewrite previously stored data.

### 12.2. Scope or Collection Changes

An index on `commerce.sales.orders` does not serve `commerce.archive.orders`. When moving old orders to an archive collection, create indexes **at the destination** before switching read queries, then verify full data transfer and freshness. Creating an index on the source does not replace DDL at the destination.

### 12.3. Two Application Versions Running Concurrently

During rolling deployments, old and new code may run simultaneously. `v2` must support new SQL++, while `v1` must not be dropped if old code still relies on it. Dependency audits must cover repository queries, template queries, background jobs, reports, and external SQL++ scripts.

## 13. Production Index Release Checklist

| Gate | Verify Before Proceeding |
| --- | --- |
| **Design** | Owner assigned, dependent query list documented, SLA criteria and key order sound |
| **Keyspace** | Bucket/scope/collection and query context verified |
| **DDL** | No index name collisions; expressions, predicates, and options match Couchbase version |
| **Permissions** | Pipeline holds index management privileges; runtime holds no excess DDL rights |
| **Resources** | Build window, Index Service capacity, and write/query impact evaluated |
| **Readiness** | Index present, definition exact, `state` usable such as `online` |
| **Plan** | `EXPLAIN` on real SQL++ shows acceptable `IndexScan`/`spans`/`Fetch`/`Order` |
| **Correctness** | Results pass for large/small tenants, `NULL`/`MISSING`, sort/page, and consistency |
| **Performance** | Query Profile, p95/p99, scan/fetch, and write load meet thresholds |
| **Cutover** | New endpoint enabled after readiness; canary/feature flag ready if needed |
| **Rollback** | Can disable new query without immediately deleting the index |
| **Cleanup** | Old index dropped only after confirming zero dependencies remain |

These items form a **control framework**, not a replacement for your organization's formal change process. Clusters with high availability requirements may add index replicas, capacity reserves, maintenance windows, and implementation-specific alerting.

## 14. Common Mistakes

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `CREATE INDEX` finished yet new query is unstable | Index not `online` yet or plan is suboptimal | Check `system:indexes`, then `EXPLAIN` |
| Index stays `deferred` forever | Created with `defer_build` without running `BUILD INDEX` | Trigger build when resources allow |
| Online wait step hangs indefinitely | Polling lacks a deadline or hides build errors | Add timeout and classify errors |
| Index is `online` yet API stays slow | Query incurs heavy `Fetch`/`Order` or unselective scan | Use Query Profile and tune index/query |
| `v2` exists yet repository chooses `v1` | Query differs from expectations; optimizer chooses by cost | Inspect real SQL++ and `EXPLAIN`; do not force hints hastily |
| Workbench query has a good plan, production does not | Workbench uses different projection/literals, missing `_class` filter | Compare actual SQL++ and parameters |
| Queries fail right after enabling new feature | Readiness gate checked DDL existence only, not state/plan | Block cutover until all criteria pass |
| Index build spikes cluster load | Missing capacity plan or building many indexes simultaneously | Adjust build schedule and monitor Index Service |
| App rollback breaks old query path | Dropped `v1` too early | Keep `v1` through transition and rollback window |
| Index created in a different scope than repository | Wrong keyspace or query context | Verify full bucket/scope/collection |
| Order whose status just changed still appears in list | Asynchronous GSI updates, non-waiting consistency | Check `REQUEST_PLUS` requirement or KV lookup by ID |
| Adding index slows down writes | Every mutation maintains more indexes | Measure write load; retain only high-value indexes |

## 15. Practice Exercise: Rolling Out `v2` Without Disrupting `v1`

Goal: simulate adding an index for the list endpoint and practice controlling deployment order. **Run DDL only in an authorized lab environment**; never execute unapproved commands directly on production.

### Step 1 — Prepare Data and `v1`

Collection `commerce.sales.orders` has data across multiple tenants and statuses. Create the old index in the lab if not present:

```sql
CREATE INDEX ix_lab_orders_tenant_v1
ON `commerce`.`sales`.`orders`(
    `tenantId`
);
```

Run `EXPLAIN` for:

```sql
EXPLAIN
SELECT META(o).id AS id, o.createdAt, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A" AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

Record the selected index, `Fetch`, `Order`, and scanned entry count from profiling. This is your **baseline**—do not assume the query definitely uses `v1` if the lab already has other indexes.

### Step 2 — Create `v2` in Deferred Mode

```sql
CREATE INDEX ix_lab_orders_tenant_status_created_v2
ON `commerce`.`sales`.`orders`(
    `tenantId`, `status`, `createdAt` DESC
)
WITH {"defer_build": true};
```

Check:

```sql
SELECT name, state, index_key, condition
FROM system:indexes
WHERE bucket_id = "commerce"
  AND scope_id = "sales"
  AND keyspace_id = "orders"
  AND name IN [
      "ix_lab_orders_tenant_v1",
      "ix_lab_orders_tenant_status_created_v2"
  ];
```

Explain why **not to enable the new endpoint** before `v2` builds, and how to distinguish `v1` serving queries from `v2` having only a definition.

### Step 3 — Trigger Build and Wait with a Deadline

```sql
BUILD INDEX ON `commerce`.`sales`.`orders`(
    `ix_lab_orders_tenant_status_created_v2`
);
```

Write polling pseudocode following section 6: respect a deadline, stop on definition drift, and PASS only when keyspace/index match and `state = "online"`. On permission errors or a `deferred` index where the migration forgot the build command, **do not** retry indefinitely.

### Step 4 — Compare Plans and Metrics

Once `v2` is online, rerun `EXPLAIN` from step 1. Inspect `IndexScan`, `spans`, `Fetch`, `Order`, and `Limit`; then measure with Query Profile.

Do not assume `v2` always beats `v1`: check differences across large tenants, common statuses, and rare statuses. If the optimizer picks another index, record it and explain possible cost/plan reasons.

### Step 5 — Simulate Canary and Rollback

Simulate enabling the new endpoint for a fraction of requests. Define clear criteria (e.g., p95 stays below team threshold, no timeout increase, Index Service not overloaded). When criteria fail, **disable the new feature**, keeping `v1` so the old path keeps serving. Do not rush to `DROP INDEX` during testing.

### Step 6 — Evaluate Retiring `v1`

Check whether any API filtering only by tenant without status still runs; `v1` may still be useful. Audit other jobs and reports. Only when zero dependencies remain should you schedule deleting `v1` through a controlled process.

### Deployment Log Template

| Event | Evidence to Record |
| --- | --- |
| DDL v2 reviewed | Dependent queries, keyspace, index keys, options |
| CREATE succeeded | DDL output, timestamp, deployment account |
| Build started | Index name and pre/post command states |
| Readiness PASS | Catalog returns exact definition and `online` |
| EXPLAIN PASS | Plan showing index name, spans, Fetch, Order |
| Canary PASS | Latency/timeouts, Query Profile, Index Service load |
| Cutover completed | Code/feature flag version, approver |
| Cleanup v1 | Proof of zero dependencies and rollback plan |

Never enter PASS without real evidence. This template is for learners to collect their own results, **not a log from a live cluster**.

### Self-Check Questions

1. Why doesn't an accepted `CREATE INDEX` prove an index is ready?
2. How does `WITH {"defer_build": true}` differ from creating an index for immediate build?
3. When should you run `BUILD INDEX`, and why must waiting be time-bounded?
4. Should an `online` index whose `index_key` differs from the expected DDL be marked readiness PASS?
5. When `v2` is online yet `EXPLAIN` still picks `v1`, which causes should you investigate?
6. Why keep `v1` during rolling deployments and canaries?
7. What different kinds of evidence do `EXPLAIN` and Query Profile provide?
8. Why might a repository returning full entities still need `Fetch` even when `v2` filters well?
9. Right after an application writes data, why doesn't an online index guarantee `NOT_BOUNDED` SQL++ queries see the mutation immediately?
10. When rolling back code, why shouldn't you automatically drop `v2`? When should `v1` be retired?
11. If migrating data to another scope, which keyspace must readiness check for indexes?
12. Design three mandatory preconditions before enabling a new endpoint that queries exclusively via `v2`.

## 16. Conclusion

**Building an index is a process, not a single statement.** With Spring Data Couchbase, design indexes from the real SQL++ of repositories/`@Query`/`CouchbaseTemplate`; create them on the exact bucket/scope/collection; use `defer_build` and `BUILD INDEX` when orchestration demands it; monitor `system:indexes` with a deadline to confirm **exact definition and `online` state**; then verify `EXPLAIN` and runtime metrics before shifting traffic.

In production, **expand in parallel → verify → switch → observe → contract** is far safer than dropping old indexes before building new ones while the application serves traffic. Separating DDL privileges, Index Service capacity, rollback, TTL, CAS, transactions, and scan consistency into clear responsibilities keeps the **SPRING_DATA_COUCHBASE** module stable as data and traffic continue to grow.
