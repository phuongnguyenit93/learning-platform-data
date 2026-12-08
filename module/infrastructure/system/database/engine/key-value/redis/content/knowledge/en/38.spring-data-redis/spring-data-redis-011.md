# Redis Repositories, Secondary Indexes, and Limits to Verify

Spring Data Redis Repositories let you declare methods such as `save`, `findById`, or `findByCategory` on a Java domain type. The framework maps entities into Redis and maintains auxiliary structures needed for queries. This fits CRUD access patterns keyed by ID plus a small set of equality predicates on indexed fields.

Repositories do not turn Redis into a relational database or a general-purpose search engine. You must understand the keys created, index maintenance overhead, TTL lifecycles, and consistency limits across multiple mutations. This lesson uses a temporary product record to walk through the trade-offs to verify before choosing this abstraction.

Examples use Spring Data Redis 3.2 as the API baseline. For other library versions, check query derivation capabilities, mapping rules, and expiration-event handling for that version.

## 1. When Are Redis Repositories a Good Fit?

A good fit is when an application stores records by ID and queries them by equality on a few indexed attributes, such as category and availability, where data can be rebuilt from an authoritative source and TTLs purge stale records.

Another fit is Redis-owned data with a clear lifecycle where the application explicitly accepts the consistency and recovery model. Using Repositories does not raise durability guarantees or wrap auxiliary keys in an atomic transaction.

| Requirement | Initial Suitability |
|---|---|
| Read, write, delete by ID | Suitable candidate for Repository |
| Exact-match queries on a few indexed fields | Potentially suitable; evaluate result-set size |
| Atomic counter increments | Direct template or specialized Redis command is usually cleaner |
| Top-N queries by score | Sorted Set usually models this directly |
| Keyword search, substrings, dynamic multi-filter queries | Not built into Redis Repositories |
| Cross-entity joins and relational constraints | Requires another design or extra coordination |
| Atomic read–check–write across conditions | Requires specialized commands, Lua, or dedicated workflow |

Do not pick Repositories merely because the interface name matches Spring Data JPA. Two modules can share `CrudRepository` while having fundamentally different storage, querying, and transaction mechanics.

## 2. Where Are Entities Stored?

Suppose an entity is annotated:

```java
@RedisHash("catalog:product")
class ProductRecord {
    @Id
    private String id;
}
```

An ID of `815` typically produces a primary key like:

```text
catalog:product:815
```

Entity fields map into a Redis Hash. The framework can also maintain keyspace sets, secondary index structures, and metadata for updates or expirations. A single `save` does not necessarily issue just one `HSET`, and one entity does not necessarily consume only one physical key.

Conceptual model:

```mermaid
flowchart LR
    R[ProductRecordRepository] --> M[Mapping and adapter]
    M --> H[Per-product Hash]
    M --> K[Keyspace ID set]
    M --> I[Secondary index Sets]
    M --> E[Metadata supporting updates and expiration as needed]
```

Exact internal key names depend on mapping and implementation details. They are useful when diagnosing issues, but external applications should never write directly to internal keys bypassing the Repository.

## 3. Minimal Entity and Repository Declaration

The entity below defines a static ten-minute TTL and two indexes:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.redis.core.RedisHash;
import org.springframework.data.redis.core.index.Indexed;

@RedisHash(value = "catalog:product", timeToLive = 600)
public class ProductRecord {
    @Id
    private String id;

    @Indexed
    private String category;

    @Indexed
    private String availability;

    private String displayName;
    private long priceMinor;

    public ProductRecord() {
    }

    public ProductRecord(String id, String category, String availability,
                         String displayName, long priceMinor) {
        this.id = id;
        this.category = category;
        this.availability = availability;
        this.displayName = displayName;
        this.priceMinor = priceMinor;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }
    public String getCategory() { return category; }
    public void setCategory(String category) { this.category = category; }
    public String getAvailability() { return availability; }
    public void setAvailability(String availability) {
        this.availability = availability;
    }
    public String getDisplayName() { return displayName; }
    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
    public long getPriceMinor() { return priceMinor; }
    public void setPriceMinor(long priceMinor) { this.priceMinor = priceMinor; }
}
```

TTL in `@RedisHash` is expressed in seconds. The 600-second lifetime here illustrates temporary data; never apply it to long-lived data lacking a recovery strategy.

Repository:

```java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface ProductRecordRepository
        extends CrudRepository<ProductRecord, String> {

    List<ProductRecord> findByCategory(String category);

    List<ProductRecord> findByCategoryAndAvailability(
            String category, String availability);
}
```

Usage:

```java
ProductRecord saved = repository.save(new ProductRecord(
        "815", "keyboard", "IN_STOCK", "Compact keyboard", 850000));

Optional<ProductRecord> byId = repository.findById(saved.getId());
List<ProductRecord> available = repository
        .findByCategoryAndAvailability("keyboard", "IN_STOCK");
```

Callers must handle `Optional.empty()` and never assume a record still exists immediately after querying. TTL expiration or another writer may remove it before the next operation.

In a properly configured Boot app, repositories can be discovered via auto-configuration. When configuring scope explicitly with `@EnableRedisRepositories`, centralize configuration and avoid two configurations scanning the same repositories twice.

```java
@Configuration(proxyBeanMethods = false)
@EnableRedisRepositories(basePackageClasses = ProductRecordRepository.class)
public class ProductRepositoryConfiguration {
}
```

Import configuration annotations from the matching Spring packages. When multiple repository modules or connection factories exist, explicitly specify packages, stores, and templates/factories rather than expecting the framework to guess from CRUD interface names.

## 4. Entity Mapping Differs from RedisTemplate Serializers

Redis Repositories map objects into Hashes, typically via `MappingRedisConverter`. They do not simply pass the whole entity through an arbitrary `RedisTemplate`'s value serializer.

Consequently:

- Setting a template's value serializer to JSON does not turn Repository entities into JSON documents inside Redis Strings.
- `@Indexed` is maintained by mapping and the adapter; writing JSON via `SET` from another service will not populate equivalent indexes.
- Type metadata may be written to aid entity deserialization. Renaming classes, packages, or type representations can break reads of existing entries.
- Nested fields, collections, maps, and custom converters must be verified against actual Hash fields and bytes.

`@TypeAlias` helps decouple persisted metadata from fully qualified Java class names per mapping config, yet does not replace schema versioning. Semantic or type changes to fields still require migration planning.

Calling `save` generally rewrites the mapped representation of the entity. Never treat it as a partial patch simply because only one field changed in Java. Extra Hash fields written outside the mapping may not survive a save. When partial updates are needed, use framework-supported partial update mechanisms and verify how they handle indexes, TTLs, and deleted fields.

## 5. Secondary Indexes Solve Equality Queries

With `@Indexed category`, the framework tracks mappings from category values to matching IDs. Conceptually:

```text
category = keyboard -> {815, 816, 902}
category = monitor  -> {701, 702}
availability = IN_STOCK -> {815, 902, 701}
```

Querying `category = keyboard AND availability = IN_STOCK` can be resolved via set operations across index sets, followed by loading Hashes for the matching IDs.

That is why queried fields require indexes under the supported query model. Derived queries do not scan every entity to emulate an unindexed SQL query. Querying unindexed fields is not a reliable full-scan fallback and may fail to return expected matches.

Equality predicates combined with `AND` and `OR` are the primary patterns to verify first. Method names like the following do not automatically work just because another Spring Data module supports them:

```text
findByPriceMinorGreaterThan(...)
findByDisplayNameContaining(...)
findByDisplayNameLike(...)
```

For numeric range queries, design a Sorted Set or a dedicated index. For full-text search and complex filtering, evaluate a dedicated search feature or query engine; Redis Repositories do not provide those capabilities automatically.

Supported query keywords, return types, and operators are defined by the module and version contract. Never wait until production traffic to discover that a familiar-looking method name is unsupported by Redis Repositories.

## 6. Index Cost Lives Outside the Annotation

Adding `@Indexed` increases both storage footprint and write amplification. When an indexed value changes, the adapter must update memberships in both old and new index sets.

Cost factors to evaluate:

| Factor | Impact |
|---|---|
| Entity count | Total ID members across index sets and keyspace set |
| Number of indexed fields | Additional memberships and metadata to maintain |
| Distinct cardinality | Can generate many small Sets and extra keys |
| Skewed high-frequency values | Large result sets and expensive set intersections/unions |
| Frequently mutated fields | Higher add/remove membership churn |
| ID size | Repeated across multiple auxiliary structures |
| TTL and expiration rate | Event volume and cleanup workload |

Indexing booleans or low-cardinality statuses creates massive index sets. Querying a value shared by most entities approaches loading the whole dataset despite nominally having an index.

Conversely, indexing near-unique values creates many tiny keys. Weigh query benefit against overhead rather than indexing every field habitually.

Adding `@Indexed` in code does not automatically backfill index memberships for existing records. Records not rewritten or reindexed will be missing from query results. Deploying a new index requires a backfill and verification plan.

## 7. Queries Returning Few Items May Still Process Many

A method returning `Page`, `Slice`, a limited list, or `Sort` does not produce a relational query execution plan. Redis Repositories may gather all matching IDs, load entities, and perform sorting or slicing partially in application memory depending on implementation.

Verify:

- How many IDs are fetched from indexes before returning one page?
- How many Hashes are loaded?
- Which fields are sorted, where does sorting run, and how many objects are buffered in memory?
- Does fetching deep pages scale with the entire matching set?
- Does `Page` total-count computation trigger extra work?

If you need the top 20 products by score out of millions, a Sorted Set models that access path far better than a derived query followed by in-memory sorting.

`findAll()` is also not a lightweight request-path operation simply because the framework hides the underlying reads. Bound scopes and use operational tooling for large-scale inventories.

## 8. Saves, Indexes, and Atomicity

Saving an entity can touch the primary Hash, keyspace set, old index sets, new index sets, and auxiliary metadata. Never assume the entire sequence executes as one atomic multi-key operation.

Concurrent readers or mid-operation failures can observe transitional states: an ID appears in an index before its Hash is readable, the Hash updated before index memberships finished adjusting, or the client does not know how far `save` progressed.

Spring Data Redis Repositories at this baseline do not support wrapping full repository operations in an annotation-driven Redis transaction. Documentation and repository setup specifically advise against transaction-enabled `RedisTemplate`s on this path.

`@Transactional` backed by a relational transaction manager does not make Redis Repositories share the database commit. If the database rolls back after a repository `save`, Redis writes are not undone.

When strict invariants are required—such as non-negative inventory—never implement them as `findById`, mutate field, and `save`. Use atomic commands, Lua scripts with validation, or an authoritative transactional store. If modifying Hashes outside the Repository, maintain secondary indexes as well so they never drift from the entity data.

## 9. Concurrent Writers Can Overwrite Each Other

Example:

```text
A reads Product 815: name = N1, category = C1
B reads Product 815: name = N1, category = C1
A changes name to N2, saves
B changes category to C2, saves stale object
```

Depending on representation and save path, B's write can revert `name` back to `N1`. Thread safety of the repository proxy does not prevent lost updates across detached reads and saves.

Do not assume JPA versioning or optimistic locking annotations carry the same behavior onto Redis Repositories. If version checks are required, select an actually supported mechanism or build explicit compare-and-set over the data and related indexes.

Partial updates reduce overwriting unrelated fields, yet still do not enforce arbitrary multi-field business conditions. Check same-field races, index consistency, and retry behavior after timeouts.

## 10. Entity TTL vs. Index Cleanup

`@RedisHash(timeToLive = 600)` sets an entity-level expiration. For dynamic lifetimes, use a dedicated property:

```java
@TimeToLive
private Long ttlSeconds;
```

This uses seconds and requires importing `org.springframework.data.redis.core.TimeToLive`. A configured property value overrides the static annotation TTL per framework contract. Avoid placing `@TimeToLive` in multiple places and relying on undocumented precedence.

When read back, the TTL field may reflect remaining seconds per mapping rules rather than the original configured duration. Values representing no expiration must be handled by their special semantics; never turn negative numbers blindly into expired `Duration`s.

A `save` or partial update may reset the expiration depending on operation path and configuration. If business rules require a fixed lifetime from creation, verify `save` does not accidentally turn it into a sliding "ten minutes from last write."

More importantly, Redis expiring a Hash key does not automatically remove its ID from secondary index Sets. Cleaning up auxiliary structures relies on Repository mechanisms, typically tied to keyspace events.

## 11. Keyspace Notifications and Post-Expiration Cleanup

Redis can publish notifications when keys expire. Spring Data Redis can listen to those events to emit application events and purge related index references.

Checklist to verify:

1. When is the repository's listener activated?
2. Is Redis configured to emit expiration notifications?
3. Does the application have permission or approval to modify server configuration?
4. If the listener is down or disconnected, what happens to orphaned indexes?
5. In Redis Cluster, does the listener receive expiration events from every required node?

An explicit configuration enabling the listener at startup:

```java
@EnableRedisRepositories(
        basePackageClasses = ProductRecordRepository.class,
        enableKeyspaceEvents = RedisKeyValueAdapter.EnableKeyspaceEvents.ON_STARTUP,
        keyspaceNotificationsConfigParameter = "")
```

This extends your existing repository configuration rather than adding a duplicate scan. `RedisKeyValueAdapter` lives in Spring Data Redis's core package.

Setting `keyspaceNotificationsConfigParameter` to an empty string prevents the adapter from issuing server `CONFIG` commands to alter notification settings. This works only when operations have already configured the required server notifications; an empty string does not enable expiration events on its own.

Managed Redis services often restrict `CONFIG` commands. Enable notifications through the provider's supported controls rather than granting broad admin privileges or ignoring startup errors while assuming the listener still receives events.

### 11.1. Expiration Events Are Not a Durable Log

Keyspace notifications are fire-and-forget Pub/Sub events, not an offset-based log where a reconnecting listener can replay missed expirations. If the application is down when keys expire, cleanup events are missed.

Indexes can then retain IDs pointing to missing Hashes. Understand how the implementation handles missing Hashes, inspect auxiliary data, and plan index reconciliation or rebuilds as needed.

Never treat expiration-event arrival as a precision business timer. The moment Redis detects expiration and the moment the application receives the notification can lag well behind the nominal TTL.

### 11.2. Shadow Copies Increase Memory Footprint

When shadow/phantom copies are enabled, Spring Data Redis stores an extra copy that outlives the primary entity so expired-event handlers still have entity content. At the baseline library version, this shadow copy expires roughly five minutes after the primary key.

Account for that memory overhead when entities are large or expiration churn is high. Disabling shadow copies changes what data is available in expiration events and does not make notifications durable. Verify whether event handlers still have enough context when only the key or ID is available.

## 12. Deleting via Repository vs. Direct Hash Deletion

`repository.deleteById(id)` gives the adapter a chance to remove auxiliary index and keyspace entries per mapping. Running `DEL` directly on the Hash does not clear memberships in secondary index Sets or keyspace sets.

Similarly:

```text
HSET catalog:product:815 category monitor
```

changes the Hash field without moving the index entry from `keyboard` to `monitor`. Subsequent queries will disagree with direct ID reads.

Never mix multiple writers in the same keyspace unless every writer obeys the exact mapping and index contract. If you prefer managing Hashes directly with templates, consider owning the index design explicitly rather than mixing Repository saves with ad-hoc raw commands.

Pattern-based deletion tools also require care. Deleting primary keys while leaving indexes creates orphaned index entries; deleting internal keys while readers remain live causes incomplete query results.

## 13. References Do Not Provide Joins or Cascades

`@Reference` models links to other Redis entities per supported mapping. It does not automatically save whole object graphs or provide cascading deletes like a configured relational ORM.

Limitations to plan for:

- Referenced entities have independent lifecycles and must be saved separately.
- Loading many entities with references can trigger multiple extra fetches.
- Target entities can expire or be deleted while source entities remain.
- Redis enforces no foreign-key constraints to prevent dangling references.
- Querying deep fields inside a referenced entity does not become an indexed join.

When only the target ID is needed for later processing, storing the plain ID keeps load and missing-target behavior explicit. When point-in-time data is needed, embedding a snapshot may fit better than `@Reference`, trading off duplication and update strategy.

## 14. Special Checks for Redis Cluster

Entity keys and secondary index keys can hash to different slots. Set intersections or multi-key operations can hit cross-slot constraints. Never assume using a Cluster client makes all derived queries and index updates behave identically to standalone mode.

Hash tags can co-locate a keyspace and related data on one slot—for instance, using a fixed tag for a bounded scope. However, forcing every entity in a keyspace onto one hash tag pins all of them to a single slot, limiting horizontal distribution for that scope.

Tagging per entity ID distributes entities well, yet cross-entity queries and shared indexes still span slots. This is an inherent data-modeling trade-off, not a config flag that satisfies both goals simultaneously.

Verify against the real topology:

- Which slots hold primary Hashes, indexes, keyspace sets, and auxiliary metadata?
- Which multi-key commands do multi-condition queries issue?
- How does the driver handle redirects and topology refreshes?
- Do expiration notifications from all nodes reach the required listeners?
- If failover or slot migration interrupts a `save`, how is data reconciled?

Never promise linear scalability for Repositories simply because Redis has multiple shards. A single-slot keyspace or hot index set can still bottleneck the system.

## 15. Rolling Out New Indexes or Schemas

Adding `@Indexed`, renaming keyspaces, changing field names, or altering converters changes the data contract.

A structured rollout process:

1. Define the new schema and target queries for the new version.
2. Determine how long legacy data remains valid and whether the source can rebuild it.
3. Choose in-place migration vs. a new keyspace, accounting for mixed old/new writers.
4. Backfill data and indexes through a rate-controlled path.
5. Reconcile a sample of IDs and query outputs against the source of truth.
6. Monitor orphaned keys, missing results, mapping errors, and TTLs.
7. Retire the old keyspace only after the transition and recovery window closes.

When data is purely cached, standing up a new keyspace and repopulating from the source is usually simpler than mutating bytes in place—though bulk repopulation must be rate-limited to protect backing stores.

When Redis holds primary data with no external copy, plan full migration, backup, and reconciliation. Adding an annotation in Java source is not a data migration plan.

## 16. Observing Abstraction Overhead

Track repository method latency, actual Redis command counts, auxiliary key counts, index memory usage, matching-set sizes, and entities actually loaded.

Warning signs worth investigating:

| Symptom | Likely Cause to Inspect |
|---|---|
| Queries miss records after adding `@Indexed` | Existing records were never reindexed |
| Query finds IDs, yet entities are missing | Expiration, external deletion, or partial-save failure |
| Saves are slow despite small Hashes | Index updates, cleanup, and multiple round trips |
| Memory fails to drop as entities expire | Orphaned indexes, shadow copies, or retained metadata |
| Queries on one status are very slow | Oversized index set loading too many entities |
| Fails only on Cluster | Slot boundaries, topology, or per-node notifications |
| Externally written fields disappear | Repository `save` overwrote the mapped entity |
| Updates lost under concurrent writers | Read–modify–save without concurrency control |

When diagnosing, run bounded queries inside authorized keyspaces. Never scan all of Redis repeatedly for dashboard index counts, and never log sensitive payloads.

## 17. Scenarios to Verify Before Adopting Repositories

A thorough verification suite should test:

1. `save` followed by `findById` restores all required fields and metadata.
2. Equality queries on indexed fields return expected records.
3. Changing an indexed field like `category` removes the ID from the old index and adds it to the new index.
4. Deleting via the Repository prevents stale entries from appearing in subsequent queries.
5. Existing records are backfilled when a new index is introduced.
6. Large result sets, pagination, and sorting stay within memory and latency budgets.
7. Entity expiration behavior is understood both while the listener is running and while it is down.
8. Shadow copies and TTL overhead are factored into capacity estimates.
9. Concurrent writers cannot violate committed business invariants.
10. Connection failures mid-save are not misread as atomic rollbacks.
11. References pointing to expired or deleted targets behave per contract.
12. The real Cluster topology supports all relied-upon queries, slots, and notifications.

Redis Repositories reduce CRUD and mapping boilerplate when access patterns align. To use them safely, treat primary Hashes, secondary index Sets, metadata, TTLs, and auxiliary cleanup as one complete data model. Once query complexity or consistency demands exceed that model, direct templates, specialized Redis structures, or another query engine will express responsibilities and costs more clearly.
