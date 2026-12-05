# Deploying Indexes Before Dependent Queries in Spring Data Couchbase

## 1. The Problem: New Code Is Live Before Its Index Is Ready

Suppose a training platform stores enrollments in Couchbase. The team adds a **“Recent Pending Enrollments”** screen and introduces a new Repository query:

```sql
SELECT META(e).id AS documentId,
       e.learnerId,
       e.courseCode,
       e.status,
       e.submittedAt
FROM `learning`.`training`.`enrollments` AS e
WHERE e.documentType = "enrollment"
  AND e.tenantId = $tenantId
  AND e.status = "PENDING"
ORDER BY e.submittedAt DESC
LIMIT 50;
```

In development, the query ran fine because a primary index existed for convenience. Production has no suitable index. Once the new application starts receiving traffic:

- The query may fail because no suitable access path/index exists.
- Or the planner selects a poorly selective index and performs costly scans/fetches/sorts.
- If the index was just created and is still building, queries cannot use it yet.
- A batch migration added new fields, yet indexes and queries were not deployed in the right order.
- Multiple application releases run side by side: the old release depends on the old index, while the new release needs the new index.

The right approach is not **“deploy code first, then run CREATE INDEX when errors appear.”** The order must be managed explicitly:

> **Design queries and indexes → create indexes first → wait until indexes are ready → run EXPLAIN and test on real data → deploy or enable dependent queries → monitor → drop old indexes only after dependencies are gone.**

This is the **index-first rollout** technique in system evolution and migration.

This lesson belongs to the **Evolution and Migration** chapter of the `SPRING_DATA_COUCHBASE` module. The module focuses on building Couchbase access layers with Spring Data document mapping, `CouchbaseRepository`, `CouchbaseTemplate`, SQL++, buckets/scopes/collections, indexes, TTL, CAS, transactions, and Reactive APIs.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish KV lookups from SQL++ queries in terms of index requirements.
2. Design secondary indexes from predicates, ordering, projections, and document types.
3. Explain primary/composite/partial/covering indexes, index key order, and redundant-index overhead.
4. Execute `CREATE INDEX`, deferred builds, and `BUILD INDEX` in a safe order.
5. Verify index metadata, `EXPLAIN` plans, and live-like data before enabling application features.
6. Build CI/CD deployment gates instead of relying on fixed sleep timers.
7. Coordinate schema changes, backfills, mixed-version queries, and indexes.
8. Design rollouts, rollbacks, legacy index cleanup, tests, and production observability.

## 2. Couchbase Has Multiple Access Paths: Only Some Need Query Indexes

A common misconception is that every Spring Data Couchbase operation requires a secondary index.

For example:

```java
CourseEnrollmentDocument found =
    repository.findById(documentId).orElseThrow();
```

With a known document ID, Repository/KV paths perform a **key-value lookup** within the bucket/scope/collection; no Global Secondary Index (GSI) is needed merely to GET that key.

However, queries searching across many enrollments by tenant, status, and timestamp require **SQL++** with a matching access path.

| Access path | Example | Index requirement |
| --- | --- | --- |
| KV GET by key | `collection.get("enrollment::acme::reg-17")` | No GSI required for key lookup |
| Repository `findById(id)` via KV mapping | Loading a doc by known ID | Does not depend on GSI the way SQL++ does |
| SDK KV replace/mutateIn by key | Updating a doc by known ID | No GSI required to locate key |
| Repository derived query | `findByTenantIdAndStatus(...)` | Usually translates to SQL++ and needs a proper index |
| Custom Repository `@Query` | Filtering, sorting, paging | Needs an appropriate index/query plan |
| `CouchbaseTemplate` query | Searching by fields/criteria | Verify the actual query and index |
| SDK `cluster.query(...)` | SQL++ SELECT/JOIN/UPDATE | Needs an access plan; secondary indexes are usually required |
| KV-only transactions by key | Reading/writing known keys | Distinct from query scans and does not require GSIs for every KV call |

**Never confuse “missing index” with “document does not exist.”** When a SQL++ query returns no rows, check keyspace, predicates, index availability, scan consistency, and type mapping before concluding the document was deleted.

### 2.1. Primary Indexes Are Not a Default Production Strategy

Couchbase supports primary indexes to provide a general access path across a keyspace. Primary indexes can be useful in local development or deliberate operational scenarios.

However, for serving:

```sql
WHERE tenantId = $tenantId
  AND status = "PENDING"
ORDER BY submittedAt DESC
LIMIT 50
```

relying on a primary index can scan large numbers of documents and cause expensive fetches, filters, and sorts. It also **masks missing secondary indexes** in test environments.

In production, design indexes for real access patterns, inspect query plans, and drop the habit of “creating a primary index so everything runs” on every collection.

### 2.2. Indexes Belong to Keyspaces, Not Just Java Entities

If documents live in:

```text
Bucket:     learning
Scope:      training
Collection: enrollments
```

then query indexes must target that exact keyspace. An identically named index on:

```text
learning._default._default
```

does nothing for queries against:

```text
learning.training.enrollments
```

since they are separate keyspaces.

Dev, staging, and production environments may differ in cluster topology, collections, DDL permissions, and Couchbase versions. An index marked online in staging **does not prove** production is ready.

## 3. Running Case Study: Querying Pending Enrollments

Suppose documents look like:

```json
{
  "_class": "enrollment",
  "documentType": "enrollment",
  "schemaVersion": 2,
  "tenantId": "acme",
  "enrollmentId": "reg-17",
  "learnerId": "learner-17",
  "courseCode": "java-101",
  "status": "PENDING",
  "submittedAt": "2026-11-25T03:30:00Z",
  "createdAt": "2026-11-25T03:29:57Z"
}
```

Each document has ID:

```text
enrollment::acme::reg-17
```

Screen requirements:

- Callers can view enrollments only for their authenticated tenant.
- Return only `status="PENDING"` records.
- Sort newest first, up to 50 records.
- Potentially switch to cursor-based pagination later.
- During schema rollout, some legacy documents still use `createdAt` instead of `submittedAt`.
- Other document types may coexist in the collection depending on data layout.

An example index for v2 queries:

```sql
CREATE INDEX ix_enroll_v2_tenant_status_submitted
ON `learning`.`training`.`enrollments`
    (tenantId, status, submittedAt DESC)
WHERE documentType = "enrollment"
  AND schemaVersion = 2;
```

This is a **composite partial secondary index**: ordered index keys filtered to documents matching a fixed predicate.

**Conditions for the index to serve the query:** the query must restrict itself to the matching v2 subset (or have a separate strategy for legacy data), and the planner must match the index based on actual expressions and filters. Creating the index alone is not enough—verify with `EXPLAIN`.

### 3.1. Query Matching the Index Scope

```sql
SELECT META(e).id AS documentId,
       e.learnerId,
       e.courseCode,
       e.status,
       e.submittedAt
FROM `learning`.`training`.`enrollments` AS e
WHERE e.documentType = "enrollment"
  AND e.schemaVersion = 2
  AND e.tenantId = $tenantId
  AND e.status = "PENDING"
ORDER BY e.submittedAt DESC
LIMIT 50;
```

If the application still needs to return v1 records, this query **intentionally excludes v1**. Never add `schemaVersion=2` to an “all enrollments” endpoint before completing backfills or transition steps.

### 3.2. Why Does the Query Need `documentType`?

If the index is partial:

```sql
WHERE documentType = "enrollment"
  AND schemaVersion = 2
```

but the query lacks an equivalent predicate allowing the planner to prove returned rows belong to the indexed subset, the planner may refuse to use that index.

In Spring Data Couchbase, Repository queries may also attach a **type filter** from the type mapper, such as `_class`. Framework-generated filters **do not automatically substitute** for a business predicate like `documentType`. Inspect the actual SQL++ and align indexes with the real predicates.

## 4. Start From Access Patterns, Not Entity Names

Before writing DDL, clarify:

- Which equality predicates are always present? `tenantId`, `status`?
- Which range filters exist? `submittedAt >= $from`?
- Which fields and directions (ASC/DESC) are sorted?
- Is there a `LIMIT`, pagination, or cursor?
- Are `DISTINCT`, `JOIN`, `UNNEST`, `GROUP BY`, or aggregates needed?
- Which fields are projected? Should the index cover them or let KV fetch bodies?
- Are there constant filters on `documentType`, `schemaVersion`, or `_class`?
- Is there tenant skew or hot tenants in data distribution?
- Are multiple app/data versions querying the collection simultaneously?
- Are write throughput and index maintenance overhead acceptable?

A query running fast across 30 sample documents does not prove the index structure works for 30 million multi-tenant documents.

### 4.1. Index Key Order Matters

Consider the predicate:

```sql
WHERE tenantId = $tenantId
  AND status = "PENDING"
ORDER BY submittedAt DESC
```

An index:

```sql
(tenantId, status, submittedAt DESC)
```

can narrow by both equality predicates and then scan in timestamp order. An index:

```sql
(submittedAt, tenantId, status)
```

has different access characteristics and should not be assumed optimal for the same query.

**Initial design guideline:** generally place selective equality keys first, followed by range/sort keys, yet confirm the final key order via `EXPLAIN` and real data characteristics. No single key order fits every workload.

### 4.2. One Composite Index Does Not Replace Every Other Index

An index `(tenantId, status, submittedAt)` serves queries filtering tenant + status. A query filtering only `WHERE status="PENDING"` across all tenants may not use it effectively due to the missing leading key.

Likewise, `WHERE tenantId=$tenantId ORDER BY courseCode` will not benefit in ordering from an index sorted by `submittedAt`.

Maintain a **query-to-index matrix** instead of creating one bloated index and claiming every query is covered.

## 5. Index Types Relevant to Safe Rollouts

| Type/Characteristic | Purpose | Rollout considerations |
| --- | --- | --- |
| Primary index | General access path | Do not rely on it as a sloppy production fallback |
| Secondary index | Lookup by field(s) | Must match query predicates |
| Composite index | Multiple ordered fields | Leading key, equality/range/sort alignment |
| Partial index | Indexes only a fixed `WHERE` subset | Queries must satisfy the index predicate |
| Covering index | Satisfies query without doc fetch per plan | Not every index covers; verify in `EXPLAIN` |
| Array index | Indexes array elements per supported syntax | Requires matching index expression and query semantics |
| Expression index | Indexes normalized/derived expressions | Query expression must match; test parser/plan |
| Replica/partitioned index | Availability and load distribution where supported | Account for resource costs and actual config |

Indexes are physical structures maintained whenever documents change. Each added index carries build cost, storage, Index Service resources, and write amplification. **Never create an index merely because a Repository method exists.**

### 5.1. Partial Indexes and Type Metadata

If Spring Data stores:

```json
{"_class":"enrollment","documentType":"enrollment"}
```

you might consider a partial index using the type mapper field:

```sql
CREATE INDEX ix_enroll_by_mapped_type
ON `learning`.`training`.`enrollments`
    (tenantId, status, submittedAt DESC)
WHERE _class = "enrollment";
```

Yet this relies on strict conditions:

1. Configuration actually uses `_class`.
2. `@TypeAlias` actually stores `"enrollment"`.
3. No legacy FQCN documents remain if the API needs to read them.
4. Repository queries actually emit the matching type filter.
5. Mapping context and index coverage have been tested.

A partial index filtered only on the new alias **cannot find legacy FQCN documents**. When changing `@TypeAlias`, keep compatible indexes and queries until migration completes.

### 5.2. Covering Is Not a Goal at Any Cost

When a query selects only a few fields, including them in the index can avoid document fetches. However, stuffing every field into an index to force covering bloats the index and slows down writes.

Prioritize correctness and access patterns first, then measure via `EXPLAIN`, latency, and Index Service metrics. Avoid wide indexes built purely on the intuition that “covering more fields is better.”

## 6. Standard Sequence: Expand Index → Verify → Deploy Query → Contract Index

This is the index-first version of **expand–migrate–contract**.

```mermaid
flowchart TD
    A["Analyze queries, data, and current indexes"] --> B["Create new index while old app runs"]
    B --> C{"Index built and online?"}
    C -->|No| D["Monitor state, resources, and errors"]
    D --> C
    C -->|Yes| E["EXPLAIN + test against realistic data"]
    E --> F{"Plan, results, and SLA pass?"}
    F -->|No| G["Adjust query/index while keeping feature off"]
    G --> E
    F -->|Yes| H["Deploy code / feature flag for new query"]
    H --> I["Canary and monitor latency, errors, plan"]
    I --> J{"Consumers still need old index?"}
    J -->|Yes| K["Keep both old + new indexes"]
    K --> I
    J -->|No| L["Drop old index in controlled step"]
```

This is a **deployment workflow**, not a database transaction. Creating indexes, building indexes, and deploying applications are independent steps requiring external orchestration and verification.

### 6.1. Why Must the Index Exist Before Code?

If new code runs before the index is online, failures strike right during rollout:

- No secondary index available.
- Index is still deferred or building.
- Index is online, yet its predicates do not match the query.
- Index sits on the wrong collection, alias, or keyspace.
- Index is online in cluster A while the new app connects to cluster B.
- Query picks an unintended index and suffers high P99 latency.

Creating the index first lets you catch and fix these issues **before exposing user traffic to the new query**.

### 6.2. An Online Index Does Not Guarantee the Feature Is Safe

`state = "online"` is a **necessary readiness condition**, not proof that the query is sound:

- The planner may ignore the index due to incompatible predicates.
- Queries may miss v1 data because of a v2-only partial index or filter.
- Index expressions/types may mismatch migrated fields.
- `ORDER BY` may trigger an expensive Sort operator.
- Queries may leak cross-tenant data if a `WHERE` filter is missing.
- Newly mutated data may not yet be visible under the chosen consistency level.

Therefore, deployment gates must check both **readiness** and **query correctness/performance**.

## 7. DDL: Creating Secondary Indexes on the Target Collection

Example composite index for v2 enrollments:

```sql
CREATE INDEX ix_enroll_v2_tenant_status_submitted
ON `learning`.`training`.`enrollments`
    (tenantId, status, submittedAt DESC)
WHERE documentType = "enrollment"
  AND schemaVersion = 2;
```

Execute this SQL++ using an account authorized to manage indexes on that keyspace. Runtime application accounts performing normal reads/writes should not hold broad DDL permissions.

Never auto-run `CREATE INDEX` on every request or from every application instance at startup. DDL belongs in a **versioned schema/index migration pipeline** with reviews and controlled execution.

### 7.1. Choosing Meaningful, Versioned Index Names

Example:

```text
ix_enroll_v2_tenant_status_submitted
```

The name documents:

- Domain/keyspace: enrollment.
- Schema/pattern scope: v2.
- Leading predicates: tenant, status.
- Sort/range key: submitted.

An index version in the **name** is distinct from the document's `schemaVersion`; it simply helps operators tell old and new indexes apart. You do not need to rename an index on every release if the plan and definition haven't changed.

### 7.2. Idempotency When Running DDL Migrations

Pipelines may retry or run across environments. Do not assume running the same `CREATE` twice always succeeds cleanly, nor assume matching names guarantee matching definitions.

Safe steps:

1. Check existing indexes by **name and keyspace**.
2. If present, compare index keys, `WHERE` predicates, state, and key options.
3. If absent, execute the approved `CREATE` DDL.
4. If the same name exists with a different definition, **fail and require reconciliation**—never automatically DROP and recreate in production.
5. If deferred/building, trigger build or wait per policy.
6. Record migration ID and outcome for auditable re-runs.

Syntax helpers like `IF NOT EXISTS` should be used only when supported by your version and **never replace verifying the actual definition**.

## 8. Deferred Build: Define First, Then Controlled `BUILD INDEX`

With multiple indexes or large collections, you can defer builds when supported by your Couchbase version:

```sql
CREATE INDEX ix_enroll_v2_tenant_status_submitted
ON `learning`.`training`.`enrollments`
    (tenantId, status, submittedAt DESC)
WHERE documentType = "enrollment"
  AND schemaVersion = 2
WITH {"defer_build": true};
```

After creating the definitions and choosing an appropriate resource window, start the build:

```sql
BUILD INDEX ON `learning`.`training`.`enrollments`
    (ix_enroll_v2_tenant_status_submitted);
```

Depending on version and configuration, `BUILD INDEX` can build multiple indexes in the same keyspace in one pass. Verify exact syntax and cluster limits.

**Deferring a build does not make an index usable for queries.** A deferred definition does not satisfy a deployment gate.

### 8.1. Why Separate Definition From Build?

- Coordinate building multiple indexes in one scan rather than triggering separate builds on each CREATE.
- Avoid resource spikes during peak traffic hours.
- Prepare DDL ahead of time and build within a maintenance/change window.
- Monitor Index Service progress and resource utilization closely.

Still, avoid kicking off too many heavy index builds simultaneously if CPU, RAM, disk, or network cannot sustain them. Check Index node capacity and SLAs first.

## 9. Verifying Index Readiness via Metadata

Couchbase exposes index metadata through system keyspaces, typically `system:indexes`.

Example:

```sql
SELECT i.name,
       i.state,
       i.keyspace_id,
       i.bucket_id,
       i.scope_id,
       i.index_key,
       i.condition
FROM system:indexes AS i
WHERE i.bucket_id = "learning"
  AND i.scope_id = "training"
  AND i.keyspace_id = "enrollments"
  AND i.name = "ix_enroll_v2_tenant_status_submitted";
```

Exact metadata field names and visibility can vary by Couchbase version and permissions; verify on your target cluster. What matters is **matching both the index definition and state**, not merely checking the name.

Once metadata reports **online**, the index is generally eligible for planner selection. Before that, it may show deferred, building, or other version-specific states.

### 9.1. A Readiness Gate Is Not `sleep 60 seconds`

Anti-pattern:

```text
CREATE INDEX
sleep 60
deploy application
```

Large indexes can take far longer than 60 seconds, or builds may stall on resource issues. A fixed sleep also wastes time when small indexes come online immediately.

Instead:

```text
CREATE/BUILD INDEX
    ↓
Poll index status per policy with a deadline
    ↓
If online + definition matches → EXPLAIN + test query
    ↓
If timeout/error → fail deployment gate; keep new query off
```

Never poll forever. Enforce an overall deadline, log states and failure conditions, and if the Query Service or metadata is unreachable, treat status as **unverified**, never as ready.

### 9.2. Readiness Is Per Environment and Per Cluster

An index online in staging says nothing about production. If production spans multiple clusters or staggered rollouts, run the gate against each cluster that the new binary will connect to.

When DNS or load balancers front multiple clusters, verify the gate and the application point at the exact same cluster and keyspace; never trust identical index names alone.

## 10. EXPLAIN: Verify Whether the Planner Picks the Index

Once the index is online, run:

```sql
EXPLAIN
SELECT META(e).id AS documentId,
       e.learnerId,
       e.courseCode,
       e.status,
       e.submittedAt
FROM `learning`.`training`.`enrollments` AS e
WHERE e.documentType = "enrollment"
  AND e.schemaVersion = 2
  AND e.tenantId = $tenantId
  AND e.status = "PENDING"
ORDER BY e.submittedAt DESC
LIMIT 50;
```

`EXPLAIN` outputs the query plan; exact structure and operator names vary by Couchbase version. Inspect:

- Does the selected index match the expected name and keyspace?
- Does the access path use an index scan rather than a primary scan?
- Does the query fetch excessive documents prior to filtering/sorting?
- Are tenant, status, type, and schema predicates pushed down properly?
- Is there an expensive Sort operator even though the query only wants the top page?
- Is the index covering as expected, or are KV fetches needed?
- Is `LIMIT` pushed down into the plan as intended?
- Are cost/cardinality estimates wildly skewed compared to real data?

**Never assert a brittle hardcoded JSON plan shape across every release.** Use flexible invariant checks plus manual review across optimizer/version upgrades, paired with actual latency and row counts.

### 10.1. Index Hints Only With Good Reason

SQL++ supports index hints under certain versions and syntaxes, yet avoid sprinkling `USE INDEX` onto every query to “force” speed. Hints tightly couple queries to index names that later rollouts may want to drop.

Focus on accurate predicates, indexes, statistics, and plan verification. If a hint is genuinely required to correct planner selection, record that **hint dependency** in the consumer list before ever dropping the index.

### 10.2. Run Real Queries on Representative Datasets

A clean `EXPLAIN` alone does not prove P99 latency:

- Test both large tenants and small tenants.
- Test tenants with many PENDING enrollments and very few PENDING enrollments.
- Test interleaved v1 and v2 documents.
- Test documents missing `submittedAt` or holding mistyped fields per policy.
- Test `LIMIT`, pagination, and sorting.
- Test realistic concurrency and mutations happening mid-query.
- Test with production-style parameters, RBAC, scopes, and mappings.

A query passing on 10 fixtures proves nothing about real query behavior over 10 million documents.

## 11. Spring Data Couchbase: Inspect the Actual Emitted Query

A Repository:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface EnrollmentRepository
        extends CouchbaseRepository<EnrollmentDocument, String> {

    List<EnrollmentDocument> findByTenantIdAndStatus(
        String tenantId, String status);
}
```

generates a SQL++ query including framework-added predicates, sorting, and type-metadata filters. Knowing only the **method name** is not enough to design an optimal index.

Check:

1. Mapping of `EnrollmentDocument`, especially `@TypeAlias`/type keys.
2. Actual JSON field names (camelCase vs. custom field names).
3. Type predicates/filters injected by the framework.
4. Whether derived queries include sorting or pagination.
5. Whether the tenant predicate is always included.
6. The exact generated SQL++ and its plan on the target cluster.

### 11.1. Sample Entity and Type Metadata

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
@TypeAlias("enrollment")
public class EnrollmentDocument {

    @Id
    private String id;

    @Version
    private Long casVersion;

    private Integer schemaVersion;
    private String documentType;
    private String tenantId;
    private String enrollmentId;
    private String learnerId;
    private String courseCode;
    private String status;
    private Instant submittedAt;
    private Instant createdAt;

    protected EnrollmentDocument() {}

    public EnrollmentDocument(
            String id, String tenantId, String enrollmentId,
            String learnerId, String courseCode,
            Instant submittedAt) {
        this.id = id;
        this.tenantId = tenantId;
        this.enrollmentId = enrollmentId;
        this.learnerId = learnerId;
        this.courseCode = courseCode;
        this.schemaVersion = 2;
        this.documentType = "enrollment";
        this.status = "PENDING";
        this.submittedAt = submittedAt;
        this.createdAt = submittedAt;
    }

    public String getId() { return id; }
    public Long getCasVersion() { return casVersion; }
    public String getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public Instant getSubmittedAt() { return submittedAt; }
}
```

Here:

- `@TypeAlias("enrollment")` drives type mapping where supported.
- `_class="enrollment"` may appear in stored JSON depending on converter configuration.
- `schemaVersion=2` is a business data contract, **distinct from CAS**.
- `@Version` maps CAS for stale-write protection, **not an index version**.
- Indexes are created separately on the collection via SQL++, never automatically created merely because a class carries `@Document`.

### 11.2. Expressing Queries With Custom `@Query`

A custom query can use Spring Data Couchbase expressions for entity selection and type filtering:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;

public interface EnrollmentRepository
        extends CouchbaseRepository<EnrollmentDocument, String> {

    @Query(
        "#{#n1ql.selectEntity} " +
        "WHERE #{#n1ql.filter} " +
        "AND documentType = 'enrollment' " +
        "AND schemaVersion = 2 " +
        "AND tenantId = $1 " +
        "AND status = 'PENDING' " +
        "ORDER BY submittedAt DESC LIMIT 50")
    List<EnrollmentDocument> findRecentPendingV2(
        String tenantId);
}
```

This is a **directional example**: verify SpEL expressions, SQL++ projections, parameter binding, keyspace/type-filter aliases, and field mappings against your actual Spring Data Couchbase version. Never treat this snippet as a guarantee of a fixed generated query shape.

If the query includes `#{#n1ql.filter}` requiring `_class`, while the partial index only filters `documentType="enrollment"` and `schemaVersion=2`, the planner still has to evaluate the type condition. You may need to align the index with the real query—yet never strip type or tenant filters merely to match an index.

### 11.3. When to Use DTO Projections

For list screens, you can project a DTO containing:

```text
enrollmentId, learnerId, courseCode, status, submittedAt
```

instead of loading the full entity. This shrinks payloads and enables covering indexes, yet:

- A DTO projection **must never** be treated as a full persistence snapshot.
- Never `repository.save` an entity reconstructed from a projection lacking CAS and unknown fields.
- To update, fetch by ID + CAS via KV GET or use an appropriate mutation API.
- When queries return full entities, verify ID and CAS metadata populate accurately.

### 11.4. Repository Pagination Is Not Exempt From Indexes

An API like:

```java
Page<EnrollmentDocument> findByTenantIdAndStatus(
    String tenantId, String status, Pageable pageable);
```

can issue both a data query and a count query depending on configuration and return type. **Inspect both the data query and the count query**, not just `EXPLAIN` on a single hand-written SELECT.

If the UI does not need a total count, consider `Slice` or cursor-based paging to avoid expensive full counts. Measure the index and scan plan for the count query too.

## 12. `CouchbaseTemplate` and SDK SQL++: They Do Not Automatically Inherit Repository Indexes

A job using `CouchbaseTemplate` or the SDK:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

public final class EnrollmentSearch {
    private final Cluster cluster;

    public EnrollmentSearch(Cluster cluster) {
        this.cluster = cluster;
    }

    public java.util.List<JsonObject> findRecentPending(
            String trustedTenantId) {
        String statement = """
            SELECT META(e).id AS documentId,
                   e.learnerId,
                   e.courseCode,
                   e.status,
                   e.submittedAt
            FROM `learning`.`training`.`enrollments` AS e
            WHERE e.documentType = "enrollment"
              AND e.schemaVersion = 2
              AND e.tenantId = $tenantId
              AND e.status = "PENDING"
            ORDER BY e.submittedAt DESC
            LIMIT 50
            """;

        return cluster.query(
            statement,
            queryOptions()
                .parameters(JsonObject.create()
                    .put("tenantId", trustedTenantId)))
            .rowsAsObject();
    }
}
```

This snippet assumes Java 17+ for text blocks, a compatible Couchbase Java SDK, and an injected `Cluster`; tenant authorization must be checked before calling the service.

Design indexes from the **actual SQL++ executed by each access path**—never assume an index built for a Repository automatically serves custom queries, Template fluent APIs, or standalone SQL++ jobs.

### 12.1. Parameters and Keyspace Names

For:

```sql
WHERE e.tenantId = $tenantId
```

bind `$tenantId` as a query parameter sourced from the authorized identity/tenant—never concatenate raw inputs into SQL++.

Bucket, scope, and collection names are identifiers, not scalar parameters. If performing multi-tenant routing by keyspace, resolve names strictly from controlled configuration/allowlists; never let user input choose collection or index names.

### 12.2. Spring Data Should Not Auto-Create Indexes at Production Startup

An application running 20 replicas must not race to create indexes in `@PostConstruct` or shared startup hooks:

- Concurrent DDL races across replicas.
- Forces granting broad Query Manage Index permissions to runtime app accounts.
- Startup readiness gets blocked by long index builds.
- Indexes get created or altered outside change-approval workflows.
- Hard to trace which instance altered cluster schema/indexes.

Manage DDL via an independent **database migration/deployment pipeline** using scoped credentials, audit logging, and pre-rollout gates.

## 13. v1/v2 Data Evolution: A New Index Does Not Alter Old Fields

Suppose v1 has:

```json
{
  "schemaVersion": 1,
  "documentType": "enrollment",
  "tenantId": "acme",
  "status": "PENDING",
  "createdAt": "2026-11-24T08:00:00Z"
}
```

while v2 moves to:

```json
{
  "schemaVersion": 2,
  "documentType": "enrollment",
  "tenantId": "acme",
  "status": "PENDING",
  "submittedAt": "2026-11-24T08:00:00Z"
}
```

Creating:

```sql
CREATE INDEX ix_enroll_v2_tenant_status_submitted
ON `learning`.`training`.`enrollments`
    (tenantId, status, submittedAt DESC)
WHERE documentType = "enrollment"
  AND schemaVersion = 2;
```

**does not add `submittedAt` to v1 documents**. Nor does a v2-only query automatically read v1.

### 13.1. Safe Sequence When Renaming a Field

A safe roadmap:

1. Identify which old index app v1 currently uses to query `createdAt`.
2. **Keep the old index** so app v1 continues operating.
3. Create the new index for v2 queries; build and verify it online.
4. Deploy compatible readers/queries capable of serving v1/v2 per contract.
5. Switch writers to v2 behind a feature flag once consumers are compatible.
6. Backfill v1 → v2 with CAS and TTL policies if business rules require it.
7. Once v2 coverage is sufficient and the new index is ready, enable v2-only queries.
8. Keep both old and new indexes during the rollback window.
9. Drop the old index only once no queries or readers still rely on the old field.

There are **two coordinated tracks**: data and indexes. Creating new indexes before new queries is necessary, yet insufficient to make a v2-only reader work on v1 bodies.

### 13.2. When Readers Still Need Both v1 and v2

Design either two query branches backed by separate indexes or a verified expression index:

- Branch v1 filters `schemaVersion=1` and sorts by `createdAt`.
- Branch v2 filters `schemaVersion=2` and sorts by `submittedAt`.
- Application logic merges them under an agreed timestamp/pagination definition when both must appear together.
- Or use a SQL++ compatibility expression paired with a matching expression index after plan verification.

Never assume an index on `submittedAt` alone returns v1 documents still carrying `createdAt`.

### 13.3. Expression Indexes Are Not Migrations

Example read-time timestamp normalization:

```sql
SELECT META(e).id AS documentId,
       IFMISSINGORNULL(e.submittedAt, e.createdAt)
           AS effectiveSubmittedAt
FROM `learning`.`training`.`enrollments` AS e
WHERE e.documentType = "enrollment"
  AND e.tenantId = $tenantId;
```

The expression provides a read view; it **does not rewrite JSON** and does not prove every legacy document has a valid `createdAt`.

To index an expression, both the index and the query must use compatible expressions so the planner actually picks the index. Never create an expression index blindly just because `IFMISSINGORNULL` appears in SELECT; measure performance and correctness first.

### 13.4. Both `schemaVersion` and Type Aliases Affect Partial Indexes

An index with:

```sql
WHERE _class = "enrollment" AND schemaVersion = 2
```

excludes:

- Documents with `schemaVersion=1`.
- Documents missing `schemaVersion`.
- Documents still storing a legacy FQCN in `_class`.
- Documents with a different business type.

That exclusion may be **intentional** for a v2-only endpoint, yet becomes a **missing-data bug** if the endpoint promises to return every enrollment.

Before creating any partial index, explicitly document which document set is indexed vs. which set the API must return.

## 14. Data Migration vs. Index Build: Which Goes First?

It depends on the migration type:

**Case A — adding a v2 query before migrating data fields:** create and build the v2 index before enabling the new query. If v2 writers aren't active yet, the index may start empty; still verify its structure and run staging fixtures/tests.

**Case B — backfilling millions of v1 → v2 documents:** the new index may be built before or after part of the data backfill depending on index maintenance overhead and online query needs. Either way, **never enable dependent queries until the index is online and the data satisfies the contract**.

**Case C — changing a hot queried field:** retain the old index while old writers/readers remain active. Maintain dual indexes temporarily to preserve availability.

Balance the resource cost of building indexes over large datasets, backfill write amplification, and cutover timing.

### 14.1. Multi-Stage Order to Prevent Data Loss

```mermaid
flowchart TD
    A["Build old + new query tests and inventory v1/v2 schemas"] --> B["Create new index without impacting live traffic"]
    B --> C["Build + verify index online"]
    C --> D["Deploy bridge readers able to read old + new"]
    D --> E["Switch CAS-safe writers to new schema"]
    E --> F["Backfill legacy with checkpoints and reconciliation"]
    F --> G{"Does new query have full data and sound plan?"}
    G -->|No| H["Keep feature off; continue migrating/tuning"]
    H --> F
    G -->|Yes| I["Canary new query"]
    I --> J["Monitor and expand traffic"]
    J --> K["Contract only after rollback window"]
```

## 15. An Online Index Differs From Query Consistency

Even after an index is online, you may still need to specify **scan consistency** for SQL++ queries reading immediately after mutations.

Example:

```text
T0 SDK KV INSERT enrollment K
T1 Client immediately calls SQL++ findByTenantAndStatus
T2 Secondary index may not reflect that mutation yet under default consistency
```

An online index means the index can serve scans; it **does not guarantee every read-after-write sees recent mutations immediately** under every query option.

### 15.1. Distinct Axes

| Axis | Question | Tool/Decision |
| --- | --- | --- |
| Index existence | Does a matching index exist? | DDL/catalog |
| Build readiness | Is the index online? | `system:indexes`/state |
| Query plan | Does the planner pick a good index? | `EXPLAIN` and profiling |
| Mutation visibility | Does the query see the latest write? | Scan consistency / `MutationState` where supported |
| Document concurrency | Could a write overwrite stale data? | CAS/`@Version` |
| Multi-document atomicity | Do multiple documents commit together? | Transactions/workflows |
| Availability | Do Index nodes/cluster meet SLA? | Replication/monitoring/capacity |

Never confuse `REQUEST_PLUS` with “create index if missing” or “lock documents.” Query consistency does not replace CAS or transactions.

### 15.2. `QueryScanConsistency` Example in the Java SDK

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryScanConsistency;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

var result = cluster.query(
    sql,
    queryOptions()
        .parameters(JsonObject.create()
            .put("tenantId", authorizedTenantId))
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS));
```

This snippet assumes `cluster`, `sql`, and `authorizedTenantId` exist in the service. `REQUEST_PLUS` makes queries wait for index catch-up and **increases latency**; it is not the right default for every read-heavy endpoint. When you need read-your-own-write via mutation state, check the consistency API for your SDK version.

Base consistency choices on API contracts: dashboards tolerate eventual visibility, whereas an immediate post-registration verification step may need a KV lookup by key or stronger scan consistency.

## 16. CI/CD: Designing a Verifiable “Index Readiness Gate”

To avoid manual steps, deployment pipelines need explicit stages:

```text
[1] Validate migration definition
          ↓
[2] Apply index DDL on target cluster
          ↓
[3] Wait for target index online, verify definition
          ↓
[4] EXPLAIN new query with representative parameters
          ↓
[5] Run correctness/smoke tests
          ↓
[6] Deploy application binaries (feature still OFF)
          ↓
[7] Canary-enable new query on small traffic slice
          ↓
[8] Monitor + promote or roll back feature
          ↓
[9] Later: drop old index after dependency audit
```

### 16.1. Gate Signals to Check

The gate passes ONLY when:

- Target cluster, keyspace, and credentials match.
- Index exists with the exact name **and expected definition**.
- State is online, neither deferred nor building.
- `EXPLAIN` produces a valid index-scan plan with no unexpected primary scan.
- Smoke queries return expected data with no permission or type-mapping errors.
- Latency metrics fall within test budgets.
- v1/v2 data satisfies the semantics of the endpoint being enabled.
- No blocking Index Service or DDL errors exist.

If any check is unknown, **fail closed**: never mark readiness as PASS by default.

### 16.2. Deployment Gate Pseudocode

```text
function indexReady(targetCluster, expectedDefinition, querySpec):
    requireAuthorizedConnection(targetCluster)
    catalog = readSystemIndexes(targetCluster)
    index = findByNameAndKeyspace(catalog, expectedDefinition)

    if index is absent:
        return NOT_READY("missing")

    if index.keys/predicate/options != expectedDefinition:
        return NOT_READY("definition mismatch")

    if index.state != "online":
        return NOT_READY("building/deferred/failed")

    plan = explain(querySpec.withRepresentativeParams)
    if plan has unexpected full scan or wrong keyspace:
        return NOT_READY("query plan mismatch")

    probe = executeSafeReadOnlySmokeQuery(querySpec)
    if probe has wrong count/tenant/data/latency:
        return NOT_READY("read correctness/performance")

    return READY
```

This is **pseudocode**, not a runnable script. DDL comparators must normalize expressions according to the metadata engine rather than doing naive string equality that breaks on whitespace or equivalent expression ordering.

### 16.3. Prevent Two Pipelines From Mutating Indexes Concurrently

Two concurrent releases can:

- Both `CREATE` the same index name with differing definitions.
- Have one pipeline `DROP` an index the other relies on.
- Trigger deferred builds exceeding cluster capacity.

Version indexes per environment, serialize/lock at the **orchestrator**, and review dependencies rather than running DDL inside application replicas.

### 16.4. Gate Controls Feature Activation

You can deploy the new binary while keeping **the index-dependent feature flag disabled**. Turn the feature on only after the gate and smoke tests pass.

If the feature toggle does not cover every consumer (batch jobs, event-driven readers, scheduled tasks), inventory and gate each consumer individually—not just a UI switch.

## 17. Canary Rollout and Post-Activation Monitoring

An index that works in tests can behave differently under production load.

Sequence:

1. Canary a small, safely selected subset of requests or tenants.
2. Watch error rates, P95/P99 latency, CPU/Index node load, and query timeouts.
3. Compare row counts and domain invariants against the legacy path where possible.
4. Ramp traffic gradually within error budgets.
5. Monitor index lag, scan throughput, memory, and slow queries.
6. On regression, disable the feature or route back to the old query whose index remains intact.

### 17.1. Key Metrics

- `query_duration_p50/p95/p99` by query fingerprint.
- `query_error_rate` and “no index available” error counts.
- `index_state` and transitions to offline/building.
- `index_scan_rate`, rows scanned vs. rows returned.
- `index_service_cpu/memory/disk`, mutation backlog, and latency.
- Index build durations and failed builds.
- Query plan changes following deployments, upgrades, or stats updates.
- Repository/Template/SDK query timeouts and retries.
- Queries falling back to unintended primary scans.
- v1 records excluded by new queries relative to contract.
- Tenant isolation check failures / authorization errors.
- Mutation throughput and write latency impact after adding indexes.

An index staying online for the first minute does not guarantee survival through peak hours.

## 18. Rollback: Disable the Query First, Keep the New Index for Now

When an enabled query hits trouble:

**Application/feature rollback:** route traffic back to the old query path; the old index must still exist.

**Index rollback:** usually **do not immediately DROP** the new index just because the feature rolled back. New indexes consume resources, yet dropping immediately makes fixing and re-rolling out harder and risks breaking another consumer already relying on it.

Preferred order:

1. Turn off the new query feature/route.
2. Check whether any other consumer relies on the new index.
3. Keep the old index so rollback binaries stay operational.
4. Fix the query or index definition in the next migration version if needed.
5. Once zero dependencies remain and the rollback window closes, drop broken new indexes or unused old indexes through change control.

### 18.1. Never Drop Old Indexes Immediately After Deploying New Code

During a rolling deployment:

```text
Node A: app v1, queries createdAt, needs idx_v1
Node B: app v2, queries submittedAt, needs idx_v2
Batch worker: queries status, may use idx_v1
```

Dropping `idx_v1` while Node A or batch workers are running strips away their access path and can break them. **Contract indexes only once code and data dependencies are gone**, not when the new build turns green.

### 18.2. Index Migrations Do Not Always Have a Safe “Down” Script

A newly added index serving multiple consumers may need to survive app rollbacks. Running an automated “down = DROP new index” during a code rollback can cause surprise outages.

Dropping an index requires a dedicated dependency audit; rolling back an app is distinct from rolling back schema/indexes.

## 19. Resource Cost of Building Indexes on Large Datasets

Index builds consume:

- CPU and RAM on the Index Service.
- Disk storage for index entries.
- Network and read load from the Data Service.
- Mutation throughput and Index Service queue backlog.
- Catch-up time for mutations occurring during the build.
- Replica/partition overhead when index redundancy is configured.

An index-first rollout does not mean blindly creating dozens of indexes at once. Plan:

1. Capacity planning before DDL.
2. Dedicated maintenance or deployment windows.
3. Limits on concurrent index builds where needed.
4. Controlled deferred builds.
5. Monitoring availability and SLAs of live workloads.
6. Ability to pause or throttle when builds impact traffic.
7. Storage/resource budgets covering both old and new indexes throughout the rollback window.

### 19.1. Unused Indexes Remain Technical Debt

Every unused index costs resources on inserts, updates, and deletes. After contraction:

- Audit all query consumers.
- Measure index usage and query plans over a representative period.
- Check whether monthly or periodic jobs still depend on the index.
- Drop in a controlled change only after zero dependencies are confirmed.
- Watch query errors after dropping and keep recreation DDL handy if needed.

Never drop an index simply because usage showed zero over a single day.

## 20. Access Control and Safety When Managing Indexes

Index-first workflows require two distinct permission profiles:

**Application account:**

- Read/write business documents.
- Run SQL++ queries against permitted keyspaces.
- No broad index DDL permissions unless explicitly responsible for migrations.

**Migration / DBA account:**

- Scoped permissions to manage indexes on approved keyspaces.
- Audited `CREATE`/`BUILD`/`DROP` operations.
- Change control and environment isolation.
- Never treat DDL privileges as license to mutate data outside migration scope.

Never grant cluster-admin permissions to a web service just so it can auto-create indexes on startup.

### 20.1. Avoid Wrong-Cluster / Wrong-Keyspace Mistakes

Before running DDL, verify:

```text
target cluster + bucket + scope + collection + index name
```

Never run commands against the wrong cluster due to similarly named dev/prod URLs. Ensure the readiness gate checks the exact environment the new binary connects to.

### 20.2. Never Log Sensitive Query Parameters

Tenant queries can carry tenant IDs or PII in parameters or rows. Logs should capture query fingerprints, index state/name, and correlation IDs—avoid dumping raw result bodies, tokens, or credentials.

## 21. Integration Test: Verify the Index Exists and Is Online Before New Queries Run

Mocked Repository unit tests never prove the Index Service finished building an index. CI/CD integration/smoke tests must connect to a test/staging Couchbase cluster configured like production.

### 21.1. Checking Index State

JUnit 5 skeleton using the Couchbase Java SDK:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import org.junit.jupiter.api.Test;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

class EnrollmentIndexReadinessIT {
    private Cluster cluster; // Injected from test fixture.

    @Test
    void requiredIndexMustBeOnline() {
        String statement = """
            SELECT i.name, i.state
            FROM system:indexes AS i
            WHERE i.bucket_id = "learning"
              AND i.scope_id = "training"
              AND i.keyspace_id = "enrollments"
              AND i.name =
                "ix_enroll_v2_tenant_status_submitted"
            """;

        List<JsonObject> rows = cluster.query(statement)
            .rowsAsObject();

        assertEquals(1, rows.size(),
            "Missing or duplicate index catalog entry");
        assertEquals("online", rows.get(0).getString("state"));
    }
}
```

**Fixture limitations:** requires catalog read permissions, a live cluster, setup/cleanup lifecycle, and potentially adjusting catalog field names for your Couchbase version. This test checks only **state and name**—it does not yet verify index definitions, query plans, or returned data. Production pipelines should also validate index keys, predicates, scope/collection, and query plans.

Never embed `CREATE`/`DROP` inside this test: its purpose is verifying **the index installed by the migration pipeline**, not letting tests alter shared schema arbitrarily.

### 21.2. Test the Index Definition, Not Only Its Name

An index with the right name yet created as:

```sql
(tenantId, createdAt)
```

instead of:

```sql
(tenantId, status, submittedAt DESC)
```

can still be `online`, yet fails to serve the new query. Gates should inspect `index_key`, partial conditions/WHERE clauses, keyspace, and options.

Catalog metadata may normalize expressions differently from your source SQL; tests should not do naive literal DDL string matching. If a definition mismatches, treat it as a **migration conflict**—never drop production indexes automatically.

## 22. Testing SQL++ Queries on v1/v2 Data and Tenant Isolation

Fixtures should include:

```text
enrollment::acme::reg-001
  schemaVersion=2, status=PENDING,
  submittedAt=2026-11-25T09:00:00Z

enrollment::acme::reg-002
  schemaVersion=2, status=PENDING,
  submittedAt=2026-11-25T10:00:00Z

enrollment::acme::reg-003
  schemaVersion=2, status=APPROVED,
  submittedAt=2026-11-25T11:00:00Z

enrollment::beta::reg-004
  schemaVersion=2, status=PENDING,
  submittedAt=2026-11-25T12:00:00Z

enrollment::acme::reg-005
  schemaVersion=1, status=PENDING,
  createdAt=2026-11-24T08:00:00Z
```

If the endpoint is specified as **v2-only**, querying tenant `acme` must return `reg-002` then `reg-001`, excluding APPROVED, `beta`, and v1. If the endpoint promises **all versions**, that result **misses `reg-005`** and must not pass.

### 22.1. v2-Only Smoke Test Example

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryScanConsistency;

import org.junit.jupiter.api.Test;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

class EnrollmentQueryIT {
    private Cluster cluster; // Fixture creates data and cleans up.

    @Test
    void recentPendingV2MustBeTenantScopedAndOrdered() {
        String statement = """
            SELECT META(e).id AS documentId
            FROM `learning`.`training`.`enrollments` AS e
            WHERE e.documentType = "enrollment"
              AND e.schemaVersion = 2
              AND e.tenantId = $tenantId
              AND e.status = "PENDING"
            ORDER BY e.submittedAt DESC
            LIMIT 50
            """;

        List<JsonObject> rows = cluster.query(
            statement,
            queryOptions()
                .parameters(JsonObject.create()
                    .put("tenantId", "acme"))
                .scanConsistency(QueryScanConsistency.REQUEST_PLUS))
            .rowsAsObject();

        List<String> ids = rows.stream()
            .map(row -> row.getString("documentId"))
            .toList();

        assertEquals(
            List.of("enrollment::acme::reg-002",
                    "enrollment::acme::reg-001"),
            ids);
    }
}
```

This is an **integration skeleton** requiring index/fixture setup and cleanup; it is not standalone copy-paste runnable code. `REQUEST_PLUS` prevents visibility flakiness right after fixture insertion; it **does not create indexes**, verify query plans, or enforce API authorization.

### 22.2. Test Mixed-Version Contracts Separately

When v1 uses `createdAt` and v2 uses `submittedAt`, add tests for compatible readers/queries:

- Are PENDING v1 records returned per contract?
- When sorting v1 and v2 together by an “effective time,” is the merged order accurate?
- Are date fields ISO-8601 strings or numeric epochs, and formatted consistently?
- How are NULL or MISSING `submittedAt` values handled?
- Are results still complete when the v2 index excludes v1?
- Does cursor pagination avoid duplicates/skips as new records arrive?

**Query correctness is a mandatory deployment gate**, not merely index-online status.

## 23. Testing `EXPLAIN` and Plan Regressions

A smoke test can run:

```java
var planRows = cluster.query(
    "EXPLAIN " + statement,
    queryOptions()
        .parameters(JsonObject.create()
            .put("tenantId", "acme")))
    .rowsAsObject();
```

This snippet belongs inside a fixture with `cluster` and `statement`; the result is the JSON query plan. Assert and inspect cleanly that:

- The plan accesses the intended keyspace.
- An appropriate index scan is used.
- It does not fall back unintentionally to a full primary scan.
- It does not pick an obsolete index.
- Tenant, status, type, and schema filters remain active.
- Sort/fetch costs stay within budget.

Never couple tests to brittle arbitrary JSON paths like `plan["~children"][1]["#operator"]` without verifying your current Couchbase version format. Optimizer plans evolve across upgrades; gates should assert **essential plan invariants** and surface details for review.

### 23.1. Why Separate Load/Performance Tests Are Needed

`EXPLAIN` shows how the engine **plans** to run a query, not actual CPU, I/O, or latency under production load. Even an online, planner-selected index can perform poorly when:

- One giant tenant dominates the keyspace.
- Data skew invalidates cardinality estimates.
- Non-covering queries fetch too many document bodies.
- Batch backfills saturate Index nodes.
- High query concurrency exhausts memory.
- Deep pagination/sorting increases scan work.

Profile queries and measure P95/P99 latency under representative data and traffic.

## 24. Testing Rollouts When Indexes Are Not Ready

A deployment integration suite should simulate at least these states in an **environment where index changes are allowed**:

1. Index does not exist yet.
2. Index definition created, but deferred.
3. Index currently building.
4. Index online, yet predicates mismatch the query.
5. Index shares the name, yet has wrong keys.
6. Index online with right definition and clean plan.
7. Index online while v1 data has not yet migrated.
8. Index offline or cluster metadata unreachable.
9. Migration account lacks DDL/metadata privileges.
10. A deployment turns the feature on before the gate passes.

General expectation: **index-dependent features must stay off** whenever readiness criteria are unmet. If a safe legacy query path exists, keep serving via the legacy path; otherwise fail cleanly rather than falling back to heavy primary scans that mask outages.

### 24.1. Gate State Model

```mermaid
stateDiagram-v2
    [*] --> NOT_PROVISIONED
    NOT_PROVISIONED --> DEFINED: CREATE INDEX
    DEFINED --> BUILDING: BUILD INDEX
    BUILDING --> ONLINE: Index service confirms
    ONLINE --> VALIDATED: EXPLAIN + smoke query PASS
    VALIDATED --> ENABLED: Enable feature/canary
    BUILDING --> BLOCKED: Build failed/deadline
    ONLINE --> BLOCKED: Wrong definition/plan
    VALIDATED --> BLOCKED: Broken data contract
    ENABLED --> DISABLED: Feature rollback
    DISABLED --> VALIDATED: After fix and re-test
```

This is a **pipeline state machine**, not literal values of Couchbase `system:indexes.state`.

## 25. Testing Rollback While Code and Indexes Coexist

Scenario:

1. App v1 uses `ix_enroll_v1_tenant_status_created`.
2. Migration creates/builds `ix_enroll_v2_tenant_status_submitted`.
3. App v2 canary begins using the new query.
4. v2 query P99 exceeds budget.
5. Feature flag disables v2 and routes back to v1.
6. Verify v1 query/index continue serving immediately with no rebuild required.
7. Keep the v2 index for diagnosis; drop only after change review.
8. After fixing and re-canarying, confirm the plan remains stable.

Tests must verify the old API **keeps returning accurate data**, not just that the old index name still appears in the catalog.

### 25.1. Dropping the Old Index Is a Separate Release

Example cleanup DDL after formal approval:

```sql
DROP INDEX `learning`.`training`.`enrollments`.
    `ix_enroll_v1_tenant_status_created`;
```

Verify exact qualified naming syntax and DROP behavior for your Couchbase version, keyspace, and index name. This belongs strictly to the **contract phase**—never run it in the same wave as CREATE/BUILD of the new index while old consumers remain.

Prerequisites before DROP:

- No v1 binaries, batch jobs, or scheduled queries remain dependent.
- No hardcoded index hints remain.
- No rollback target needs the old query/index.
- Usage and plans observed over a sufficiently long window.
- Recovery DDL/runbook archived if needed.
- Cluster resources allow keeping both until the safe cutoff.

## 26. Common Operational Failures and Remedies

| Symptom | Common cause | What to check |
| --- | --- | --- |
| SQL++ reports no index available | Not created, not online, or query lacks matching index | `system:indexes`, keyspace, `EXPLAIN` |
| CREATE succeeds yet feature fails | Index still deferred or building | State and `BUILD INDEX` |
| Index online yet query scans heavily | Wrong key order, predicate, or filter | `EXPLAIN` and query parameters |
| Query misses legacy documents | Partial index or query limits to v2/new alias | `schemaVersion`, type metadata, contract |
| Repository `findById` works, `findByStatus` fails | KV GET differs from SQL++ query | Query index and SpEL type filter |
| Staging PASS, prod FAIL | Cluster, index, config, or data differences | Gate must run against production |
| New query slows when backfill starts | Rising index maintenance and KV workload | Capacity, throttling, P99 |
| Index online yet read-after-write misses doc | Scan consistency / async indexing | Read consistency and KV ID lookup |
| Sort stays slow | Index does not support `ORDER BY` as expected | Key order, DESC, FETCH/SORT |
| Type filter misses index | `_class`/`@TypeAlias` differs from stored data | Converters, actual emitted SQL++ |
| Primary index hides missing index | Primary scan masks absent secondary index | Query plans, remove fallback policy |
| App rollback breaks after dropping old index | Dropped too early | Dependencies / rollback window |
| DDL rejected | Missing Query Manage Index permission | Migration account RBAC |
| Multiple pipelines CREATE same index name | Missing serialization / migration history | Orchestrator, catalog verification |
| Catalog shows index with wrong definition | Name collision or environment drift | Diff keys, predicates, options |
| v1/v2 COUNT query is slow | Count query picks a different plan | Inspect both count query and index |
| Cursor paging duplicates or skips | Unstable sort key or concurrent inserts | Tie-breaker, cursor design |
| Timeout during index build | Insufficient capacity or too short deadline | Index Service, sizing, retry policy |

### 26.1. “Index Online” With Wrong Data: Prioritize Correctness

A severe failure is an index that is online with great latency while the query **leaks another tenant or silently drops v1 enrollments**.

Do not stare only at performance dashboards. Verify parity against test fixtures and shadow reads where appropriate. If a v2 query is specified as v2-only, state that clearly in the API contract. If the endpoint promises all enrollments, missing v1 records is a bug even at 5 ms latency.

## 27. Stable Paging and Sorting Strategies

An index serving:

```sql
ORDER BY e.submittedAt DESC
LIMIT 50
```

may suffice for page one, yet if multiple enrollments share the same `submittedAt`, ordering is not strictly deterministic. When paging:

- Add a deterministic tie-breaker such as document ID.
- Align index keys, `ORDER BY`, and cursor fields.
- Avoid deep `OFFSET` on mutating datasets when zero skips/duplicates matter.
- Define behavior when new documents arrive between pages.
- Standardize timezone and representation of `submittedAt`.
- Re-check the query plan after adding the tie-breaker.

Example:

```sql
SELECT META(e).id AS documentId,
       e.learnerId,
       e.submittedAt
FROM `learning`.`training`.`enrollments` AS e
WHERE e.documentType = "enrollment"
  AND e.schemaVersion = 2
  AND e.tenantId = $tenantId
  AND e.status = "PENDING"
ORDER BY e.submittedAt DESC, META(e).id ASC
LIMIT 50;
```

**This is a different query from the original**, so its index and `EXPLAIN` plan must be designed and tested anew. Never assume an index on `submittedAt` alone optimizes a `META().id` tie-breaker.

Roll out the paging index **before** enabling cursor pagination. Validate incoming cursor tokens and never allow callers to tamper with tenant or predicate fields inside a cursor.

## 28. Reactive SQL++ Queries Also Depend on Index Readiness

Reactive APIs do not bypass index requirements. A Reactive SDK query returns results via a Publisher, yet the Index Service and SQL++ engine still require an online index and will fail or time out without one.

Sketch example:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import reactor.core.publisher.Mono;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

public final class ReactiveEnrollmentSearch {
    private final Cluster cluster;

    public ReactiveEnrollmentSearch(Cluster cluster) {
        this.cluster = cluster;
    }

    public Mono<Integer> countPendingV2(String tenantId) {
        String statement = """
            SELECT COUNT(*) AS total
            FROM `learning`.`training`.`enrollments` AS e
            WHERE e.documentType = "enrollment"
              AND e.schemaVersion = 2
              AND e.tenantId = $tenantId
              AND e.status = "PENDING"
            """;

        return cluster.reactive().query(
                statement,
                queryOptions().parameters(
                    JsonObject.create()
                        .put("tenantId", tenantId)))
            .flatMap(result ->
                result.rowsAsObject()
                    .next()
                    .map(row -> row.getInt("total")));
    }
}
```

This illustrates reactive style; verify exact count typing and `rowsAsObject()` behavior on your SDK version—especially numeric types and overflow if `COUNT` exceeds `int`. Production code should use an appropriate numeric type and handle Reactor error signals per contract.

### 28.1. Never Retry Queries Infinitely When an Index Is Missing

A pipeline like:

```java
return findPending()
    .retryWhen(Retry.indefinitely());
```

will not magically create a missing index or fix a bad predicate. Instead, it triggers a retry storm that degrades the system further.

Classify errors cleanly:

- Missing/offline index or DDL mismatch → fail gate / keep feature disabled.
- Transient timeout after index is online → bounded retry per policy.
- Query syntax/type mismatch → fix code/contract.
- Data schema mismatch → migration/compatibility logic.
- Authorization error → never retry as an infrastructure blip.

With a Reactive Spring Data repository, subscribing after deployment **does not auto-create missing indexes**.

## 29. Case Study: Rolling Out Pending Enrollment Search

Live system:

```text
Cluster: production
Keyspace: learning.training.enrollments

Application v1:
  Queries PENDING by createdAt
  Index: ix_enroll_v1_tenant_status_created

Application v2:
  Queries PENDING by submittedAt
  Planned index: ix_enroll_v2_tenant_status_submitted

Data:
  60% schemaVersion=1
  40% schemaVersion=2
  Mix of large and small tenants
```

**Questions:**

1. Why can't you deploy query v2 first and run `CREATE INDEX` afterward?
2. Does Repository `findById` necessarily require a GSI the way `findByStatus` does?
3. Propose the composite/partial index DDL for query v2.
4. Why won't an index `WHERE schemaVersion=2` serve all v1 documents?
5. How do you manage A1 and A2 running side by side?
6. Describe deferred builds and gate PASS criteria.
7. Beyond `system:indexes.state=online`, why must you run `EXPLAIN`?
8. When queries by tenant/status run slowly, how should you inspect index key ordering?
9. If queries pass in staging yet production misses 60% of enrollments, how do you investigate?
10. Why doesn't `REQUEST_PLUS` fix a missing index error?
11. If feature v2 causes high P99 latency, how should you roll back?
12. When is it safe to `DROP` the v1 index?
13. Which tests are needed for tenant isolation, sorting, versions, and count queries?
14. If another app uses SDK SQL++ instead of a Repository, does it still need indexes?
15. When switching from `OFFSET` to a cursor with an ID tie-breaker, which indexes and tests must change?

**Hints:** follow index-first, check online + definition + plan, retain both old and new indexes across the rollout window, never confuse index readiness with mutation visibility, never treat a v2 partial index as sufficient for an all-versions API, and drop old indexes only once all code/data dependencies are gone.

## 30. Checklist Before Enabling an Index-Dependent Query

1. Is the exact query and access pattern documented?
2. Did you distinguish KV ID lookups from SQL++ queries requiring indexes?
3. Are the exact target cluster, bucket, scope, and collection verified?
4. Have you inspected the actual SQL++ emitted by Repository/Template/SDK?
5. Were type filters/`@TypeAlias` and field mappings verified?
6. Are tenant and authorization predicates enforced?
7. Are index keys ordered for equality, range, sort, and data skew?
8. Is there a clear rationale for primary/composite/partial/covering/expression index choices?
9. Do partial indexes cover the exact document set the endpoint must return?
10. Are mixed `schemaVersion`s, legacy fields, and type aliases handled?
11. Is DDL managed by a migration pipeline instead of auto-create on app replicas?
12. Does the migration account hold scoped RBAC without excessive privileges?
13. Was the index created before enabling the new query?
14. If using deferred build, was `BUILD INDEX` executed?
15. Is the index state online on the **exact target cluster**?
16. Have index name, keyspace, keys, predicates, and options been verified?
17. Is polling bounded by a deadline and failure policy instead of a fixed sleep?
18. Did `EXPLAIN` confirm the expected index path with no surprise primary scan?
19. Were count queries and pagination queries checked if Repositories emit them?
20. Did smoke queries pass on production-like data?
21. Were business results, tenant isolation, sorting, and `LIMIT` verified?
22. Were P95/P99 latencies measured on large tenants, small tenants, and concurrent load?
23. Is scan consistency / read-after-write behavior aligned with the API contract?
24. Is index readiness kept distinct from CAS, transactions, and durability?
25. Are canary rollout, feature flags, and query rollback ready?
26. Are old indexes preserved throughout rolling deployments?
27. Were batch jobs, SDK callers, and index hints audited before dropping old indexes?
28. Does the new index fit within Index Service cost and capacity budgets?
29. Are dashboards tracking index builds, states, scans, storage, errors, and query plans?
30. Do rollout tests simulate missing, deferred, building, online, and mismatched-definition index states?
31. Are infinite retries avoided in Reactive SQL++ when indexes are missing?
32. Is there a runbook for diagnosing data mismatches and index/query filters?
33. Are checkpoints, backfills, and compatibility readers ready if queries depend on new fields?
34. Are clear exit criteria defined for closing the rollback window and contracting old indexes?

## References

- [Spring Data Couchbase Reference](https://docs.spring.io/spring-data/couchbase/reference/): Repositories, queries, templates, and mapping.
- [Spring Data Couchbase — Repository Queries](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository-queries.html): derived/custom queries, type filtering, and projections.
- [Couchbase Server — Indexes](https://docs.couchbase.com/server/current/learn/services-and-indexes/indexes/indexes.html): purpose, index types, and Index Service.
- [Couchbase SQL++ Language Reference](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/index.html): `CREATE INDEX`, `BUILD INDEX`, `EXPLAIN`, `SELECT`/`WHERE`, and system keyspaces.
- [Couchbase Java SDK — Querying with SQL++](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html): `QueryOptions`, parameters, scan consistency, and SDK querying.
- [Couchbase Java SDK — Key-Value Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): key-based lookups and CAS.
- [Couchbase Server — Query Service](https://docs.couchbase.com/server/current/learn/services-and-indexes/services/query-service.html): query planning, execution, and operational requirements.
- [Project Reactor Reference](https://projectreactor.io/docs/core/release/reference/): error signals and retries for reactive queries.

## Conclusion

**Deploying indexes before dependent queries is a prerequisite for releasing Spring Data Couchbase changes safely.** Design indexes from the actual emitted SQL++, target keyspace, and document set; create and build them via an independent pipeline; wait until online; and verify definitions, `EXPLAIN` plans, query results, and performance before enabling code or feature flags. On evolving data, always account for `schemaVersion`, legacy fields, and type metadata: a new index covering only v2 does not upgrade or surface v1 records automatically. During rolling deployments, retain both old and new indexes until every consumer and rollback target has moved; rolling back a feature rarely requires dropping the new index immediately. Clearly separate index readiness from query consistency, CAS, transactions, and durability. **Proof of a completed rollout is not that `CREATE INDEX` succeeded, but that the new query returns complete, accurate, properly authorized data within SLA on the live cluster without disrupting queries still relying on old indexes.**
