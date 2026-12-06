# Directly Caching Mutable Objects or ORM Entities

> **Module:** DATA_CACHING · **Chapter:** Design Pitfalls

A Spring Boot service uses Caffeine to cache `CourseView`. A controller fetches the object from the cache, appends a "viewed" badge to a list inside the object, and returns the response. The next request hits the same cache key and sees the previous user's badge. Another code path directly caches a JPA `Course` entity; when the Redis serializer walks the object graph, Hibernate lazy proxies initialize relationships, firing dozens of extra SQL queries. Another request closes its transaction while still holding an entity proxy and hits `LazyInitializationException`. When a writer updates the course, the cache retains an in-memory mutated object that no longer reflects the database snapshot.

All of these bugs share one root cause: **the cache is storing an object graph with mutable state and a persistence lifecycle**, while the application treats it like an immutable value. Caches do not automatically copy objects, detach entities from persistence contexts, freeze nested collections, or know which mutations demand invalidation.

In the **DATA_CACHING** module, we design caches to reduce latency and data-source load while controlling correctness, freshness, and capacity—practicing cache keys, TTL, eviction, invalidation, stampede protection, distributed caching, Caffeine, Redis, and Spring Cache. This lesson focuses on the pitfall of **directly caching mutable objects or ORM entities**, how it corrupts data, triggers unexpected queries, causes race conditions, and breaks consistency, and how to replace it with immutable snapshots/DTO projections backed by clear contracts.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain aliasing: multiple callers holding references to the same cached object.
2. Distinguish mutable objects, shallow immutability, deep immutability, and immutable snapshots.
3. Identify risks of caching entities in transient, managed, detached, or removed states.
4. Understand JPA/Hibernate persistence contexts, dirty checking, lazy proxies, lazy collections, and transaction lifecycles.
5. Explain why serialization can trigger lazy loading, N+1 queries, or reference cycles.
6. Design DTO projections carrying tenant, locale, projection, and source revision scope.
7. Use Caffeine L1 and Redis L2 without unintended shared mutable state.
8. Align cache put/evict with transaction commits, rollbacks, and outbox events.
9. Write tests catching mutation leakage, stale snapshots, lazy loading, and query-count regressions.
10. Build a review checklist and migration plan away from entity/mutable-object caching.

## 2. Core Problem: Caches Usually Store References, Not Copies

In an in-memory cache like Caffeine, stored values are **object references**. When a caller retrieves a value, the cache returns that exact reference; if the caller mutates the object, other callers can observe the change.

~~~java
Cache<Long, CourseView> cache = Caffeine.newBuilder().build();

CourseView cached = new CourseView(
    735L, "Redis cơ bản", new ArrayList<>());
cache.put(735L, cached);

CourseView fromCache = cache.getIfPresent(735L);
fromCache.tags().add("seen-by-user-17");

CourseView nextRequest = cache.getIfPresent(735L);
// nextRequest may observe the newly added tag.
~~~

Illustrative snippet; assumes `CourseView.tags()` returns a mutable list. The cache map itself may be thread-safe, yet **objects stored inside the map do not automatically become thread-safe**.

### 2.1. Aliasing

~~~mermaid
flowchart TD
    C["Caffeine cache entry K"] --> O["CourseView object"]
    R1["Request A"] --> O
    R2["Request B"] --> O
    R3["Background task"] --> O
    R1 --> M["Mutate tags / status / price"]
    M --> O
    O --> R2
    O --> R3
~~~

Three callers can read and write the same object concurrently. Request A adds a tag, Request B reads it, and a background task alters status while Response C is serializing. State is shared unintentionally with no transaction boundary protecting it.

### 2.2. Thread-Safe Maps Do Not Make Values Thread-Safe

`ConcurrentHashMap` protects map operations; Caffeine likewise protects its internal cache structure. Neither locks `ArrayList`, `HashMap`, `Date`, mutable nested DTOs, or Hibernate proxies inside a value. Concurrent mutations produce:

- Lost updates: two writers overwrite each other's changes.
- Inconsistent snapshots: a response reads some fields before mutation and others after.
- `ConcurrentModificationException` while iterating a modified collection.
- Memory visibility/race bugs when objects are published or mutated without proper synchronization.
- Cross-request data leakage when one caller attaches user-specific state to a shared cached value.

### 2.3. Cache Eviction Does Not Revoke Already-Issued References

When a cache entry is evicted, callers that already fetched the object still hold references. A background task can keep mutating that instance, and another request can hold a stale reference after invalidation. Thus **evicting a key does not make existing object references vanish across the application**.

## 3. What Bugs Do Mutable Objects Cause?

| Mutation Type | Possible Consequence | Example |
| --- | --- | --- |
| Mutating scalar fields | Subsequent callers see values not in DB | `course.setTitle("draft")` |
| Adding/removing list items | Cached value mutates outside business transactions | `tags.add(...)` |
| Mutating nested maps | Concurrent requests overwrite shared metadata | `settings.put(...)` |
| Mutating date objects | Hard-to-debug stale timestamps | `Date.setTime(...)` |
| Replacing collection post-cache | Snapshot stops being a snapshot | `setTags(new ArrayList<>())` |
| Mutating entity associations | ORM relationship diverges from persistence context | `course.getLessons().clear()` |
| Mutating DTO in response mapper | Next response gets polluted | `view.setViewed(true)` |

### 3.1. Cross-Request Bug Example

~~~java
@Cacheable(cacheNames = "courseDetails", key = "#courseId")
public CourseView getCourse(long courseId) {
    return repository.loadView(courseId);
}

public CourseView forCurrentUser(long courseId) {
    CourseView view = getCourse(courseId);
    view.setLastViewedBy(currentUserId());
    return view;
}
~~~

If `getCourse` returns the same mutable reference from Caffeine, the current user's `lastViewedBy` leaks into the shared cache. Furthermore, keying strictly by `courseId` lacks tenant/user scope if the representation is private.

**Proper fix:** cached values hold only shared, immutable data; request/user-specific fields live in a separate response object without touching the cached snapshot.

### 3.2. Do Not Mutate to "Enrich Responses"

A common anti-pattern:

~~~java
CourseView view = cache.getIfPresent(key);
view.setCanEdit(permissionService.canEdit(currentUser, view));
view.setHighlighted(true);
return view;
~~~

`canEdit` and `highlighted` depend on request/user/UI context and do not belong in a shared cached value. Construct a new response instead:

~~~java
CourseResponse response = new CourseResponse(
    view.id(),
    view.title(),
    permissionService.canEdit(currentUser, view),
    true
);
return response;
~~~

### 3.3. Unmodifiable Collections Are Not Necessarily Deeply Immutable

`Collections.unmodifiableList(list)` wraps a list to block writes through the wrapper, yet other code holding the underlying `list` can still mutate it. `List.copyOf(list)` copies list structure so it cannot be mutated via the list API, yet **copies only the list structure**—not mutable elements inside it.

~~~java
List<TagView> tags = List.copyOf(sourceTags);
~~~

If `TagView` is mutable, callers can still mutate individual tags. Deep immutability requires every object reachable from the cached root to be immutable or defensively copied/encapsulated.

## 4. Shallow Immutability vs. Deep Immutability

A Java `record` prevents reassigning component references after construction, yet nested lists, maps, or objects can remain mutable.

~~~java
public record CourseSnapshot(
    long id,
    String title,
    List<TagView> tags
) {}

public class TagView {
    private String name;
    public void setName(String name) { this.name = name; }
}
~~~

`CourseSnapshot` is shallowly immutable: `title` and `id` cannot be reassigned, yet the list or `TagView` can still change.

### 4.1. Immutable Nested DTO

~~~java
public record TagView(String name, String color) {}

public record CourseSnapshot(
    long id,
    String title,
    List<TagView> tags,
    long sourceRevision
) {
    public CourseSnapshot {
        tags = List.copyOf(tags);
    }
}
~~~

Here:

- `TagView` holds only immutable `String` components.
- The compact constructor copies the list structure so caller mutations to the input list cannot leak in.
- `CourseSnapshot` references only immutable values.

This is deeply immutable **for this simple object graph**. Adding a `Map<String,Object>` or mutable nested class later requires re-evaluating immutability.

### 4.2. Defensive Copies at Input and Output

~~~java
public final class CourseSnapshot {
    private final long id;
    private final List<TagSnapshot> tags;

    public CourseSnapshot(long id, List<TagSnapshot> tags) {
        this.id = id;
        this.tags = List.copyOf(tags);
    }

    public List<TagSnapshot> tags() {
        return tags;
    }
}
~~~

Defensive copying in the constructor stops callers from mutating the source list after snapshot creation. The accessor returns an immutable list whose elements must also be immutable. Never expose an internal mutable collection hoping callers will refrain from modifying it.

### 4.3. Do Not Use Shallow "Copy Constructors" for Nested Graphs

~~~java
CourseView copy = new CourseView(
    original.id(),
    original.title(),
    original.tags()  // same reference!
);
~~~

This copies only the root object. If `tags` is mutable, both objects still share the same list. Deep copying requires copying every nested mutable object or converting them to immutable value types.

### 4.4. Serialization Is Not a Default Deep-Copy Mechanism

Serializing and deserializing solely to clone objects can:

- Invoke lazy getters and trigger database queries.
- Drop transient/computed fields or alter defaults.
- Lose object identity, comparators, or custom collection semantics.
- Fail on proxies, cycles, unsupported types, or schema mismatches.
- Waste CPU and allocations on the hot path.

Design clean immutable DTOs instead of using serialization round-trips as a bandage for mutable caches.

## 5. Why Directly Caching JPA/Hibernate Entities Is Especially Dangerous

A JPA entity is not a plain Java value holder. It participates in a **persistence context lifecycle**, dirty checking, lazy loading, relationship management, optimistic locking, and transaction semantics.

### 5.1. Entity Lifecycle States

| State | Meaning | Risk When Cached Directly |
| --- | --- | --- |
| **Transient** | Not yet persisted/attached | ID may be absent; object may continue mutating |
| **Managed** | Tracked by a persistence context | Dirty checking/flush can persist unintended mutations |
| **Detached** | Left the persistence context | Edits do not auto-flush; lazy proxies may fail to load |
| **Removed** | Marked for deletion in context | Cache may continue serving a deleted entity |

Persistence contexts usually maintain an identity map: within one context, one row/entity identity maps to one managed instance. That instance belongs to **one unit of work / transaction boundary**—not as an immutable value shared across request threads.

### 5.2. Caching Managed Entities Can Trigger Unintended Dirty Checking

~~~java
@Transactional
public Course loadAndCache(long id) {
    Course course = entityManager.find(Course.class, id);
    localCache.put(id, course); // anti-pattern
    return course;
}
~~~

If a caller or component calls `course.setTitle(...)` while the entity remains managed in the same persistence context, Hibernate can write that mutation to the DB on flush/commit even if the caller only meant to "tweak response text." If detached, the mutation does not persist, creating confusing divergence between memory and DB.

Never let cached objects participate in write workflows. Keep read-model caches and command/update aggregates strictly separated.

### 5.3. Transaction Rollbacks Can Leave Invalid Cache Values

~~~text
T0 transaction begins
T1 load managed Course v42
T2 mutate title to "New title"
T3 put entity into Caffeine/Redis
T4 transaction rolls back
T5 another request reads cached "New title"
~~~

The cache published **uncommitted state**. The DB reverted to v42 while the cache serves the aborted text. Rule: publish derived cache values only from committed state or under protocols enforcing proper visibility and compensation.

### 5.4. Transaction Commit Succeeds Yet Invalidation Fails

~~~text
T0 DB commit course revision43
T1 cache eviction attempted
T2 Redis timeout / event lost
T3 cache still serves revision42
~~~

This is another failure mode. `@CacheEvict` or `cache.evict()` does not make PostgreSQL and Redis atomic. For critical writes, use a transactional outbox or durable invalidation, measure lag, and enforce source revision guards.

## 6. Lazy Proxies and Lazy Collections

Hibernate often returns proxies for `@ManyToOne(fetch = LAZY)` and persistent collections for `@OneToMany`. The object graph looks populated, yet parts load lazily only when getters run.

~~~java
@Entity
public class Course {
    @Id
    private Long id;

    private String title;

    @ManyToOne(fetch = FetchType.LAZY)
    private Instructor instructor;

    @OneToMany(mappedBy = "course", fetch = FetchType.LAZY)
    private List<Lesson> lessons;
}
~~~

This is an illustrative entity. Actual fetch behavior depends on mappings, queries, and providers; never assume all associations are lazy or eager.

### 6.1. LazyInitializationException

~~~text
1. Repository loads Course inside transaction.
2. Entity/proxy is stored in cache.
3. Transaction and EntityManager close.
4. Later request reads cached entity.
5. Serializer or mapper calls course.getLessons().
6. Proxy needs a closed persistence context -> failure.
~~~

`LazyInitializationException` occurs when an uninitialized proxy/collection is accessed after its session closes. Keeping `EntityManager` open longer to "fix" it stretches transactions, holds DB connections, and increases load—that is not a valid caching solution.

### 6.2. Serialization Can Trigger N+1 Queries

Suppose an API returns 100 courses and the serializer reads `course.getInstructor().getName()` or `course.getLessons().size()`. If associations are lazy, serialization can emit extra queries per entity/association. When caching to Redis, serializing the entity to write it can trigger those exact N+1 queries.

~~~text
GET courses -> 1 query
serialize 100 entities:
  instructor lazy load -> up to 100 queries
  lessons lazy load -> additional queries
~~~

Actual query count depends on fetch strategy, batching, and persistence context; the example illustrates the N+1 hazard. Measure SQL statement counts in tests, not just repository method duration.

### 6.3. Eager Loading Does Not Automatically Solve Object Caching

Flipping every association to `FetchType.EAGER` produces bloated graphs, heavy joins, Cartesian products, and overfetching. Design fetch plans per use case, map to DTO projections, and cache snapshots instead of turning an entity graph into one giant object.

### 6.4. Bidirectional Relationships and Reference Cycles

~~~text
Course -> lessons[]
Lesson -> course
Course -> lessons[]
...
~~~

Serializers hit infinite cycles, stack overflows, duplicate traversals, or require object-identity annotations. Slapping `@JsonIgnore` on fields just to make serialization run hides the fact that you are still caching persistence entity graphs. DTOs should model only the needed projection cleanly without cycles.

### 6.5. `Hibernate.initialize()` Is Not a Default Fix

You can initialize an association inside a transaction, yet calling it per entity in a loop causes N+1 queries and overfetching. Prefer DTO queries, controlled `JOIN FETCH`, or `@EntityGraph`; for paginated collections, watch out for join row multiplication and provider execution rules.

## 7. Entity Identity, equals/hashCode, and Cache Keys

Entities often have generated IDs and mutable fields. If `equals()`/`hashCode()` rely on mutable fields, using an entity as a key in `HashMap`, Caffeine, or `Set` makes entries unretrievable after mutation.

~~~java
@Entity
public class Course {
    @Id
    @GeneratedValue
    private Long id;

    private String title;

    @Override
    public int hashCode() {
        return Objects.hash(title); // risky: title is mutable
    }
}
~~~

This is an anti-pattern. After `title` changes, `hashCode` changes, leaving the entry stranded in the wrong hash bucket. Use an **immutable key value** constructed from required dimensions; never use entity objects as cache keys.

### 7.1. Generated IDs Before Persistence

If equality relies on generated IDs, two transient entities with `id=null` may erroneously compare equal depending on implementation. Once persisted, assigning IDs alters equality/hash semantics. Verify entity equality per project rules, and keep cache keys independent of mutable entity lifecycles.

### 7.2. Composite Identity

A course ID may only be unique within a tenant. Keys must include tenant:

~~~text
course-detail:v5:tenant17:course735:projection-public
~~~

Never cache solely by `courseId` when multiple tenants can share IDs or when permissions/locales vary output.

### 7.3. Never Use `toString()` as a Key

Entity `toString()` can touch mutable fields, lazy associations, PII, or recursive relationships, and formats change across builds. Use typed immutable key factories, canonicalization, and schema versions.

## 8. Do Not Confuse Application Cache With Hibernate Second-Level Cache

Hibernate has distinct cache levels:

| Layer | Contents | Lifecycle |
| --- | --- | --- |
| First-level cache | Managed entity identity inside persistence context | Tied to `EntityManager`/Session |
| Second-level cache | Entity/collection state per provider & cache region | Shared across sessions per configuration |
| Query cache | Query results/metadata per provider | Depends on invalidation and query spaces |
| Application cache | App-defined DTOs/projections/values | Governed by Caffeine/Redis/Spring Cache policy |

Hibernate second-level cache does not simply store one Java entity instance and hand the same reference to every thread; providers serialize/hydrate state with specific concurrency strategies. Never equate it with manually running `cache.put(id, entity)` into Caffeine.

### 8.1. When to Consider Hibernate L2

If your goal is caching entity state within Hibernate mappings using a supported provider, configure cache regions, concurrency strategies, invalidation, and version semantics per that provider's docs, and test multi-node transaction behavior. Never flip `@Cache` onto high-write/mutable entities merely because the annotation exists.

### 8.2. When Application DTO Caching Fits Better

- The API needs a small, stable projection.
- Response shape differs from the entity.
- Keys must vary by locale, tenant, audience, or query parameters.
- You cache public read models or aggregate summaries.
- You want independent control over serializers, TTL, source revisions, and invalidation.

Both caches can coexist with clear owners, regions, and metrics; avoid caching the same entity state in both without knowing which invalidation path is authoritative.

## 9. Design DTO Projections Before Caching

Instead of caching `Course` entities, query and build a **use-case snapshot**:

~~~java
public record CourseTagSnapshot(String name, String color) {}

public record CourseSnapshot(
    long tenantId,
    long id,
    String title,
    String status,
    List<CourseTagSnapshot> tags,
    long sourceRevision
) {
    public CourseSnapshot {
        tags = List.copyOf(tags);
    }
}
~~~

Components and nested elements are immutable, and the constructor copies the list structure. The snapshot holds no `EntityManager`, Hibernate proxies, or back-references to entities.

### 9.1. DTO Constructor Projections

For flat scalar projections:

~~~java
public record CourseSummary(
    long tenantId,
    long id,
    String title,
    String status,
    long sourceRevision
) {}

public interface CourseRepository extends JpaRepository<Course, Long> {
    @Query("""
        select new com.example.cache.CourseSummary(
            c.tenantId,
            c.id,
            c.title,
            c.status,
            c.sourceRevision
        )
        from Course c
        where c.tenantId = :tenantId
          and c.id = :courseId
        """)
    Optional<CourseSummary> findSummary(
        long tenantId, long courseId);
}
~~~

Package and class names in constructor expressions must match your real app; this illustrates Spring Data JPA. The query selects only needed fields instead of loading and serializing a full entity graph.

### 9.2. Projections With Nested Collections

When responses need tags or lessons:

1. Query course summaries scoped by tenant/course.
2. Batch-query related collections using `IN (:courseIds)` or an appropriate fetch plan.
3. Map into immutable nested snapshots within the transaction/read boundary.
4. Cache the completed snapshot.

Never query child collections per course in a loop when batching is possible. With `JOIN FETCH` on collections plus pagination, watch out for duplicate rows, page semantics, and query plans—"fewer queries" is not automatically cheaper.

### 9.3. Using EntityGraph When Mapping Entities Inside a Transaction

~~~java
public interface CourseRepository extends JpaRepository<Course, Long> {
    @EntityGraph(attributePaths = {"instructor"})
    Optional<Course> findByTenantIdAndId(
        long tenantId, long id);
}

@Service
public class CourseSnapshotLoader {
    private final CourseRepository repository;

    @Transactional(readOnly = true)
    public CourseSnapshot load(long tenantId, long id) {
        Course entity = repository
            .findByTenantIdAndId(tenantId, id)
            .orElseThrow();

        List<CourseTagSnapshot> tags = entity.getTags().stream()
            .map(tag -> new CourseTagSnapshot(
                tag.getName(), tag.getColor()))
            .toList();

        return new CourseSnapshot(
            tenantId,
            entity.getId(),
            entity.getTitle(),
            entity.getStatus(),
            tags,
            entity.getSourceRevision()
        );
    }
}
~~~

This illustrates mapping an entity to a DTO **inside a transaction**. `@EntityGraph` declares a fetch plan only for `instructor`; if `tags` is not fetched yet, iterating it triggers another query inside the transaction. Check SQL counts and consider DTO queries or batch fetching instead of endlessly expanding entity graphs.

### 9.4. The Transaction Boundary Ends the Entity Lifecycle

Cache values should come from a fully read, validated snapshot inside the transaction/read boundary; cache the **DTO**, never the managed entity. If mapping needs lazy associations, load that projection inside the transaction rather than letting proxies escape to the serializer.

### 9.5. DTOs Also Need Scope and Version

`CourseSnapshot` includes `tenantId`, `sourceRevision`, projection, and locale if output depends on them. If `title` is localized without storing locale in the record or key, caches can return the wrong language. For public projections, never include private fields expecting the UI to hide them.

## 10. Caffeine L1: Caching Immutable Snapshots

~~~java
Cache<CourseCacheKey, CourseSnapshot> l1 =
    Caffeine.newBuilder()
        .maximumSize(50_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .recordStats()
        .build();
~~~

Because Caffeine hands out the same object reference to multiple callers, immutable snapshots let callers read safely without mutating shared state. `recordStats()` tracks statistics only—it does not make objects immutable or thread-safe.

### 10.1. When You Must Return a Mutable Response

Keep cached snapshots immutable and build a fresh response object per request:

~~~java
public CourseResponse toResponse(
        CourseSnapshot snapshot,
        UserContext user) {
    return new CourseResponse(
        snapshot.id(),
        snapshot.title(),
        permissionService.canEdit(user, snapshot),
        new ArrayList<>(snapshot.tags())
    );
}
~~~

`CourseResponse` can be mutable if a framework demands it, since it belongs solely to that request and never enters the cache. If elements inside the response are also mutable, copy/reconstruct them for isolation.

### 10.2. Do Not Cache a Collection and Return a Mutable View

~~~java
List<CourseSnapshot> cached = cache.getIfPresent(key);
return cached; // risky if the list itself can be modified
~~~

Cache `List.copyOf(...)` or an immutable wrapper holding immutable elements. Never wrap `Collections.unmodifiableList` around a mutable list whose backing reference remains writable elsewhere.

### 10.3. Immutable Objects Can Still Be Too Large

Immutability is not free. A snapshot carrying 10,000 lessons and full instructor metadata still bloats heap, serialization time, and Redis bandwidth. Keep projections lean per API, cap collections/pagination, use `maximumWeight` where appropriate, and measure payload size distributions.

## 11. Redis L2: Serialize DTOs, Never Entity Graphs

Redis stores bytes rather than sharing Java object references across JVMs. That prevents direct cross-process aliasing, yet **does not automatically make data immutable**: deserialization can yield a fresh mutable object that a request mutates inside Caffeine L1 or along the response path.

~~~java
RedisCacheConfiguration courseConfig =
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofMinutes(2))
        .computePrefixWith(name -> "app:" + name + "::")
        .serializeValuesWith(
            RedisSerializationContext.SerializationPair
                .fromSerializer(courseSnapshotSerializer));
~~~

Illustrative Spring Data Redis config; `courseSnapshotSerializer` needs explicit schema/version handling. Verify cache names and prefixes directly on physical Redis keys.

### 11.1. Why Serializing Entities Is Dangerous

- Serializers invoke getters across fields, triggering lazy proxies.
- Bidirectional associations trigger cycles or huge payloads.
- Hibernate proxies/interceptors hold session/provider-tied state.
- Entities contain internal flags, audit columns, or private fields unsuitable for APIs.
- Class/package/field refactors across builds break deserialization or shift semantics.
- An entity may hold dirty uncommitted state.

### 11.2. Value Envelope

~~~json
{
  "formatVersion": 1,
  "projectionSchema": "CoursePublicV5",
  "sourceRevision": 43,
  "generation": 8,
  "loadedAt": "2026-12-05T04:00:00Z",
  "hardExpiresAt": "2026-12-05T04:02:00Z",
  "value": {
    "tenantId": 17,
    "id": 735,
    "title": "Redis cơ bản",
    "status": "PUBLISHED"
  }
}
~~~

Illustrative payload. `formatVersion` is distinct from `projectionSchema` and `sourceRevision`; readers must validate tenant, projection, revision, and hard age before serving. Never reset `loadedAt`/`hardExpiresAt` when copying a Redis value into Caffeine.

### 11.3. Redis GET Is Not a Deep-Copy Guarantee

Redis GET + deserialization normally allocates a fresh client object, yet if an adapter memoizes or returns a reference from a local near-cache, aliasing returns. Base your contract on immutable values rather than assuming serializers copy defensively.

## 12. Spring Cache: Cache DTO Methods, Not Repository Entities

Anti-pattern:

~~~java
@Cacheable(cacheNames = "courseEntities", key = "#id")
public Course findCourse(long id) {
    return repository.findById(id).orElseThrow();
}
~~~

Better design:

~~~java
@Cacheable(
    cacheNames = "coursePublicSnapshotsV5",
    key = "@courseKeyFactory.key(#tenantId, #courseId, #locale)"
)
public CourseSnapshot getPublicSnapshot(
        long tenantId, long courseId, String locale) {
    return snapshotLoader.load(tenantId, courseId, locale);
}
~~~

`CourseSnapshot` is an immutable projection; the key factory captures tenant, course, locale, projection, and generation (where `courseKeyFactory.key(...)` resolves or accepts the current generation). Invoke the service via the Spring proxy so caching advice runs. Never place authorization checks solely inside the cached method body where cache hits skip execution; enforce authorization at an always-executed boundary.

### 12.1. `sync=true` Does Not Fix Mutable Values

`@Cacheable(sync=true)` can instruct providers to synchronize loading for the same key, depending on the provider. It does not clone values, deep-freeze DTOs, or fix dirty checking. Single-flight prevents duplicate loads; immutable snapshots prevent shared-state mutation—two separate problems.

### 12.2. `@CachePut` With Entities Remains Risky

`@CachePut` always executes the method and caches its return value; if it returns a managed entity, the cache still receives a transaction-bound object graph. Switching annotations does not fix the bug. Map to an immutable DTO from semantically valid committed data and publish under transaction-safe rules.

## 13. Transactions, Cache Puts, and Invalidation

Cache updates/evictions and DB commits are not automatically atomic. Advice/interceptor ordering between `@Transactional` and Spring Cache affects when cache operations fire; never assume `@CacheEvict` runs post-commit without verifying runtime configuration.

### 13.1. Never Publish Uncommitted Snapshots

~~~text
DB transaction begins
  load entity
  mutate entity
  cache PUT DTO before commit   <- unsafe
DB transaction rolls back
cache still contains candidate
~~~

When publishing cache updates from mutations, base them on committed data and current versions. Common patterns emit post-commit events or, for crash durability, use a transactional outbox.

### 13.2. Outbox Pattern

~~~sql
BEGIN;

UPDATE course
SET title = :title,
    source_revision = source_revision + 1
WHERE tenant_id = :tenant_id
  AND id = :course_id;

INSERT INTO outbox_event(event_id, event_type, aggregate_id, payload)
VALUES (:event_id, 'CourseChanged', :course_id, :payload);

COMMIT;
~~~

Consumers then advance generations or evict the proper cache family and notify L1 instances. Outbox ensures invalidation intent commits alongside the domain change; it does not make cache updates instantaneous everywhere. Monitor lag and use revision fences on reads/publishes.

### 13.3. Evict or Update Value?

| Approach | When Suitable | Risk |
| --- | --- | --- |
| Evict key | Value cheap to rebuild, low write rate | Cold misses / stampedes |
| Bump generation | Many variants depend on one group | Old keys linger in memory |
| Put new immutable snapshot | Reliable new snapshot/version ready | Write ordering & partial failures |
| TTL only | Staleness acceptable within hard budget | Updates do not reflect immediately |

When updating snapshots, construct a new immutable instance rather than mutating the cached object in place. Publish conditionally against `sourceRevision`/generation so slow loaders cannot overwrite newer versions.

### 13.4. Never Mutate Objects In Place After Caching

~~~java
CourseSnapshot current = cache.getIfPresent(key);
current.tags().add(newTag); // impossible for a well-designed immutable DTO
~~~

To change data, construct a fresh snapshot from authoritative or validated state, advance revision/generation, and publish conditionally. Never turn a cache into an in-place domain editor.

## 14. Testing Mutation Leakage With Caffeine

### 14.1. Test Exposing Shared References

~~~java
@Test
void mutableValueIsSharedAcrossCacheReaders() {
    Cache<Long, MutableCourseView> cache =
        Caffeine.newBuilder().build();
    MutableCourseView original =
        new MutableCourseView(735L, new ArrayList<>());
    cache.put(735L, original);

    MutableCourseView first = cache.getIfPresent(735L);
    MutableCourseView second = cache.getIfPresent(735L);

    assertSame(first, second);
    first.tags().add("added-by-request-a");

    assertTrue(second.tags().contains("added-by-request-a"));
}
~~~

This is a **regression demonstration** showing an in-memory cache returning the same reference. `MutableCourseView` is a hypothetical class with a mutable `List<String> tags`. This test does not represent desired behavior; it demonstrates why callers must never be allowed to mutate cached values.

### 14.2. Test Immutable Snapshots

~~~java
@Test
void immutableSnapshotCannotBeChangedThroughCaller() {
    List<TagView> sourceTags =
        new ArrayList<>(List.of(new TagView("java", "blue")));
    CourseSnapshot snapshot =
        new CourseSnapshot(17, 735, "Redis cơ bản",
            "PUBLISHED", sourceTags, 43);

    sourceTags.add(new TagView("injected", "red"));

    assertEquals(1, snapshot.tags().size());
    assertThrows(
        UnsupportedOperationException.class,
        () -> snapshot.tags().add(new TagView("bad", "red"))
    );
}
~~~

Assumes `CourseSnapshot` and immutable `TagView` from earlier. This verifies the list structure is copied and unmodifiable through its accessor. If `TagView` were mutable, add a test attempting element mutation; `List.copyOf` does not deep-copy elements.

### 14.3. Test Nested Objects

~~~java
@Test
void cachedNestedElementsMustAlsoBeImmutable() {
    TagView tag = new TagView("java", "blue");
    CourseSnapshot snapshot = snapshotWith(tag);

    // TagView is a record with String components, no setters.
    assertEquals("blue", snapshot.tags().getFirst().color());
}
~~~

Uses Java 21's `List.getFirst()` (use `get(0)` on older Java). The goal is verifying every nested component is immutable, not just the root record.

### 14.4. Test Response Isolation

Build distinct responses from the same snapshot for two users with different permissions. Assert:

- Cached snapshot carries no user-dependent `canEdit` field.
- Response A has `canEdit=true`, Response B has `false`.
- Mutating Response A leaves both the snapshot and Response B untouched.

Never use a course-ID-only key to share an object holding per-user flags.

## 15. Testing the JPA/Hibernate Lifecycle

### 15.1. Test Detached Lazy Proxies

An integration test with Hibernate can stage:

~~~java
Course detached;
try (EntityManager em = entityManagerFactory.createEntityManager()) {
    em.getTransaction().begin();
    detached = em.find(Course.class, 735L);
    em.getTransaction().commit();
}
assertThrows(
    LazyInitializationException.class,
    () -> detached.getLessons().size()
);
~~~

This is integration test pseudocode; exact behavior depends on the association truly being lazy, uninitialized, and detached from a closed context. Do not use this to claim every entity always throws; the point is proving **you must not depend on lazy proxies outside a session**.

### 15.2. Test DTO Projections Do Not Unexpectedly Lazy-Load

For query projections:

~~~text
1. Enable SQL statement counter/statistics in test.
2. Call repository.findSummary(tenant, course).
3. Map/serialize CourseSummary.
4. Assert expected query count.
5. Assert zero extra SELECTs fire while serializing DTO.
~~~

If a projection fetches collections, specify expected query counts (e.g., 1 summary query + 1 batched tags query). Avoid brittlely asserting a single query if the fetch plan legitimately needs two; assert **no N+1 scaling with entity count**.

### 15.3. Test Serialization Does Not Initialize Entity Associations

In integration tests:

- Record SQL count before serialization.
- Serialize the DTO projection.
- Record SQL count after serialization.
- Assert serialization triggers zero extra queries.

Never standardize on serializing entities for API caches; test the actual DTO path used by the app.

### 15.4. Test Dirty Checking Is Never Driven by Cache Mutations

~~~text
1. Load managed entity in transaction.
2. Map to immutable CourseSnapshot.
3. Cache snapshot.
4. Caller builds a separate response and mutates response fields.
5. Commit read transaction.
6. Reload entity from a new persistence context.
7. Assert DB title/status/sourceRevision unchanged.
~~~

This proves response mapping never mutates the managed entity. When legitimate command/update flows modify entities, test them via dedicated domain services/transactions.

## 16. Testing Transactions and Invalidation

### 16.1. Rollback Must Not Leave Uncommitted Cache Values

~~~text
Arrange: current DB/cache revision=42.
Act:
  transaction loads entity
  candidate DTO revision43 is built
  transaction is forced to rollback
Assert:
  cache does not serve revision43
  source remains revision42
  no invalidation event is reported as committed
~~~

If cache `PUT` runs before commit, this catches nonexistent DB values leaked into cache.

### 16.2. Commit Followed by Delayed Invalidation Event

~~~text
1. Cache holds immutable snapshot v42.
2. DB transaction commits v43 + outbox event.
3. Pause outbox consumer.
4. Reader requests minRevision43.
5. Reader must not serve v42 as a valid v43 response.
6. Resume consumer; generation advances and cache refreshes.
~~~

If business rules permit stale-while-revalidate, tests must enforce an approved hard-age/freshness policy rather than calling v42 fresh merely because physical TTL remains.

### 16.3. Stale Loader Publish Race

~~~text
Loader A reads entity revision42 and maps immutable DTO.
Writer commits revision43 and advances generation.
Loader A resumes and attempts cache PUT.
Expected: conditional publish rejects A's stale candidate.
~~~

Immutable snapshots stop post-mapping mutation yet **do not guarantee the snapshot is the latest**. Version fencing remains essential.

### 16.4. Test Outbox Duplicates and Out-of-Order Events

Event rev44 can arrive before rev43; consumers must never roll generations backward. Duplicate events must not trigger endless invalidation storms. Measure `sourceRevision`, `generation`, `invalidationLag`, and `stalePublishRejected`.

## 17. Testing Redis Serializers and Cache Values

| Test | Objective |
| --- | --- |
| DTO round-trip | Decode exact semantic fields and versions |
| Unknown format | Typed rejection, never default to empty object |
| Missing required field | Controlled validation failure |
| Null vs absent | Preserve exact semantics |
| Nested collections | Remain immutable after deserialization/mapping |
| Payload too large | Enforce bounded decode/size policy |
| Non-ASCII text | Proper UTF-8/escaping |
| Entity proxy accidentally supplied | Test fails fast or adapter rejects |
| Serializer upgrade | Golden-bytes compatibility |
| TTL envelope | Redis TTL never exceeds hard deadline |

Redis GET/deserialization usually creates a new object, yet deserialized DTOs can still be mutable. Once placed in Caffeine, references can be shared within the JVM. Thus immutability contracts must hold at **both tiers**.

### 17.1. Do Not Only Test JSON Parsing

A field `"priceMinorUnits": 199000` can parse cleanly while business mapping misinterprets units. Assert semantic fields, currency, status, locale, revision, and tenant scope; syntax parsing is only the baseline.

### 17.2. Serializers Must Not Walk Entity Graphs

At the cache adapter boundary, prefer type allowlists and typed DTO serializers. Add code-review/test guards forbidding `@Entity` types from entering application cache APIs. Never point package-wide reflective serializers at arbitrary objects.

## 18. Observability for Mutable-State and ORM Cache Bugs

Suggested signals:

| Metric / Log Signal | What It Catches |
| --- | --- |
| `cache_value_type` (bounded class/family) | Cache adapter mistakenly receiving entity types |
| `cache_mutation_attempt_total` | Code paths attempting to mutate cached snapshots if instrumented |
| `cache_decode_error_total` | Serializer/proxy/schema mismatches |
| `hibernate_sql_statement_total` | Serialization/mapping firing extra SQL |
| `hibernate_lazy_load_total` (if supported) | Unexpected lazy loads |
| `db_query_count_per_request` | N+1 regressions |
| `cache_source_revision` / stale rejects | Stale snapshots |
| `cache_payload_size_bytes` | Bloated entity graphs/payloads |
| `cache_invalidation_lag_seconds` | DB commit to cache update delay |
| `jvm_allocation_rate` / GC pauses | Copy/mapping cost |

Names are suggestions, not all auto-exported by Spring/Hibernate. Keep raw entity IDs, user IDs, and PII out of metric labels; use bounded cache families, query classes, and outcomes.

### 18.1. Never Log `entity.toString()`

An entity's `toString()` can invoke getters, trigger lazy loading, walk relationships, or print sensitive fields. Log safe structured metadata—entity type, cache family, operation, error class, permitted source revision, and trace ID—never whole entity graphs.

### 18.2. Measure Mapping Cost

DTO projections can take slightly more CPU/allocations than returning raw entity references, yet eliminate shared mutable state and ORM lifecycle leaks. Measure:

- Projection query duration.
- DTO mapping duration.
- Serialized bytes and Redis network.
- Caffeine heap and evictions.
- API p95/p99.

Pick lean projections rather than caching whole graphs just to dodge mapping costs.

## 19. A Complete Read Path Using Immutable Snapshots

Design pattern:

~~~java
@Service
public class CourseReadService {
    private final CourseCacheFacade cache;
    private final CourseCacheKeyFactory keyFactory;
    private final CourseGenerationProvider generations;
    private final AuthorizationService authorization;

    public CourseResponse getCourse(
            UserContext user,
            long tenantId,
            long courseId,
            String locale) {
        authorization.requireCanViewCourse(
            user, tenantId, courseId);

        long generation = generations.currentCourseGeneration(
            tenantId, courseId);
        CourseCacheKey key = keyFactory.create(
            tenantId, courseId, locale, "public", generation);

        CourseSnapshot snapshot = cache.get(key);
        return toResponse(snapshot, user);
    }

    private CourseResponse toResponse(
            CourseSnapshot snapshot, UserContext user) {
        return new CourseResponse(
            snapshot.id(),
            snapshot.title(),
            authorization.canEdit(user, snapshot),
            new ArrayList<>(snapshot.tags())
        );
    }
}
~~~

Illustrative code; `CourseGenerationProvider` represents reading the current generation rather than hardcoding a constant. `CourseCacheFacade` orchestrates Caffeine/Redis and the snapshot loader. Authorization runs at the boundary before caching; per-user response fields are built separately. Constructor/dependency injection is omitted to highlight the read flow.

### 19.1. Snapshot Loader Mapping Inside a Transaction

~~~java
@Service
public class CourseSnapshotLoader {
    private final CourseRepository repository;

    @Transactional(readOnly = true)
    public CourseSnapshot load(
            long tenantId, long courseId, String locale) {
        CourseSummary summary = repository
            .findSummary(tenantId, courseId)
            .orElseThrow(CourseNotFoundException::new);

        List<CourseTagSnapshot> tags =
            repository.findTagSnapshots(tenantId, courseId)
                .stream()
                .map(row -> new CourseTagSnapshot(
                    row.name(), row.color()))
                .toList();

        return new CourseSnapshot(
            tenantId,
            summary.id(),
            localize(summary.title(), locale),
            summary.status(),
            tags,
            summary.sourceRevision()
        );
    }
}
~~~

Repository methods represent illustrative projection queries. If titles are localized in the database, pass `locale` as a query parameter; if localized in the service, include `locale` in the cache key. `@Transactional(readOnly=true)` wraps reading and mapping without letting entities or proxies escape.

### 19.2. Keep User Context Out of Shared Snapshots

`CourseSnapshot` must not carry `currentUserCanEdit`, `lastViewedBy`, or `isBookmarkedByCurrentUser` if those vary per caller. Add response-specific fields after retrieving the snapshot; if a feature truly needs per-user cached state, give it a dedicated cache family/key and explicit security scope.

### 19.3. Never Mutate Cached Snapshots in Mappers

Mappers must be pure transformations:

~~~text
CourseSnapshot + UserContext -> new CourseResponse
~~~

Zero side effects on the snapshot. Unit tests can capture snapshot state before/after mapping and assert equality, hashes, and fields remain untouched.

## 20. Migrating Away From Entity / Mutable-Object Caches

If your system already caches entities directly, do not simply swap return types while reusing the legacy namespace. Legacy caches may hold serialized entity graphs, proxy metadata, or incompatible shapes.

### 20.1. Step 1 — Inventory

- Locate all cache writers and readers for the entity family.
- Check whether callers mutate objects after cache hits.
- Verify whether keys include tenant, locale, projection, and version.
- Check whether serializers trigger lazy loading or leak private fields.
- Measure payload sizes, query counts, and cache hits/misses.
- Map TTLs, invalidation paths, background jobs, and older app versions.

### 20.2. Step 2 — Create a New DTO Namespace

~~~text
Old: course-entity:v2:{tenant}:{id}
New: course-snapshot:v5:{tenant}:{id}:{locale}:{projection}:{generation}
~~~

A new namespace keeps readers from mis-decoding legacy entity bytes as DTOs. New cached values carry format/schema versions, `sourceRevision`, `generation`, and `hardExpiresAt`.

### 20.3. Step 3 — Rebuild From Source

For legacy entity caches, prefer re-querying the source and mapping clean DTOs. Never deserialize legacy entities and blindly copy fields—legacy values may be detached, missing lazy fields, stale, or tainted with private fields. Only migrate legacy entries using mappers with verified schemas and provenance.

### 20.4. Step 4 — Canary and Compare Semantics

During canary rollout:

- Compare DTO projections against authoritative queries.
- Count lazy loads and SQL statements in loaders.
- Verify tenant, locale, and projection isolation.
- Verify response mutations do not affect caches.
- Measure payload sizes, serialization time, heap, and p95/p99.
- Monitor invalidation in the new namespace.

Shadow comparisons must never log raw entity/DTO payloads; log mismatch categories and controlled identifiers only.

### 20.5. Step 5 — Retire Legacy Writers and Readers

Once traffic shifts and rollback windows pass:

1. Stop legacy entity cache writers.
2. Stop legacy readers once zero consumers remain.
3. Maintain invalidation for any namespaces still serving traffic.
4. Let legacy keys expire by TTL or clean up via scoped, budgeted namespace purges.
5. Never run `KEYS *` or `FLUSHALL` to clean a single cache family.

### 20.6. Rollback

If DTO migration hits bugs, fall back to the legacy cache only if legacy entries remain scoped, fresh, decodable, and compatible with legacy code. If legacy entity values hold lazy proxies, detached state, or missed invalidations, ignore them and rebuild boundedly from source rather than putting broken entity graphs back on the hot path.

## 21. Anti-Patterns to Recognize

| Anti-Pattern | Why It Is Dangerous | Replacement |
| --- | --- | --- |
| Caching JPA entity instances in Caffeine | Shared mutable state & session lifecycle | Immutable DTO snapshots |
| Caching entities in Redis with generic Java serializers | Proxy/graph/compatibility/security risks | Typed versioned DTO codecs |
| Returning mutable lists/maps from cache | Callers mutate shared values | Immutable collections + deeply immutable elements |
| Using entities as cache keys | Mutable equality/hashCode/ID lifecycle | Immutable typed keys |
| Serializing entities to "deep copy" | Lazy queries, cycles, CPU burn | Explicit projections/mappings |
| Enabling EAGER on all associations | Huge graphs, overfetch/N+1 variants | Use-case fetch plans |
| Calling `Hibernate.initialize` in a loop | N+1 queries | DTO projections / batch fetches |
| Logging `entity.toString()` | Lazy loading, PII, cycles | Structured safe metadata |
| `@Cacheable` around entity-returning methods | Cache hits skip lifecycle/auth checks | Cache immutable read models |
| `@CachePut` entities before commit | Uncommitted state leaks into cache | After-commit/outbox publishing |
| Evicting only local Caffeine | Other pods stay stale | Shared generations/invalidation |
| Using `List.copyOf` assuming deep immutability | Nested elements remain mutable | Immutable nested DTOs |
| Clearing all of Redis on schema errors | Wipes other namespaces, causes stampedes | Versioned namespaces/quarantine |

### 21.1. Common Misconceptions

**"Entities are just POJOs."** Entities carry lifecycles, persistence contexts, and proxy behavior; never treat them as plain cache DTOs.

**"Redis serializes it, so it's immutable."** Redis stores bytes; post-deserialization objects can still be mutable.

**"`ConcurrentHashMap` protects the object."** It protects map operations, not nested fields or collections.

**"Read-only transactions make entities immutable."** `readOnly=true` is a transaction/flush hint; it does not make Java objects immutable or protect against cross-caller mutations.

**"Evicting is enough."** Callers may still hold references; stale loaders may refill; other pods' L1 caches may miss invalidation.

## 22. Comprehensive Scenario: An Entity Mutated After a Cache Hit

A service runs:

- A `Course` entity with `@ManyToOne(fetch=LAZY)` instructor and `@OneToMany(fetch=LAZY)` lessons.
- Caffeine L1 keyed by `courseId`.
- Redis L2 using a generic JSON serializer.
- Controller setting `viewedByUserId` on the object prior to response serialization.
- An admin updating course title in a transaction.
- Invalidation clearing only Caffeine on the pod handling the write.

As traffic grows:

1. User A fetches the entity from L1 and mutates `viewedByUserId`.
2. User B reads the same reference and sees User A's marker.
3. Another pod reads Redis, and serialization triggers lazy lessons/instructor loads.
4. SQL count jumps; a detached proxy throws `LazyInitializationException`.
5. Admin commits a new title while other pods keep old L1/L2 snapshots.
6. An in-flight loader finishes after invalidation and writes back the old entity revision.

### 22.1. Root Cause Breakdown

| Symptom | Direct Cause | Missing Mechanism |
| --- | --- | --- |
| User B sees A's marker | Shared mutable reference | Immutable shared snapshot |
| `LazyInitializationException` | Detached proxy used after session close | DTO projection inside transaction |
| SQL queries spike | Serializer triggers lazy relationships | Fetch plan/projection & query-count tests |
| Other pods return old title | Local-only invalidation | Shared invalidation/generation |
| Old value gets refilled | Unfenced loader | Source revision/generation conditional publish |
| Huge Redis payloads | Full entity graph with relationships | Lean projections of needed fields only |

### 22.2. Remediation Plan

1. Create an immutable `CourseSnapshotV5` containing only fields needed for public responses.
2. Query summaries and tags via projections/batches inside a read transaction.
3. Cache snapshots keyed by tenant, course, locale, projection, and generation.
4. Construct response-specific fields in controllers/services without mutating snapshots.
5. Configure Redis with a typed, schema-versioned DTO serializer.
6. Have writers commit DB + outbox events; consumers advance generations across L1 and L2.
7. Allow old loaders to publish only if generation/`sourceRevision` remains current.
8. Test mutation isolation, query counts, cross-pod invalidation, and stale fills.

## 23. Self-Assessment Questions

1. Why can Caffeine return the exact same object reference to multiple callers?
2. Does a thread-safe cache map make a nested `ArrayList` thread-safe?
3. What does `List.copyOf()` protect, and what does it leave unprotected?
4. Do Java records automatically guarantee deep immutability?
5. Why can caching a managed entity cause unintended dirty checking and flushes?
6. What happens when a lazy proxy is accessed after `EntityManager` closes?
7. How can entity serialization trigger N+1 queries?
8. Why is setting `FetchType.EAGER` on every relationship not a general fix?
9. How does Hibernate second-level cache differ from Caffeine/Redis application caching?
10. Why are entities with mutable `equals/hashCode` unsuitable as cache keys?
11. When are DTO projections preferable to caching entities?
12. Why are immutable DTOs still necessary when Redis deserializes fresh objects?
13. Does `@Cacheable(sync=true)` fix mutation leakage?
14. Why can caching before transaction commit leave uncommitted state in the cache?
15. Why is `@CacheEvict` not automatically atomic with DB commits?
16. Why doesn't `DEL` stop an older loader from refilling a stale snapshot?
17. How do you test that serialization triggers zero lazy loads?
18. What test catches a response mapper mutating a cached snapshot?
19. Why shouldn't legacy cached entities be blindly deserialized and copied into a new DTO namespace?
20. Which metrics detect ORM graph and payload regressions?

### 23.1. Suggested Answers

**1.** In-memory caches store references; `getIfPresent` returns the exact stored instance.

**2.** No. Map safety does not protect nested value object graphs against concurrent mutations.

**3.** It creates an immutable list structure copying element references; it does not deep-copy or freeze nested mutable elements.

**4.** No. Record components cannot be reassigned, yet nested objects can still be mutable.

**5.** Edits made to a managed entity can be detected by Hibernate and flushed on transaction commit, even if meant only for response formatting.

**6.** The proxy attempts to initialize without an open persistence context and can throw `LazyInitializationException`.

**7.** Serializers call getters and walk relationships, triggering lazy loads per entity/association.

**8.** EAGER can cause overfetching, bloated graphs, duplicate rows, and heavy memory/network use; design fetch plans per use case.

**9.** Hibernate L2 caches entity/collection state under provider strategies; application caches store app-managed values/projections. Never conflate it with sharing raw Java entity instances.

**10.** Mutations alter `hashCode`/equality, making entries unfindable inside hash-based structures.

**11.** Whenever APIs need small, stable, versioned projections decoupled from persistence lifecycles and carrying dedicated cache keys.

**12.** Deserialization creates a new object, yet if it has setters or mutable collections, placing it in Caffeine exposes shared references across threads in the JVM.

**13.** No. `sync=true` coalesces same-key loads per provider; it neither deep-copies nor freezes values.

**14.** The transaction can roll back after cache publication, leaving uncommitted state cached.

**15.** The DB and Redis do not share a transaction; interceptor ordering can vary and cache operations can fail.

**16.** Loaders reading before invalidation can finish after `DEL`; generation/`sourceRevision` fencing at publish time is required.

**17.** Count SQL statements before/after serializing the DTO and assert zero unexpected lazy loads; test with closed sessions when DTOs are session-independent.

**18.** Fetch a snapshot, build multiple responses, mutate one response, and assert the snapshot and other responses stay unchanged.

**19.** Legacy bytes can be stale, miss fields, contain detached proxies, or expose fields outside the new projection; mappers need explicit contracts/provenance.

**20.** SQL count per request, lazy-load count where available, payload bytes, serializer duration/errors, cache value family/type, source revision, invalidation lag, and heap/GC.

## 24. Review Checklist Before Caching Any Object

~~~text
OBJECT MODEL
Is the object a DTO/value snapshot or a JPA/Hibernate entity?
Does the root object have setters or mutable fields?
Are nested collections or maps mutable?
Are elements inside collections mutable?
Does a record hold references to mutable objects?
Are defensive copies used in constructors/accessors where needed?
Can callers mutate the object after a cache hit?
Does cache eviction leave stray references outside the cache?

ORM LIFECYCLE
Is the entity transient, managed, detached, or removed?
Does the object hold Hibernate proxies or PersistentCollections?
Which lazy relationships could getters/serializers trigger?
Can mapping cause N+1 queries or reference cycles?
Could dirty checking flush mutations introduced by a response mapper?
Could the object be published prior to transaction commit?
Could a rollback leave nonexistent DB state in the cache?
Do entity equals/hashCode depend on mutable or generated fields?
Is Hibernate L2 cache being confused with application caching?

PROJECTION AND CACHE KEY
Does the DTO include only fields needed by the use case?
Are tenant, user, locale, projection, and filters reflected in the key?
Are sourceRevision/generation and hardExpiresAt preserved?
Does the DTO store per-user flags inside a shared cache?
Does the key use an immutable value object rather than entity/toString?
Do serializers and format versions have explicit contracts?

L1/L2 AND SERIALIZATION
Are Caffeine values deeply immutable?
Does the Redis serializer accept typed DTOs rather than entity graphs?
Can deserialized values still be mutated afterward?
Do physical TTLs respect hard freshness deadlines?
Are payload sizes and serialization durations measured?
Are raw entities, toString(), and serialized payloads kept out of logs?

TRANSACTION AND INVALIDATION
Do cache puts happen only from committed/validated snapshots?
Do DB writes and invalidations use a durable outbox when needed?
Do cache evictions/updates separate local L1 from shared L2?
Are old loaders blocked from publishing after generation/sourceRevision advances?
Are duplicate and out-of-order invalidation events idempotent?
Do permission revocations enforce their own freshness policy?

TESTS
Tested mutation leakage across two cache gets?
Tested nested collection and element immutability?
Tested response mapping leaves snapshots unchanged?
Tested lazy proxies after session close?
Tested SQL count/serialization produces zero N+1?
Tested transaction rollback never publishes uncommitted values?
Tested commit + delayed invalidation + stale fills?
Tested tenant/locale/projection key isolation?
Tested Redis round-trips and unknown serializer versions?
Tested payload sizes, query counts, and latency regressions?
~~~

## 25. Conclusion

**Directly caching mutable objects or ORM entities** turns a cache into unintended shared mutable state. Caffeine usually holds heap references; one caller mutating a list, field, or entity affects unrelated requests. JPA/Hibernate entities carry persistence contexts, dirty checking, lazy proxies, and transaction lifecycles; serialization can trigger queries, create N+1 storms, fail on detached proxies, or bloat payloads far beyond expectations.

The safe design is **caching immutable snapshots/DTO projections** built from the source inside an appropriate transaction/read boundary. Copy or freeze nested collections and elements, build keys incorporating tenant/locale/projection/version, serialize DTOs under versioned schemas, and construct caller-specific response fields separately. Neither `@Cacheable(sync=true)`, Redis serialization, nor `List.copyOf()` alone solves full object-graph and lifecycle safety.

Finally, tie cache updates to transaction commits, outbox/invalidation, and source revision fencing; test mutation isolation, query counts, lazy loading, rollbacks, and stale-fill races. Caching reduces load safely only when values remain **properly scoped, properly versioned, and protected from out-of-contract caller mutations**—otherwise a high hit ratio merely spreads corrupted data faster.
