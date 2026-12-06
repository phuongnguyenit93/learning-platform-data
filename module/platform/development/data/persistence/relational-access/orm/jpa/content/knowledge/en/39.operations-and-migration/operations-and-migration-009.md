# Planning Provider and Jakarta Persistence Version Upgrades

When an application uses Java Persistence API (JPA) or Jakarta Persistence for years, changing the persistence provider (for example, moving from an older Hibernate ORM release to a newer one, or switching to EclipseLink) can impact the entire data path. Upgrading from the `javax.persistence` platform to `jakarta.persistence` also changes API boundaries, transitive libraries, and runtime environments.

An upgrade should never be treated as **swapping one dependency, fixing imports, and restarting the app**. An application can compile cleanly yet misread enums, generate duplicate IDs during a rolling deployment, execute bulk UPDATEs missing tenant predicates, or emit different SQL that spikes response times. Conversely, many changes in SQL, proxies, or flush ordering are valid implementation differences that do not necessarily break business behavior.

This lesson belongs to the **Operations and Migration** chapter of **Data Persistence Relational Access ORM JPA**, focusing on **practical upgrade planning**: defining scope, inventorying dependencies, selecting a supported version stack, analyzing data risks, rehearsing on legacy schemas and data, preparing phased rollouts, monitoring production, and rolling back safely.

Overarching principles:

1. **Use data and business invariants as the benchmark**, not merely whether the app starts up.
2. **Pin a supported stack combination**, covering Jakarta Persistence API, provider, framework, JDK, JDBC driver, database, and transaction manager.
3. **Decouple library upgrades from schema migrations when possible**, reducing variables changing at once.
4. **Never let two incompatible ID generators write to the database concurrently** during a rolling deployment.
5. **Migrations must handle existing data**; testing only against an empty schema is insufficient.
6. **Rollbacks must account for code, schema, and newly written data**, not just redeploying the old binary.
7. **Every step requires go/no-go criteria**, test evidence, telemetry, and a decision owner.

---

## 1. Distinguishing Provider, Specification, and Platform Upgrades

At least four kinds of changes are often lumped into a single "upgrade JPA" request:

| Change | Conceptual Example | Affected Components |
|---|---|---|
| Provider implementation | Older Hibernate → newer Hibernate | SQL, dialect, generators, cache, query parser, proxies |
| Provider switch | Hibernate → EclipseLink | Extensions, enhancement/weaving, config, and runtime behavior |
| API/specification | JPA `javax.persistence` → Jakarta Persistence `jakarta.persistence` | Imports, binary types, XML namespaces, metamodel, annotations |
| Platform/framework | Spring Boot/Spring Data or Jakarta EE runtime generation bump | Dependency alignment, transaction integration, class loading, JDK |

A single upgrade may combine all four, yet the plan must track **each axis** separately so errors can be attributed accurately.

### 1.1. Changing the API Does Not Inherently Alter Business Behavior

An entity still persists, loads, and removes per JPA semantics. However, if application code uses Jakarta APIs while a third-party module still uses `javax.persistence.EntityManager`, the system may fail to link or bootstrap.

### 1.2. Switching Providers May Preserve the API

If two providers implement the same Jakarta Persistence generation, many repository/service interfaces still compile. Yet custom annotations, query hints, custom types, or DDL generation may not be portable.

### 1.3. Upgrading the Framework Can Pull In a New Provider

A framework BOM/dependency management update can change provider versions and transitives. Never upgrade a framework without inventorying the actual resolved persistence implementation.

---

## 2. Deliverables of an Upgrade Plan

A reviewable migration plan should produce these artifacts:

1. **Current-state inventory**: actual running versions, not only build declarations.
2. **Target-state matrix**: supported API/provider/JDK/framework/driver/DB combinations.
3. **Dependency and extension impact report**: provider-specific APIs, annotations, and SQL requiring updates.
4. **Data/schema impact report**: tables, indexes, constraints, sequences, type mappings, data compatibility.
5. **Test/benchmark evidence**: baselines, compatibility suites, regression runs, and performance budgets.
6. **Execution plan**: per environment, cutover steps, owners, checkpoints, and maintenance windows if needed.
7. **Backward/forward compatibility strategy**: ensuring old/new binaries coexist during rolling deploys.
8. **Rollback/roll-forward strategy**: defining when reversal is possible vs. backup restore or forward data repair.
9. **Production monitoring and runbook**: metrics, alerts, rollout-halt triggers, and responsible owners.
10. **Post-migration closure**: data verification, retiring legacy configs, updating documentation and ownership.

Plans lacking a viable rollback or failing to scope database writes during version transition are rarely ready for production.

---

## 3. Scoping and Risk Assessment Before Starting

Initial questions:

- How many services share the same database or entities?
- How many independent applications/jobs still run the older provider?
- Is there a zero-downtime SLA or is a maintenance window allowed?
- Are there multi-tenant shared tables, schema-per-tenant, or database-per-tenant layouts?
- Is there financial, ledger, audit, or retention-regulated data?
- Are distributed JTA/XA transactions used or only local DB transactions?
- Do events/outboxes and consumers depend on entity IDs/schemas?
- Must multiple database engines/dialects be supported?
- Is legacy data written by SQL procedures, batch jobs, or non-JPA services?
- Do API clients rely on ID formats, enum values, or sort ordering?

### 3.1. Classifying Services by Impact

A low-volume admin app allowing downtime can upgrade simply. An order/payment service handling continuous writes across many pods, consumers, and strict correctness guarantees requires phased migration, old/new compatibility checks, and reconciliation.

### 3.2. Defining Non-Negotiable Invariants

Example:

~~~text
Invariant A: One order_request_id creates at most one Order per tenant.
Invariant B: Debit/credit totals in a transfer must balance.
Invariant C: Every OrderLine references a valid Order.
Invariant D: A user never sees another tenant's rows.
Invariant E: Versioned updates never overwrite stale state.
Invariant F: Consumers never reprocess an event as a new business effect.
~~~

These invariants are a stronger standard than "all HTTP endpoints return 200."

---

## 4. Inventorying Existing Versions

Capture a baseline from the running environment:

| Component | What to Record | Why |
|---|---|---|
| JDK | Version, vendor/runtime image | Bytecode, reflection, instrumentation |
| JPA/Jakarta API | Artifact and version | Package/API/feature contract |
| Provider | Exact implementation/version | SQL, generators, hints, mappings |
| Framework | Spring Boot/Data or Jakarta EE version | Transactions, dependency BOM |
| JDBC driver | Artifact/version | Generated keys, batching, type conversion |
| Database | Engine, major/minor, topology | Dialect, SQL, isolation, failover |
| Migration tool | Flyway/Liquibase version | Schema state and rollout |
| Cache | L2/query cache provider/config | Eviction, serialization, tenant keys |
| Enhancement | Build-time/load-time weaving plugin | Lazy loading, dirty tracking |
| Transaction owner | `RESOURCE_LOCAL`/JTA/Spring TM | Flush/commit boundaries |
| App topology | Pods/nodes, background workers | Rolling compatibility |
| Native SQL | Queries/stored procedures/views | Dialect coupling |

### 4.1. Verify Runtime Instead of Reading Build Files Alone

When an application pulls many dependencies, the loaded runtime version can differ from a module declaration. Record runtime banners, class/package metadata, dependency resolution trees, and the active persistence unit/provider.

### 4.2. Hunt for Transitive Dependencies

An old library pulling `javax.persistence-api` into an app using `jakarta.persistence-api` causes conflicts/mismatches. Inspect the classpath/module path, annotation processors, and dependency BOMs.

### 4.3. Pay Extra Attention to Easily Overlooked Libraries

Audit listeners, custom Hibernate types, metamodel generators, JSON mappings, spatial modules, validation integrations, cache plugins, and migration scripts are often missed during main code reviews.

---

## 5. Selecting a Target Combination Rather Than Independent Versions

Example decision table:

| Axis | Baseline | Proposed Target | Required Evidence |
|---|---|---|---|
| API | Current JPA/Jakarta | Target Jakarta | Provider genuinely supports API |
| Provider | Current runtime | Target runtime | Compatibility notes + integration |
| Framework | Current | Supported release line | BOM alignment |
| JDK | Current | Supported JDK | Build and runtime compatibility |
| Driver | Current | Compatible driver | Vendor matrix + DB tests |
| Database | Current | Keep unchanged or migrate separately | Dialect/DDL/SQL tests |
| Transaction manager | Current | Target compatible | Commit/rollback/timeout tests |
| Cache | Current cache stack | Target compatible | Provider cache integration |

### 5.1. "Latest" Is Not a Goal in Itself

The goal is a combination supported by the vendor/framework, still receiving security updates, and meeting feature/operational needs. Never force a Hibernate version into a framework BOM if dependency integration does not support it.

### 5.2. Never Guess Compatibility from Major Numbers

A provider may implement an API generation yet still require specific JDK/runtime/driver versions. Confirm combinations against official documentation at planning time and validate against the real target.

### 5.3. Produce a Signed-Off Compatibility Matrix

Mark each combination explicitly as **supported**, **unsupported**, or **needs experiment**. A job failing on an unsupported combination does not prove a bug in the new provider.

---

## 6. Changes Between JPA and Jakarta Persistence to Identify

Moving from older `javax.persistence` generations to Jakarta Persistence 3.x (`jakarta.persistence`) primarily shifts package namespaces and ecosystem alignment.

Before:

~~~java
import javax.persistence.Entity;
import javax.persistence.EntityManager;
import javax.persistence.GeneratedValue;
~~~

After:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.EntityManager;
import jakarta.persistence.GeneratedValue;
~~~

### 6.1. More Than Search-and-Replace on Source Imports

Audit all of the following:
- Entity annotations.
- Entity listeners and converters.
- Criteria API and static metamodels.
- `persistence.xml` version/namespace.
- `orm.xml` if used.
- Reflection strings/annotation scanning.
- Bytecode enhancement/weaving.
- JPA metamodel processors.
- Bean Validation, CDI, JTA, Servlet if the entire platform transitions generations.
- Third-party library APIs and method signatures.

### 6.2. `javax.persistence.EntityManager` and `jakarta.persistence.EntityManager` Are Different Types

A module accepting `javax.persistence.EntityManager` is not binary-compatible with `jakarta.persistence.EntityManager`. Putting both API JARs side by side does not resolve type incompatibility.

### 6.3. Do Not Blindly Rename Every `javax` Package

Java SE packages like `javax.sql.DataSource` keep their own roles. Replace only packages belonging to the migrating Jakarta EE APIs; never run a global string replace of `javax` to `jakarta`.

### 6.4. XML Must Be Updated Deliberately

Namespaces, schema versions, and entity mappings in persistence descriptors must match the target API/provider. An outdated XML version can break bootstrap even after Java annotations are updated.

---

## 7. Building a Module-by-Module Plan for Namespace Migration

A multi-module application:

~~~text
platform/
  domain-model/
  persistence-adapter/
  repository-api/
  business-service/
  rest-api/
  worker-jobs/
  reporting/
  integration-tests/
~~~

### 7.1. Establish Dependency Ordering

- Check target JDK/framework.
- Upgrade libraries directly using Jakarta.
- Migrate domain entity annotations/converters/listeners.
- Migrate repositories/EntityManager/Criteria APIs.
- Upgrade JPA processors/weaving/compiler plugins.
- Migrate Spring/Jakarta EE transaction integration.
- Migrate tests and fixture bootstraps.
- Migrate background workers and model-reading modules.
- Verify container packaging and runtime behavior.

### 7.2. Avoid Maintaining Hybrid Dual-API Entity Modules Arbitrarily

If old/new runtimes must coexist temporarily, consider separating deployables/adapters cleanly, building per profile, or designing a tested compatibility layer. Never assume a single entity JAR carrying annotations from both generations works reliably across providers.

### 7.3. Keep Builds Reproducible

Pin dependency locks/BOMs, container image tags, and migration versions closely enough to reproduce failures. Avoid floating versions during rollout.

---

## 8. Newer APIs Do Not Automatically Exist in Older Versions

Version-sensitive examples:

- `GenerationType.UUID` was standardized in **Jakarta Persistence 3.1**.
- `Query.getSingleResultOrNull()` belongs to **Jakarta Persistence 3.2**.
- Vendors may offer UUID generators or nullable single-result alternatives earlier as extensions.

### 8.1. Define a Compatibility Floor

If a library must run on Jakarta Persistence 3.0, portable module source code cannot arbitrarily call 3.2 APIs and expect older runtimes to support them.

### 8.2. Feature Adapters

Isolate use cases needing newer APIs from core compatibility modules. Methods differing in API shape can sit behind adapters compiled/tested per target profile.

### 8.3. Avoid Uncontrolled Reflection Fallbacks

Reflection hides compile-time incompatibilities and turns them into runtime failures. If dynamic compatibility is needed, define explicit behavior and tests.

---

## 9. Inventorying and Classifying Provider-Specific Extensions

Components potentially coupled to Hibernate or EclipseLink:

| Group | Example Dependency | Migration Path |
|---|---|---|
| Annotations | `@Filter`, `@BatchSize`, custom fetches | JPA equivalent or adapter |
| Custom types | `UserType`, JDBC type descriptors | Port to target type system |
| Generators | Sequence optimizers, custom UUID generators | Audit DDL and ID collisions |
| Query language | HQL extensions, vendor functions | Portable JPQL or native query |
| Hints | Fetch/timeout/cache/lock hints | Map target features or drop carefully |
| Cache | L2 region factories, query cache | Reconfigure and test invalidation |
| Enhancement | Hibernate enhancement/EclipseLink weaving | Update build/runtime setup |
| Statistics | Vendor metrics | Adapt telemetry |
| Schema | Auto-DDL, naming strategies | Migration scripts as source of truth |
| APIs | Unwrapping `Session`, provider query APIs | Dedicated adapter |

### 9.1. Split Into Three Categories

- **Removable**: extensions no longer needed.
- **Standard-replaceable**: migrate to `EntityGraph`, Criteria, `AttributeConverter`, JPA locks, etc.
- **Required vendor-specific**: isolate behind an adapter or accept an architectural trade-off.

### 9.2. Never Force a New Provider to Understand Old Properties

A setting like `hibernate.jdbc.batch_size` is not a standard JPA property; another provider may ignore or interpret it differently. An app running despite ignored properties may suffer silent throughput regressions.

### 9.3. Verify Security Equivalence After Conversion

If a Hibernate `@Filter` is replaced by an application-scoped JPQL predicate, prove every path—including `find`, native queries, counts, and bulk DML—still preserves tenant authorization.

---

## 10. Mappings Requiring Pre-Upgrade Review

Priority checklist:

1. `@Id`, `@GeneratedValue`, sequence/table/identity generators.
2. `@EmbeddedId`, `@IdClass`, `@MapsId`.
3. `@OneToOne`, `@ManyToOne`, `@OneToMany`, `@ManyToMany`.
4. Owning sides, join columns/tables, and cascades.
5. `orphanRemoval`, delete semantics, and FK constraints.
6. `@Inheritance`, discriminators, mapped superclasses.
7. `@Access` field/property modes.
8. `@Version` optimistic locking.
9. `@Enumerated`, `@Convert`, `@Lob`, column definitions.
10. Temporal/decimal/UUID/JSON/custom types.
11. Entity listeners, validation, and lifecycle callbacks.
12. Fetch graphs, lazy proxies, bytecode enhancement.
13. Named queries, native mappings, stored procedures.

### 10.1. Never Edit Mappings Just to Make Tests Green

If an older provider tolerated a non-portable mapping, a newer provider flagging an error may be an opportunity to fix the mapping properly. Changes must still preserve data schemas and business semantics rather than dropping fields/constraints just to pass bootstrap.

---

## 11. Sample Entity for Scoping Migration Impact

~~~java
@Entity
@Table(
    name = "purchase_order",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_order_tenant_request",
        columnNames = {"tenant_id", "request_id"}
    )
)
public class PurchaseOrder {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "order_seq"
    )
    @SequenceGenerator(
        name = "order_seq",
        sequenceName = "order_id_seq",
        allocationSize = 50
    )
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "request_id", nullable = false)
    private String requestId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Version
    private long version;
}
~~~

This single mapping drives multiple upgrade decisions:

- Does the new provider map `SEQUENCE` compatibly with the existing DB sequence?
- Does `allocationSize` use a pooled optimizer matching the DDL/`INCREMENT`?
- During rolling deployment, can old and new providers allocate IDs safely together?
- Are DB enum strings compatible with names after refactoring?
- Does generated DDL alter column precision/types?
- Does the unique constraint remain intact, preserving tenant/request scoping?
- Does `@Version` protect concurrent updates under identical semantics?

### 11.1. Never Infer Schema Solely from Annotations

When production uses migrations, inspect actual database DDL and stored data—not just Java source files.

---

## 12. ID Generator Risks During Rolling Deployment

This is one of the highest-risk areas in a provider upgrade.

Suppose the old provider allocates IDs from a database sequence using one algorithm while the new provider uses a different pooled allocation strategy. If old and new pods run together:

~~~text
Old pod: reads sequence, allocates IDs per rule A
New pod: reads sequence, allocates blocks per rule B
                      |
                      v
             Potential overlap / duplicate IDs
~~~

### 12.1. Never Change `allocationSize` Independently of Sequence DDL

Some pooled optimizers require database sequence `INCREMENT BY` to match allocation size. There is no universal rule across all providers; verify the generator algorithm, database state, and exact versions.

### 12.2. Do Not Test Only Each Version in Isolation

Old-only and new-only tests passing do not prove **mixed-version coexistence** is safe. Test concurrent old/new inserts against the same DB/sequence with representative schemas.

### 12.3. Never Adjust Sequences While Live Traffic Writes Without a Plan

Altering sequence start/increment/cache in production must account for locks, in-flight allocations, pods holding cached unused ID blocks, and rollback behavior.

### 12.4. Quiescing Writes May Be Necessary

If two allocators cannot be proven compatible, choose a **write freeze / single-writer cutover** instead of rolling mixed writes. A maintenance window is safer than attempting zero downtime without proof.

---

## 13. Distinguishing Technical IDs from Business Identifiers

An Order may carry:

~~~text
id = 108922                   (surrogate PK)
request_id = "req-abc-123"     (idempotency key)
order_number = "SO-2026-052"  (business reference)
~~~

### 13.1. Primary Keys Need Not Be Gapless

Sequence/identity caching, rollbacks, and pooling naturally create gaps. Upgrades should not run scripts to "fill ID gaps" without an explicit business justification.

### 13.2. Unique Business Keys Remain Essential

Two retried requests may receive two distinct technical IDs; a unique `(tenant_id, request_id)` constraint is what enforces command idempotency.

### 13.3. Changing PK Types Is a Major Migration

Switching Long → UUID touches primary keys, foreign keys, join tables, DTOs, APIs, events, analytics, and cache keys. Decouple it from provider upgrades whenever possible.

---

## 14. Data Types: Where Silent Data Corruption Happens

Old and new mappings can differ in storage representation:

| Java Type | What to Check | Risk |
|---|---|---|
| `String` | Length, Unicode, collation | Truncation, altered sorting |
| `BigDecimal` | Precision, scale | Monetary rounding |
| `Instant` | Timestamp precision, timezone | Time skew |
| `LocalDateTime` | Session timezone semantics | Time drift |
| `Enum` | STRING/ORDINAL | Misread status |
| `UUID` | Native UUID/BINARY/CHAR | Wrong column size/ordering |
| `Boolean` | DB representation | 0/1/null misconversion |
| `@Lob` | CLOB/BLOB strategy | Encoding/stream failures |
| JSON/custom | Type descriptors/JDBC mappings | Unreadable payloads |
| `@Convert` | Auto-apply, null handling | Altered ciphertext/values |

### 14.1. Never Switch `EnumType.ORDINAL` to `STRING` Without Migrating Data

A database storing `1` does not turn into `"ACTIVE"` just by editing an annotation. Execute an explicit data migration, reversible if possible.

### 14.2. Time Handling Requires an Explicit Policy

Reading back an `Instant` may lose sub-millisecond precision depending on the DB. Test rules must reflect storage precision and timezone contracts rather than disabling assertions.

### 14.3. Monetary Fields Must Preserve Numeric Integrity

A new provider picking a different JDBC type can alter `BigDecimal` scale or rounding. Use representative edge cases and DB-readback tests.

---

## 15. Planning for JPQL, Criteria, and Native SQL

There are three query layers:

1. **JPQL** targeting the entity model under a standard contract.
2. **Criteria API** constructing typed/untyped query trees.
3. **Native SQL** coupled to a database engine/dialect.

### 15.1. Inventory Queries

Catalog all:
- Named queries.
- Spring Data `@Query` methods.
- Derived repository methods.
- Criteria/Specification builders.
- QueryDSL or custom DSLs.
- Native SQL in repositories/services.
- Stored procedures/functions.
- Bulk `UPDATE`/`DELETE`.
- Locks/hints.
- Paginated/count/search/export queries.

### 15.2. HQL Extensions Are Not Portable JPQL

A Hibernate HQL query may rely on syntax/functions unsupported by EclipseLink. Aim to convert to standard JPQL or isolate in vendor adapters. Never fix parser errors by arbitrarily mutating entity mappings.

### 15.3. Query Result Cardinality

Verify 0/1/many rows, `getSingleResult` exceptions, `getResultList`, `GROUP BY`, and aggregate null semantics. Collection join fetches can multiply rows; do not write business code relying on implicit provider deduplication.

### 15.4. Pagination and Stable Ordering

Count queries and data queries must share identical filters; pageable queries need deterministic `ORDER BY` clauses. When upgrading providers, inspect SQL plans and memory usage for collection fetch joins combined with pagination.

### 15.5. Security Predicates Must Never Disappear

In multi-tenant apps, JPQL/native/bulk paths all require tenant/owner/ACL filters. A provider change that disables a vendor filter is a **security vulnerability**, not merely a query regression.

---

## 16. Schema: Prefer Reviewed Migration Scripts Over Auto-Generation

In production, schemas are usually governed by Flyway, Liquibase, or reviewed DDL workflows.

### 16.1. Never Enable `create-drop` When Booting a New Provider

Settings like `create-drop` belong in disposable tests, **never** in production. Auto-DDL can wipe tables/data or alter column types unexpectedly.

### 16.2. Standard Workflow

~~~text
Existing schema + existing data
             |
             v
   Apply reviewed migration scripts
             |
             v
   Validate table/column/index/FK/sequence
             |
             v
   Bootstrap target provider in validate mode
             |
             v
       Execute compatibility tests
~~~

### 16.3. Classify Schema Diffs

Key differences to check:
- Identity/sequence naming and increments.
- Default schema/catalog.
- Quoted identifiers.
- Unicode/text column widths.
- Temporal precision.
- Decimal/numeric types.
- Join table naming.
- FK `ON DELETE` rules.
- Unique constraints/indexes.
- Partial indexes.
- Nullable/default values.

### 16.4. Maintain a Single Source of Truth

When migration files are the source of truth, provider schema validation should verify against them. Never alter production DDL solely because a provider suggests a different auto-generated layout.

---

## 17. Expand–Migrate–Contract for Zero Downtime

A standard strategy for immediately incompatible schemas is **expand–migrate–contract**.

~~~text
Phase 1: EXPAND
    Add new columns/tables/indexes
    Do not drop old columns
    Old app still reads/writes safely

Phase 2: MIGRATE
    Run backfill, dual-read/dual-write if needed
    Reconcile counts/checksums/business invariants

Phase 3: CUT OVER
    New app reads new path
    Old app stops using old path

Phase 4: CONTRACT
    Drop old schema after rollback window closes
~~~

### 17.1. Example: Converting a Status Column

Initial state:

~~~sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    status_code SMALLINT NOT NULL
);
~~~

Target string status:

~~~sql
ALTER TABLE purchase_order
ADD COLUMN status_name VARCHAR(32);
~~~

Backfill with approved mappings:

~~~sql
UPDATE purchase_order
SET status_name =
    CASE status_code
        WHEN 0 THEN 'CREATED'
        WHEN 1 THEN 'PAID'
        WHEN 2 THEN 'CANCELLED'
        ELSE NULL
    END
WHERE status_name IS NULL;
~~~

### 17.2. Do Not Enforce `NOT NULL` While Backfilling

After backfill, confirm zero unexpected nulls, all writers populate the new column, and constraints are ready. Only then tighten `NOT NULL`/unique or drop the old column.

### 17.3. Dual-Write Carries Risks

When old/new columns must be written in the same transaction, ensure consistent, idempotent logic and reconciliation. Dual-writing across two systems without atomic commits requires an explicit recovery strategy.

### 17.4. Contract Only After the Rollback Window Closes

Dropping old columns prematurely prevents old code from running on rollback. Contract should be an independent release with separate approval rather than bundled with cutover.

---

## 18. Migrating Legacy Data Must Be Verified

A freshly created target schema may pass every CRUD test, while production data contains:

- Legacy enum ordinals.
- Newly invalid nulls.
- Duplicate business keys created by legacy jobs.
- Out-of-range timestamps.
- ID sequences lagging behind max PK.
- Orphan FKs.
- Invalid encodings.
- Unknown discriminator values.
- Legacy serialized custom types.
- Rows inserted by native SQL outside JPA.

### 18.1. Inventory Data Quality

Run reconciliation queries (in permitted environments), for example:

~~~sql
SELECT status_code, COUNT(*)
FROM purchase_order
GROUP BY status_code;
~~~

and:

~~~sql
SELECT MAX(id)
FROM purchase_order;
~~~

### 18.2. Use Sanitized Production-Like Snapshots

Never bring PII, tokens, or payment details into CI. Snapshots must reflect representative values/sizes/cardinality and constraints using proper masking/anonymization.

### 18.3. Backfills Must Be Resumable

Migrations spanning millions of rows may need chunked batches, checkpoints, idempotent retries, lock timeouts, and throttling. Re-running an interrupted script must never corrupt data.

### 18.4. Post-Backfill Reconciliation

Compare row counts, business aggregates, uniqueness, FK integrity, null rates, and checksums/hashes of key fields—never rely solely on SQL affected-row counts.

---

## 19. Transaction Semantics and `@Transactional`

The upgrade plan must clarify **who owns transactions**.

### 19.1. `RESOURCE_LOCAL`

~~~java
EntityTransaction tx = em.getTransaction();
try {
    tx.begin();
    em.persist(order);
    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
~~~

This applies to JPA `RESOURCE_LOCAL`, not directly to Spring/JTA-managed `EntityManager`s.

### 19.2. Spring `@Transactional`

When invoked through a Spring proxy, commit normally happens **after the method body returns**. Commit exceptions surface to the caller at the proxy boundary. Migrations must test rollback rules, checked/unchecked exception policies, transaction propagation, and self-invocation.

### 19.3. JTA

JTA transaction managers have their own recovery/status contracts. Never call `em.getTransaction()` on a JTA-managed `EntityManager`. Applications using XA/distributed resources need deeper migration/recovery plans.

### 19.4. Flush Is Not Commit

`em.flush()` synchronizes changes inside a transaction without guaranteeing commit. If a new provider flushes at a different point while post-commit business state remains accurate, that is not necessarily a regression.

### 19.5. Lost `COMMIT` ACK

Connection drops at the commit boundary can leave outcomes ambiguous. Never retry order creation with a fresh operation key; use idempotency, durable receipts/outboxes, and fresh-connection reconciliation where required.

---

## 20. Locking and Concurrent Updates

Verify two concurrency layers:

- **Optimistic**: `@Version`, `OptimisticLockException`.
- **Pessimistic**: `LockModeType.PESSIMISTIC_WRITE` and related locks/timeouts.

### 20.1. Upgrades Can Shift Exception Timing

Stale version conflicts may surface at `merge`, `flush`, or `commit`. Tests should span the full transaction and inspect root causes rather than asserting an exception occurs on one exact Java line when the spec permits multiple points.

### 20.2. DB Locking Behavior May Differ

A new provider can emit different lock SQL or execution plans. Test lock waits, deadlocks, isolation, timeout mapping, and rollback behavior against the real DB.

### 20.3. Access-Control Races

If ACL policies change while a transaction updates a row, `@Version` on the row does not detect membership revocation. Preserve security contracts and DB policies across provider upgrades.

---

## 21. Caches, Sessions, and Enhancement

Separate:

- First-level persistence context cache.
- Second-level entity cache.
- Query cache.
- Application/HTTP caches.
- Bytecode enhancement/weaving.

### 21.1. L1 Is Scoped per `EntityManager`

Calling `find` for the same PK within one context returns the cached managed instance. A fresh-transaction readback must account for L2 caching if verifying DB state.

### 21.2. L2/Query Caches Are Provider-Dependent

Hibernate and EclipseLink use different integrations and settings. Never treat region factories, concurrency strategies, or query cache TTLs as portable configuration.

### 21.3. Cache Invalidation Correctness

Test:
- Update followed by post-commit read.
- Delete not returning stale results.
- Cross-tenant IDs never colliding.
- Bulk `UPDATE`/`DELETE` not leaving stale cached state out of policy.
- Rolling old/new instances using compatible cache serializers/key versions.

### 21.4. Lazy Loading and Enhancement

Switching providers can change proxy/weaving/bytecode enhancement mechanics. Final entity classes, constructors, access strategies, and lazy basic attributes must be verified against the target spec and provider.

---

## 22. Compatibility with Non-JPA Services

A database is frequently accessed by:
- SQL ETL jobs.
- Reporting/BI.
- CDC pipelines.
- Messaging consumers.
- Legacy applications.
- Stored procedures.
- Admin scripts.
- External integrations.

### 22.1. Do Not Migrate Only the ORM Application

Changing columns/sequences or enum mappings can break an external SQL job even when every JPA test passes. Inventory upstream/downstream dependencies by table and field.

### 22.2. Event Schemas May Depend on ID/Data Types

Changing Order IDs from `Long` to `UUID` requires separate consumer migrations. Maintain event compatibility/serialization contracts across rolling deployments.

### 22.3. Database Triggers and Defaults

A new provider may send explicit `NULL` instead of omitting a column, preventing DB defaults from firing. Test against the actual schema and triggers.

---

## 23. Building a Minimum Test Matrix

| Test Layer | Objective | Pass Condition |
|---|---|---|
| Compile/dependency | API/framework alignment | Zero class/type mismatches |
| Bootstrap | Real persistence unit | Right provider and entity set |
| Mapping | ID/basic/relationships | DB readback and FKs accurate |
| CRUD | persist/find/merge/remove | New transaction sees expected state |
| Transaction | rollback/commit/timeout | No partial writes |
| Constraints | PK/unique/FK | Duplicates/orphans rejected |
| Versioning | Concurrent stale updates | No lost updates |
| JPQL/Criteria | Search/projection/count | Correct cardinality/filters |
| Native SQL | Dialect integration | Results/schema types accurate |
| Pagination | Stable sort/count | No missing/duplicate rows per contract |
| Fetch/cache | Lazy/graph/L2 | No stale/unauthorized rows |
| Security | Tenant/owner/ACL | Zero cross-tenant leaks |
| Migration data | Legacy read/write | Zero semantic corruption |
| Performance | SQL/N+1/batching/latency | Within SLO/budgets |
| Operational | Canary/rollback | Fail-fast and recoverable |

### 23.1. Test Against the Target DB

H2 can cover smoke tests, but sequences, locking, native SQL, collations, and generated keys require a production-equivalent database.

### 23.2. Test Beyond Exact Exception Classes

Spring/providers may translate errors into different exception types. In domain-level tests, assert business meaning and DB effects; at the integration layer check causes/SQLState as needed.

---

## 24. Sample JPA Contract Test with JUnit 5

~~~java
final class JpaTestTx {

    static <T> T execute(
            EntityManagerFactory emf,
            Function<EntityManager, T> action) {

        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();
            T result = action.apply(em);
            tx.commit();
            return result;
        } catch (RuntimeException | Error failure) {
            if (tx.isActive()) {
                try {
                    tx.rollback();
                } catch (RuntimeException cleanup) {
                    failure.addSuppressed(cleanup);
                }
            }
            throw failure;
        } finally {
            em.close();
        }
    }
}
~~~

Imports include `jakarta.persistence.*` and `java.util.function.Function`. This helper is for `RESOURCE_LOCAL` tests; do not use it on JTA/Spring-managed `EntityManager`s.

A business contract test:

~~~java
@Test
void committedOrderCanBeReadFromNewContext() {
    String requestId = UUID.randomUUID().toString();

    Long id = JpaTestTx.execute(emf, em -> {
        PurchaseOrder order =
            buildOrderForTenant(42L, requestId);

        em.persist(order);
        em.flush();

        return order.getId();
    });

    Long storedId = JpaTestTx.execute(
        emf,
        em -> em.createQuery(
            """
            SELECT o.id FROM PurchaseOrder o
            WHERE o.tenantId = :tenantId
              AND o.requestId = :requestId
            """,
            Long.class
        )
        .setParameter("tenantId", 42L)
        .setParameter("requestId", requestId)
        .getSingleResult()
    );

    assertEquals(id, storedId);
}
~~~

`buildOrderForTenant` is a test fixture factory creating valid Order fields, not a JPA API. Tests must run against the target provider and real DB schema.

### 24.1. Why a Fresh Transaction?

To prevent `em.find()` in the same L1 cache from hiding flush/commit or mapping bugs.

### 24.2. Avoid Mixing Newer APIs in Portable Core Tests Targeting Older Specs

If supporting Jakarta Persistence 3.0, avoid calling `getSingleResultOrNull()` in shared test code compiled against that API. Isolate version-specific tests by API profile.

---

## 25. Testcontainers and Database Matrix

Testcontainers runs the real DB engine in integration tests. A Spring Boot test example:

~~~java
@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class OrderPersistenceTest {

    @Container
    static PostgreSQLContainer<?> db =
        new PostgreSQLContainer<>("postgres:16");

    @DynamicPropertySource
    static void configure(
            DynamicPropertyRegistry registry) {

        registry.add(
            "spring.datasource.url",
            db::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            db::getUsername
        );
        registry.add(
            "spring.datasource.password",
            db::getPassword
        );
    }
}
~~~

The image version in this example is not a fixed recommendation; use the DB engine/version matching production. Align Spring dependencies/annotation imports with the target framework version.

### 25.1. `@DataJpaTest` Usually Rolls Back by Default

`flush()` inside a `@DataJpaTest` does not prove durable commit. For committed-state tests, use `TransactionTemplate` or `TestTransaction`/appropriate test-level transaction configuration.

### 25.2. One Container Does Not Simulate Everything

Primary/replica lag, failover, sharding, network partitions, and XA recovery require dedicated test environments if the application depends on them.

---

## 26. Strategy for Running Two Providers Side by Side to Compare

A safe non-production workflow:

~~~text
Baseline build/profile
   JPA API A + Provider A + DB schema S
             |
             v
      Shared contract suite
             |
             v
        Baseline results

Target build/profile
   Target API + Provider B + same schema S
             |
             v
      Shared contract suite
             |
             v
        Compare results
~~~

### 26.1. Never Put Both Providers on the Runtime Classpath Accidentally

If the classpath contains two implementations, service discovery may pick an unexpected provider. Specify an explicit provider and assert runtime identity.

### 26.2. Run Equivalent Test Fixtures

Schemas, data distributions, transaction boundaries, feature flags, and DB versions must share the same baseline for meaningful comparison.

### 26.3. Distinguish Valid Differences from Regressions

Provider A emitting 3 queries vs. B emitting 4 queries may be a performance finding rather than a behavioral bug if data is accurate. Conversely, B dropping a tenant predicate is a security regression even with fewer queries.

---

## 27. Performance Baseline Before Migration

Select representative use cases:

- Create 1 Order + 10 Lines + Outbox.
- Load Order details.
- List 50 Orders via DTO projection.
- Multi-criteria search filter.
- Export 100,000 rows in chunks.
- Bulk update 1,000 rows.
- Concurrent order creation.
- Optimistic lock conflicts.
- Soft-deletes and counts.
- Warm/cold cache reads.

### 27.1. Metrics to Measure

| Metric | Why |
|---|---|
| Requests/s and p95/p99 latency | Customer experience |
| JDBC SQL executions/batches | N+1 and write-path regressions |
| DB CPU/WAL/redo | Data write cost |
| Lock waits/deadlocks | Transaction contention |
| Connection pool waits | Saturation |
| Heap/GC | Entity graphs/caches |
| Sequence allocations | ID generator compatibility/performance |
| SQL errors/rollback rates | Persistence correctness |
| Cache hits/staleness | Read consistency |
| Outbox lag | Downstream consistency |

### 27.2. Set Thresholds Before Measuring

Illustrative example:

~~~text
- Zero cross-tenant leakage or duplicate Orders.
- P95 order-create latency stays within signed SLO threshold.
- SQL count for list endpoint stays within guardrail.
- DB CPU/locks remain in safe operating band.
- Error/retry rates stay within canary baseline tolerance.
~~~

Real thresholds must reflect service SLOs/load tests; never copy arbitrary numbers across applications.

### 27.3. Verify Driver/Provider Batching

`IDENTITY` often restricts ORM INSERT batching in certain Hibernate paths; `SEQUENCE` with pooled allocation can perform better. Verify actual batch executions rather than assuming `batch_size` works automatically.

---

## 28. Readiness Gates: Advance Only with Evidence

A phased plan:

| Gate | Objective | Blockers (Do Not Proceed If) |
|---|---|---|
| G0 – Scope | Lock target/invariants/risks | Missing owner or architecture inventory |
| G1 – Compile/Bootstrap | Run right stack | API/provider mismatch |
| G2 – Correctness | Portable/extension tests pass | Data/transaction/security regression |
| G3 – Migration rehearsal | Legacy schema/data migrate cleanly | Backfill fails reconciliation |
| G4 – Performance | Meet budgets | N+1/locks/latency breach SLO |
| G5 – Rollback | Able to revert/roll forward | No recovery path |
| G6 – Canary | Stable production evidence | Error/correctness alerts |
| G7 – Cutover | Shift 100% traffic | Mixed-version gap/collision |
| G8 – Contract | Remove old schema/config | Old consumers remain / rollback window open |

### 28.1. Go/No-Go Requires Accountable Owners

Database migration owners, service owners, SRE, and security/compliance where relevant must understand what they are approving. Never let "green tests" substitute for business sign-off on irreversible changes.

### 28.2. Never Bypass a Gate for a Deadline

If mixed-version sequence allocator writes are not proven compatible, do not force a rolling deployment just for zero downtime. Choose a maintenance cutover or redesign.

---

## 29. Environment-by-Environment Rollout Plan

A progression:

1. **Developer sandbox**: compile, bootstrap, adjust APIs/extensions.
2. **Ephemeral integration DB**: portable JPA contracts and constraints.
3. **Production-like staging**: migration scripts, sanitized legacy data, load tests.
4. **Pre-production rehearsal**: cutover sequence, rollback, operational runbook.
5. **Production canary**: small traffic subset if architecture allows.
6. **Progressive rollout**: scale traffic or pods while watching metrics.
7. **Post-cutover monitoring**: maintain alerts and reconciliation.
8. **Contract cleanup**: remove legacy paths once the rollback window closes.

### 29.1. Never Mirror Production PII to Staging Arbitrarily

Use synthetic/sanitized datasets with access controls. Test data security is part of the migration plan.

### 29.2. An Environment Named "Staging" Is Not Automatically Enough

Compare DB versions, collations, constraints, indexes, pools, load patterns, and transaction managers. A tiny staging instance can miss sequence/lock hotspots.

---

## 30. Canary When Multiple App Instances Share One DB

Canary is not always safe for persistence upgrades.

~~~text
Production:
   Old pod A ─┐
   Old pod B ─┤
   New pod C ─┴──> Shared database
~~~

### 30.1. Mixed-Write Risks

The new pod may:
- Allocate IDs via a different generator.
- Write a new status format.
- Omit updating a legacy column.
- Publish a new event schema.
- Change lock/version semantics.
- Write incompatible entries to shared caches.

### 30.2. Prerequisites for Canary

- Backward/forward compatible schema.
- Concurrently compatible ID generators.
- Old code can read rows written by new code.
- New code can read rows written by old code.
- Compatible event/DTO/cache formats.
- Transaction/business invariants verified via mixed-version tests.

### 30.3. When Prerequisites Are Not Met

Use write-quiesce, blue/green with controlled switchover, or a maintenance window with rollback. Never assume "canary = low traffic so low risk" for data corruption.

---

## 31. Feature Flags, Dark Launches, and Shadow Reads

Sometimes the target provider can be run to **shadow-read** the same data without writing to production.

### 31.1. Shadow Reads

Compare normalized DTO outputs between baseline and target, stripping unstable fields like internal proxy classes, SQL aliases, or execution timestamps.

### 31.2. Avoid Data Leaks via Shadow Pipelines

Shadow requests require production-equivalent authentication/tenant scoping, log redaction, and data-access controls. Never copy raw PII to out-of-policy monitoring stores.

### 31.3. Shadow Writes Are Dangerous

Do not "trial write" to production hoping to roll everything back: triggers, sequences, external side effects, or locks leave real impact. Use isolated DBs, disposable tenants, or transaction-safe sandboxes with dedicated threat assessments if shadow writes are needed.

### 31.4. Feature Flags Do Not Replace Schema Migrations

Toggling off a feature flag does not restore a dropped column. Keep independent versioning/rollback plans.

---

## 32. Zero-Downtime Scenario with an Expand-Only Schema

An illustrative plan:

~~~text
Release N:
   Add new nullable columns/indexes
   Keep legacy behavior
   Verify old apps continue working

Release N+1:
   Deploy code reading old+new
   Backfill gradually
   Compare old/new fields

Release N+2:
   Enable new provider/API behavior
   Dual-write fields if contract requires
   Monitor correctness and latency

Release N+3:
   Disable old readers/writers
   Verify rollback window expired

Release N+4:
   Drop legacy schema/config
~~~

Release labels are illustrative. Smaller systems may merge steps without concurrency risk; complex systems may need extra phases.

### 32.1. Adding Indexes Is Not Always Instantaneous

Some DBs support online/concurrent index builds with caveats. Verify lock behavior and resource usage; never assume a large `CREATE INDEX` leaves live traffic untouched.

### 32.2. Backfills Need Pacing

Backfilling millions of rows can spike replication lag, WAL, lock contention, and cache pressure. Cap batch sizes and concurrency, checkpoint progress, and monitor metrics.

---

## 33. Write-Freeze Procedure When Mixed-Version Writes Are Unsafe

If provider versions use incompatible ID allocators/schemas:

1. Switch the system to reject **new writes** per business contract.
2. Stop workers, schedulers, and async consumers writing to the target DB.
3. Wait for in-flight transactions to finish or time out safely.
4. Record checkpoints: DB backup/snapshot, sequence state, migration version.
5. Apply required config/schema migrations.
6. Deploy the target binary uniformly across writers.
7. Smoke-test create/update/delete with controlled data.
8. Run reconciliation/uniqueness/foreign-key checks.
9. Re-open writes progressively and monitor.
10. On failure, execute the rehearsed rollback/restore plan.

### 33.1. Read-Only HTTP Does Not Mean Zero System Writes

Background workers, CDC repair jobs, scheduled maintenance, retry queues, and integration jobs can still write. Inventory every writer.

### 33.2. Do Not Lose Queued Operations

When stopping workers, track in-flight jobs, ack status, idempotency keys, and replay behavior to resume safely.

---

## 34. Rollback: Three Distinct Levels

1. **Binary rollback**: redeploy the old app/provider version.
2. **Configuration rollback**: revert settings, flags, datasource routing, cache region options.
3. **Data/schema rollback**: reverse migrations or restore snapshot/PITR/roll-forward repair.

### 34.1. Binary Rollback Is Safe Only When Old Code Reads New Writes

If the target provider wrote a new enum representation or altered primary key schemas, redeploying the old binary may boot yet misprocess data.

### 34.2. Data Rollback Can Lose Valid Writes

Restoring a snapshot from 10 minutes earlier can wipe valid Orders/Payments committed in that window. Evaluate RPO/RTO, event replay, reconciliation, and business approval—never treat restore as harmless.

### 34.3. Forward-Fix Can Be Safer Than Reverse DDL

Once a schema/data migration is irreversible, preserving a compatibility layer and shipping a forward-fix on the target may carry less risk than dropping new fields/reverting types.

### 34.4. Document "Point of No Automatic Rollback" Criteria

Examples:
- New rows are incompatible with the old binary.
- Sequence allocator changed and old pods must no longer allocate IDs.
- Old column was dropped.
- Provider-specific serialized cache format changed.
- Data transform discarded source information.

These criteria must be documented in the rollback runbook prior to production.

---

## 35. Risk Analysis by Likelihood × Impact

Illustrative risk register:

| Risk | Early Signal | Impact | Mitigation |
|---|---|---|---|
| javax/jakarta mismatch | `NoClassDefFoundError`/bootstrap fail | Service unavailable | Dependency alignment + smoke tests |
| Wrong provider chosen | Wrong runtime implementation | False-green tests | Assert provider identity |
| Sequence allocator overlap | Duplicate PK/unique error | Data correctness | Mixed-version tests/write freeze |
| Enum mapping change | Misread statuses | Business corruption | Data migration/readback |
| N+1 after upgrade | SQL count/p99 spike | Performance | Fetch plans + benchmarks |
| ACL filter dropped | Cross-tenant results | Security incident | Negative authorization tests |
| Bulk DML semantics shift | Missing audit/version checks | Data consistency | Explicit DML contract tests |
| Stricter query parser | Startup/query exceptions | Endpoint errors | Named query execution suite |
| Incompatible cache keys | Stale/cross-tenant cache | Data leak | Cache migration/namespacing/disable |
| Rolling schema incompatibility | Old pods fail on new rows | Outage | Expand–contract |
| Backfill causes locks | Waits/replica lag | Latency/outage | Throttle, monitor, pause |
| Rollback fails | Old code cannot read new data | Prolonged incident | Rehearsal + forward-fix plan |

### 35.1. Assign an Owner to Every Risk

Each major risk needs an accountable person, status, and mitigation evidence. Avoid vague entries like "team will check" lacking an owner or metric.

---

## 36. Investigation Runbook When Canary Fails

### Step 1. Identify the Layer

- Compile/bootstrap?
- Datasource/driver?
- Query parsing?
- Schema/sequences?
- Transactions/locking?
- Cache/fetching?
- Security/tenants?
- Data representation?

### Step 2. Isolate

Compare baseline and target with matching requests/tenants/schemas and correlation IDs. Never log raw secrets or PII.

### Step 3. Verify Correctness

If there are signs of duplicate business effects, unauthorized access, or corrupted writes, **halt traffic/write scaling immediately per runbook**. Minor performance bugs can be tuned, whereas data corruption/leaks are an immediate no-go.

### Step 4. Inspect Operational Metrics

DB error rate, locks, sequence usage, slow queries, p99, connection pools, CPU/GC, outbox lag.

### Step 5. Decide

- Keep canary isolated for investigation if impact is bounded and safe.
- Roll back binary if schema/data remain compatible.
- Disable write paths if mixed-version/collision risk exists.
- Execute controlled forward-fix if rollback is unsafe.
- Recover data via DBA/business reconciliation if corruption occurred.

### Step 6. Record Postmortem Evidence

Version combination, migration ID, timestamps, fault window, data impact, fix/rollback, and new regression tests.

---

## 37. Production Go/No-Go Criteria

A release should be approved only when:

- Runtime implementation and API versions are verified.
- Portable contract suite passes on target.
- Vendor extension changes are reviewed.
- Production migration scripts have been rehearsed.
- Legacy data reads/writes accurately.
- ID generators have a mixed-version plan or write freeze.
- Query/count/pagination/ACL tests pass.
- Optimistic locks and DB constraints pass.
- No known data corruption/security blockers exist.
- Load/performance budgets meet targets.
- Cache/connection pool metrics are healthy.
- Backfill has checkpoints and pause/resume paths.
- Rollback or roll-forward runbook has been rehearsed.
- Owners/SRE/DBA know how to monitor and halt rollout.

### 37.1. "Manually Tested One Endpoint" Is Insufficient

The persistence layer serves many paths: workers, exports, bulk jobs, scheduled tasks, and events. Every critical writer/reader must be covered in the plan.

---

## 38. Illustrative Work-Stream Roadmap

Exact timelines are not mandatory, yet work can be divided into phases:

| Phase | Key Activities | Deliverable |
|---|---|---|
| Kickoff | Scope, owners, invariants, risks | Approved charter |
| Inventory | Dependencies, schemas, extensions | Current-state report |
| Target selection | Supported compatibility combinations | Target matrix |
| Standard refactor | javax→jakarta, remove extensions | Build/runtime profiles |
| Data planning | DDL, ID generators, backfill | Migration scripts |
| Compatibility testing | CRUD/queries/transactions/ACL | Test evidence |
| Performance testing | SQL/p95/p99/lock budgets | Performance report |
| Rehearsal | Cutover, rollback, data reconciliation | Runbook evidence |
| Canary/rollout | Progressive deployment/monitoring | Production telemetry |
| Closure | Contract old schema, docs | Final sign-off |

### 38.1. Never Ship on Schedule Alone If Gates Fail

When hitting a data blocker, return to investigation and testing; never proceed to rollout solely because a target date arrived.

---

## 39. Concise Change Plan Template for Review

~~~text
CHANGE ID:
SERVICE / DATABASE:
OWNER:
CURRENT JDK / API / PROVIDER / DRIVER / DB:
TARGET JDK / API / PROVIDER / DRIVER / DB:

BUSINESS INVARIANTS:
  - ...
  - ...

CODE CHANGES:
  - Namespace/API:
  - Provider extensions:
  - Queries:
  - Mapping/converters:

DATA/SCHEMA:
  - DDL migration:
  - Backfill:
  - Sequence/ID allocation:
  - Legacy compatibility:

TEST EVIDENCE:
  - Portable suite:
  - DB-specific suite:
  - Concurrency:
  - Tenant/ACL:
  - Performance:

DEPLOYMENT:
  - Expand schema:
  - Mixed-version compatibility:
  - Canary/write freeze:
  - Cutover:
  - Monitoring window:

GO / NO-GO:
  - Conditions:
  - Approvers:

ROLLBACK / FORWARD FIX:
  - Binary compatibility:
  - Schema/data restore:
  - RPO/RTO:
  - Reconciliation:

POST-CUTOVER:
  - Metrics:
  - Cleanup:
  - Lessons learned:
~~~

This template spares reviewers from guessing "does upgrading the provider change DB sequences?" or "who owns verifying legacy data?"

---

## 40. Common Anti-Patterns

| Anti-Pattern | Why Dangerous | Proper Alternative |
|---|---|---|
| Swapping dependency and deploying at once | Unknown runtime/DDL effects | Inventory + gates |
| Changing only `javax` imports | Misses framework/metamodel/XML alignment | Module-by-module migration |
| Mixing multiple provider JARs | Runtime may pick wrong one | Explicit implementation |
| Assuming API version alone suffices | Provider/driver/DB require support matrices | Target combination |
| Upgrading DB and provider simultaneously | Hard to isolate regressions | Separate axes when possible |
| Enabling `create-drop` to "fix schema" | Can wipe production data | Reviewed migrations |
| Changing `allocationSize` during rolling deploy | ID collision risk | Proven generator compatibility |
| Testing only on clean schemas | Legacy data goes untested | Data rehearsal |
| Using H2 as proof for all DBs | Dialects/locks differ | Production-like DB |
| Testing only GET endpoints | Mutations/rollbacks may fail | Full CRUD/transactions |
| Skipping bulk/native query tests | Bypass filters/callbacks | Explicit coverage |
| Ignoring ACL after provider switch | Data leaks | Tenant negative tests |
| Comparing exact SQL text only | False regressions | Behavioral contracts |
| Skipping performance budgets | N+1 surfaces in production | SQL + latency budgets |
| Skipping canary mixed-write tests | Key/schema compatibility gaps | Mixed-version tests |
| Treating rollback as just binary redeploy | Old code misreads new data | Data/schema rollback plan |
| Dropping old columns too early | Loses rollback path | Expand–contract |
| Backfilling in one giant transaction | Locks/WAL/rollback cost | Chunks/checkpoints |
| Ignoring cache observability | Stale/cross-tenant data | Cache migration tests |
| Overlooking background workers | Old writers keep writing | Full writer inventory |
| Disabling failing tests to pass gates | Masks correctness regressions | Root-cause + fix |

---

## 41. Practice Exercises

### Exercise 1. Is upgrading a provider just changing a Maven/Gradle dependency?

**Answer:** No. Check API/framework/driver/DB combinations, mappings, SQL, transactions, schemas, caches, performance, and rollbacks.

### Exercise 2. Changing `javax.persistence.EntityManager` to `jakarta.persistence.EntityManager`

An older library still accepts the `javax` type. Can it be used directly?

**Answer:** There is no binary compatibility between the two types; a compatible version/module/adapter is required.

### Exercise 3. Must every `javax` package change to `jakarta`?

**Answer:** No. Java SE packages such as `javax.sql.DataSource` are not part of the Jakarta Persistence namespace migration.

### Exercise 4. The new provider boots successfully

Is that enough for go/no-go?

**Answer:** Not yet. Test CRUD/queries, schema/data, locks, security, and performance evidence.

### Exercise 5. The new provider alters `GenerationType.AUTO`

**Answer:** Inspect the actual generator and sequence/identity DDL, IDs, batching, and mixed-version behavior.

### Exercise 6. `allocationSize` changes from 1 to 50

Can old and new pods roll out concurrently right away?

**Answer:** No, unless allocators and DB sequence settings are proven compatible. A write freeze may be required.

### Exercise 7. Legacy enums stored as ordinals

Can switching to `STRING` be done solely via annotation?

**Answer:** No. Requires data backfill/mapping and a rollback plan.

### Exercise 8. Legacy data has nulls while target mapping is `NOT NULL`

**Answer:** Audit data quality and fix/backfill before tightening constraints.

### Exercise 9. A Hibernate `@Filter` does not exist in the new provider

**Answer:** Replace with a portable query/security layer or DB RLS tested across all read/write paths.

### Exercise 10. A JPQL query previously used an HQL extension

**Answer:** Rewrite as portable JPQL or isolate in a provider adapter; test parsing and behavior on target.

### Exercise 11. Switching providers reduces SQL count

Is it guaranteed faster?

**Answer:** No. Measure p95/p99, DB CPU, locks, network, memory, and correctness.

### Exercise 12. `@DataJpaTest` flushes then clears

Has test data committed?

**Answer:** Usually not; test transactions roll back by default at test end.

### Exercise 13. Target provider changes `INSERT` order

**Answer:** It is a regression only if it violates FKs/constraints/business state or budgets; do not enforce exact SQL order unguaranteed by the spec.

### Exercise 14. Old app cannot read new statuses

**Answer:** Binary rollback is unsafe. Require expand–contract/dual-read or a forward-fix plan.

### Exercise 15. Data backfill is interrupted mid-run

**Answer:** Use checkpoints/chunks/idempotent retries rather than re-running blindly and risking duplicates/corruption.

### Exercise 16. User T1 sees T2's row after upgrade

**Answer:** Security no-go; halt rollout, inspect vendor filters/native SQL/cache/tenant scoping, and remediate.

### Exercise 17. Testcontainers using H2 instead of PostgreSQL

**Answer:** H2 cannot prove PostgreSQL-specific SQL/locks. Use a representative DB engine/version.

### Exercise 18. Switching `Long` PK to `UUID` in the same upgrade

**Answer:** Major data/API migration; separate releases if possible, accounting for FKs/events/caches/mixed writers.

### Exercise 19. `@Version` stale update fails at commit instead of merge

**Answer:** Timing can differ; test across the entire transaction and verify final DB state.

### Exercise 20. Old/new providers share an L2 cache

**Answer:** Verify formats/keys/invalidation; consider separating cache namespaces and warming up cleanly.

### Exercise 21. Low-traffic canary sharing a sequence

**Answer:** Even low traffic carries collision/mixed-allocator risk; test before canary.

### Exercise 22. A background worker was forgotten

**Answer:** It may keep writing legacy schema/IDs; inventory all writers and include them in the cutover plan.

### Exercise 23. Restoring a database snapshot

**Answer:** Can lose valid new writes; requires RPO/RTO, reconciliation/approval, and must never be viewed as a harmless rollback.

### Exercise 24. New provider query count jumps from 4 → 104

**Answer:** Investigate N+1/fetch plans, compare latency and SLOs; do not stop at passing CRUD tests.

### Exercise 25. Dropping old columns right after cutover

**Answer:** Blocks rollbacks. Contract only after the rollback window closes and legacy readers/writers stop.

### Exercise 26. Provider property is ignored yet the app still runs

**Answer:** Verify real behavior such as batching/fetch/timeouts; vendor-specific configs are not portable.

### Exercise 27. Testing only a single tenant

**Answer:** Misses cross-tenant leaks; seed T1/T2 and owner/ACL negative cases.

### Exercise 28. New JPA API while metamodel compiler still uses `javax`

**Answer:** Annotation processor mismatch; upgrade the processor and rebuild generated sources.

### Exercise 29. Auditing schema using the new provider's auto-DDL

**Answer:** Never treat generated DDL as the source of truth if migrations manage the schema; diff and review against the real schema.

### Exercise 30. Making the go/no-go decision

**Answer:** Base it on correctness, data reconciliation, compatibility, performance, rollout/rollback readiness, and owner sign-off—not deadlines alone.

---

## 42. Pre-Approval Upgrade Checklist

1. Is the change category clearly defined: API/provider/platform/DB?
2. Are owners, business invariants, and service scope documented?
3. Are all writers/readers inventoried?
4. Is the target support matrix verified?
5. Are exact runtime versions recorded?
6. Is the dependency BOM/lock reproducible?
7. Are `javax`→`jakarta` packages/XML/metamodels addressed?
8. Are provider extensions inventoried?
9. Is there a plan for custom types/converters/listeners?
10. Have ID/composite key/association mappings been reviewed?
11. Are schema diffs and migration scripts ready?
12. Is there a plan for enum/timezone/decimal/UUID data?
13. Has legacy data been checked on staging?
14. Are backfill checkpoints and reconciliation ready?
15. Is sequence/generator compatibility assured?
16. Are mixed-version writes proven safe or is a write freeze planned?
17. Are portable CRUD/transaction tests present?
18. Are optimistic locking and unique/FK constraints tested?
19. Are JPQL/Criteria/native/bulk suites present?
20. Are tenant/ACL negative tests present?
21. Are fetching, caches, and lazy behavior tested?
22. Are Spring/JTA transaction boundaries tested?
23. Are production-like Testcontainers databases used?
24. Are baseline and target performance measurements captured?
25. Are SQL/N+1/p95/p99/lock budgets set?
26. Has staging rehearsal run on representative data?
27. Does the canary/rollout plan have halt triggers?
28. Are binary/config/schema/data rollbacks addressed?
29. Are RPO/RTO and data-restore ownership defined?
30. Is old-app readability of new writes tested if binary rollback is planned?
31. Are outbox/consumer/event compatibility plans ready?
32. Are auditing and security logging in place?
33. Is an incident/reconciliation runbook ready?
34. Are producer/consumer/DB metrics monitored?
35. Is go/no-go approval explicit?
36. Is the timing for dropping old schemas/configs defined?
37. Are post-cutover verification and incident reviews scheduled?
38. Are remaining vendor dependencies documented?

---

## 43. End-to-End Workflow

~~~text
                 Provider / Jakarta Persistence upgrade request
                                    |
                                    v
                          Inventory + business invariants
                                    |
                                    v
                          Select supported target stack
                                    |
                                    v
                          Compatibility impact analysis
                                    |
                 +------------------+------------------+
                 |                                     |
                 v                                     v
          Code/API namespace                      Data/DDL impact
          + vendor extensions                     + ID generators
                 |                                     |
                 +------------------+------------------+
                                    |
                                    v
                          Contract/integration tests
                                    |
                                    v
                      Legacy data + schema rehearsal
                                    |
                                    v
                        Performance + mixed-version tests
                                    |
                                    v
                        Rollback/forward-fix ready?
                               /             \
                              No             Yes
                              |               |
                              v               v
                       Rework / hold     Go/no-go approval
                                              |
                                              v
                                   Canary or write-freeze cutover
                                              |
                                              v
                                 Production verification/monitoring
                                              |
                                              v
                                Contract obsolete schema/config
~~~

### 43.1. Zero Downtime Never Outranks Correctness

If two providers cannot write safely against the same sequence/schema, a controlled maintenance window is the right choice over a mixed deployment risking duplicate keys or lost data.

### 43.2. Close the Migration Only After Data Reconciliation

A green deployment in the orchestration platform does not mean the migration is finished. Close the change only after invariants, queries, transaction behavior, security, performance, and rollback/closure plans are verified.

---

## 44. Summary

**Planning a JPA provider or Jakarta Persistence upgrade is a data-system change, not merely a build dependency update.** Key takeaways:

1. Separate **API**, **provider**, **framework/platform**, **JDK**, **driver**, and **database**; select supported combinations rather than isolated versions.
2. Inventory actual runtime/dependency graphs, including legacy modules, jobs, custom types, caches, query hints, and build-time enhancement.
3. Transition `javax.persistence` to `jakarta.persistence` deliberately; update XML/metamodels/third-party integrations beyond source imports.
4. Review mappings, generated IDs, sequence allocations, enum/time/decimal types, and native queries against the **existing production schema**.
5. Use **reviewed migrations**, plus expand–migrate–contract when old/new binaries must coexist.
6. Test **mixed-version writes**, especially ID generators and event/data representations, before canary/rolling deployments.
7. Maintain portable contract suites, provider/database-specific suites, Testcontainers, and concurrency tests; verify durable state from a fresh transaction.
8. Enforce tenant/ACL predicates, uniqueness, FK integrity, optimistic locking, and idempotency as non-negotiable invariants.
9. Measure SQL counts, batching, locks, p95/p99, caches, and DB resource usage to block performance regressions.
10. Design rollbacks **for binaries, configuration, schemas, and newly written data**, with explicit RPO/RTO/reconciliation; never assume redeploying old code suffices.
11. Gate each stage on go/no-go criteria, owners, observability, incident runbooks, and explicit contract timing for legacy schemas.
12. Keep legacy configs/columns until the rollback window expires and all consumers/writers have moved off them.

A successful upgrade is one where **the application continues reading accurately, writing accurately, enforcing concurrency properly, leaking zero data, and recovering cleanly on failure**. When a plan defines how to prove each of those properties before production, changing providers or upgrading Jakarta Persistence becomes a controlled engineering change rather than an experiment on live data.
