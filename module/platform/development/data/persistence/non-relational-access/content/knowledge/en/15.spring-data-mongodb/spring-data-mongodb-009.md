# Intentional Index Management and Avoiding Auto-Creation Assumptions

A Java developer sees `@Indexed(unique = true)` on a Spring Data MongoDB entity and concludes: "MongoDB already prevents duplicate emails." That conclusion **can be wrong**. An annotation is **metadata declaring desired index intent**; an index only protects data once it is successfully built on the right collection with the expected options. If the application has automatic index creation disabled, lacks index migrations, or index creation failed, `save()` calls can still write two documents with the same email.

This lesson belongs to the **Spring Data MongoDB** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module, which guides Java applications accessing document, key–value, wide-column, and graph models via MongoDB, Redis, Cassandra, and Neo4j. Here we focus on **intentional index management in Spring Data MongoDB**: query-driven design, accurate annotation semantics, automatic vs. programmatic index creation, verifying actual database state, migration planning, and controlling performance, durability, and consistency. Principles around data constraints and query protection remain useful when evaluating other NoSQL stores, though their APIs and indexing capabilities **are not the same** as MongoDB's.

> **Core principle:** `@Indexed` or `@CompoundIndex` is not proof that an index exists. An **active database index** is the basis for expecting unique constraints and query optimization. Both index existence and whether queries actually **use** it must be verified independently.

## 1. Indexes Are Part of the Storage Contract, Not Just Optimization

MongoDB creates an index on `_id` by default. Additional indexes serve two purposes:

1. **Finding data faster:** filtering by `tenantId`, `status`, `createdAt` and sorting newest orders first.
2. **Enforcing invariants:** preventing two active accounts in the same tenant from sharing the same `emailNormalized`.

These two needs are related yet cannot substitute for one another. Dropping a search index may leave an API returning correct results while scanning huge numbers of documents. Dropping a **unique index** relied upon for business key integrity allows concurrent requests to create **corrupt data**.

| Goal | Example Query / Invariant | Suggested Index | Risk If Missing |
| --- | --- | --- | --- |
| Lookup by ID | `findById("u42")` | `_id` (created by MongoDB by default) | Missing object by ID is a business outcome; never create a redundant index duplicating `_id` |
| Find tenant profiles | `tenantId=t1, active=true` | Compound index per access pattern | Scans many profiles before filtering |
| Latest orders feed | `tenantId=t1,status=PAID`, sort `placedAt DESC,_id DESC` | `{tenantId:1,status:1,placedAt:-1,_id:-1}` | Expensive sorts, slow deep offsets |
| Unique email per tenant | At most one `active=true` user per email per tenant | Unique compound + partial filter if aligned with policy | Race creates duplicate accounts |
| Expire profiles by deadline | `purgeAfter` marks date eligible for deletion | TTL on a BSON Date field | Never purges, or misunderstands deletion timing |
| Location / full-text queries | Proximity search / keyword search | 2dsphere / text index where supported | Commands may fail or miss latency targets |

**More indexes are not always better.** Every insert, update, or delete may have to maintain associated indexes; indexes consume memory and disk, adding work for replication, backups, and migrations. Index design must stem from **real queries, real data, and business invariants**.

## 2. Three Layers to Distinguish in Spring Data MongoDB

```mermaid
flowchart TD
    A["Java entity: @Document, @Indexed, @CompoundIndex"] --> B["Spring Data mapping metadata / IndexResolver"]
    B --> C{"Is an index-creation workflow enabled?"}
    C -->|Yes| D["Send createIndexes/createIndex to MongoDB"]
    C -->|No| E["Metadata exists only in source code"]
    D --> F{"Server creates/acknowledges index?"}
    F -->|Yes| G["Index present in collection"]
    F -->|Error| H["Index fails contract; fix and verify"]
    G --> I["Inspect getIndexes/getIndexInfo"]
    I --> J["Use explain to measure query plan"]
```

**Layer 1 — Entity Metadata:** `@Indexed` and `@CompoundIndex` state intent. They do not issue database DDL commands whenever you call `save`.

**Layer 2 — Creation/Update Process:** this may be auto-creation when enabled, deliberate `IndexOperations` calls, migration jobs, or operational scripts. Many production systems use independent migrations to control timing and cluster load.

**Layer 3 — Actual State and Execution Path:** `getIndexes()` proves the index exists; `explain` shows whether MongoDB chooses it for a specific query. An existing index may still be ignored due to mismatched filters, sort order, collation, selectivity, or shard routing.

Never infer from `findByEmail(...)` on a repository that Spring automatically creates an index on `email`. **Repository method names describe query construction**, not DDL.

## 3. Since Spring Data MongoDB 3.0: Auto-Index Creation Is Off by Default

Per Spring Data MongoDB documentation, starting in **3.0** annotation-based index creation **must be explicitly enabled**; it is **off by default**. This prevents uncontrolled index creation from impacting collection lifecycles and performance. When enabled, Spring Data may create indexes for initial `@Document` entities on startup and when an entity type is first accessed. It is not meant as a full migration tool.

### 3.1. Configuration in Spring Boot

Example `application.yml` when a team chooses **not** to auto-create indexes at runtime:

```yaml
spring:
  data:
    mongodb:
      auto-index-creation: false
```

This explicit configuration fits when indexes are managed via an independent migration process. If a development environment genuinely wants Spring Data to auto-create indexes for experimentation, it can explicitly enable:

```yaml
spring:
  data:
    mongodb:
      auto-index-creation: true
```

**Enabling it in development does not mean enabling it in production.** Multiple instances starting simultaneously may all race to check/create indexes, turning migrations into deployment side effects. Creating a unique index on a collection that already has duplicates will fail. Building indexes on large collections carries distinct operational costs and prerequisites.

Verify property names and auto-configuration behavior against the **Spring Boot/Spring Data versions in use**, especially if the app defines a custom `MongoMappingContext`, `MongoTemplate`, or overrides auto-configuration.

### 3.2. Manual MongoDB Configuration in Java

When extending `AbstractMongoClientConfiguration`, override:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.config.AbstractMongoClientConfiguration;

@Configuration
public class MongoConfiguration extends AbstractMongoClientConfiguration {
    @Override
    protected String getDatabaseName() {
        return "learning";
    }

    @Override
    protected boolean autoIndexCreation() {
        return false;
    }

    // MongoClient, credentials, URI, TLS, and other settings
    // are managed by environment/infrastructure configuration.
}
```

If the project configures `MongoClient` and mapping differently, inspect the project's actual configuration path; **never** add a duplicate configuration class causing bean collisions just to "turn on indexes". Returning `false` signals that indexes are managed **outside automatic annotation processing**.

### 3.3. Why You Cannot Rely Solely on Auto-Index

Spring Data documentation explicitly notes that automatic creation does not guarantee recreating indexes if a collection is dropped and recreated **while the application is running**. Furthermore, auto-creation does not solve:

- Migrating from an old index to a new index with different names, keys, collations, or options.
- Deduplicating dirty records before creating a unique index.
- Planning index builds across large collections on multiple replicas/shards.
- Monitoring progress, rollbacks, and readiness gates before traffic ramps up.
- Ensuring all deployment environments share the **exact approved index specification**.

Thus, auto-index can help in exercises or tiny apps, while production demands an **explicit operational and verification contract**.

## 4. Declaring Entity Indexes: Reading Annotation Semantics Accurately

Suppose a learner profile service enforces this policy: normalized email must be unique among **active accounts in the same tenant**; soft-deleted accounts may be retained temporarily for recovery.

```java
import java.time.Instant;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.MongoId;
import org.springframework.data.mongodb.core.mapping.FieldType;
import org.springframework.data.mongodb.core.index.CompoundIndex;
import org.springframework.data.mongodb.core.index.Indexed;

@Document(collection = "users")
@CompoundIndex(
    name = "uq_active_email_by_tenant_v1",
    def = "{ 'tenantId': 1, 'emailNormalized': 1 }",
    unique = true,
    partialFilter = "{ 'active': true }"
)
public class UserDocument {
    @MongoId(FieldType.STRING)
    private String id;

    private String tenantId;
    private String emailNormalized;
    private String displayName;
    private boolean active;
    private long version;
    private Instant createdAt;
    private Instant deletedAt;

    @Indexed(name = "idx_user_purge_after_v1", expireAfter = "0s")
    private Instant purgeAfter;

    // Constructors, accessors, and mapping conventions per project.
}
```

This is **entity metadata**, not proof the indexes exist. Key details to read carefully:

- `@Document(collection = "users")` specifies the collection for the entity and helps Spring Data register it as a persistent entity for metadata processing.
- `@MongoId(FieldType.STRING)` requests storing `id` as a BSON string in `_id`, avoiding type-conversion surprises with string IDs. If using `@Id` or `ObjectId`, standardize schemas and codecs accordingly.
- `@CompoundIndex` declares a compound index on `tenantId` and `emailNormalized`. `unique=true` instructs MongoDB to reject duplicate index keys within the constrained set.
- `partialFilter` restricts **which documents enter the index** to `active: true`; it is not an implicit query filter added to every repository call.
- `@Indexed(expireAfter = "0s")` on `purgeAfter` describes a TTL index expiring at the **timestamp stored in that field** (provided it maps to a valid BSON Date). The TTL monitor purges eligible documents periodically, **not on the exact millisecond**, and does not check legal holds or clean up external stores outside MongoDB.

### 4.1. The Primary Key `_id` Already Has a Unique Index

Never add `@Indexed(unique = true)` to a property mapped to `_id` just to "guarantee uniqueness": MongoDB already creates the `_id` unique index automatically. Adding another identical index adds needless overhead.

Conversely, a business key like `tenantId+emailNormalized` is **not** unique merely because the entity has `@Id`. A dedicated unique index is needed on the right fields, collection, and filter conditions.

### 4.2. Do Not Forget Default States in Partial Unique Indexes

If `active` is a primitive boolean and legacy documents lack the `active` field, Spring may read it with a default value differing from business expectations; meanwhile, MongoDB's partial index evaluates only data **actually stored on the server**. Documents missing `active` **do not match** `{active:true}`, allowing duplicate emails unchecked by that index.

Before relying on a partial unique index:
1. Backfill/normalize `active` across legacy data.
2. Ensure every user-creation path explicitly writes `active:true`.
3. Address restoring soft-deleted accounts if their email was already reused.
4. Ensure actual queries include `active:true` when expecting to use this index.

If policy **forbids** reusing emails after soft deletion, never use a partial index that relaxes the constraint. A non-partial unique compound index is more appropriate then.

### 4.3. Mapped Field Names Can Differ from Java Property Names

`@Field("email_normalized")` maps Java property `emailNormalized` to BSON name `email_normalized`. Know whether index definitions, template queries, and migration scripts expect **Java property names** or **stored field names**. Mapping-aware Spring Data APIs generally translate names; direct `mongosh` commands must use **actual BSON field names**. The safest check is inspecting `getIndexes()` and a real document after applying mapping.

Never alter `@Field` annotations without migrating **stored data, indexes, and queries** together.

## 5. Other Index Annotations and When to Use Them

Avoid scattering `@Indexed` across every property "just in case someone searches by it". Distinguish the types supported by Spring Data MongoDB:

| Declaration | Characteristic | When to Use |
| --- | --- | --- |
| `@Indexed` | Single-property index with unique/partial/TTL options | Queries frequently filter by that single field |
| `@CompoundIndex` | Multi-field index with sort directions | Filter by tenant/status then sort by time |
| `@TextIndexed` | Adds field to collection's text index | Using classic MongoDB text search capabilities |
| `@GeoSpatialIndexed` | Geo index for spatial types/coordinates | Distance or geometric region queries |
| `@HashIndexed` | Hashed index on a field | Specific hashed access patterns or hashed shard keys |
| `@WildcardIndexed` | Indexes dynamic field structures | Variable-structure metadata, trading storage and write cost |

Key notes:

- MongoDB has a **limit on text indexes per collection**; do not annotate unrelated fields expecting multiple independent text indexes on one collection. Evaluate exact full-text search needs and dedicated search engines when appropriate.
- Hashed indexes suit specific key distributions; they **cannot** become unique indexes for business invariants and have limits on range queries.
- Wildcard indexes are not a "index everything to make every query fast" silver bullet, nor do they provide compound sorts or uniqueness across arbitrary fields.
- For `Map` properties with dynamic keys, `IndexResolver` typically **skips** map mappings unless `@WildcardIndexed` is used, because static key names aren't known. An annotation on another property does not ensure dynamic map keys are indexed.
- Indexes on embedded document fields may require nested/prefix paths; verify actual index names and paths in the database.

## 6. Designing Compound Indexes from Queries, Not Field Counts

Suppose the `orders` collection serves the API:

```text
GET /tenants/t1/orders?status=PAID&limit=20
Sort: placedAt descending, _id descending
```

MongoDB query after Spring Data mapping:

```javascript
db.orders.find({
  tenantId: "t1",
  status: "PAID"
}).sort({
  placedAt: -1,
  _id: -1
}).limit(20);
```

A candidate index:

```javascript
db.orders.createIndex(
  { tenantId: 1, status: 1, placedAt: -1, _id: -1 },
  { name: "idx_order_feed_tenant_status_time_id_v1" }
);
```

Using `@CompoundIndex`:

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.index.CompoundIndex;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "orders")
@CompoundIndex(
    name = "idx_order_feed_tenant_status_time_id_v1",
    def = "{ 'tenantId': 1, 'status': 1, 'placedAt': -1, '_id': -1 }"
)
public class OrderDocument {
    @Id
    private String id;
    private String tenantId;
    private String status;
    private Instant placedAt;
    // Other order fields...
}
```

**Field order matters.** Equality filters on `tenantId` and `status` align with prefix fields; `placedAt, _id` support sort order under that filter. However, if an API also filters by `customerId`, an index lacking that field may not be optimal. Measure across common values, rare values, large tenants, and small tenants.

**Do not confuse an existing index with an actively used index:** if a query transforms values, uses an incompatible sort order or mismatched collation, or the optimizer estimates a scan is cheaper, the plan may skip this index. Query tuning is a separate step after migration.

### 6.1. `LIMIT 20` Does Not Guarantee Reading Only 20 Documents

Without an index supporting the sort, MongoDB may read and sort huge numbers of orders just to return the newest 20. With a fitting index, the access path becomes far shorter. Verify using `explain("executionStats")`, inspecting `keysExamined`, `docsExamined`, `SORT` stages, and actual latency.

Indexes also carry **write costs**; a collection ingesting hundreds of thousands of events per minute may suffer under dozens of rarely used indexes.

## 7. Creating Indexes Deliberately via `MongoTemplate` and `IndexOperations`

Beyond annotations, Spring Data provides `IndexOperations` to create, list, and manage indexes. For modern code, `createIndex(IndexDefinition)` is the right API; `ensureIndex(...)` still appears in older docs/versions, yet was **deprecated in Spring Data MongoDB 4.5** and replaced by `createIndex(...)`.

The example below targets **Spring Data MongoDB 4.5+ / 5.x** and assumes a Spring-configured `MongoTemplate` and `OrderDocument` mapped to collection `orders`:

```java
import org.springframework.data.domain.Sort;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.index.Index;
import org.springframework.data.mongodb.core.index.IndexOperations;

public final class OrderIndexDefinitions {
    private OrderIndexDefinitions() {}

    public static String createOrderFeedIndex(MongoTemplate template) {
        IndexOperations indexOps = template.indexOps(OrderDocument.class);

        Index definition = new Index()
            .on("tenantId", Sort.Direction.ASC)
            .on("status", Sort.Direction.ASC)
            .on("placedAt", Sort.Direction.DESC)
            .on("_id", Sort.Direction.DESC)
            .named("idx_order_feed_tenant_status_time_id_v1");

        return indexOps.createIndex(definition);
    }
}
```

**What this program does not do:**

- It does not analyze all existing queries and design optimal indexes automatically.
- It does not automatically drop redundant indexes or modify options on old indexes.
- It does not guarantee success if the collection already contains uniqueness-violating data.
- It does not guarantee that merely because `createIndex` returns an index name, queries will use it.
- It does not automatically throttle index-build resource cost if executed right as API traffic arrives.

In older Spring Data versions, `ensureIndex(...)` creates an index if absent; pick APIs matching your **actual dependency version** rather than copying snippets blindly.

### 7.1. Programmatic Unique Partial Index Creation

Using the programmatic API for active-account email uniqueness:

```java
import org.springframework.data.domain.Sort;
import org.springframework.data.mongodb.core.index.Index;
import org.springframework.data.mongodb.core.index.PartialIndexFilter;
import org.springframework.data.mongodb.core.query.Criteria;

String indexName = mongoTemplate.indexOps(UserDocument.class).createIndex(
    new Index()
        .on("tenantId", Sort.Direction.ASC)
        .on("emailNormalized", Sort.Direction.ASC)
        .unique()
        .partial(PartialIndexFilter.of(Criteria.where("active").is(true)))
        .named("uq_active_email_by_tenant_v1")
);
```

If the entity also declares `@CompoundIndex` with the **exact same index**, you do not need both automatic and manual creation firing on every startup. One clear source of truth prevents drift and name/option collisions. Even though MongoDB handles duplicate creation requests for identical specs in specific ways, never rely on that in place of controlled migrations.

**Never combine partial index and sparse index without checking MongoDB/Spring Data restrictions**; those two features have documented incompatibilities. For partial indexes, filters must align with business logic, and queries expecting to use the index must satisfy conditions the planner can prove are covered.

### 7.2. TTL Index via API

Suppose `purgeAfter` is a BSON Date set only when a user becomes eligible for purging:

```java
import java.time.Duration;
import org.springframework.data.domain.Sort;
import org.springframework.data.mongodb.core.index.Index;

mongoTemplate.indexOps(UserDocument.class).createIndex(
    new Index()
        .on("purgeAfter", Sort.Direction.ASC)
        .expire(Duration.ZERO)
        .named("idx_user_purge_after_v1")
);
```

TTL with `expire(Duration.ZERO)` triggers deletion once the timestamp in the field passes per MongoDB rules. Still, the TTL monitor **is not a precise timer**. It only deletes documents from this collection—it does not clean Redis caches, Cassandra feeds, Neo4j nodes, or backups. Any **legal hold**, audit requirement, or recovery window must be handled in **data policy** before setting a purge timestamp.

**Never build an arbitrary compound TTL index** expecting one index to serve multi-field queries and TTL cleanup simultaneously. MongoDB enforces strict rules on TTL index structure; typically you need a dedicated single-field Date index for TTL and separate compound indexes for read queries.

## 8. Leveraging Annotation Metadata with `IndexResolver` While Controlling Execution Timing

To keep annotations as the **definition source** without enabling default startup auto-indexing, Spring Data provides `MongoPersistentEntityIndexResolver`:

```java
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.index.IndexOperations;
import org.springframework.data.mongodb.core.index.IndexResolver;
import org.springframework.data.mongodb.core.index.MongoPersistentEntityIndexResolver;
import org.springframework.data.mongodb.core.mapping.MongoPersistentEntity;
import org.springframework.data.mongodb.core.mapping.MongoPersistentProperty;
import org.springframework.data.mapping.context.MappingContext;

public final class UserIndexCreator {
    public static void createDeclaredIndexes(MongoTemplate template) {
        MappingContext<? extends MongoPersistentEntity<?>,
                       MongoPersistentProperty> mappingContext =
            template.getConverter().getMappingContext();

        IndexResolver resolver =
            new MongoPersistentEntityIndexResolver(mappingContext);

        IndexOperations operations = template.indexOps(UserDocument.class);
        resolver.resolveIndexFor(UserDocument.class)
            .forEach(operations::createIndex);
    }
}
```

How it works:

1. Spring's mapping context knows entities and mapping annotations.
2. The resolver translates annotation metadata into `IndexDefinition` objects.
3. `IndexOperations` sends index creation commands to the database.
4. The application explicitly **controls when** it executes and checks outcomes/exceptions.

This can run in a deployment phase or migration job once the environment is ready. Spring Data also illustrates running on `ContextRefreshedEvent`; however, **"after context refresh" does not mean "before any request"** in every architecture. If traffic must wait until indexes exist, enforce readiness/rollout gates properly.

### 8.1. `IndexResolver` Does Not Understand Arbitrary Dynamic Fields

For `Map<String, Object>` properties with dynamic keys, the resolver cannot infer static index names for arbitrary keys. Per Spring Data docs, it skips map properties unless `@WildcardIndexed` is present. Thus, "an entity with a metadata map + `@Document`" will not automatically create indexes for `metadata.level`, `metadata.region`, and every other key.

If business queries routinely filter a few known fields, model them explicitly in the schema or create indexes via migration. Wildcard indexes must be benchmarked: their write/disk costs and sort/constraint limits do not match targeted compound indexes.

## 9. Production Strategy: Index Migrations Instead of Implicit Startup Creation

In multi-instance systems, runtime auto-indexing introduces uncertainty: startup ordering, build duration, option changes, dynamic collection creation, DDL privileges, and duplicate-data failures. A transparent workflow:

```mermaid
flowchart LR
    A["Define access patterns + index spec"] --> B["Preflight data, quota, and topology"]
    B --> C["Run migration/DBA job with clear owner"]
    C --> D["Verify index keys/options on server"]
    D --> E["Measure explain/latency under workload"]
    E --> F["Roll out app depending on index"]
    F --> G["Monitor, planned rollback ready"]
```

Example rollout plan for an order-list index:

| Step | Task | Completion Criterion |
| --- | --- | --- |
| 1. Design | Specify query, index keys, sort directions, name, options | Reviewed for both query gain and write overhead |
| 2. Data audit | Check missing/null fields, duplicate emails, collection size | Remediation plan ready for violating records |
| 3. Prepare | Verify DDL privileges, disk headroom, replica/shard topology, load | Sufficient capacity and deployment window |
| 4. Build | Create versioned index outside individual app pods | Monitor build job and MongoDB errors |
| 5. Verify | Inspect `getIndexes()`/`getIndexInfo()`; check keys, unique, partial filter, TTL, collation | Index matches full **spec**, not just name |
| 6. Measure queries | `explain("executionStats")` on real queries and load tests | Plan/latency improved without degrading writes |
| 7. Release | Deploy code relying on the index; monitor error rates and resources | No unexpected duplicates or timeouts |
| 8. Cleanup | After sufficient observation, confirm old index is unused | Rollback plan ready; never drop actively used indexes |

**Never mark a migration "DONE" just because a script ran** if DDL failed mid-way or hit the wrong collection. Record schema/index versions and verification outputs; if a critical unique index is missing, **failing fast / failing readiness** is far safer than accepting traffic and writing corrupt data.

### 9.1. Why "Every Instance Creates Indexes on Startup" Causes Outages

Suppose 30 Java instances boot simultaneously after a deploy. If every pod tries to build a unique index on a collection with tens of millions of documents:

- Competing DDL requests amplify validation and build work.
- Duplicate data errors crash multiple instances on startup.
- New traffic arriving before index verification can violate business invariants.
- Rolling back application code does not safely roll back index changes.
- Editing options on an annotation does not automatically modify an existing index in MongoDB.

Separate **migrations from request-serving startup**, or run a single leader-locked migration step, verify outcomes, and gate rollout on preconditions.

### 9.2. "Recreating an Index with the Same Name" Does Not Upgrade Options

MongoDB does not alter all options of an existing index merely because a client re-issues `createIndex` with the same name/keys and new options. Incompatible options fail; updating supported options requires `collMod` where applicable or a **create-new-index, shift-traffic, drop-old-index** strategy depending on server version and index type.

Specifically, never flip `unique=false` to `unique=true` in an annotation expecting a silent upgrade: duplicates may exist and must be cleaned up first. **Dropping an old index** can open a window for duplicates or cause queries to fall back to collection scans, so plan and authorize index drops carefully.

## 10. Verifying Real Indexes from MongoDB and Java

The most direct check in the MongoDB shell:

```javascript
db.users.getIndexes();

db.orders.getIndexes();
```

Output includes index names, key patterns, and options such as `unique`, `partialFilterExpression`, `expireAfterSeconds`, or `collation`.

In Java with `IndexOperations`:

```java
import java.util.List;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.index.IndexInfo;

List<IndexInfo> indexes =
    mongoTemplate.indexOps(UserDocument.class).getIndexInfo();

for (IndexInfo info : indexes) {
    System.out.println("Index name: " + info.getName());
    // Production checks must compare actual keys/options from metadata,
    // not just check the name.
}
```

**Note:** `getIndexInfo()` only reflects metadata read at a point in time. For critical unique indexes, verify keys, uniqueness, partial filters, TTL, and collation against the **target definition**; if the mapping API omits certain options, inspect the raw index spec via MongoDB tools or driver commands.

Never let operators read code annotations and mark a migration PASS. **The deployed database index** is the source of truth for actual state, while the **approved specification** is the source of truth for desired state.

### 10.1. Checking Query Plans with `explain`

```javascript
db.orders.find({
  tenantId: "t1",
  status: "PAID"
}).sort({
  placedAt: -1,
  _id: -1
}).limit(20).explain("executionStats");
```

Interpreting signals:

| Signal | Interpretation |
| --- | --- |
| `IXSCAN` / index stage | Uses an index access path; still inspect examined counts and fetches |
| `COLLSCAN` | Scans the collection; acceptable on tiny collections, dangerous on large/hot APIs |
| `totalKeysExamined` | Number of index entries scanned |
| `totalDocsExamined` | Number of documents read/evaluated |
| `nReturned` | Returned document count, not total work performed |
| `SORT` / blocking sort stage | May be sorting large intermediate sets unassisted by index |
| `winningPlan`, shard routing | Which plan won; did the query scatter across shards? |

**Having an index does not guarantee the planner uses it.** For partial index `{active:true}`, a query omitting `active:true` cannot use that index because it would omit unindexed documents and yield wrong results. For collation, queries must match collation rules; for sorting, field order and direction matter. `hint` helps controlled experiments, yet hardcoding `hint` everywhere without measurements and lifecycle plans is brittle.

### 10.2. "Missing Index" vs. "Unhelpful Index" Are Different Diagnoses

- Missing index: inspect whether migration/auto-index actually ran and succeeded.
- Index exists yet unused: inspect predicates, selectivity, sorting, collation, query plans, and shard keys.
- Index used yet slow: inspect `keysExamined/docsExamined`, fetches, hot tenants, pools, replica lag, costly group/sort stages, and consistency settings.
- Index present yet writes slowed: inspect index count, update patterns, hot keys, index size, and replication resources.

Accurate diagnosis prevents blindly adding indexes when the true cause is the *query pattern* or data skew.

## 11. Unique Indexes, Null, Sparse, and Partial Filters: Lessons from Real Data

The hardest migration failures arise not in Java annotations, but in **existing data**. Suppose a million users include thousands without emails, many soft-deleted accounts, and duplicate emails from an old import.

### 11.1. `unique` Does Not Mean "Field Required"

A unique index prevents duplicate **indexed values**. It does not perform full schema validation or ensure every document has a valid email. On single-field unique indexes, missing/null fields carry special indexing semantics and can fail index creation when multiple documents lack the field. On compound unique indexes, uniqueness applies to the **tuple** of values, including missing/null fields per BSON rules.

Therefore, before building an index, **decide the missing/null policy** rather than flipping `unique=true` over unnormalized data.

### 11.2. `sparse` and `partialFilter` Are Not the Same

- **Sparse index:** skips documents lacking the indexed field, though with nuances around explicit null and multi-field keys; cannot express arbitrary rules like "active accounts only".
- **Partial index:** indexes only documents matching `partialFilterExpression`, such as `{active:true}`. Use it when the constraint applies strictly to a subset.

Spring Data supports `@Indexed(sparse = true)` and `partialFilter`, yet **do not combine options restricted from working together** per API docs. Never assume a sparse index exempts all nulls from uniqueness checks.

### 11.3. Migrating Unnormalized Emails

Preflight example finding duplicate email groups among active accounts per tenant (illustrative; run cautiously on large collections):

```javascript
db.users.aggregate([
  { $match: { active: true } },
  {
    $group: {
      _id: {
        tenantId: "$tenantId",
        emailNormalized: "$emailNormalized"
      },
      count: { $sum: 1 },
      ids: { $push: "$_id" }
    }
  },
  { $match: { count: { $gt: 1 } } }
]);
```

**Caution:** `$push` accumulating arrays of IDs can consume heavy memory if duplicate groups are large. In production, count or sample with limits, partition by tenant, and run off-peak. Never delete duplicate accounts automatically just to make a migration pass: resolve ownership, auditing, and merge policies explicitly.

After cleaning duplicates, create the unique index and **verify it built successfully** before enabling writes that rely on uniqueness.

### 11.4. Unique Indexes Do Not Cover Every Sharding Case

On sharded collections, MongoDB imposes **restrictions tying unique indexes to the shard key**. A unique index valid on an unsharded collection is not automatically supported as a cluster-wide uniqueness constraint if the shard key does not align. Before relying on `{tenantId,emailNormalized}` uniqueness, verify collection shard key, MongoDB version, and routing policies.

Never replace a DB unique constraint with `findByEmail` followed by `save`: two instances can both observe "not found" before either inserts. Under concurrent creates, the database must be the final guard; Java adapters translate duplicate keys into conflicts or idempotent replays.

## 12. TTL Indexes Actually Delete Data: Lifecycle Control Required

`@Indexed(expireAfter = "0s")` on `purgeAfter` is often treated as minor configuration. In practice, it becomes an active **document deletion policy** once the index exists and `purgeAfter` passes.

Suppose:

```javascript
{
  _id: "u42",
  active: false,
  deletedAt: ISODate("2026-11-29T00:00:00Z"),
  purgeAfter: ISODate("2026-12-29T00:00:00Z")
}
```

With a TTL index having `expireAfterSeconds = 0` on `purgeAfter`, MongoDB's TTL monitor deletes the document after it expires, subject to background scheduling and load. **Never rely on TTL for immediate access revocation**: the instant `active=false`, the application must block logins/writes rather than waiting for the document to disappear.

Any **legal hold**, audit mandate, or recovery window must be enforced in **data policy** before setting `purgeAfter`. TTL has no knowledge of whether Redis/Cassandra/Neo4j sync jobs finished, nor does it scrub backups.

### 12.1. Changing TTL Is Not a Harmless One-Line Java Edit

Changing `expireAfter = "30d"` to `expireAfter = "0s"` dramatically alters **data deletion behavior**. Never deploy such changes casually without migration reviews, retention/backup alignment, and rollback plans. Check index types, current options, supported admin commands for updating TTL options, and immediate purge consequences for already-expired documents.

**Important note:** MongoDB may retain storage space for reuse after deletes; TTL purges do not automatically shrink disk files or erase historical snapshots.

## 13. Index Creation Failures: How Should the Application React?

Index DDL can fail due to duplicate data, missing permissions, incompatible keys/options, topology, resource limits, or dropped connections. These are **deployment/schema failures**, distinct from ordinary `find` request errors.

| Scenario | Signal | Appropriate Response |
| --- | --- | --- |
| Unique index over duplicate data | Duplicate key during index build | Halt rollout relying on index; remediate data authoritatively and retry |
| Index name already used with different spec | Index options/key conflict | Compare desired vs. actual; plan migration instead of forcing overwrites |
| MongoDB user lacks DDL privileges | Authorization error | Grant DDL rights to migration principal; avoid broad DDL rights for runtime app |
| Insufficient disk/resources | Slow/failed build or cluster pressure | Schedule builds, capacity plan, and monitor cluster |
| Lost response during index creation | DDL state unknown | Inspect actual server index specs before retrying/proceeding |
| Auto-index disabled | No index creation happens from metadata | Run explicit migration or approved configuration |
| Collection dropped/recreated at runtime | Indexes gone | Collection management step must recreate/verify indexes before serving |
| Index exists with wrong collation/partial filter | Unique/query semantics deviate | Never mark PASS based solely on index name |

**Never** catch exceptions from `createIndex`, log a warning, and keep booting if the system relies on a unique index to protect data invariants. Conversely, for an index solely optimizing a non-critical report, a controlled degraded mode may exist **if** unindexed query cost and load caps are well understood.

### 13.1. Separating DDL Privileges from the Application Account

A practical operational rule: request-serving apps hold only needed CRUD permissions, while a migration runner or DBA principal holds index DDL privileges executed during controlled windows. When doing so, disable runtime auto-indexing so app startup never attempts DDL with an unprivileged account.

This limits blast radius if a misconfiguration or new app version would otherwise trigger an expensive index build. It does not require complex tooling for every team—just **clear ownership, timing, preflight checks, verification, and rollback** proportional to risk.

## 14. Measuring Index and Distributed Costs: One Right Index May Still Not Suffice

In a multi-tenant system with millions of orders, evaluate together:

- **Read latency:** `p50/p95/p99`, `docsExamined`, `keysExamined`, sort stages, round trips.
- **Write amplification:** how many indexes each insert/update maintains, write conflict/duplicate rates.
- **Storage:** `totalIndexSize`/index sizes, cache hit ratios, growth rate, headroom for index builds.
- **Sharding:** do filters target the shard key? Per-shard indexes do not eliminate scatter-gather.
- **Replication:** secondaries lag behind primaries; indexed queries can still return stale reads.
- **Transactions:** within multi-document transactions, read/write concern and snapshots are separate; indexes do not guarantee repeatable read/serializability.
- **Failures:** post-write timeouts can yield unknown outcomes; unique indexes prevent duplicates without telling you whether a prior attempt completed.

An index can cut read CPU while slowing writes. On write-heavy workloads, fewer well-chosen indexes beat adding one per repository method. When a new query appears, evaluate whether an **existing compound index prefix** serves it before adding another index.

### 14.1. When Indexes Alone Cannot Solve the Problem

An aggregation summing customer revenue may have to read many orders before `$group`, even when `$match` hits an index. An index on source documents does not materialize a post-grouping `revenue` total. For high-frequency reports on large datasets, use a tenant/monthly materialized read model or a controlled event-driven projection.

Similarly, for ID cache lookups Redis provides native key access; for massive time-series writes Cassandra needs partition keys matched to access patterns; for traversing friend networks Neo4j indexes starting nodes and bounds traversals. **Spring Data MongoDB indexes do not replace choosing the right NoSQL model.**

## 15. Exercise: Managing Indexes for a Java Learning Platform

A Spring Boot app stores two collections:

- `users`: `_id`, `tenantId`, `emailNormalized`, `active`, `createdAt`, `purgeAfter`.
- `lesson_events`: `_id`, `tenantId`, `userId`, `courseId`, `eventType`, `occurredAt`.

Contracts:

1. Within a tenant, no **two active users** share the same normalized email.
2. `GET /users/{id}` reads a profile by `_id` and checks `active`.
3. `GET /users/{id}/events?courseId=c17&limit=20` returns the 20 newest events ordered by `occurredAt DESC, _id DESC`.
4. Soft-deleted users cannot log in; after retention expires they can be purged if no legal hold applies.
5. Production runs multiple Java instances and must not build indexes on startup per pod.

**Practical Tasks:**

1. Identify which indexes MongoDB creates automatically vs. which must be defined. Why doesn't `@Id` prove email uniqueness?
2. Design `@CompoundIndex` for active email per tenant with a matching `partialFilter`. What happens if legacy records lack `active`?
3. Design a compound index for `lesson_events` covering `tenantId, userId, courseId` and time order. Why does `limit 20` not make a query cheap automatically?
4. Use `MongoTemplate.indexOps(YourEntity.class)` and `IndexOperations.createIndex(...)` to create one of those indexes.
5. Distinguish `getIndexInfo()`/`db.collection.getIndexes()` from `explain("executionStats")`. Why is one alone insufficient?
6. Simulate a collection containing two active users with identical emails prior to creating the unique index. What fails during migration and how should data be resolved?
7. If the service scales to 20 instances, why should production auto-index remain disabled?
8. If the entity changes `@Field("occurred_at")`, how do you verify stored fields and active index specs?
9. Design a rollout workflow to add a new index, deploy new queries, monitor, and drop the old index. What breaks if you drop the old index before new code rolls out?
10. If MongoDB fails over while Java creates an index or inserts a user, how must unknown outcomes be verified?

**Reference Hints:** `_id` is indexed by default; email needs a unique compound partial index if policy allows reuse for inactive accounts; event feeds need an index like `{tenantId:1,userId:1,courseId:1,occurredAt:-1,_id:-1}` matching the exact query. Disable production auto-indexing and run explicit migrations, verify names/keys/options on the server, then inspect `explain` on real queries. Never ignore index build errors when the index guards invariants. For soft deletes, never rely on TTL alone; filter `active` and enforce authorization immediately.

### 15.1. Minimum Test Matrix

| Test | Expectation |
| --- | --- |
| Auto-index off, entity has `@Indexed` | Annotation alone **does not** imply index exists |
| Migration runs on fresh collection | Index created with right keys/options |
| Migration reruns same spec | No duplicate unintended indexes; compatibility verified |
| Migration alters options under old name | Reports error/conflict or follows replacement procedure; never silently edits |
| Two Java instances create identical active email | Unique index blocks invariant violation; adapter classifies duplicate key |
| Two users with same email in different tenants | Allowed if policy and compound unique index permit |
| Inactive user and active user share email | Allowed per chosen partial index policy; restore handles conflicts |
| Missing `active` in legacy data | Not assumed inside partial index; normalized via migration |
| TTL `purgeAfter` expired | Eligible documents purged on schedule; not expected at exact tick |
| Rename stored field `@Field` | Index migration and query mapping verified |
| Query omits partial filter condition | Planner does not force index and drop valid results |
| Large data and high write load | Measure latency, keys/docs examined, index size, write impact |

## 16. Checklist for Reliable Index Deployment

1. **Contract:** Which query or invariant does each index serve? Is there an owner?
2. **Keys:** Are index keys, field order, sort directions, name, and version explicit?
3. **Semantics:** Do unique/null/partial/sparse/collation/TTL match data and lifecycle policies?
4. **Annotations:** Are `@Document` and metadata valid? Is auto-index behavior understood (on vs. off)?
5. **Process:** Who creates the index, when, and on which collection? Does it complete before traffic arrives?
6. **Legacy data:** Are there duplicates or missing fields? Is a safe migration/backfill planned?
7. **Production:** Do builds have capacity, topology, and scheduling plans?
8. **Verification:** Were actual server index keys/options checked—not just annotations or index names?
9. **Plan:** Does `explain` confirm query index usage? Do `docsExamined`/`keysExamined` and sorts meet targets?
10. **Versioning:** Is there an add-new, switch-query, drop-old workflow with rollback?
11. **Distribution:** Are unique indexes shard-key compatible; do read/write concerns meet requirements?
12. **Security:** Does only the migration principal hold DDL privileges while apps keep least privilege?
13. **Failures:** If an index build fails or is unknown, does the app halt writes relying on uniqueness?
14. **Observability:** Are index sizes, create failures, duplicate-key rates, p95/p99 latency, and write overhead monitored?

## 17. Conclusion

**Intentional index management means separating declaration, deployment, and verification.** `@Indexed`/`@CompoundIndex` annotations state what the application **wants**; auto-index settings or authorized migrations determine whether index creation **actually runs**; MongoDB metadata confirms the index **exists with exact specs**; and `explain` plus load testing show whether the index **actually helps** queries.

Since Spring Data MongoDB 3.0, never assume annotations create indexes because auto-index creation is **disabled by default**. In production, prefer owned schema/index migrations, preflight deduplication before unique builds, post-create option verification, and concurrency/failover testing. A missing index does not merely slow queries—it can allow duplicate business keys; a misconfigured TTL index can delete data prematurely. Correctness, performance, and data lifecycle all start from a **deployed and verified index contract, never an annotation that merely looks right**.

### Official References

- Spring Data MongoDB — [Index Creation](https://docs.spring.io/spring-data/mongodb/reference/mongodb/mapping/mapping-index-management.html): auto-index, `IndexResolver`, metadata, and collection lifecycle.
- Spring Data MongoDB — [IndexOperations API](https://docs.spring.io/spring-data/mongodb/reference/api/java/org/springframework/data/mongodb/core/index/IndexOperations.html): `createIndex`, `ensureIndex` (deprecated in newer releases), `getIndexInfo`.
- Spring Data MongoDB — [Indexed annotation API](https://docs.spring.io/spring-data/mongodb/reference/api/java/org/springframework/data/mongodb/core/index/Indexed.html): `unique`, `partialFilter`, `expireAfter`.
- MongoDB Manual — [Create an Index](https://www.mongodb.com/docs/manual/core/indexes/create-index/): index builds, write impact, and operational constraints.
- MongoDB Manual — [Manage Indexes](https://www.mongodb.com/docs/manual/tutorial/manage-indexes/): observing, altering, and checking index state.
