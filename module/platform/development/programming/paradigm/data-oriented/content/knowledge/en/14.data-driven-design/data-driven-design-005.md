# Separating Frequently Read Data from Rarely Updated Data

A learning platform may read **enrollment counts, completion progress, and aggregate metrics** thousands of times per second, while updating **course title, category, description, or author** only a few times per day. If every progress aggregation pass must traverse objects packed with unused text fields and metadata, the program may read excess data, increase allocations, and lose memory locality advantages.

In **Data Oriented Programming (DOP)**, we organize data by **access patterns and change lifecycles**, without forcing every field of an entity to live in one object sharing one update strategy. A common design keeps frequently scanned columns in a **hot read model**, and rarely used or rarely updated data in a separate **metadata model**, joining them via logical identifiers when needed.

However, **frequently read** and **rarely updated** are two independent properties. A physics coefficient might be read every frame yet change only once a month; it is still *hot-read* data. This lesson clarifies how to classify data, build immutable snapshots, enforce consistency rules, and measure properly so a deliberate optimization does not turn into a slower, overly complex structure.

This lesson belongs to the **Data-Driven Design** chapter of the **DATA_ORIENTED_PROGRAMMING** module. The primary examples use Java 17; the principles also apply to SoA, ECS, batch-processing systems, read projections, and SIMD-suitable pipelines.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Analyze **read frequency**, **update frequency**, co-used field groups, and required freshness.
2. Distinguish **hot-read**, **cold-read**, **hot-write**, and **cold-write** data without conflating those labels.
3. Design a hot SoA holding numeric columns needed for scan loops and cold metadata accessed by ID on demand.
4. Explain the difference between **source of truth**, **read projection**, and **cache**.
5. Apply **immutable snapshots**, **copy-on-write**, or persistent/sharded structures according to change frequency.
6. Understand how versioning, consistency, and invalidation affect results when multiple consumers read at different times.
7. Implement a Java 17 example separating frequently read data from rarely updated metadata while preserving results by ID.
8. Evaluate join costs, allocations, synchronization, caching, batching, ECS, and layout choices using proper benchmarks.

## 2. Start from Workload, Not Only Object Classes

Suppose a course entity contains:

```text
Course
  id
  title
  description
  category
  author
  enrolledLearners
  completedLearners
  active
  accessPolicy
  createdAt
```

Consumers have different behaviors:

| Consumer | Frequently Read Fields | Assumed Frequency |
| --- | --- | --- |
| Summary dashboard | `id`, `enrolledLearners`, `completedLearners`, `active` | Full scan many times/second |
| Detail page | `title`, `description`, `category`, metrics for one ID | Per user request |
| Content admin | `title`, `category`, `author`, `description` | Updated a few times/day |
| Access check | `accessPolicy`, current status | Potentially checked frequently |
| Search system | `title`, `category`, and search index | Heavy reads, updated with content |

If all consumers use a full `Course`, logic can still be correct, yet numeric scan loops may traverse many objects and unrelated fields. On large datasets, allocation cost, cache behavior, and loaded data volume can become significant.

A split model:

```text
                            Course ID
                               |
               +---------------+--------------+
               |                              |
               v                              v
       Hot read store                   Metadata store
       ids[]                            Map<Id, CourseMeta>
       enrolled[]                       title / category
       completed[]                      author / description
       active[]                         ...
               |                              |
               v                              v
       Dashboard / batch               Detail page
               \                              /
                \------- Join by ID ---------/
                         when needed
```

**There is no default requirement to create two services, two databases, or two tables.** The split can simply be two structures sharing one owner within a single process.

### 2.1. Classifying by Consumer

`title` is rarely read by the dashboard, yet heavily read by the search service. A search read index can optimize `title` on its own; the dashboard's hot SoA does not need to carry full text payloads.

Therefore, **hot/cold is a property of the workload**, not a permanent label on a field in an enterprise schema.

## 3. Read Frequency and Write Frequency Are Two Independent Dimensions

| Reads | Writes | Example | Options to Consider |
| --- | --- | --- | --- |
| Many | Rare | Feature flags, public config, stable coefficients | Immutable snapshot, read cache, hot column if kernel scans |
| Many | Many | Real-time metrics, entity positions | Single writer, SoA/batch, partitioning, versioned snapshots |
| Few | Rare | Long descriptions, author bios | Store separately, load on demand |
| Few | Many | A log stream or staging data | Append/batch write, write-optimized structure |

**Keep in mind:** a field that is **rarely written** can still be **continuously read**. A versioned immutable configuration table can be ideal for a hot path because readers share one snapshot, yet placing it behind chains of random lookups every frame may still perform poorly.

### 3.1. Change Frequency vs. Change Scope

There are important differences:

- Updating one metadata entry among one million entries.
- Updating an entire configuration at once.
- Continuously updating a hot counter.
- Changing the schema of an entire component group.

Even at the same low frequency, the **number of modified values** can differ enormously. Copy-on-write for a small configuration table may be reasonable; copying one million records every time a single course's title changes can be very expensive.

### 3.2. Freshness Matters More Than the "Cold" Label

`accessPolicy` might change only a few times a month, yet when access is revoked, subsequent requests may need to see the effect immediately. Do not cache permissions indefinitely merely because write frequency is low.

Determine:

1. How long are readers permitted to see stale versions?
2. Does a read result affect critical decisions or only display?
3. Which fields must be read from **the exact same version**?
4. When an update fails, must the system return the old version, reject, or retry?

## 4. Why Can a Hot SoA Improve Locality?

Suppose there are one million courses and the dashboard only sums two integer fields:

```java
long totalEnrolled = 0L;
for (int i = 0; i < size; i++) {
    totalEnrolled += enrolled[i];
}
```

With **Structure of Arrays (SoA)**, `enrolled[]` is a primitive array scanned contiguously. This loop avoids traversing each course's title, description, or metadata.

Primitive data estimate:

```text
ids[]       : 1_000_000 long -> ~8 MB
enrolled[]  : 1_000_000 int  -> ~4 MB
completed[] : 1_000_000 int  -> ~4 MB

Three columns: ~16 MB of value data
```

This counts element sizes only, **excluding array headers, alignment, index maps, or JVM overhead**. Reading only two `int` columns touches roughly 8 MB of logical data, not all text fields.

Potential benefits:

- Fewer unrelated fields accessed in hot loops.
- Sequential read patterns can be friendlier to CPU caches and prefetchers.
- Fewer DTO/objects allocated when only statistics are needed.
- Easier to write uniform kernels suited for SIMD evaluation.

Still, **there is no guarantee SoA is always faster than AoS**. In Java, `List<Course>` holds an array of object references; physical placement is governed by the JVM. Working set size, cache, JIT, lookup counts, and update frequency all affect performance.

### 4.1. Cost of Joining When Details Are Needed

An API needing both metrics and metadata:

```text
courseId
   -> idToIndex[courseId]
        -> enrolled[index], completed[index]
   -> metadataById[courseId]
        -> title, category, description
```

One or two extra map lookups may be acceptable if the detail API is rare compared to the dashboard. If **most** requests need complete information, splitting can introduce more indirection and allocations than a combined read model.

## 5. Source of Truth, Read Model, and Cache

Three related yet non-equivalent concepts:

**Source of truth:** the authority establishing business state, e.g., the database storing committed enrollment records.

**Read model / materialized projection:** a representation derived from the source of truth, optimized for a query pattern. E.g., active learner counts per course.

**Cache:** stores a previously computed/loaded value or snapshot to avoid repeating work; requires a refresh policy.

```text
Course enrollment command
            |
            v
Transaction at source of truth
            |
            v
Event / commit signal
            |
            v
Update read projection
            |
            v
Fast dashboard read
```

This is **an optional architecture**, not a requirement for doing DOP. In small applications, write and read models can share a transaction—or even the same structure.

### 5.1. Projections Can Lag Behind the Source

Example:

```text
12:00:00   Data source confirms enrollment
12:00:01   Dashboard still shows old total
12:00:02   Projection updates from event
```

That is a form of **eventual consistency**. A dashboard may accept a documented lag. Yet deciding whether seats remain in a class must check the authoritative source or a transaction with suitable guarantees. Never use a lagging read projection as the sole basis for critical write decisions.

## 6. Invariants Between Hot Store and Cold Metadata

A split model:

```text
HOT:
  ids[0..size)
  enrolled[0..size)
  completed[0..size)
  idToIndex: ID -> slot

COLD:
  metadataById: Map<ID, CourseMeta>
```

Invariants:

1. `0 <= size <= capacity` and every hot array has at least `size` elements.
2. Within `ids[0..size)`, IDs are unique if the contract maps one course to one row.
3. For every active `i`: `idToIndex.get(ids[i]) == i`.
4. For every ID in the map, the mapped slot must contain that exact ID.
5. If every active course requires metadata, every hot ID must exist in `metadataById`.
6. Columns `enrolled[i]` and `completed[i]` describe the same entity `ids[i]`.
7. Routine metadata edits do not alter hot slots by themselves.
8. When exporting a read snapshot, versioning and ownership must prevent readers from seeing partially updated state.

**Never use a hot array's index to index an independent metadata store** unless that store commits to maintaining identical ordering. Joining by ID is much easier to keep contract-safe.

## 7. Complete Java 17 Example: Hot Columns and Immutable Metadata

The following program illustrates:

- `long[] ids`, `int[] enrolled`, `int[] completed` as hot read columns.
- `Map<Long,Integer> idToIndex` to locate slots by ID.
- `Map<Long,CourseMeta> metadataById` holding immutable metadata records.
- `renameCourse` building a new metadata map version on rare updates.
- `overview` combining hot and cold data only when needed.
- `statsSnapshot` and `metadataSnapshot` allowing callers to hold captured values.

**Note:** the class below intentionally has **a single owner/thread** reading and writing. This is not a thread-safe concurrent access example; `Map.copyOf` does not protect mutable numeric arrays.

Save as `HotColdCourseDemo.java`, run with Java 17 or later:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public final class HotColdCourseDemo {
    private HotColdCourseDemo() {}

    public record CourseMeta(
            long id, String title, String category
    ) {
        public CourseMeta {
            if (id <= 0) {
                throw new IllegalArgumentException("ID must be positive");
            }
            title = requireText(title, "title");
            category = requireText(category, "category");
        }
    }

    public record HotStats(
            long id, int enrolled, int completed
    ) {}

    public record CourseOverview(
            CourseMeta metadata, int enrolled, int completed
    ) {}

    private static String requireText(
            String input, String field
    ) {
        String value = Objects.requireNonNull(
                input, field
        ).strip();
        if (value.isEmpty()) {
            throw new IllegalArgumentException(
                    field + " must not be empty"
            );
        }
        return value;
    }

    public static final class CourseStore {
        private final long[] ids;
        private final int[] enrolled;
        private final int[] completed;
        private final Map<Long, Integer> idToIndex;
        private Map<Long, CourseMeta> metadataById;

        public CourseStore(List<CourseMeta> courses) {
            Objects.requireNonNull(courses, "courses");
            int size = courses.size();

            ids = new long[size];
            enrolled = new int[size];
            completed = new int[size];

            Map<Long, Integer> nextIndex = new HashMap<>();
            Map<Long, CourseMeta> nextMetadata = new HashMap<>();

            for (int i = 0; i < size; i++) {
                CourseMeta course = Objects.requireNonNull(
                        courses.get(i), "course"
                );

                if (nextIndex.putIfAbsent(
                        course.id(), i
                ) != null) {
                    throw new IllegalArgumentException(
                            "Duplicate ID: " + course.id()
                    );
                }

                ids[i] = course.id();
                nextMetadata.put(course.id(), course);
            }

            idToIndex = Map.copyOf(nextIndex);
            metadataById = Map.copyOf(nextMetadata);
        }

        public int courseCount() {
            return ids.length;
        }

        // Hot path scans only one primitive column.
        public long totalEnrolled() {
            long total = 0L;
            for (int value : enrolled) {
                total += value;
            }
            return total;
        }

        // No need to look up metadata to filter metrics.
        public List<Long> halfCompletedCourses() {
            List<Long> result = new ArrayList<>();
            for (int i = 0; i < ids.length; i++) {
                if (enrolled[i] > 0
                        && 2L * completed[i] >= enrolled[i]) {
                    result.add(ids[i]);
                }
            }
            return List.copyOf(result);
        }

        public Optional<HotStats> stats(long id) {
            Integer slot = idToIndex.get(id);
            if (slot == null) return Optional.empty();

            int i = slot;
            return Optional.of(new HotStats(
                    ids[i], enrolled[i], completed[i]
            ));
        }

        // Only the single owner may update the arrays.
        public boolean updateStats(
                long id, int nextEnrolled, int nextCompleted
        ) {
            if (nextEnrolled < 0 || nextCompleted < 0
                    || nextCompleted > nextEnrolled) {
                throw new IllegalArgumentException(
                        "Requires 0 <= completed <= enrolled"
                );
            }

            Integer slot = idToIndex.get(id);
            if (slot == null) return false;

            enrolled[slot] = nextEnrolled;
            completed[slot] = nextCompleted;
            return true;
        }

        // Creates a new metadata version; does not copy hot arrays.
        public boolean renameCourse(
                long id, String nextTitle
        ) {
            String title = requireText(
                    nextTitle, "title"
            );
            CourseMeta old = metadataById.get(id);
            if (old == null) return false;

            Map<Long, CourseMeta> next =
                    new HashMap<>(metadataById);
            next.put(
                    id,
                    new CourseMeta(
                            old.id(), title, old.category()
                    )
            );

            metadataById = Map.copyOf(next);
            return true;
        }

        public Map<Long, CourseMeta> metadataSnapshot() {
            return metadataById;
        }

        // Joins only when the caller needs full data.
        public Optional<CourseOverview> overview(long id) {
            Integer slot = idToIndex.get(id);
            CourseMeta meta = metadataById.get(id);
            if (slot == null || meta == null) {
                return Optional.empty();
            }

            return Optional.of(new CourseOverview(
                    meta, enrolled[slot], completed[slot]
            ));
        }

        public List<HotStats> statsSnapshot() {
            List<HotStats> out = new ArrayList<>();
            for (int i = 0; i < ids.length; i++) {
                out.add(new HotStats(
                        ids[i], enrolled[i], completed[i]
                ));
            }
            return List.copyOf(out);
        }

        public void assertConsistent() {
            if (idToIndex.size() != ids.length
                    || metadataById.size() != ids.length) {
                throw new IllegalStateException(
                        "Hot/cold do not share the same ID set"
                );
            }

            for (int i = 0; i < ids.length; i++) {
                Integer mapped = idToIndex.get(ids[i]);
                if (mapped == null || mapped != i
                        || !metadataById.containsKey(ids[i])) {
                    throw new IllegalStateException(
                            "Invalid mapping at slot " + i
                    );
                }
                if (enrolled[i] < 0 || completed[i] < 0
                        || completed[i] > enrolled[i]) {
                    throw new IllegalStateException(
                            "Invalid progress"
                    );
                }
            }
        }
    }

    public static void main(String[] args) {
        CourseStore store = new CourseStore(
                List.of(
                        new CourseMeta(
                                101, "Intro to Java", "Java"
                        ),
                        new CourseMeta(
                                202, "DOP Basics", "Design"
                        ),
                        new CourseMeta(
                                303, "Intro to SQL", "Database"
                        )
                )
        );

        store.updateStats(101, 120, 80);
        store.updateStats(202, 75, 40);
        store.updateStats(303, 0, 0);

        System.out.println(
                store.totalEnrolled()
        ); // 195
        System.out.println(
                store.halfCompletedCourses()
        ); // [101, 202]

        Map<Long, CourseMeta> oldMetadata =
                store.metadataSnapshot();
        List<HotStats> oldStats = store.statsSnapshot();

        store.renameCourse(202, "Data Design");
        store.updateStats(202, 80, 42);
        store.assertConsistent();

        System.out.println(
                oldMetadata.get(202L).title()
        ); // DOP Basics

        System.out.println(
                store.metadataSnapshot().get(202L).title()
        ); // Data Design

        System.out.println(
                store.overview(202).orElseThrow()
        );

        System.out.println(
                oldStats.get(1).enrolled()
        ); // 75: old snapshot unchanged
    }
}
```

### 7.1. Optimized Boundaries

`totalEnrolled()` and `halfCompletedCourses()` do not have to allocate a `CourseOverview` for each entity and do not look up metadata inside the hot loop. When the detail page needs name/category, `overview(id)` performs a lookup only for that ID.

`renameCourse` copies the metadata map to produce a new version. Since `CourseMeta` holds immutable `long` and `String` values, records in the old version are unaffected after a rename.

### 7.2. Costs and Limits

**Do not assume copy-on-write is free.** `new HashMap<>(metadataById)` iterates/copies the map structure proportional to entry count: each rename costs roughly `O(n)` plus extra allocations. With small sets and rare updates, that can be acceptable; with millions of courses and frequent updates, another approach is needed.

`updateStats` writes two numeric columns sequentially. If multiple threads read/write concurrently without coordination, a reader might observe new `enrolled` alongside old `completed`; this is a single-threaded example, not a thread-safe snapshot.

The example also assumes a fixed set of courses. When adding/removing courses, the hot store, ID map, and metadata must be updated as **one consistent logical change**.

## 8. Read-Very-Often, Write-Rarely Data: Immutable Snapshots

A typical case is a feature-flag or configuration table, read on almost every request yet rarely updated.

```text
Reader A --> Snapshot v7
Reader B --> Snapshot v7

Writer creates Snapshot v8
          |
          v
Publish a single v8 reference

Reader C --> Snapshot v8
```

Each reader can hold one snapshot throughout an operation. Only when configuration changes does a new version need to be created.

### 8.1. Java 17 Example with AtomicReference

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

final class ReadMostlyFlags {
    private final AtomicReference<Map<String, Boolean>> current =
            new AtomicReference<>(Map.of());

    public boolean enabled(String key) {
        Objects.requireNonNull(key, "key");
        Map<String, Boolean> snapshot = current.get();
        return snapshot.getOrDefault(key, false);
    }

    public void update(String key, boolean value) {
        Objects.requireNonNull(key, "key");

        current.updateAndGet(old -> {
            Map<String, Boolean> next = new HashMap<>(old);
            next.put(key, value);
            return Map.copyOf(next);
        });
    }

    public Map<String, Boolean> snapshot() {
        return current.get();
    }
}
```

`AtomicReference.get()` provides a reference to the current snapshot map. `updateAndGet` may re-invoke the lambda under write contention, so the function producing the new version must have **no external side effects**: do not send notifications, write business logs, or perform non-repeatable I/O inside the lambda.

`Map.copyOf` creates a map that cannot be mutated through the map API. `Boolean` values are also immutable, so each snapshot stays stable. **If values are mutable objects, `Map.copyOf` does not deep-copy those objects.**

The example defines missing keys as `false`. For security-sensitive flags, handling missing keys must be defined by an explicit security policy, not inferred from this example.

### 8.2. One Request, One Configuration Version

If a decision must read multiple flags from **the same version**:

```java
Map<String, Boolean> flags = store.snapshot();

boolean featureA =
        flags.getOrDefault("featureA", false);
boolean featureB =
        flags.getOrDefault("featureB", false);
```

Both lookups on `flags` use the same map. Replacing them with two calls to `store.enabled(...)` allows a writer to publish a new version in between, causing the request to observe two different versions.

## 9. Reading Hot/Cold Data from Different Versions

A detail API might experience:

```text
Read hotStats version 12
Writer updates metadata 7 -> 8
Read metadata version 8

Response = Hot v12 + Meta v8
```

This may be good enough for display, yet it **is not a transactional snapshot at a single point in time**.

Three common contract levels:

| Level | Meaning | Example |
| --- | --- | --- |
| Best effort | Accepts that fields may originate from different times | Informational dashboard |
| Version-aware | Response includes `version`/`asOf` showing freshness of each part | Analytics API needing reconciliation |
| Consistent snapshot | All parts come from a consistent data boundary | Decisions with strong invariants |

You cannot arbitrarily attach two version counters and declare them consistent. If hot and metadata come from two separate transactional sources, you need a shared **epoch/commit** definition, transaction, or appropriate synchronization protocol.

### 9.1. When Is Eventual Consistency Inappropriate?

A read path can use lagging figures for charts, yet **should not** rely on a lagging projection to decide:

- Whether a course still has seats open for enrollment.
- Whether a user still has permission to access a resource.
- Whether an account is still active or suspended.
- Whether inventory, quota, or balance is sufficient for a transaction.

The authoritative source must enforce invariants at commit time via transactions or appropriate concurrency controls.

## 10. Cache Invalidation and Event Processing

Whenever data is replicated for fast reads, you must define how it stays fresh.

```text
CourseMeta(id=202, version=7, title="DOP Basics")
CourseMeta(id=202, version=8, title="Data Design")
```

Cases to handle:

1. Update succeeds, yet cache has not received the signal.
2. Events arrive late.
3. Events are delivered multiple times.
4. Version 7 event arrives after version 8.
5. Projection drops an event and needs rebuilding.
6. Source rolled back or cancelled a request.
7. Readers hold an old snapshot while writer updates.

Common strategies:

- **Invalidate on write:** delete/mark cache dirty upon successful source write.
- **Event-based refresh:** update projection from versioned, idempotent events.
- **TTL:** refresh on a timer, accepting a policy-bounded level of staleness.
- **Batch rebuild:** reconstruct snapshots periodically/by epoch.
- **Read-through:** on cache miss, load from the authoritative source.

**TTL does not replace transactions or strong freshness guarantees.** Shortening expiration only alters the probability and duration of stale reads under normal conditions.

## 11. Cost of Copy-on-Write: Rare Updates on a Large Set

Copying an entire `Map` when editing one entry has cost proportional to entry count.

Let:

- `N`: number of metadata entries.
- `Q`: number of reads in an interval.
- `U`: number of updates in the same interval.
- `Tcopy(N)`: time to build a new map snapshot.
- `Tread`: snapshot lookup time.

A directional cost model:

```text
SnapshotCost ~ Q * Tread + U * Tcopy(N)
```

When `Q` is very large and `U` is small, paying on the write path keeps reads simple. Yet when `N` or `U` grows large, consider alternatives:

| Option | Benefit | Trade-off |
| --- | --- | --- |
| Copy whole map | Easy to understand; each copy is a snapshot | `O(N)` per update |
| Persistent map | Shares immutable structure | Extra indirection/objects, varies by algorithm |
| Sharded snapshot | Copy shard instead of whole table | Shard management and cross-shard consistency |
| Indexed database | Keyed row updates | I/O/transactions, added latency |
| Locked mutable map | Avoids copying whole table | Lock contention and concurrency rules |
| Batch updates | One build for multiple changes | Publication latency and batch handling |

**Structural sharing** means old/new versions share **immutable** nodes—not shared references to a mutable object that continues to be modified.

### 11.1. When Using Sharding

For example, one million entries split across 100 roughly equal shards. Instead of copying one million entries per update, copy roughly 10,000 entries in the affected shard, assuming distribution and implementation permit.

However, if a request requires a consistent snapshot across multiple shards, you cannot merely grab each shard at arbitrary times and assume a unified system version.

## 12. Rarely Written Data Can Still Be a Hot-Read Column

For example, a physics system needs `weight` every frame:

```java
for (int i = 0; i < size; i++) {
    result[i] = input[i] * weights[i];
}
```

`weights[]` may be updated only a few times a year, yet it is **hot read data**. Storing weights in a `Map<EntityId,Double>` and looking up each entity inside the loop can hurt locality.

A combined approach:

- Keep `weights[]` or a sequentially accessed numeric table on the hot path.
- Keep `description`, `authoringNotes`, and editing info in cold metadata.
- Update `weights[]` at batch/version boundaries with clear publication rules if concurrent readers exist.
- If many entities share a config, consider grouping by `configId` to cut lookups.

**Split by which fields are used together, not by a single "rarely written" label.**

## 13. AoS, SoA, and Indirection Cost

**Array of Structures (AoS):**

```text
Course(id, enrolled, completed, title, category)
Course(id, enrolled, completed, title, category)
...
```

**SoA + metadata:**

```text
ids       [101, 202, 303, ...]
enrolled  [120,  75,   0, ...]
completed [ 80,  40,   0, ...]

metadataById:
  101 -> CourseMeta(...)
  202 -> CourseMeta(...)
  303 -> CourseMeta(...)
```

SoA can scan a few numeric columns quickly, yet detail APIs must look up metadata by ID. The right choice depends on the ratio of query types.

In Java, `List<Course>` usually holds an array of object references and does not guarantee primitive fields of records sit contiguously like C structs. Primitive arrays specify element contiguity more clearly, though physical placement and JIT optimizations remain managed by the JVM.

### 13.1. A System with Multiple Consumers

If the dashboard uses a hot SoA, search uses an inverted index, and UI uses full `CourseOverview`, the system may maintain **multiple read representations** from one source of truth.

That is a deliberate trade-off: faster reads per consumer at the cost of higher update, versioning, reconciliation, and operational complexity. Do not replicate data without a real need.

## 14. Insertions, Deletions, and Layout Changes

The Java example has a fixed course count. When allowing inserts/deletes, both models must stay in sync:

**Adding a course:**

1. Validate ID and metadata.
2. Ensure ID does not already exist.
3. Allocate hot slot and append numeric columns.
4. Update `idToIndex`.
5. Add metadata.
6. Publish completed state only according to the chosen protocol.

**Deleting a course:**

1. Decide soft delete, archive, or physical delete.
2. Delete/mark hot row.
3. Handle metadata and relationships.
4. If the hot store uses swap-remove, update `idToIndex` for the moved last entity.
5. Invalidate caches and update read projections.

Never delete on only one side and leave an ID missing metadata when the contract requires completeness. If valid intermediate states exist, represent them explicitly.

### 14.1. Slot Versioning and IDs

Logical IDs identify entities. Dense slots can shift during sorting, compaction, or swap-remove. If a consumer holds a raw slot over time, after a layout change it may read the wrong entity's data.

Solutions include storing IDs and re-looking them up, using `layoutVersion`, or designing stable handles/generations. However, a version check **does not provide synchronization by itself** if a writer can mutate layout between check and read.

## 15. Multiple Threads: State Must Be Published Consistently

A writer executing:

```text
ids = newIds
enrolled = newEnrolled
completed = newCompleted
metadata = newMetadata
```

does not perform an **atomic swap of all four structures**. Unsynchronized readers can see new numeric arrays paired with old metadata.

Valid organizations:

**Single writer / phase boundaries:** one owner updates, readers access only during permitted phases.

**Whole-state lock:** protects the map, arrays, and related invariants together.

**Immutable aggregate snapshot:** bundle components belonging to the same version into one object, then publish **a single snapshot reference** via a synchronization mechanism such as `AtomicReference<Snapshot>`.

```text
Snapshot v7 = {ids, numbers, metadata, index}
                      |
           Build new version separately
                      |
                      v
Snapshot v8 = {newIds, newNumbers, newMeta, newIndex}
                      |
               Publish one reference
```

Arrays/maps inside a snapshot **must not be mutated after publication**. If a writer reuses old buffers while readers still hold them, it is not an immutable snapshot. Double buffering is safe only with proper buffer ownership and lifecycle rules.

A `ConcurrentHashMap` for metadata does not make two `enrolled`/`completed` arrays automatically consistent either.

## 16. Batch Processing and SIMD

A hot update loop:

```java
for (int i = 0; i < size; i++) {
    completed[i] = Math.min(
            enrolled[i],
            completed[i] + increments[i]
    );
}
```

has primitive arrays and uniform operations, potentially suiting cache/SIMD optimizations. Yet this snippet **lacks sufficient constraints**: `increments[i]` could be negative; `int` addition can overflow and produce wrong numbers.

If the contract requires `0 <= completed <= enrolled`, compute candidates more safely:

```java
long candidate =
        (long) completed[i] + increments[i];

if (candidate < 0 || candidate > enrolled[i]) {
    throw new IllegalArgumentException(
            "Invalid progress value"
    );
}
```

If the whole batch must be **all-or-nothing**, prepare all candidates in a workspace, validate completely, and then commit; never throw an exception mid-loop after modifying half the data.

### 16.1. Batch Snapshots

A pipeline can:

```text
Receive batch commands
          |
          v
Validate and compute in workspace
          |
          v
Check batch-wide invariants
          |
          v
Publish a read snapshot
```

Confining mutations to a workspace and publishing a single version lets multiple consumers read more consistent data, at the cost of batch refresh latency.

**There is no guarantee** primitive arrays will auto-vectorize on every JVM/CPU. To conclude SIMD helps, inspect generated code and real performance measurements.

## 17. ECS: Frequently Processed Data and Rarely Used Metadata

In **Entity–Component–System (ECS)**, a physics system may need:

```text
Position
Velocity
CollisionFlags
Mass
```

A UI inspector may need:

```text
DisplayName
Description
AuthoringMetadata
```

Placing long UI metadata inside every chunk that the physics system must traverse can bloat the hot data region. Metadata can be separated and looked up by entity ID when the user opens the inspector.

Yet `Mass` rarely changes while physics still reads it every frame: consider keeping it on the hot path or organizing data for fast coefficient access.

### 17.1. Shared Configs

If many entities share one configuration:

```text
entityId -> configId
configId -> immutable Config(weight, maxSpeed)
```

Sharing configs avoids duplicating records. Yet performing a random map lookup by `configId` every frame can hurt performance. You can group entities by config ID, use a small indexed table, or copy **truly hot coefficients** into numeric columns.

When a shared config updates rarely, clarify which version applies to the current physics frame; do not let one frame observe half-old, half-new parameters if the contract requires a uniform config.

### 17.2. Archetype Transitions

Adding/removing components can move an entity between archetypes/chunks. Related columns must move, entity-ID-to-location mappings must update, and cached slots must be invalidated. Two independent ECS component stores **do not automatically share the same dense index**.

## 18. Do You Need CQRS or Event Sourcing?

**CQRS** (*Command Query Responsibility Segregation*) separates the model serving **write commands** from the model serving **read queries**. A read projection can be designed as SoA or summary tables for fast answers.

However:

- Separating hot arrays from metadata inside one class **is not necessarily CQRS**.
- CQRS **does not mandate** event sourcing.
- CQRS **does not mandate** splitting into two services or two databases.
- If read/write models share a transaction, eventual consistency is not inherent.
- Event sourcing stores events as the authoritative data source, distinct from merely having a cache/read projection.

Use the simplest design meeting requirements. Every added replicated structure requires schema management, updates, rebuilds, verification, and recovery.

## 19. Total Cost and Break-Even Analysis

A decision-oriented model:

```text
CostSplit =
    HotScan
  + DetailJoin
  + ColdUpdate
  + ProjectionRefresh
  + Synchronization
  + AllocationAndGC

CostTogether =
    FullRecordRead
  + Update
  + Synchronization
  + AllocationAndGC
```

Suppose building a read model takes 20 ms, yet saves 0.5 ms per dashboard pass:

```text
20 ms < k * 0.5 ms
=> k > 40
```

At least **41 passes** are needed before the next rebuild for savings to exceed preparation cost, considering only those two quantities. If a detail API also pays extra join overhead, the break-even point shifts.

### 19.1. What to Measure?

| Group | Metrics |
| --- | --- |
| Hot path | Throughput, P50/P95/P99, bytes read, cache misses if measurable |
| Cold update | Copy/rebuild time, allocations and GC |
| Detail API | Join frequency, map/database lookup latency |
| Memory | Live set and peak while building snapshots |
| Consistency | Projection lag, cache age, version errors |
| Correctness | ID alignment, invariants, and snapshot consistency |
| Operations | Rebuildability, handling duplicate or late events |
| System-wide | Cost across all consumers, not just one loop |

For Java, use benchmarks with JIT warm-up and multiple iterations; JMH helps for microbenchmarks. Never infer speed from a single `System.nanoTime()` call in `main`.

## 20. Common Design Errors

**Error 1 — Assuming rarely updated means rarely read.** Coefficients read every frame stay on the hot path even if updated rarely.

**Error 2 — Splitting every field into its own map.** Adds lookups and hurts maintainability without supporting evidence.

**Error 3 — Copying a whole large map on every single-entry edit.** `O(N)` cost can exceed read benefits.

**Error 4 — Treating `Map.copyOf` as a deep copy.** Mutable objects inside can still change.

**Error 5 — Calling two reads from different versions a consistent snapshot.** Aggregate snapshots or proper transactions are needed.

**Error 6 — Using a lagging projection for strong write decisions.** Can corrupt capacity, permissions, or quotas.

**Error 7 — Forgetting invalidation/cache versioning.** Stale data lives too long or old events overwrite newer ones.

**Error 8 — Confusing entity IDs with dense slots.** Two independent stores have separate layouts; join by ID.

**Error 9 — Inserting/deleting only in hot or cold.** ID sets diverge and lookups return incomplete results.

**Error 10 — Using a thread-safe map while ignoring two mutable arrays.** Readers can still observe half-updated data.

**Error 11 — Calling a mutable buffer a snapshot.** If a writer keeps modifying it, readers do not have a stable snapshot.

**Error 12 — Measuring only scan speed while ignoring model update cost.** The overall pipeline may actually be slower.

**Error 13 — Tests that only count records.** Must verify IDs and all related values.

**Error 14 — Caching permissions without consistency.** Can cause security issues even when updates are rare.

## 21. Practice Exercises

### 21.1. Exercise 1 — Classifying Fields by Frequency

A course has:

```text
id, title, category, description,
enrolled, completed, active,
accessPolicy, authorBio
```

Assumptions:

- The dashboard scans all courses 20 times/second needing only `id/enrolled/completed/active`.
- The detail page opens 50 times/minute needing descriptive fields.
- Admins edit `title/category` 5 times/day.
- Access permissions are checked on every relevant request.

Build a **read/write/freshness** table for each field. Propose a hot read model, cold metadata, and dedicated handling for `accessPolicy`.

### 21.2. Exercise 2 — Tracing Snapshots

```text
Meta v1: title="DOP Basics"
Hot  v9: enrolled=75, completed=40

After update:
Meta v2: title="Data Design"
Hot  v10: enrolled=80, completed=42
```

A request reads Hot v9 then Meta v2. Explain:

1. Is the result necessarily wrong?
2. Is it a point-in-time consistent snapshot?
3. Can a dashboard accept it?
4. If deciding enrollment eligibility, where must data come from?
5. How can `asOf`/versioning be designed?

### 21.3. Exercise 3 — Comparing Copy-on-Write and Sharding

There are 1 million metadata entries and 100 updates/minute. One approach copies the whole map per update; another splits into 100 roughly equal shards.

Roughly compute entries touched per minute, then state the impact of:

- Uneven shard distribution.
- Cross-shard consistent queries.
- Peak memory and GC.
- Lookups by ID.
- Old versions retained by readers.

**Hint:** whole-map copy touches roughly 100 million entries across 100 updates; copying one 10,000-entry shard per update touches roughly 1 million entries under uniform assumptions, excluding other overhead.

### 21.4. Exercise 4 — Java 17 Testing

Write tests for `HotColdCourseDemo`:

1. Duplicate IDs are rejected.
2. Empty title/category is rejected.
3. `updateStats` does not alter metadata.
4. Renaming does not alter `totalEnrolled`.
5. Old metadata snapshot retains old title.
6. Old stats snapshot retains old numbers.
7. `overview(id)` merges metadata and stats accurately.
8. Non-existent IDs return empty/false per contract.
9. `completed > enrolled` is rejected.
10. If adding/deleting courses, which structures must be synchronized?

### 21.5. Exercise 5 — Choosing Layout for Two Workloads

**Workload A:** frequently scans 500,000 courses for aggregation; detail API is rare.

**Workload B:** most requests load full course details by ID; dashboard aggregates once/day.

Compare SoA + cold metadata, full records, materialized read projections, and caching. Analyze lookups, scans, memory, and refresh costs. Is the same design likely best for both A and B?

### 21.6. Exercise 6 — ECS and Shared Config

A simulation has Position, Velocity, ModelConfig, and Description. Physics reads `weight/maxSpeed` every frame; UI opens Description only occasionally; ModelConfig changes weekly.

Design:

- Hot components/columns.
- Cold metadata looked up by ID.
- How configs are shared among entities of the same model.
- When coefficients should be copied into SoA instead of map lookup.
- How to guarantee a frame uses a single config version.

### 21.7. Exercise 7 — Break-Even Point

Building a read model takes 20 ms and saves 0.5 ms per scan pass.

1. How many passes before rebuild are needed to break even?
2. If rebuilding is required every 10 passes, what is the outcome?
3. If the detail API slows down by 10 ms total, how does the break-even point shift?
4. What else must be measured to confirm real gains?

**Hint:** with a 20 ms setup cost, `k >= 41` is needed. With 10 ms extra cost elsewhere, at least 61 passes are required.

## 22. Self-Check Questions

1. Why are read frequency and write frequency two independent dimensions?
2. How should data that is rarely updated yet read every frame be stored?
3. How does SoA help numeric scan loops avoid unrelated data?
4. Why can splitting metadata slow down a detail API?
5. How does a source of truth differ from a read projection and a cache?
6. When is eventual consistency acceptable?
7. What does `Map.copyOf` guarantee and not guarantee?
8. Why do immutable snapshots suit read-many/write-rare workloads?
9. Why must the function passed to `AtomicReference.updateAndGet` have no side effects?
10. If calling `current.get()` twice, are you guaranteed the same version?
11. When does copying the entire map per update become a bottleneck?
12. How do sharding and structural sharing help single-entry updates?
13. Why must hot SoA and cold metadata join by ID?
14. Why is a method updating two arrays not automatically atomic for multithreaded readers?
15. When should snapshots be published in batches?
16. How should ECS separate rarely used metadata from hot components?
17. Which costs must be measured beyond hot loop duration?
18. Which test verifies that renaming does not alter progress numbers?

## 23. Summary

**Separating frequently read data from rarely updated data** is a decision driven by **consumers, access frequencies, update lifecycles, and consistency requirements**, not a rule that "everything changing slowly belongs away from the hot path." A field can be read heavily while still rarely written; in that case, an immutable snapshot or a scan-optimized hot read column can be especially fitting.

When workloads scan large volumes, **SoA with only the truly required columns** can cut unrelated data. Rarely used metadata can reside separately, be joined by ID when consumers require it, and be updated via immutable records, copy-on-write, or another scheme suited to size and write rate. Every new boundary needs explicit contracts for IDs, versions, cache invalidation, and consistency.

Following **Data Oriented Programming**, keep mutation ownership transparent, separate processing from data shape, and measure **the total workload**. A faster read path is only worth keeping when its benefits exceed join, update, synchronization, versioning, and structural complexity costs.
