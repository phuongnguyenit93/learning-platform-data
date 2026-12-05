# Automatic Index Creation Configuration and Production Deployment Boundaries in Spring Data Couchbase

During development, learners often want to add `@QueryIndexed` to an entity, start the application, and immediately have an index for repository queries. Spring Data Couchbase offers an **automatic index creation mechanism from mapping metadata** in supported versions and configurations. However, when a system runs multiple instances, multiple collections, and large datasets, letting every application startup potentially request index changes impacts permissions, performance, deployment ordering, and incident response.

This lesson belongs to the **Indexes** chapter of the **SPRING_DATA_COUCHBASE** module. Its goal is to establish a clear boundary between **convenient index management in local/test** and **controlled index management in production**, tied to document mapping, repositories, `CouchbaseTemplate`, SQL++, bucket/scope/collection design, reactive queries, TTL, CAS, transactions, and consistency.

The examples describe principles for **Spring Data Couchbase versions supporting `@QueryIndexed`, `@CompositeQueryIndex`, and `autoIndexCreation()`**. Exact API names, required privileges, and bootstrap behavior must be checked against your application's **specific version**. In particular, do not assume a single universal Spring Boot property applies across all versions just because an example shows a toggle flag.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish annotation declarations, index creation configuration, the index build process, and Query Service index selection.
2. Enable or disable `autoIndexCreation()` in Spring Data Couchbase configuration in controlled environments.
3. Understand why automatic index creation fits hands-on exercises well yet carries risks when multiple instances start concurrently in production.
4. Establish a step-by-step index rollout workflow: design DDL, create, wait for readiness, verify `EXPLAIN`, switch queries, and retire old indexes.
5. Verify keyspace names, index state, permissions, schema drift, performance, and consistency after changes.

## 2. Four Distinct States of an Index

The most important rule is never to collapse these four states into one:

| State | Required Evidence | What You **Cannot** Conclude Yet |
| --- | --- | --- |
| **Declared** | Entity has `@QueryIndexed` or `@CompositeQueryIndex` | Do not know whether Couchbase has the index |
| **Creation requested** | Auto-index mechanism ran or migration issued DDL successfully | Do not know if index building has finished |
| **Ready** | `system:indexes` shows an available state, typically `online` | Not guaranteed the optimizer uses the index |
| **Used effectively** | `EXPLAIN` and metrics confirm index selection and proper scan/`Fetch`/sort | Not guaranteed read gains outweigh write and operational costs |

Overview lifecycle:

```mermaid
flowchart TD
    A["Entity annotation or DDL file"] --> B["Enable deployment mechanism / run migration"]
    B --> C["Issue CREATE INDEX on the right collection"]
    C --> D["Index Service builds and syncs the index"]
    D --> E["Verify state: online"]
    E --> F["EXPLAIN on actual SQL++"]
    F --> G["Measure scan, Fetch, Order, and latency"]
    G --> H{"Sufficient performance and acceptable cost?"}
    H -->|Yes| I["Put into use and monitor"]
    H -->|No| J["Adjust index / query design"]
    J --> C
```

When a repository calls `findById(id)` with a known document ID, Spring Data Couchbase typically uses a KV operation: that call **does not need a Query Service GSI/primary index**. The indexes in this lesson serve **property-based SQL++**, such as `findByTenantIdAndStatus(...)` or a `CouchbaseTemplate` query.

## 3. Illustrative Model: One Collection and Two Query Patterns

The order system uses:

| Component | Example Value |
| --- | --- |
| Bucket | `commerce` |
| Scope | `sales` |
| Collection | `orders` |
| Document ID | `order::1001` |

Document:

```json
{
  "_class": "salesOrder",
  "tenantId": "T-A",
  "customerId": "C-42",
  "status": "PAID",
  "createdAt": "2026-11-20T08:15:00Z",
  "total": 1500000,
  "currency": "VND"
}
```

`_class` illustrates the entity discriminator; actual storage depends on configuration and `@TypeAlias`. `createdAt` in the example is a consistent UTC ISO-8601 string simulating time-based queries. If Java stores `Instant` via another converter, inspect the actual JSON representation before indexing this field.

Two business queries:

```sql
-- Find orders for a customer
SELECT META(o).id AS id, o.customerId, o.status
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = "C-42";

-- List orders by tenant and status, newest first
SELECT META(o).id AS id, o.tenantId, o.status, o.createdAt
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "T-A" AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

A single-field index on `customerId` and a composite index `(tenantId, status, createdAt DESC)` are initial candidates. Collection name, type values, and extra Spring Data conditions must be verified against the real SQL++.

## 4. Declaring Indexes in the Model: What Can Annotations Do?

In supported Spring Data Couchbase versions, `@QueryIndexed` marks a field for a secondary index and `@CompositeQueryIndex` declares a composite index on an entity. Example:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.index.QueryIndexed;
import org.springframework.data.couchbase.core.index.CompositeQueryIndex;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@TypeAlias("salesOrder")
@Scope("sales")
@Collection("orders")
@CompositeQueryIndex(
    name = "ix_orders_tenant_status_created",
    fields = {"tenantId", "status", "createdAt DESC"}
)
public class SalesOrder {
    @Id
    private String id;

    @QueryIndexed(name = "ix_orders_customer")
    private String customerId;

    private String tenantId;
    private String status;
    private String createdAt;
    private long total;

    // Constructors, getters, and setters omitted.
}
```

In query intent, they correspond roughly to this DDL:

```sql
CREATE INDEX ix_orders_customer
ON `commerce`.`sales`.`orders`(`customerId`);

CREATE INDEX ix_orders_tenant_status_created
ON `commerce`.`sales`.`orders`(
    `tenantId`, `status`, `createdAt` DESC
);
```

These two SQL++ statements only illustrate the **intent** of the annotations; do not assume the framework always emits these exact DDL strings or names. Actual index names and expressions must be read from `system:indexes` in the running environment.

### 4.1. Annotations Are Declarations, Not Complete Migrations

`@QueryIndexed` and `@CompositeQueryIndex` support the index configurations exposed by the API. They do not cover all Index Service features and operational policies:

- Conditional indexes like `WHERE status = "OPEN"` or `WHERE _class = "salesOrder"` need **predicate** control; usually better suited to direct SQL++ DDL.
- Array indexes with `DISTINCT ARRAY ... FOR ... IN ... END`, `ALL ARRAY`, or `FLATTEN_KEYS` usually need separate design and verification.
- Covering indexes, expression indexes, complex sort orders, or build/replica options may require DDL that annotations cannot fully express.
- Dropping, renaming, or replacing old indexes across application versions **should not be inferred** merely from editing annotations and restarting.

More importantly, **annotation-created indexes and script-created indexes are both real indexes in Couchbase**. Once they exist, the Query Service chooses access paths based on SQL++ and optimizer plans, not on how the index was created.

## 5. Enabling `autoIndexCreation()` in Appropriate Environments

### 5.1. Disabled by Default and Must Be Explicitly Enabled

Under the supported Spring Data Couchbase configuration model, automatic index creation is **disabled by default**. Even when an entity has `@QueryIndexed`, the application will not create indexes unless this mechanism is enabled.

A common approach is overriding the hook in a class extending `AbstractCouchbaseConfiguration`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.config.AbstractCouchbaseConfiguration;

@Configuration
public class CouchbaseConfig extends AbstractCouchbaseConfiguration {
    // Required connection and bucket configuration methods
    // of AbstractCouchbaseConfiguration omitted.

    @Override
    protected boolean autoIndexCreation() {
        return true;
    }
}
```

This is an **excerpt**, not a complete runnable standalone configuration. The application needs connection details, credentials, bucket settings, and repository configuration matching its version.

**Note for Spring Boot:** do not arbitrarily create an extra `AbstractCouchbaseConfiguration` class if the application already uses auto-configuration or custom Couchbase config. Identify **the active configuration class** and the hook supported by your version.

### 5.2. Do Not Hardcode `true` for All Environments

To share the same codebase across local and production, you can use an **application-defined configuration flag**:

```java
import org.springframework.core.env.Environment;
import org.springframework.data.couchbase.config.AbstractCouchbaseConfiguration;

public abstract class EnvironmentAwareCouchbaseConfig
        extends AbstractCouchbaseConfiguration {

    private final Environment environment;

    protected EnvironmentAwareCouchbaseConfig(Environment environment) {
        this.environment = environment;
    }

    @Override
    protected boolean autoIndexCreation() {
        return environment.getProperty(
            "app.couchbase.create-query-indexes", Boolean.class, false
        );
    }
}
```

This is a **pattern for reading a custom property**, not a complete startup configuration. Your project's real configuration can apply the same idea using whichever bean or config class controls index creation. The property `app.couchbase.create-query-indexes` is **not claimed to be a built-in Spring Boot property**.

Example of two environment configurations:

```yaml
# application-local.yml
app:
  couchbase:
    create-query-indexes: true
```

```yaml
# application-prod.yml
app:
  couchbase:
    create-query-indexes: false
```

When using Spring profiles, verify which profile is actually active and the property source precedence order. The goal is letting local/test proactively create indexes while production uses a dedicated DDL deployment process.

### 5.3. One Configuration Source, One Index Management Source

In a project combining Spring Boot auto-configuration with manual Couchbase configuration, placing an override in the wrong spot can leave the flag ignored or cause duplicate beans. Before concluding auto-index is enabled:

1. Verify your Spring Data Couchbase version and how `CouchbaseTemplate`/repositories are initialized.
2. Locate the configuration class that actually controls application mapping and index creation.
3. Confirm property/profile sources and runtime values.
4. Check results in Couchbase rather than relying solely on an "application started" log line.

When production uses SQL++ migrations, that mechanism should be the **single agreed source of index management**. Never let application auto-index creation accidentally compete with deployment pipelines.

## 6. Prerequisites Before Auto-Index Creation Succeeds

Creating an index is a **Couchbase system operation**, not merely an internal Spring Data task. Typical prerequisites include:

| Prerequisite | What Happens If Unmet? |
| --- | --- |
| Cluster connectivity | Application cannot issue index creation requests |
| Matching bucket/scope/collection exists | Creation on wrong keyspace fails or fails to serve real repositories |
| Query/Index Service and build resources available | Index creation/build may fail to complete as expected |
| Account has index management privileges on target scope | DDL requests may fail with authorization errors |
| Entity/index metadata lies within framework scan scope | Annotations on unscanned classes may create no indexes |
| Index name has no unintended collision | DDL may error or an existing index may differ from desired structure |
| Build process completes | Queries cannot use the index until it reaches a usable state |

**Privilege scope:** an application reading/writing documents may not need index-creation privileges. Conversely, automatic index creation needs permission to run the corresponding DDL operations. In production, separate the **runtime account** from the **index deployment account** to restrict privileges and reduce unintended changes.

### 6.1. Do Not Equate "Create Command Succeeded" with "Index Online"

Indexes need time to build over existing data and catch up with mutations. On large collections, building an index consumes CPU, memory, I/O, and Index Service resources. An accepted DDL statement does not guarantee all queries can immediately use the new index.

Metadata check query:

```sql
SELECT name, state, is_primary, index_key, condition
FROM system:indexes
WHERE bucket_id = "commerce"
  AND scope_id = "sales"
  AND keyspace_id = "orders";
```

Inspect the name, key order, predicate, and `online` state (or equivalent available state on your version). If the index is not ready, diagnose build/permissions/capacity before enabling code that depends on it.

### 6.2. Field Names and Mappings Can Drift

Java example using:

```java
import org.springframework.data.couchbase.core.mapping.Field;

@Field("created_at")
private String createdAt;
```

When a composite annotation uses the string `"createdAt DESC"`, verify whether the actual index is created on **JSON key `created_at`**. Do not assume mapping and index expression strings are resolved identically across all versions/frameworks.

Compare `index_key` from `system:indexes` against the SQL++ executed by the application. Similarly, `@TypeAlias` can change `_class` values, affecting query conditions and partial indexes.

## 7. Why Does Auto-Index Creation Require Caution in Production?

Suppose 12 Spring Boot instances start up together during a deployment. Each instance may run repository bootstrap and process index metadata. When every instance holds DDL privileges, these issues must be controlled:

- **Duplicate creation requests:** multiple instances detect a missing index and simultaneously request creation. Even if the system/framework handles some duplicate cases, do not assume the process is completely race-free or error-log-free.
- **Unpredictable timing:** the index may still be building when the new application version begins receiving traffic.
- **Cluster capacity risk:** building a large index during peak hours can contend for resources with live user queries and writes.
- **Overly broad runtime privileges:** granting DDL permissions to every runtime instance just for startup index creation is a decision requiring scrutiny.
- **Harder change tracking:** code and actual indexes can drift due to annotation edits, release rollbacks, or environment differences.
- **Harder accountability:** when indexes are created by app startup instead of a logged deployment pipeline, tracing when and why changes occurred becomes harder.

Not every risk occurs in every setup, but together they make turning app startup into a migration step difficult to operate safely in production.

### 7.1. Do Not Rely on App Startup to Fix Every Type of Drift

Distinguish these changes:

| Code Change | What Must Be Handled in Couchbase |
| --- | --- |
| Adding a new index annotation | Index creation/build and query verification |
| Changing `fields` order in `@CompositeQueryIndex` | May need a new index; do not assume the old index is altered in-place |
| Changing `name` | May create an index with the new name while the old one remains |
| Removing an annotation | Does not mean the index was dropped from Couchbase |
| Renaming a JSON field via `@Field` | Must re-evaluate old indexes, SQL++, and legacy data |
| Changing collection/scope | Needs indexes on the new keyspace; old keyspace indexes do not move |

A controlled migration workflow handles these changes cleanly, especially when multiple application versions must run concurrently.

### 7.2. Runtime Account vs. Deployment Account

Commonly recommended operational model:

```text
Deployment pipeline (restricted DDL privileges)
    └── create / build / verify index
           └── confirm online state + query plan
                 └── deploy or enable application feature
                       └── runtime account: only permissions needed for read/write/query
```

Exact permission names vary by Couchbase RBAC configuration and version; grant only the index management privileges required on the target scope per your environment documentation. Avoid granting cluster-wide admin rights solely for an index creation step.

## 8. Index Rollout Workflow for Production

Suppose a new feature needs an order list by `tenantId`, `status`, and `createdAt DESC`. New index:

```sql
CREATE INDEX ix_orders_tenant_status_created_v2
ON `commerce`.`sales`.`orders`(
    `tenantId`,
    `status`,
    `createdAt` DESC
);
```

To roll out safely, you can follow the six phases below.

### Phase 1 — Analyze Workload and Author Migration

Before creating the index, collect the actual SQL++ sent by repositories/`@Query`/`CouchbaseTemplate`, including:

- `WHERE` predicates, `_class` entity type conditions, SQL++ parameters, tenant conditions, and soft-delete flags.
- `ORDER BY`, `LIMIT`, pagination, and any `JOIN`/`UNNEST` clauses.
- `SELECT` projection: full entity or selected fields only.
- Call frequency, latency targets, cardinality, and write ratio.

Derive key order from these patterns. For `tenantId = ? AND status = ? ORDER BY createdAt DESC`, an index with equality keys first and the timestamp key afterward is a strong candidate. If queries omit `tenantId` or filter only by time, design and evaluate a different index.

Store the DDL in your project's change management system along with rationale, owner, target endpoints, rollout date, and verification plan. Use intentional versioning like `_v2` when replacing an old index without disrupting active queries.

### Phase 2 — Test on Representative Data and Environments

In staging, create the index, wait for the build to complete, and check `system:indexes`. Test data should include large/small tenants, common/rare statuses, document counts, and mutation rates close enough to production to measure impact.

If there are substantial differences in Couchbase version, Index Service topology, permissions, or features, staging results are only directional. Plan around real production cluster conditions.

### Phase 3 — Create the Index When Load Permits

Execute DDL through the authorized deployment account/pipeline. Identify needed resources, change window, and build metrics to watch beforehand. Couchbase may support deferred index building to build multiple indexes together in supported versions/configs; only use that option after verifying syntax and limits on your cluster.

Monitor index building until it reaches an available state. If the build fails or cluster resource usage crosses acceptable thresholds, resolve that before switching on the feature.

### Phase 4 — Verify SQL++ Plans Before Switching Queries

`EXPLAIN`:

```sql
EXPLAIN
SELECT META(o).id AS orderId,
       o.tenantId, o.status, o.createdAt
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "T-A"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

Look for these in the output:

| Component | Meaning |
| --- | --- |
| `IndexScan` or `IndexScan3` | Which index is the query selecting? |
| `spans` | Is it narrowed by both equality keys? |
| `Fetch` | Does it need to fetch original JSON because projection/conditions are not covered? |
| `Order` | Does it need extra sorting, or can it reuse index order? |
| `covers` | Which fields can be read directly from the index? |
| `Limit` | Is the result limit pushed into the plan appropriately? |

Exact operator names can vary across Couchbase versions. On real queries emitted by Spring Data, `_class` conditions or projections may differ from hand-written SQL++ examples; **always rerun `EXPLAIN` on the real statement**.

### Phase 5 — Deploy the Application in Dependency Order

For features that only perform properly once the new index exists, the typical safe order is:

1. Prepare DDL/index and verify the build completes.
2. Confirm the Query Service sees the index, and `EXPLAIN` plus baseline metrics meet targets.
3. Deploy the application version or enable the new query feature flag.
4. Monitor query latency, timeouts, wait times, scans, and Index Service load.

If older app versions must keep using the old index during rollout, maintain both indexes for a controlled transition window. Never drop the old index while any running app version or endpoint still depends on it.

### Phase 6 — Retire Old Indexes After Verification

Verify which queries still use the old index via execution plans and observed metrics. Only when zero dependencies remain should you consider:

```sql
-- Run only after verifying no dependencies remain:
DROP INDEX `commerce`.`sales`.`orders`.`ix_orders_old`;
```

**Note:** This `DROP INDEX` example illustrates lifecycle governance, not a required step in the hands-on exercise. Destructive changes belong inside an approved deployment process with a recovery plan in case an application still relies on the old index.

## 9. Application Rollback Does Not Mean Index Rollback

Suppose you created `_v2`, deployed the new application release, and then had to roll back the code. In that scenario:

- **Code rollback:** reverts queries to the previous version or disables the feature flag.
- **Index rollback:** is a separate decision; you can keep the new index temporarily if it imposes negligible load, or drop it after confirming nothing uses it.
- **Data rollback:** if the migration also renamed fields or changed document formats, you need a data compatibility strategy; indexes do not transform JSON automatically.

Do not automatically drop the new index just because app code rolled back, since another service version or running report might already be using it. Before replacing an existing index, define how long old and new indexes can coexist and the criteria for removal.

If an index migration fails, hold off enabling code that relies on it, log the failure, and fix the DDL, capacity, or permissions. Never silently fall back to a primary index on an endpoint with strict SLAs just to "make the query run."

## 10. Relationship Between Index Lifecycle and Spring Data Couchbase

### 10.1. Repositories and `@Query`

Illustrative repository:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;

public interface SalesOrderRepository
        extends CouchbaseRepository<SalesOrder, String> {

    List<SalesOrder> findByTenantIdAndStatusOrderByCreatedAtDesc(
        String tenantId, String status
    );

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
           "AND tenantId = $1 AND status = $2 " +
           "ORDER BY createdAt DESC LIMIT 20")
    List<SalesOrder> findLatestOrders(String tenantId, String status);
}
```

Both derived queries and `@Query` can use SQL++ to search by properties. Whether an index came from annotations or migrations does not change how the optimizer optimizes SQL++. `#{#n1ql.filter}` may inject an entity type condition; a composite index that does not cover `_class` may produce a different plan than illustrative SQL++.

During index transitions, check **both existing repository methods** and new queries. Optimizing solely around one hand-written SQL++ statement can overlook mapping conditions injected by Spring Data.

### 10.2. `CouchbaseTemplate`

`CouchbaseTemplate` is used when flexible queries, projections, or complex predicates are needed. If the template executes SQL++, it still depends on real Query Service indexes. Hence, migration workflows must account for SQL++ emitted by templates as well, not just repository methods.

If a query selects a small projection (such as ID, `status`, and `createdAt`), consider a covering index to reduce `Fetch`. If the template/repository returns full entities containing large arrays, an index covering `WHERE` will likely still not cover `SELECT`; verify both plans and real data.

### 10.3. Reactive APIs

`ReactiveCouchbaseRepository` and reactive templates support asynchronous I/O and backpressure, yet SQL++ queries still require appropriate indexes. Auto-creating indexes on startup does not optimize a reactive query scanning too many index entries.

In multi-instance reactive environments, concurrent query volume can be high: control when indexes build, monitor Query/Index Services, and prevent bootstrap from unexpectedly creating indexes during replica scale-outs.

## 11. Where Do Consistency, TTL, CAS, and Transactions Fit?

### 11.1. An Online Index Does Not Mean Queries Always See the Latest Mutation

Couchbase maintains GSIs asynchronously relative to KV operations. After `repository.save(order)` completes, SQL++ may temporarily miss the updated state if scan consistency does not require waiting for the index to catch up.

| Scan Consistency | Practical Impact |
| --- | --- |
| `NOT_BOUNDED` | Does not wait for indexes to catch up with mutations at query time; typically lower wait time, though results may be stale |
| `REQUEST_PLUS` | Waits for indexes to catch up with relevant mutations at query time; fresher results, though latency may increase |

This is a **query consistency** concern, separate from whether an index has been created or built successfully. To read back a just-written document by its known ID, KV `findById` is the direct path.

### 11.2. TTL and Index Updates

Documents with TTL expire according to data lifecycle policies. Indexes must update to reflect inserts, updates, deletes, and expirations, yet `@QueryIndexed` is not a TTL mechanism and does not speed up TTL expiration. Creating many indexes automatically also increases maintenance work when documents are deleted or expire.

### 11.3. CAS and Transactions

CAS detects concurrent document update conflicts; transactions provide atomicity across groups of operations under Couchbase's transaction protocol. They are write and business-integrity mechanisms, not replacements for SQL++ indexes.

For example, an `OPEN → PAID` order transition may require CAS to avoid concurrent overwrites. An index on `status` must reflect that update, and SQL++ remains subject to scan consistency. Do not assume creating an index automatically resolves consistency or write-concurrency issues.

## 12. Troubleshooting Index Creation and Deployment Issues

| Symptom | Hypothesis to Verify | Resolution |
| --- | --- | --- |
| `@QueryIndexed` present, yet no index exists | Auto-index flag disabled in active config, or entity unscanned | Verify active hook/runtime, logs, and `system:indexes` |
| App reports missing privileges when creating indexes | Runtime account lacks required DDL permissions | Grant permissions only where auto-create is intended, or move DDL to pipeline |
| Index appears on a different collection | Scope/collection or bucket mapping mismatch | Compare annotations, config, and `system:indexes` |
| After editing `@Field`, index goes unused | JSON field name and index key diverged | Check `index_key` and actual SQL++ |
| Index just created, yet repository still fails | Index not built/`online` yet, or query needs a different index | Check state, `EXPLAIN`, and predicates |
| Multiple starting instances log DDL errors | Duplicate creation requests or bootstrap conflict | Separate index deployment from runtime; enforce one creation source |
| Query runs, yet is slow | Index lacks leading key or performs heavy `Fetch`/`Order` | Analyze spans, Query Profile, and redesign keys |
| After code rollback, index is "left over" | Schema and code lifecycles are decoupled | Verify dependencies and clean up per plan |
| New index is huge and writes slow down | Too many indexed fields/expressions or build resource contention | Measure size and write cost; adjust strategy |
| Query returns stale status after `save` | Asynchronous GSI updates and default consistency | Consider `REQUEST_PLUS` or KV lookup by ID |

### Step-by-Step Diagnosis

1. **Check entity metadata and configuration:** are annotations, hooks, and profiles active as expected?
2. **Check Couchbase:** are bucket/scope/collection, permissions, and Index Service health right?
3. **Check the real index:** do name, `index_key` order, `condition`, and `state` match?
4. **Check the real query:** what SQL++ do derived repositories/`@Query`/templates actually send?
5. **Check the optimizer:** are index scan, spans, fetch, sort, and limit appropriate?
6. **Check the workload:** can cluster resources handle scanned entry counts and write rates?

Never modify many indexes at once before finding the root cause: a "wrong key order" index and a "not yet online" index require completely different fixes.

## 13. Practice Exercise: Moving from Local Auto-Index to Production Migration

Suppose your team is building a "Tenant Order List" page requiring fast queries on `commerce.sales.orders`. There are two practice tracks: local and simulated staging/production.

### Track A — Local: Observing Annotations and Auto-Index

1. Create a test collection `commerce.sales.orders` with order data containing `tenantId`, `status`, and `createdAt`.
2. Declare `@CompositeQueryIndex(name = "ix_orders_tenant_status_created", fields = {"tenantId", "status", "createdAt DESC"})` on the entity.
3. Enable `autoIndexCreation()` in the actually active configuration class, scoped strictly to local/test profiles.
4. Start the application once and inspect `system:indexes`; confirm the index has the expected keys and state.
5. Run `EXPLAIN` on the repository-equivalent SQL++; inspect `IndexScan`, `Fetch`, and `Order`.

Also test dropping the `tenantId` condition from the query: an index leading with `tenantId` may no longer be a good fit. Always base conclusions on the actual execution plan.

### Track B — Simulated Staging/Production: Managing Indexes via DDL

1. Set `app.couchbase.create-query-indexes: false` in the configuration used by the simulated environment.
2. Put the `CREATE INDEX` DDL into a named/versioned migration describing the deployment scope.
3. Use an account with index-creation privileges to run the migration against the target collection.
4. Wait for the index to become `online` and verify `EXPLAIN` on the real SQL++.
5. Once the index is ready, enable the new endpoint/feature; monitor Query Profile.
6. If replacing an old index, verify zero queries still depend on it before scheduling removal.

### Sample Index Release Checklist

| Item | Verification Question |
| --- | --- |
| **DDL** | Are index name, keyspace, key order, predicate, and required projection accurate? |
| **Permissions** | Does the pipeline have build/create privileges while runtime holds no excess DDL rights? |
| **Data** | Were tenant/status distributions, sizes, and mutation rates accounted for? |
| **Build** | Did the index reach a usable state with zero build errors? |
| **Query** | Does `EXPLAIN` on the real Spring Data query pick the expected index? |
| **Performance** | Do you have measurements for scan, `Fetch`, `Order`, latency, and write cost? |
| **Rollout** | Is the feature deployed after the index while maintaining compatibility with older code? |
| **Rollback** | Do you know how to disable the new query and keep/drop the index based on real dependencies? |
| **Monitoring** | Is someone watching Index/Query Services and the endpoint post-deploy? |

This checklist trains operational thinking; an organization's formal release process may add testing, access control, and approval gates.

## 14. Self-Check Questions

1. Why does an entity having `@QueryIndexed` not prove Couchbase has created the index?
2. Does enabling `autoIndexCreation()` mean every index is already `online` before the application serves requests?
3. Why shouldn't every production runtime instance retain index-creation privileges just to support annotations?
4. If you change `fields` order in `@CompositeQueryIndex`, why must you inspect the old index and potentially author a new migration?
5. How can you confirm an index was created on the right bucket/scope/collection?
6. Why must you run `EXPLAIN` on the actual SQL++ emitted by the repository, including `_class` filters?
7. Once a new index is `online`, what else must be measured before declaring the query optimized?
8. Describe the rollout order for an index before enabling an endpoint that depends on it.
9. During an application rollback, why shouldn't you automatically run `DROP INDEX` immediately?
10. Why do auto-created indexes not replace TTL, CAS, transactions, or scan consistency?

## 15. Conclusion

Spring Data Couchbase can support creating secondary indexes from annotations when automatic index creation is enabled. This mechanism speeds up local/test setup and helps learners see the relationship between entities, repositories, and SQL++. However, **annotation declaration, index creation, build completion, and query optimization are four independent states that must each be verified**.

In production, manage indexes as part of system change control: version DDL, separate deployment permissions, build and verify indexes before enabling dependent code, inspect `EXPLAIN` plans and Query Profile metrics, and drop old indexes only after verifying zero dependencies remain. This approach helps the **SPRING_DATA_COUCHBASE** data layer achieve strong performance and consistency while keeping operational costs under control.
