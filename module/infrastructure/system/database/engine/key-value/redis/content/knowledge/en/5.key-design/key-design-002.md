# Key Design by Entity, Relationship, and Access Pattern

Redis stores data by **key**, but how keys are designed directly determines which commands the application must call, the number of network round-trips, memory usage, scalability, and consistency. When working with Redis, do not start by asking "what tables do we have to convert into keys?"—ask **how the application reads and writes data**.

For example, an online learning platform needs to read course info by ID, check whether a student is enrolled, retrieve a student's course list, display a leaderboard, and cache course details. Each requirement may suit a different key and data structure. Redis supports String, Hash, List, Set, Sorted Set, and Streams; TTL helps manage data lifecycles. Proper design must also account for persistence, concurrent operations, replication, Redis Cluster, and how the Java client accesses data.

This lesson belongs to the **Key Design** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. We will design a small yet scalable Redis model in which **entities**, **relationships between entities**, and **access patterns** are the three deciding factors.

## 1. Start from Access Patterns, Not Table Names

Suppose the system has `Course`, `Student`, `Enrollment`, and `Lesson` entities. Before creating Redis keys, list the actual queries and updates that must be served.

| Code | Application Need | Operation to Optimize | Suggested Redis Structure |
| --- | --- | --- | --- |
| Q1 | View course details by ID | Read a few attributes or all data of an entity | Hash or String containing serialized data |
| Q2 | Check whether student 7 is enrolled in course 42 | Membership check without scanning a list | Set of students belonging to the course |
| Q3 | List courses taken by student 7 | Query the reverse relationship | Set or Sorted Set of courses belonging to the student |
| Q4 | Get the top 10 highest-scoring students in course 42 | Ordered query by score | Sorted Set |
| Q5 | Increment view count for lesson 100 | Concurrent writes from multiple Java instances | Numeric String with `INCR` |
| Q6 | Return a frequently read course info page | Expirable and reloadable cache | String with TTL |
| Q7 | Get published courses under the Redis topic | Filter by a non-primary-key attribute | Secondary index Set or query the source database |

For each query, add four pieces of information: **read/write frequency**, **expected element count**, **acceptable staleness**, and **target latency**. For example, "check enrollment" called every time a lesson opens may require a fast membership lookup. By contrast, "list all enrollments for the year" may be a reporting task better suited to a relational database.

```mermaid
flowchart TD
    A[Business Requirement] --> B[Read and Write Patterns]
    B --> C{Read by key or condition?}
    C -->|By ID| D[Hash / String]
    C -->|Membership relationship| E[Set]
    C -->|Ordered / scored| F[Sorted Set]
    C -->|Arbitrary filtering, complex JOIN| G[Source database or dedicated index]
    D --> H[Design key, TTL, updates, and monitoring]
    E --> H
    F --> H
    G --> H
```

This model guides the initial choice; a single business feature can use multiple structures in parallel. Redis does not automatically create foreign keys, relational indexes, or guarantee that all keys representing the same entity stay in sync.

## 2. Build a Consistent Key Naming Convention

Redis has no data directory tree. Colons `:` in key names are purely an **application-defined convention** that helps distinguish data type, environment, and owner. For example:

```text
edu:v1:tenant:acme:course:42:meta
│   │  │      │    │      │  └─ purpose: metadata
│   │  │      │    │      └──── entity ID
│   │  │      │    └─────────── entity type
│   │  │      └──────────────── tenant
│   │  └─────────────────────── tenant scope
│   └────────────────────────── key convention version
└────────────────────────────── system name
```

Sample keys used throughout this lesson:

| Key Name | Role | Redis Type |
| --- | --- | --- |
| `edu:v1:tenant:acme:course:42:meta` | Attributes of course 42 | Hash |
| `edu:v1:tenant:acme:course:42:members` | Students in course 42 | Set |
| `edu:v1:tenant:acme:student:7:courses` | Courses of student 7 | Set |
| `edu:v1:tenant:acme:course:42:leaderboard` | Leaderboard of course 42 | Sorted Set |
| `edu:v1:tenant:acme:lesson:100:views` | View counter for lesson 100 | String |
| `edu:v1:tenant:acme:cache:course:42` | Cached API response | String with TTL |
| `edu:v1:tenant:acme:index:courses:published` | IDs of published courses | Set |

A good convention typically has the following properties:

1. **Stable:** renaming a course's display title does not change the key if its ID remains 42. Use immutable IDs whenever possible.
2. **Scoped:** separate environments, applications, or tenants to prevent two modules from accidentally writing to the same key.
3. **Purposeful:** suffixes like `:meta`, `:members`, `:views` clarify structure and usage.
4. **Versioned when migration is needed:** `v1` helps distinguish two different encodings during a transition period; it is not mandatory for every system.
5. **No sensitive data exposure:** avoid embedding emails, phone numbers, session tokens, passwords, or personal information directly in key names. Key names can appear in logs and monitoring tools.
6. **Length-bounded:** overly long key names waste RAM and bandwidth. User-supplied values should be normalized, length-checked, or mapped to a stable ID/hash before assembling keys.

Do not assume that merely having `tenant:acme` in a key makes Redis automatically block other tenants from reading it. Tenant isolation and access control are responsibilities of application architecture, ACLs, connections, and operational procedures.

## 3. Represent an Entity with a Hash or a String?

For Q1, course information can be stored as a Hash:

```redis
HSET edu:v1:tenant:acme:course:42:meta title "Redis Foundations" level "beginner" status "published" owner_id "9"
HGET edu:v1:tenant:acme:course:42:meta title
HMGET edu:v1:tenant:acme:course:42:meta title status
HGETALL edu:v1:tenant:acme:course:42:meta
```

Hash allows updating a single field without rewriting all data:

```redis
HSET edu:v1:tenant:acme:course:42:meta title "Redis in Practice"
HGET edu:v1:tenant:acme:course:42:meta title
```

If the application only reads and writes an entire serialized DTO, a String holding JSON may be simpler:

```redis
SET edu:v1:tenant:acme:cache:course:42 "{\"id\":42,\"title\":\"Redis in Practice\",\"status\":\"published\"}" EX 300
GET edu:v1:tenant:acme:cache:course:42
```

| Criterion | Hash | String Containing JSON |
| --- | --- | --- |
| Accessing one attribute | Direct `HGET` | Typically must fetch the whole string and parse JSON on the client |
| Updating one attribute | `HSET` | Typically must read, modify JSON, and write back; can introduce races |
| Fetching the whole object | `HGETALL` or select fields via `HMGET` | `GET` one value then deserialize |
| Schema management | Application defines field names and semantics | Application defines JSON schema |
| Memory/performance | Depends on field count, sizes, and how Redis encodes the Hash | Depends on payload size and mutation frequency |
| Common TTL | Key-level TTL; Hash field-level TTL depends on Redis version | Key-level TTL on String |

There is no universal "Hash is always faster than JSON" answer. A Hash with thousands of fields and frequent `HGETALL` calls can be very bandwidth-heavy; a large JSON String modified repeatedly also incurs serialization and transfer overhead. Choose based on how many fields are read, update patterns, data sizes, and actual benchmarks.

**One entity can correspond to multiple keys**: metadata in a Hash, members in a Set, and scores in a Sorted Set. Conversely, deleting the entity requires identifying all related keys and establishing a cleanup policy.

## 4. Representing One-to-Many and Many-to-Many Relationships

In a relational database, an `enrollments(student_id, course_id)` table can serve enrollment queries. In Redis, the two questions "who belongs to course 42?" and "which courses is student 7 enrolled in?" may require **two lookup directions**.

### Course → Students Relationship

```redis
SADD edu:v1:tenant:acme:course:42:members student:7 student:8
SISMEMBER edu:v1:tenant:acme:course:42:members student:7
SCARD edu:v1:tenant:acme:course:42:members
```

`SISMEMBER` returns `1` if student 7 belongs to the Set, `0` otherwise. `SCARD` returns the member count. Sets deduplicate elements, which fits an "enrolled or not" relationship, though they do not store enrollment order.

### Student → Courses Relationship

```redis
SADD edu:v1:tenant:acme:student:7:courses course:42
SADD edu:v1:tenant:acme:student:8:courses course:42
SMEMBERS edu:v1:tenant:acme:student:7:courses
```

`SMEMBERS` is suitable when the element count is small and bounded. For very large sets, use `SSCAN` for incremental iteration or design an ordered pagination scheme with a Sorted Set or database. `SSCAN` does not provide stable page-number pagination under concurrent updates.

```mermaid
flowchart LR
    C[course:42:members / Set] -->|student:7| S1[Student 7]
    C -->|student:8| S2[Student 8]
    S1 -->|course:42| R[student:7:courses / Set]
```

The two Sets are **two representations of the same relationship**, so both must be updated and reconciled. Redis does not maintain inverted indexes automatically like a relational database. When student 7 leaves course 42, you must remove `student:7` from the course's Set and `course:42` from the student's Set.

### When the Relationship Has Its Own Attributes

An enrollment record might have a timestamp, payment status, progress, and exam results. Storing membership in a Set alone is not enough to describe the whole relationship. You can add:

```text
edu:v1:tenant:acme:enrollment:42:7:meta
```

with a Hash containing `enrolled_at`, `progress`, and other attributes, provided the ID-pair access pattern is stable. However, this increases the key count and the risk of partial updates. If the data is an authoritative enrollment record requiring strong transactions/constraints, an RDBMS should typically hold the source of truth while Redis Sets serve as fast, rebuildable read indexes.

## 5. Choosing Sets, Sorted Sets, and Secondary Indexes by Query

### When Order Is Needed: Use a Sorted Set

Q4 needs the highest-scoring students. A Sorted Set stores each unique member with a score:

```redis
ZADD edu:v1:tenant:acme:course:42:leaderboard 95 student:7 80 student:8
ZREVRANGE edu:v1:tenant:acme:course:42:leaderboard 0 9 WITHSCORES
ZSCORE edu:v1:tenant:acme:course:42:leaderboard student:7
ZREVRANK edu:v1:tenant:acme:course:42:leaderboard student:7
```

`ZREVRANGE 0 9` returns up to 10 members in descending score order. `ZREVRANK` returns the **0-based** rank in descending order, or nil if the member does not exist. For score-based rankings that update frequently, Sorted Sets avoid having the application read all members and sort them itself.

If you want to list a student's courses **by enrollment time**, a Sorted Set with `course:42` as the member and a timestamp as the score may fit better than a Set. However, if you only need membership checks, a Set has a simpler model. Choose the structure by **operation**, not by the word "list" in the business description.

### When Filtering by Status/Topic: Intentional Secondary Indexes

Redis does not automatically index every field in a Hash. To support Q7, the application can maintain Sets of IDs:

```redis
SADD edu:v1:tenant:acme:index:courses:published 42 43
SADD edu:v1:tenant:acme:index:courses:topic:redis 42
SINTER edu:v1:tenant:acme:index:courses:published edu:v1:tenant:acme:index:courses:topic:redis
```

The `SINTER` result in the example is ID `42`. However, if course 42's status transitions from `published` to `draft`, **both the metadata Hash and the index Set** must be updated. If the index Set is forgotten, queries return wrong results. On large sets, Set intersection can be CPU-intensive and return many elements; do not treat Redis as a general-purpose ad-hoc query engine.

When you need flexible multi-attribute filtering, stable pagination, relational queries, or reporting aggregations, consider querying the source database or a dedicated search/indexing system. Avoid creating dozens of manual indexes if no real query relies on them.

## 6. Designing Key Lifecycles and TTLs by Data Nature

TTL is not a default parameter that "every key should have." Expiration must match the data's semantics and reconstructibility:

| Data Category | Example | Suggested TTL Principle | When the Key Disappears |
| --- | --- | --- | --- |
| Source-backed cache | `cache:course:42` | Set TTL based on required freshness; e.g., 300s for testing | Re-read database and populate cache |
| Temporary state | Session or deduplication lock | Set TTL per business and security lifetime | Handle expired session or retry request |
| Source metadata in Redis | `course:42:meta` if Redis is primary store | Typically do not set arbitrary TTLs | May cause business data loss |
| Relationships/secondary indexes | `course:42:members`, `index:courses:published` | Typically live with the entity lifecycle and sync workflow | Queries become wrong/incomplete if indexes expire independently |
| Seasonal leaderboard | `leaderboard:season:2026` | Plan season closeout, archival, and cleanup | Must know whether results were persisted to long-term storage |

Cache example:

```redis
SET edu:v1:tenant:acme:cache:course:42 "{\"id\":42,\"title\":\"Redis in Practice\"}" EX 300
TTL edu:v1:tenant:acme:cache:course:42
PERSIST edu:v1:tenant:acme:cache:course:42
TTL edu:v1:tenant:acme:cache:course:42
```

After `PERSIST`, if the key still exists, `TTL` returns `-1`: it no longer has an expiration. This command is for illustration; in real cache paths, removing TTL without an invalidation policy can leave stale cache entries around indefinitely.

Two common failure cases:

1. **Mismatched TTLs:** the metadata key still exists while the index Set has expired, causing an entity to disappear from lists even though direct ID lookup still finds it.
2. **Unintentional TTL reset:** certain whole-key overwrite commands (such as a plain `SET`) can strip the previous TTL unless a TTL-preserving option is used, whereas Hash field update commands do not automatically clear the key's TTL.

Beyond expiration, Redis also performs **eviction** when reaching `maxmemory` under the configured policy. A key whose TTL has not expired can still be evicted if the policy permits it; therefore, never rely on a cache key's presence as proof that business data is guaranteed to remain.

## 7. Multi-Key Updates: Consistency and Concurrency

Representing a relationship bidirectionally speeds up reads but introduces the **dual write** problem. Consider student 7 enrolling in course 42:

```text
1. Write the enrollment record to the business database.
2. Add student:7 to course:42:members.
3. Add course:42 to student:7:courses.
4. Refresh or invalidate related caches.
```

If step 2 succeeds and step 3 fails, the two sides in Redis become inconsistent. If the database commits but Redis fails to update, Redis serves stale indexes. When Redis serves strictly as a **replica/fast read index**, a sound approach is to write to the database first, emit events via a reliable mechanism such as a transactional outbox if needed, and then update or rebuild Redis keys; run periodic reconciliation to repair drift.

### Can Redis Combine Two Commands Atomically?

In **single-node** Redis, you can use a Redis transaction to execute queued commands without other clients' commands interleaving:

```redis
MULTI
SADD edu:v1:tenant:acme:course:42:members student:7
SADD edu:v1:tenant:acme:student:7:courses course:42
EXEC
```

However, `MULTI`/`EXEC` **does not automatically roll back succeeded commands if another command fails at execution time**; nor does it create a distributed transaction with PostgreSQL/MySQL. If the application needs conditional checks and related updates, use `WATCH` for optimistic concurrency or a script/Redis Function for appropriate atomic logic.

In **Redis Cluster**, multi-key operations have a **same hash slot** constraint. The two keys in the example belong to different entities and usually do not share a slot; such a multi-key transaction cannot automatically run across arbitrary Cluster configurations. The design must choose between co-locating via hash tags, updating independently with reconciliation, or changing the relationship representation. The next section explains this trade-off.

Additionally, a single `SADD` command is atomic for that Set; if a client resends the same member, the Set does not create duplicates. Still, single-key atomicity does not turn the entire enrollment, payment, and notification workflow into a single transaction.

## 8. Redis Cluster, Hash Slots, and Hot Keys

Redis Cluster distributes keys across **hash slots**. Commands operating on multiple keys in a single operation typically require the involved keys to reside in the same slot. Redis supports **hash tags**: when a key name contains a valid pair of curly braces, the substring inside `{...}` is used to compute the slot.

For example, the two keys below map to the same slot because they share the same hash tag:

```text
edu:v1:{acme:course:42}:meta
edu:v1:{acme:course:42}:members
```

This is useful if a design genuinely requires atomic multi-key operations **within the scope of course 42**. However, `edu:v1:{acme:student:7}:courses` does not share the course's hash tag, so this naming cannot be relied upon for multi-key transactions spanning the bidirectional relationship.

Do not assign the same tag to an **entire tenant** merely to put every key in one slot: that can funnel all traffic onto one shard and defeat partitioning. Grouping all keys of a huge course can also create a hotspot; co-locate only keys that truly need to be operated on together. Before designing hash tags, understand the workload and the Java client's Cluster limitations.

### Hot Keys and Oversized Collections

A key like `course:42:views` can receive tens of thousands of increments per second if a course is extremely popular. Even though `INCR` is a simple operation, **one key still belongs to one slot/primary**, concentrating load. You can consider sharding the counter across multiple bucket keys and aggregating periodically, though this complicates exact real-time reads.

Similarly, a `course:42:members` Set with millions of elements read via `SMEMBERS` on every request will consume excessive bandwidth and memory. For "does student 7 belong to the course?", `SISMEMBER` is more suitable; to iterate a very large list, use `SSCAN` or a deterministic ordered pagination model.

## 9. Memory Cost, Performance, and Observability

When designing keys, do not count only the value's bytes. Redis also spends memory on key names, object management structures, expiration metadata, allocator overhead, and internal data structure overhead. One million tiny Hash keys can consume far more RAM than expected from the raw data size. Conversely, stuffing too many objects into one giant Hash makes full reads and cleanup expensive.

| Symptom | Possible Design Cause | How to Investigate/Adjust |
| --- | --- | --- |
| `used_memory` grows rapidly | Many small keys, large payloads, duplicated indexes | `INFO memory`, `MEMORY USAGE <key>`, and measure on sample data |
| Certain Redis requests are very slow | `HGETALL`, `SMEMBERS`, large `LRANGE`, slow scripts | `SLOWLOG GET 10`, measure latency on Java side |
| Cache disappears before TTL | Eviction upon hitting memory limit | `INFO stats`, `maxmemory`, and `maxmemory-policy` |
| Many Redis calls per API request | Overly fragmented keys or client N+1 access | Evaluate field grouping, pipelining, and read ordering |
| One shard bears disproportionate load | Hot key or hash tag grouping too many keys | Inspect request distribution by key/slot and consider load splitting |
| List results mismatch direct ID lookup | Inverted index / secondary Set missed an update | Reconcile against source data and write paths |

Commonly used inspection commands:

```redis
TYPE edu:v1:tenant:acme:course:42:meta
HLEN edu:v1:tenant:acme:course:42:meta
SCARD edu:v1:tenant:acme:course:42:members
ZCARD edu:v1:tenant:acme:course:42:leaderboard
MEMORY USAGE edu:v1:tenant:acme:course:42:meta
INFO memory
INFO stats
```

`MEMORY USAGE` returns an estimated byte count for an existing key and does not represent total system overhead. `INFO` reflects the connected server and may require appropriate permissions. Latency should be measured on the client/API side as well (p95/p99, timeouts, cache hit/miss), not only command execution time inside Redis.

To inspect key names, use `SCAN` to iterate in batches and avoid `KEYS *` on large systems:

```redis
SCAN 0 MATCH edu:v1:tenant:acme:course:* COUNT 100
```

This command executes **one scan step**, returning a cursor and a batch of results; you must pass the returned cursor to the next call until it returns `0` to complete a full pass. `COUNT` is a hint, not a guarantee of exactly 100 keys. `SCAN` does not produce a consistent snapshot under concurrent modifications and may return duplicates; scanning applications must handle that.

## 10. Hands-On Lab: Key Design for Course 42

The commands below can be entered directly into `redis-cli` on a **dedicated practice Redis instance**. To keep the exercise repeatable, all keys use the `edu:v1:tenant:acme:` prefix and only the listed keys are cleaned up. Do not run delete commands on shared Redis instances or ones serving live data.

### Step 1 — Create Entities and Relationships

```redis
HSET edu:v1:tenant:acme:course:42:meta title "Redis Foundations" level "beginner" status "published"
HSET edu:v1:tenant:acme:course:43:meta title "Java Essentials" level "beginner" status "published"
SADD edu:v1:tenant:acme:course:42:members student:7 student:8
SADD edu:v1:tenant:acme:student:7:courses course:42
SADD edu:v1:tenant:acme:student:8:courses course:42
ZADD edu:v1:tenant:acme:course:42:leaderboard 95 student:7 80 student:8
SET edu:v1:tenant:acme:lesson:100:views 0
SADD edu:v1:tenant:acme:index:courses:published 42 43
SADD edu:v1:tenant:acme:index:courses:topic:redis 42
SET edu:v1:tenant:acme:cache:course:42 "{\"id\":42,\"title\":\"Redis Foundations\"}" EX 300
```

### Step 2 — Verify Read Patterns

```redis
HGET edu:v1:tenant:acme:course:42:meta title
SISMEMBER edu:v1:tenant:acme:course:42:members student:7
SMEMBERS edu:v1:tenant:acme:student:7:courses
ZREVRANGE edu:v1:tenant:acme:course:42:leaderboard 0 1 WITHSCORES
SINTER edu:v1:tenant:acme:index:courses:published edu:v1:tenant:acme:index:courses:topic:redis
INCR edu:v1:tenant:acme:lesson:100:views
TTL edu:v1:tenant:acme:cache:course:42
```

Expected observations: course 42 title is `Redis Foundations`; membership check for student 7 returns `1`; student 7's Set contains `course:42`; leaderboard ranks student 7 ahead of student 8; intersection of the two indexes returns `42`; view count after one `INCR` is `1`; cache TTL counts down and may expire depending on when commands are run.

### Step 3 — Test a Change and Identify Risk

```redis
HSET edu:v1:tenant:acme:course:42:meta status "draft"
HGET edu:v1:tenant:acme:course:42:meta status
SISMEMBER edu:v1:tenant:acme:index:courses:published 42
SREM edu:v1:tenant:acme:index:courses:published 42
SISMEMBER edu:v1:tenant:acme:index:courses:published 42
```

Immediately after changing the `status` field to `draft` but before `SREM`, index queries still treat course 42 as published. This clearly illustrates **redundant data requiring synchronization**. In a real application, you must define the authoritative data source and a reconciliation policy if a write step fails.

### Step 4 — Clean Up Only the Lab Data

In a dedicated practice environment, delete the exact keys created in Step 1 rather than using `FLUSHDB` or `FLUSHALL`:

```redis
UNLINK edu:v1:tenant:acme:course:42:meta edu:v1:tenant:acme:course:43:meta edu:v1:tenant:acme:course:42:members edu:v1:tenant:acme:student:7:courses edu:v1:tenant:acme:student:8:courses edu:v1:tenant:acme:course:42:leaderboard edu:v1:tenant:acme:lesson:100:views edu:v1:tenant:acme:index:courses:published edu:v1:tenant:acme:index:courses:topic:redis edu:v1:tenant:acme:cache:course:42
```

`UNLINK` removes the specified keys from the keyspace and frees most of the memory asynchronously. The return value is the number of keys that actually existed and were removed; it may be less than 10 if some keys were already deleted or the cache expired.

## 11. Design Checklist for a New Feature

Before introducing a new group of keys to production Redis, answer:

1. Which APIs/processing flows read or write this data group? Does each flow require ID lookup, membership check, sorting, or filtering?
2. Which entity, tenant, and environment does the key belong to; is the ID stable, and could it accidentally contain sensitive data?
3. Why choose String, Hash, Set, or Sorted Set? If multiple structures describe one entity, what maintains consistency?
4. Is Redis the primary data store or a rebuildable cache/index? If Redis loses data, where does the system recover from?
5. How are TTL, eviction policy, memory limits, and key deletion when an entity is retired defined?
6. When multiple Java instances write concurrently, which operations must be atomic? If running Cluster, are keys that must be operated on together in the same slot?
7. When an entity grows from 100 to one million elements, will the current read commands still be suitable? Are there hot keys or unbalanced shards?
8. Are metrics in place for response time, cache hit/miss, memory usage, evictions, and index drift?

**Key takeaway:** Effective Redis key design starts from **the application's access patterns**, followed by choosing the data structure, key naming convention, TTL, and relationship maintenance strategy. Hash/String supports entity data; Set represents membership relationships; Sorted Set solves ordered queries; secondary indexes serve known filters. Each auxiliary structure speeds up reads at the cost of extra memory and write-synchronization responsibility. As the system scales, evaluate consistency, Redis Cluster, hot keys, persistence, and recovery from authoritative data together.
