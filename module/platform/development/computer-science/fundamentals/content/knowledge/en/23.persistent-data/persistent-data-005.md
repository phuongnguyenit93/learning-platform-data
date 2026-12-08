# Document, Key-Value, and Graph Models and Their Access Patterns

A learning platform must store **student profiles**, **lessons**, **learning progress**, **login sessions**, **courses with prerequisites**, and **relationships between learners and topics**. Not all of this data should be accessed the same way.

- When a course page displays the full title, description, and several content items for a lesson, a **document model** can be convenient because it bundles related fields into a single unit.
- When every request needs an immediate lookup of a login session via a key string, a **key–value model** fits well whenever the exact key is known.
- When answering "which lessons are direct or indirect prerequisites of this lesson?", a **graph model** naturally expresses vertices and multi-hop relationships to traverse.

Yet those are only **initial design hypotheses**. Choosing where to store data must consider **query shapes**, data volume, update rates, indexes, integrity constraints, transactions, durability, security, and operations. A model that seems to "match the data shape" can still perform poorly if frequent queries lack efficient support.

This lesson, **"Document, Key-Value, and Graph Models and Their Access Patterns,"** in the **Persistent Data** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** module, builds computer science foundations across data representation, data structures, query algorithms, and storage trade-offs. We connect concepts to services running on operating systems, networks, databases, and practical problems of a learning platform.

**Outcomes after this lesson:** Name which data and operations suit each model; read example queries; distinguish **data expressiveness** from **performant queryability**; estimate access costs; specify transaction/consistency needs accurately; and propose models driven by access patterns rather than product branding.

## 1. What Are Persistent Data and a "Data Model"?

### 1.1. Transient Runtime State Differs from Persistent Data

While a program runs, a list or dict in RAM holds transient state. If the process terminates abruptly with data only in RAM, the information is lost. **Persistent data** is managed to outlive a process's lifecycle under a storage system's contract.

Examples:
- Published lessons must survive a web server restart.
- Grading results must be recorded and recoverable after faults.
- Learning progress must not disappear merely because an API worker restarts.
- A cache can be cleared and reloaded as long as the **source of truth** remains intact.

**Writing to a database does not automatically guarantee zero data loss.** Durability promises depend on transactions, acknowledgments, write-ahead logging, replication, backups, storage hardware, and explicit configuration.

### 1.2. A Data Model Organizes Meaning and Access Operations

A **data model** describes object types, structures, relationships, and operations permitted on data.

- **Relational:** tables, rows, columns, keys, and relationships joined via `JOIN` conditions.
- **Document:** collections of documents with fields and nested structures, typically carrying an identifier.
- **Key–value:** mappings from unique keys to values via a key-based access interface.
- **Graph:** vertices, edges, and properties queried via paths and relationships.

These are **logical models**, not assertions that disk bytes physically match textbook diagrams. An engine may use B-trees, LSM-trees, hash tables, logs, page caches, or other physical structures underneath any logical model.

### 1.3. Logical Model, Physical Storage, and Access Methods

Keep three layers separate:

| Layer | Question | Example |
| --- | --- | --- |
| Logical model | What objects exist and how do they relate? | Document with `lessons` array; graph with `PREREQUISITE` edges |
| Access method | How do queries locate data? | B-tree index, hash lookup, adjacency index |
| Physical organization | How are bytes written, compressed, partitioned, and recovered? | Storage pages, WAL, replicas, SSTables |

**Never assume** that because a product is called a "graph database," every graph query is fast, or because one is "key–value," every operation is exact O(1) under all conditions. Performance depends on indexes, implementation, data volume, caches, partitioning, and query shapes.

### 1.4. Schemas Can Be Explicit or Flexible

A **schema** specifies fields and data constraints—for instance, each lesson has `lesson_id`, `title`, and published status.

- With documents, schemas may be checked in the app or DB and can allow multiple structural versions side by side.
- With key–value, values may be opaque bytes or structured payloads whose semantics follow a contract.
- With graphs, schemas may describe vertex/edge types, labels, properties, and supported constraints.

**Flexible schema does not mean "no schema needed."** Without defining types, constraints, identifiers, and version upgrades, data rapidly becomes unreadable, unsearchable, and unmaintainable.

### 1.5. One Entity Can Be Represented Across Multiple Models

Consider student U42 with display name "An" enrolled in course C7:

**Document:**

~~~json
{
  "_id": "U42",
  "displayName": "An",
  "enrollments": [
    {"courseId": "C7", "status": "active"}
  ]
}
~~~

**Key–value (conceptual):**

~~~text
Key: student:U42
Value: {"displayName":"An","enrollments":[{"courseId":"C7","status":"active"}]}
~~~

**Graph:**

~~~text
(:Student {id: "U42", displayName: "An"})
             |
             | ENROLLED_IN {status: "active"}
             v
(:Course {id: "C7"})
~~~

All three **can represent the facts**, yet queries like "find U42," "find all students in C7," and "find courses taken by friends of U42" carry different costs and implementations.

## 2. Start from Access Patterns, Not Database Brand Names

### 2.1. What Is an Access Pattern?

An **access pattern** characterizes a typical operation:

- **Lookup inputs:** Is an exact key known, or only filter predicates?
- **Desired output:** One object, a paginated list, or a path?
- **Frequency:** Queries per second, peak bursts?
- **Payload size:** A few hundred bytes or multi-MB result sets?
- **Mutations:** Write volume, single-object contention vs. multi-object updates?
- **Latency:** 10 ms, 100 ms, or background processing?
- **Consistency:** Must reads immediately follow writes, or is slight lag allowed?
- **Authorization:** Who can view which fields or relationships?

Illustrative table:

| Business query | Input | Output | Key pattern |
| --- | --- | --- | --- |
| Fetch login session | Verified session token | Session state | Exact-key lookup, TTL |
| Display a lesson | `lesson_id` | Lesson content | Get-by-ID, document projection |
| List published lessons | `course_id`, status, cursor | Paginated list | Filter, sort, pagination |
| View learner progress | `student_id`, `course_id` | Progress | Composite key, atomic update |
| Find multi-level prerequisites | `lesson_id` | Reachable vertex set | Graph traversal |
| Recommend courses via connections | `student_id` & neighborhood | Ranked list | Multi-hop traversal + ranking |
| Weekly study statistics | Time range | Aggregate | Scan/aggregation or analytics pipeline |

**Never pick one model just because "everything is JSON."** JSON is a data representation; it does not determine indexing, scanning, joining, or traversal.

### 2.2. Read-Heavy vs. Write-Heavy Workloads Differ

A course catalog may be **heavily read and rarely edited**. A clickstream event log may be **continuously appended with rare point reads**. Seat inventory or enrollment capacity may face **contended updates** demanding strict transactions.

Choosing a model depends on:
- Read/write ratio.
- Unit size.
- Rate of schema change.
- Depth of required joins.
- Time-series aggregation vs. point lookups.
- Write contention on the same key/document/node.

A giant document holding frequently updated counters easily turns into a **write hotspot**, even though reading the whole document feels convenient.

### 2.3. Point Queries, Set Queries, and Path Queries

~~~text
Point query:
  student_id -> one profile

Set query:
  status=published AND category=math
  -> many lessons filtered/sorted/paginated

Path query:
  lesson L7 -> prerequisites -> prerequisites -> ...
  -> multi-hop relationship chain
~~~

All three can run on various DBs. Yet the **dominant access pattern** and indexing/traversal primitives strongly drive simplicity and speed.

### 2.4. Document the Workload Before Designing Collections, Graphs, or Keys

A practical workflow:

1. List the 10–20 most important queries.
2. For each query, note inputs, expected cardinality, sorting, and result caps.
3. List core mutations and business transactions.
4. Identify queries sensitive to tail latency.
5. Estimate growth in learners, lessons, edges, and requests.
6. Only then model documents/keys/vertices/edges and indexes.

Unanswered items must be marked as **assumptions**, rather than silently assuming every query needs identical speed.

## 3. The Key-Value Model: Mapping Identifiers to Payloads

### 3.1. Concept

A key–value store manages a mapping:

\[
K\rightarrow V,
\]

where each key identifies a value under the store's protocol. Core operations typically include:

- **PUT/SET(key, value):** Write or replace a value.
- **GET(key):** Retrieve the value for a key.
- **DELETE(key):** Remove a key.
- **EXISTS(key):** Test whether a key exists.
- **EXPIRE/TTL(key):** Manage expiration lifetimes where supported.
- **CAS / conditional update:** Version-checked updates where supported.

**Not every key–value store exposes all these APIs.** Some support prefix scans, ranges, sorted sets, streams, or structured subfields; others expose only basic get/put.

### 3.2. Session Identifier Example

~~~text
Key:
  session:9f3a...           (properly issued unguessable identifier)

Value:
  {
    "studentId": "U42",
    "scope": ["view_courses"],
    "issuedAt": "2026-11-29T08:00:00Z"
  }

TTL:
  3600 seconds
~~~

This key is **illustrative**, not a real valid token. For secure sessions, consider storing a **hash of the secret token** rather than plaintext bearer tokens unnecessarily, paired with proper entropy, rotation, and revocation policies.

Because requests carry the session key directly, key lookup is natural—there is no need to scan all sessions matching `displayName`.

### 3.3. Keys Are Part of the Application Contract

Key design should:
- Avoid collisions across entity kinds: `student:U42`, `lesson:L10`, `progress:U42:C7`.
- Include namespace/tenant prefixes when shared: `tenant:T2:session:S9`.
- Cap lengths and standardize encoding.
- Separate user-supplied segments from system-generated segments.
- Encode/escape delimiters if IDs may contain separator characters.
- Mitigate **key collisions** and hot keys.

A composite key joining `student_id` + `course_id` needs unambiguous framing so `(ab, c)` never collides with `(a, bc)`. Use structured encoding or escaping rather than unseparated string concatenation.

### 3.4. Redis-Like Illustration

The commands below illustrate syntax common in a key–value store supporting these types—not a blueprint for a complete auth system:

~~~text
SET progress:U42:C7 '{"completed":12,"total":20}'
GET progress:U42:C7
DEL progress:U42:C7

SET session:S9 '{"studentId":"U42"}' EX 3600
TTL session:S9
~~~

Redis and specific engines differ across versions, config, persistence modes, and semantics. Never assume every KV store supports `SET ... EX` or identical JSON handling.

### 3.5. Where Does Exact-Key Lookup Shine?

When the app knows the **exact key**, the lookup path is short: locate the key in an index and return its value. With a hash index, average algorithmic lookup is near O(1) **under typical conditions**; B-tree/LSM engines and underlying storage change real cost.

Never claim every KV query is universally O(1):
- Requests may hit disk or network hops.
- Huge values dominate transfer time.
- Hash collisions, compaction, locking, and cache misses intervene.
- Range scans and secondary queries carry different costs.
- Cross-region sharding adds latency.

**Optimizing exact-key lookups** is the main strength—not a fixed-nanosecond guarantee.

### 3.6. Querying Non-Key Attributes Can Be Awkward

If students sit under `student:<id>`, finding "all students in city X" has no fast path **without a secondary index**.

Options include:
- Choosing a DB with built-in secondary indexing.
- Maintaining app-managed index keys (e.g., `city:X` -> set of student IDs).
- Using a separate document/search index.
- Building a synchronously or asynchronously updated read model.

Hand-maintained secondary indexes risk **inconsistency** if writing the primary key succeeds and updating the index fails. Use transactions, atomic batches, or repair reconciliation.

## 4. Access-Driven Key-Value Design: Sessions, Counters, Caches, and Idempotency

### 4.1. Login Sessions and Expiration

Sessions can be fetched via unguessable keys. Typical requirements:
- Exact-key GET by session identifier.
- Automatic TTL expiration per policy.
- Immediate revocation on logout or risk detection.
- Permission checks on every request.
- Never log raw sensitive tokens.
- Define **fail-closed vs. fail-open** store failure policies appropriately—never silently bypass auth when the store fails.

A TTL does not guarantee identical millisecond deletion across all replicas, nor does the client learn instantly when a session is revoked. Distinguish **logical expiration, physical deletion, and cached tokens**.

### 4.2. Cache-Aside: The Cache Is Not the Source of Truth

Common pattern:

~~~text
GET course:C7
     |
     v
Cache has value?
   /        \
 yes        no
 |           |
 v           v
Return     Query authoritative database
cache         |
              v
         Write cache with TTL
              |
              v
            Return data
~~~

Pseudocode:

~~~python
def get_course(course_id, cache, database):
    key = "course:" + str(course_id)

    cached = cache.get(key)
    if cached is not None:
        return cached

    course = database.get_course(course_id)
    if course is None:
        return None

    cache.set(key, course, ttl_seconds=60)
    return course
~~~

`get/set` is a **conceptual interface**; signatures vary by client. Distinguish cache misses from cached `None` if `None` is a valid negative-cache value—use a sentinel object or explicit wrapper.

Risks:
- **Stale cache:** DB changed while cache TTL has not expired.
- **Cache stampede:** many concurrent misses hammer the DB simultaneously.
- **Cache penetration:** repeated lookups for nonexistent keys bypass the cache.
- **Hot key:** one wildly popular key bottlenecks a cache shard.
- **Eviction:** memory pressure evicts entries early.

Never write business logic assuming caches are always populated and durable.

### 4.3. Counters and Atomic Updates

Suppose 20 concurrent requests increment a lesson view count. Flawed pattern:

~~~text
v = GET viewCount:L10
SET viewCount:L10 = v + 1
~~~

Two workers both read `v=10` and write `11`, causing a **lost update**. Where the KV store offers atomic increments, use them:

~~~text
INCR viewCount:L10
~~~

However, an atomic increment on **one key** does not make three separate key updates an all-or-nothing transaction. Know the store's **atomicity boundaries**.

### 4.4. Idempotency Keys for Side-Effecting Requests

An order-creation or submission endpoint may be retried after a timeout. Re-executing blindly can create duplicate records or double grading.

Logical pattern:

~~~text
Idempotency key: request:K239

First attempt:
  verify not yet processed
  atomically claim processing ownership for K239
  execute operation
  record queryable outcome/state

Retry attempt:
  observe K239 already processed or in progress
  return stored outcome or appropriate status
~~~

Merely claiming a temporary `SETNX` key before calling an external system still leaves uncertainty if the process crashes right after the external call succeeds. **End-to-end idempotency** binds the key to **authoritative business outcomes** under a sufficiently durable protocol; a transient lock alone does not guarantee exactly-once.

### 4.5. Rate Limiting and Quotas

A KV store can hold:
- Request counts per window.
- Token bucket state.
- In-flight job counts.
- Last-activity timestamps.

Conceptual key:

~~~text
rate:user:U42:minute:2026-11-29T08:31
  -> 37
~~~

Across multiple API workers, a shared rate-limiter store enforces global key limits unlike per-process memory. Still account for clock sync, atomicity, TTLs, retries, store outages, and fallback behavior.

**Never assume `GET` followed by `SET` is atomic.** Use atomic store primitives or transactions when limits matter strictly.

### 4.6. Does a Key-Value Store Always Survive Crashes?

No. Some KV stores act purely as RAM caches; others support snapshots/append logs; many default to non-synced writes per command. "Key–value" describes the **data model/interface**, not a durability guarantee.

For important data, verify:
- Does acknowledgment mean in RAM, in a WAL, or synced with `fsync`?
- Are replicas acknowledged before returning success?
- What write window can be lost on power failure?
- Do backups and tested restores exist?
- Are accidental deletes and accidental expirations prevented?

### 4.7. Key-Value Stores vs. Document Primary Keys

Document DBs also use primary keys like `_id`. That does not reduce the document model to plain key–value: document DBs add **secondary indexes, nested field filters, aggregations, projections**, and partial field updates.

Conversely, KV stores offering hashes or sorted sets support richer queries than bare `GET`. **Categorization highlights dominant access shapes**, not rigid walls between products.

## 5. The Document Model: Field Sets and Nested Structures

### 5.1. What Is a Document?

A **document** is a self-contained data unit of field–value pairs supporting nested objects and arrays. Common representations include JSON-like structures, BSON, or engine-specific binary formats.

Example lesson document:

~~~json
{
  "_id": "L10",
  "courseId": "C7",
  "title": "Đồ thị cơ bản",
  "status": "published",
  "durationMinutes": 35,
  "tags": ["graph", "algorithm"],
  "author": {
    "id": "U9",
    "displayName": "Giảng viên Minh"
  },
  "resources": [
    {"type": "video", "url": "/videos/L10"},
    {"type": "article", "url": "/articles/L10"}
  ],
  "updatedAt": "2026-11-29T09:00:00Z",
  "schemaVersion": 2
}
~~~

Intuitive strength: a lesson page needs title, status, tags, author preview, and resources together. One document **packages fields commonly read together**.

### 5.2. Documents Are Not Plain JSON Files on Disk

JSON is a **data syntax**; a document database is a **full engine managing storage, queries, indexes, updates, authorization, and durability** behind its API.

Writing a JSON object to disk does not grant indexes, transactions, replication, or query planning. Conversely, a document DB may encode documents internally in binary rather than raw UTF-8 JSON text.

### 5.3. Structural Flexibility

Two documents in one collection can carry different fields:

~~~json
{"_id":"L10","title":"Đồ thị cơ bản","durationMinutes":35}
~~~

~~~json
{"_id":"L11","title":"BFS và DFS","quizId":"Q42","difficulty":"medium"}
~~~

Flexibility helps when:
- Different lesson types carry varying metadata.
- Schemas evolve iteratively.
- Resource sub-objects vary by media type.
- Fields are genuinely optional.

Still, define clearly:
- Which fields are mandatory?
- Which fields are nullable vs. omitted?
- Which value types are allowed?
- Which states are valid?
- How does code handle older versions?
- Which validators/indexes/constraints apply?

Omitting strict DB-level schemas **shifts schema enforcement onto the application** rather than eliminating schema responsibility.

### 5.4. Collections and Identifiers

In the document model, a **collection** groups documents, each keyed by a **document ID** for direct lookups.

~~~text
Collection: lessons

  L10 -> {title, courseId, tags, resources, ...}
  L11 -> {title, courseId, quizId, ...}
  L12 -> {title, courseId, prerequisites, ...}
~~~

A technical document ID does not automatically enforce every business uniqueness rule. `courseCode` may need its own unique index alongside `lesson_id`. In multi-tenant apps, clarify whether IDs are globally unique or per-tenant unique.

### 5.5. Field Queries and Projections

A capable document DB supports:

~~~javascript
// MongoDB-like syntax illustrating concepts; requires matching collection/indexes.
db.lessons.find(
  {courseId: "C7", status: "published"},
  {title: 1, durationMinutes: 1, _id: 1}
)
~~~

**Filter** selects matching documents. **Projection** returns only needed fields, trimming payload size when supported by the DB and driver.

Not every document store uses this query syntax. The point is querying by **internal fields**, not solely by ID.

### 5.6. Nested Fields and Arrays

A lesson may store `tags` as a string array and `resources` as an object array. Document DBs often support indexing and querying nested paths and arrays:

~~~javascript
db.lessons.find({"author.id": "U9"})
~~~

Understand array query semantics, multikey indexes, and multi-predicate filters carefully. Across an array of objects, two independent conditions may match **two different array elements** unless you explicitly use the DB's element-matching syntax requiring both conditions on the same element.

For invariants requiring predicates to match the exact same array sub-object, use the **semantically right query operator**.

### 5.7. One Document Can Be a Convenient Atomicity Boundary

Many document DBs provide atomic updates **within a single document**. Updating `status` and `updatedAt` together in one document update is atomic under product guarantees.

However, single-document atomicity:
- Does not make **multi-document** updates atomic.
- Does not create cross-collection transactions automatically.
- Does not guarantee power-loss durability under weak write-concern settings.
- Does not stop application-level lost updates if code computes from stale reads.

Hence document boundaries directly affect how you enforce **business invariants**.

## 6. Embed vs. Reference: Core Choice of Document Modeling

### 6.1. Embed When Read Together with Tightly Bound Lifecycles

If a lesson has a few small resources always shown alongside it, embedding works well:

~~~json
{
  "_id": "L10",
  "title": "Databases",
  "resources": [
    {"id": "R1", "kind": "pdf", "label": "Reading guide"},
    {"id": "R2", "kind": "video", "label": "Intro video"}
  ]
}
~~~

**Advantages:**
- One fetch retrieves related sub-items.
- Fewer round-trips/lookups when UI needs all parts.
- Easy atomic updates across bundled fields when supported.

**Costs:**
- Larger document sizes.
- Array edits touch larger storage units and can cause contention.
- Embedded data may be duplicated across many documents.
- Unbounded array growth hits document size and indexing limits.

### 6.2. Reference When Entities Are Independent or Many-to-Many

Suppose instructor U9 teaches hundreds of lessons. Embedding the instructor's entire profile inside every lesson forces massive fan-out updates whenever an avatar changes.

A referenced design:

~~~json
{
  "_id": "L10",
  "title": "Đồ thị cơ bản",
  "authorId": "U9"
}
~~~

Separate instructor document:

~~~json
{
  "_id": "U9",
  "displayName": "Giảng viên Minh",
  "avatarUrl": "/avatars/U9.png"
}
~~~

The UI may perform **two queries, lookup joins, or caching** to show the author name. In return, each attribute lives in one authoritative location.

**Trade-off:** References avoid duplication yet add lookup steps; embedding cuts lookups yet increases duplication and update fan-out.

### 6.3. Cardinality Is Decisive

Four relationship cardinalities:
- **One-to-one:** a lesson and its tightly bound display config.
- **One-to-few:** a lesson and a small bounded list of resources.
- **One-to-many (unbounded):** a course and millions of view events.
- **Many-to-many:** students taking many courses and courses having many students.

Embedding an **unbounded array**—such as every student view of a course inside the course document—is a poor design even if convenient initially.

When relationships grow to millions of links or records, separate them into dedicated collections, partitions, or another model.

### 6.4. Fields Changing at Different Frequencies

When author names rarely change, caching `displayName` inside lesson documents can be **intentional denormalization** for fast reads. Define explicitly:
- Is the embedded name a historical snapshot at publication time?
- Or must it update whenever the author edits their profile?
- Is there a sync job or version tag?
- Do users accept slight staleness?

Denormalization is not inherently wrong; **failing to define copied-data semantics is**.

### 6.5. Concurrent Updates to One Huge Document

If every student updates progress inside a single `progress` array on **one course document**, thousands of updates/sec turn that document into a **write hotspot**.

A cleaner split:
- One course document for relatively static metadata.
- One progress document per `(student_id, course_id)`.
- Or dedicated transaction/query records.

**Good document boundaries follow read/write units that mutate together**, not merely conceptual ownership like "all belong to this course."

### 6.6. Anti-Pattern: One Giant Document for the Entire App

~~~json
{
  "_id": "all-data",
  "students": [ "... millions of students ..." ],
  "courses": [ "... millions of courses ..." ],
  "events": [ "... billions of events ..." ]
}
~~~

This fails on document size limits, lock contention, memory pressure, indexing, updates, and permissions. **Documents are not permission to pack every related record into an unbounded blob.**

### 6.7. Questions to Decide Embed vs. Reference

1. Are both objects nearly always read together?
2. Is the child referenced by many other records?
3. Is relationship growth predictably bounded?
4. Do child items carry independent lifecycles?
5. Must both update atomically together?
6. Is slight staleness in duplicated fields tolerable?
7. Do queries need to filter/paginate child items directly?
8. Will writes to the same parent document create hotspots?

There is no universal "always embed" or "always reference" rule. Base it on **workload** and correctness contracts.

## 7. Indexes and Queries in the Document Model

### 7.1. Missing Indexes Cause Wide Document Scans

A query fetching published lessons for course C7:

~~~javascript
db.lessons.find(
  {courseId: "C7", status: "published"}
)
~~~

With millions of documents and no matching index, the engine must **scan vast numbers of documents**. That does not mean the document model cannot filter—it means **this access path is unindexed**.

A candidate compound index may start with `(courseId, status)`, depending on queries and planner behavior:

~~~javascript
// MongoDB-like illustration:
db.lessons.createIndex({courseId: 1, status: 1})
~~~

**No single index optimizes every query.** If queries frequently sort by `publishedAt`, re-evaluate query shapes and compound index field order.

### 7.2. Composite Indexes and Prefix Rules

An index on `(courseId, status, updatedAt)` follows a specific field order. In many B-tree systems, it supports queries matching a **leftmost prefix**, though actual index usage for filtering/sorting depends on equality vs. range predicates, sort direction, and the query planner.

Example access pattern:

~~~text
Filter: courseId = C7
        status = published
Sort:   updatedAt DESC
Limit:  20
~~~

A matching index lets the DB fetch one page of recently updated lessons without scanning the whole collection and sorting in memory. Always verify via **`EXPLAIN`/query plans**, selectivity, and realistic data.

### 7.3. Indexes Speed Up Reads at the Cost of Writes

Whenever an indexed field updates, the DB must update indexes too. Excessive indexes:
- Inflate disk storage.
- Slow writes and compaction/page maintenance.
- Consume RAM for index caches.
- Complicate inserts, updates, and deletes.
- Impact replicas and backups depending on product architecture.

**Never index every field** just in case. Base indexes on **important, frequent, or costly queries**.

### 7.4. Projections and Payload Size

If a lesson document embeds 2 MB of Markdown while the catalog screen needs only `title` and `durationMinutes`, projections cut bytes returned to the app:

~~~javascript
db.lessons.find(
  {status: "published"},
  {title: 1, durationMinutes: 1}
)
~~~

The DB may still read underlying document pages depending on engine layout; never claim projection eliminates all physical disk I/O unless covered by an index. Even so, shrinking response payloads, serialization, and app memory helps materially.

### 7.5. Offset Pagination vs. Cursor/Keyset Pagination

An API listing 20 lessons per page can use:
- Offset: skip N records, then take limit.
- Cursor/keyset: remember the last sort key from the previous page and resume after it.

Large offsets grow expensive skipping many records, and concurrent inserts/deletes shift pages causing duplicates or gaps. Cursor/keyset pagination works well with stable sort keys and matching indexes.

Keyset logic example:

~~~text
Sort key:
  (publishedAt DESC, lessonId DESC)

Page 1:
  take first 20 records

Cursor:
  last record's (publishedAt, lessonId)

Page 2:
  fetch records strictly after cursor in the same ordering
~~~

Adding a **unique tie-breaker** like `lessonId` stabilizes order when timestamps tie. If full-list snapshot consistency across concurrent edits matters, specify snapshot semantics too.

### 7.6. Full-Text Search Is Not Plain Equality Filtering

Finding "lessons discussing shortest path" may require:
- Full-text indexes.
- Tokenization and language rules.
- Vietnamese diacritic normalization, stemming, or analyzers.
- Relevance ranking and typo tolerance.
- Authorization and publication-status filters.

Unanchored regex scans over huge text fields exhaust resources. Complex search often calls for a **dedicated search index**, even when authoritative metadata lives in a document store.

### 7.7. Array Queries and Costs

Indexing small `tags` arrays works fine. Yet arrays of hundreds of thousands of elements cause huge multikey index bloat and oversized documents.

Never embed the list of **every viewer** inside a lesson document merely to answer "who watched this?". High-cardinality relationships and privacy rules favor dedicated structures.

### 7.8. Inspecting Query Plans

In many DBs, `explain` reveals:
- Was an index used?
- How many index keys vs. documents were examined?
- How many results were returned?
- Did the engine perform an in-memory sort or post-index filter?
- Estimated and actual execution cost/latency?
- Cross-shard scatter-gather?

Never rely on O(log n) index theory alone—check **query plans, selectivity, value distributions, and result sizes**.

## 8. Updating Documents and Data Integrity

### 8.1. Atomic Updates vs. Manual Read–Modify–Write

Two workers update progress for `U42:C7`:

~~~text
Worker A reads completed = 12
Worker B reads completed = 12

A computes 13 and writes 13
B computes 13 and writes 13
~~~

One increment vanishes if two distinct completions occurred. Where the DB offers **atomic increments or conditional updates** on a document, prefer them over unsynchronized read–modify–write:

~~~javascript
// MongoDB-like illustration incrementing one field:
db.progress.updateOne(
  {_id: "U42:C7"},
  {$inc: {completedCount: 1}}
)
~~~

Even so, a bare counter fails if completion events retry. If **each lesson may count at most once**, enforce uniqueness on `(student_id, lesson_id)`, check state, and apply transactions/idempotency.

### 8.2. Multi-Document Writes and Transactions

A single workflow might:
1. Create a submission.
2. Decrement remaining attempts.
3. Enqueue a grading job.
4. Write an audit record.

Mutating documents independently without transactions or compensation leaves partial state on mid-flight failures.

Some document DBs support **multi-document transactions** depending on version and deployment mode. Verify:
- Atomicity scope.
- Isolation level.
- Duration/size limits.
- Conflict retry behavior.
- Write concern and durability.
- External side effects (emails/messages) still sit outside DB transactions.

**Never equate "NoSQL" with "no transactions."** Transactional support varies across products and setups.

### 8.3. Referential Integrity with References

If `lesson.authorId = U9` and author `U9` is deleted, the app risks **dangling references** without checks or cascades.

Mitigations:
- Forbid deleting authors referenced by lessons.
- Soft-delete while retaining minimal author records.
- Update references inside transactions.
- Run background reconciliation jobs.
- Store deliberate historical author snapshots.

Never assume a document DB enforces **foreign key constraints** merely because a field is named `authorId`.

### 8.4. Unique Constraints and Idempotency

Lesson completion records often require uniqueness on:

\[
(studentId,lessonId).
\]

If two requests insert concurrently, checking "record does not exist" in app code before inserting **fails under races**. Enforce a **unique index/constraint** in the authoritative DB and handle duplicate-key outcomes cleanly.

Enforce invariants at the **authoritative data store**, not only inside one web process when multiple API instances run.

### 8.5. Versioning and Optimistic Concurrency

A document with a version field:

~~~json
{
  "_id": "progress:U42:C7",
  "completedCount": 12,
  "version": 7
}
~~~

A **compare-and-swap** update requires `version == 7` in its filter while incrementing `version`. If another worker committed first, the update matches zero rows and retries after re-reading.

This **optimistic concurrency control** fits moderate contention well, though it does not give multi-document snapshot isolation across separate reads.

### 8.6. Historical State vs. Event Logs

For a learning system, distinguish:
- **Current state:** 12/20 lessons complete.
- **Event history:** when L10 finished, from which device, whether later revised.

A current-state document renders dashboards nicely yet does not replace a reliable **audit log**. When traceability matters, model history explicitly with permissions, retention, event recording, and deduplication.

## 9. The Graph Model: Vertices, Edges, and Properties

### 9.1. What Is a Graph?

A graph is commonly modeled as:

\[
G=(V,E),
\]

where `V` is the set of **vertices (nodes)** and `E` is the set of **edges (relationships)**.

In a **property graph**, vertices and edges can hold:
- Labels or types.
- Key–value properties.
- Direction.
- Identifiers.
- Supported schema constraints.

Example:

~~~text
(:Student {id:"U42"})
       |
       | ENROLLED_IN {since:"2026-09"}
       v
(:Course {id:"C7"})
       |
       | CONTAINS
       v
(:Lesson {id:"L10"})
       |
       | REQUIRES
       v
(:Lesson {id:"L03"})
~~~

Answering "which lessons must precede L10?" directly traverses **`REQUIRES` edges**, not just single-document attributes.

### 9.2. Property Graphs vs. RDF

Two graph families are widely used:
- **Labeled property graphs:** nodes/edges carry labels and properties; queries focus on pattern matching and traversals.
- **RDF:** stores facts as subject–predicate–object triples with semantic ontologies and query interfaces like SPARQL.

Never assume every graph DB shares node semantics, Cypher syntax, RDF triples, or schemas. This lesson uses property graphs for clarity.

### 9.3. What Do Vertices Represent?

Clean models define clear node identities:

~~~text
Student {id}
Course  {id}
Lesson  {id}
Topic   {id}
~~~

Never create two `Lesson` nodes for the same `lesson_id` simply because two courses link to it if the domain treats them as **the same lesson**. Conversely, if each course owns distinct lesson versions, include course/version in the node identity per contract.

**Stable identity and uniqueness** underpin graph queries, never optional afterthoughts.

### 9.4. Directed Edges Express Asymmetric Relationships

For example:

~~~text
L10 --REQUIRES--> L03
~~~

We define this as **L10 requires completing L03 first**. Arrow direction is vital: finding prerequisites of L10 follows outgoing `REQUIRES` edges from L10, while finding lessons unlocked by L03 traverses **incoming edges in reverse**.

Never write vague "related" edges ignoring direction and semantics. Even for symmetric links like `FRIENDS_WITH`, specify storage and query rules to prevent unintended duplicates.

### 9.5. Edges Can Carry Properties

Enrollment edge:

~~~text
U42 --ENROLLED_IN {joinedAt:"2026-09-01", status:"active"}--> C7
~~~

`joinedAt` and `status` naturally belong to the **relationship between U42 and C7**, neither solely student nor solely course. Yet if enrollments accumulate rich lifecycle workflow (payments, invoices, multi-step reviews), modeling Enrollment as its own **node/entity** or relational record often fits better.

### 9.6. Graphs Can Contain Cycles

Example:

~~~text
L10 REQUIRES L03
L03 REQUIRES L05
L05 REQUIRES L10
~~~

This forms a **cycle**, signaling broken data in a prerequisite system meant to be acyclic.

If the domain demands a **DAG (directed acyclic graph)**, enforce checks or transactional workflows blocking cycle-creating edges. **Graph DBs do not forbid cycles automatically** merely because you name an edge `REQUIRES`.

### 9.7. Vertex Degree

For vertex `v`:
- **Out-degree:** count of outgoing directed edges.
- **In-degree:** count of incoming directed edges.

A popular lesson or topic can gather hundreds of thousands of edges, creating a **supernode / high-degree vertex**. Traversals fanning through every neighbor grow expensive even with fast adjacency indexes.

### 9.8. Graphs Are Not Only for Social Networks

Graph-friendly domains include:
- Lesson prerequisites.
- Package/build dependencies.
- Permission/role hierarchies.
- Fraud/risk link analysis.
- Knowledge graphs and pathfinding.
- Routing/transport networks.
- Service/infrastructure dependency maps.

Even so, a workload that **mostly looks up one object by ID** gains nothing from a graph DB just because entities have relationships.

## 10. Graph Queries: Pattern Matching and Traversal

### 10.1. Direct Neighbors

Finding immediate prerequisites of L10:

~~~cypher
// Cypher-like syntax for graph DBs supporting this pattern language.
MATCH (lesson:Lesson {id: "L10"})-[:REQUIRES]->(pre:Lesson)
RETURN pre.id, pre.title
~~~

Here:
- `MATCH` declares the node-and-edge pattern.
- `REQUIRES` restricts directed edge type.
- Results return `pre` nodes **one hop away**.

A single SQL `JOIN` or an embedded `prerequisiteIds` array in a document handles one-hop lookups easily too. Graphs show clearer advantages when **multi-hop traversals are central and relationships are richly connected**.

### 10.2. Multi-Hop Queries

Finding prerequisites at depth 1–3:

~~~cypher
MATCH (lesson:Lesson {id: "L10"})-[:REQUIRES*1..3]->(pre:Lesson)
RETURN DISTINCT pre.id, pre.title
~~~

This illustrates Cypher-like variable-length paths; exact syntax, node/edge uniqueness semantics, and optimization vary across engines and versions. Without depth bounds, multi-hop queries can explode in path count.

### 10.3. Choosing Hop Depths

- **One hop:** "which instructor teaches this lesson?"
- **Two hops:** "courses taught by instructors I follow?"
- **Unbounded/variable hops:** "all indirect prerequisites of this lesson?"
- **Shortest path:** "minimum relationship hops connecting two concepts?"
- **Pattern matching:** "do learners A and B share common instructors or topics?"

Permitted path depth belongs in the specification. **Avoid unbounded traversals** when three hops suffice.

### 10.4. BFS and DFS on Graphs

On unweighted graphs, **Breadth-First Search (BFS)** finds shortest hop distances to reachable nodes. **Depth-First Search (DFS)** fits general traversal, connected components, and cycle detection with appropriate state tracking.

BFS pseudocode:

~~~text
BFS(start):
    visited = {start}
    queue = [start]

    while queue not empty:
        u = pop_front(queue)
        for v in neighbors(u):
            if v not in visited:
                visited.add(v)
                push_back(queue, v)
~~~

With in-RAM adjacency lists, BFS complexity is typically stated as:

\[
O(|V|+|E|).
\]

**Never plug `O(V+E)` naively to forecast distributed graph query latency**: each neighbor expansion may incur disk I/O, network RPCs, locks/transactions, and large payload transfers.

### 10.5. Weights and Shortest Paths

When edges carry weighted study durations, hop-count BFS does not minimize total weight. For **non-negative weights**, Dijkstra's algorithm applies under its preconditions. Negative weights need different algorithms and negative-cycle detection.

In a knowledge graph, the "best related lesson" is rarely just the fewest hops—you often need **relevance weights, ranking, or learning-path constraints**.

### 10.6. Cycle Detection in Prerequisites

Domain rule:

~~~text
There exists no lesson L such that
L REQUIRES ... REQUIRES L.
~~~

Adding `L03 REQUIRES L10` when `L10` already indirectly requires `L03` creates a cycle. You can traverse in reverse before inserting the edge, yet under concurrency **check-then-write races** occur; use serialized transactions or consistent locking.

### 10.7. Filter First, Traverse Second

Efficient graph queries start from **index-anchored nodes**:

~~~text
Find Student by unique student_id
          |
          v
Traverse ENROLLED_IN
          |
          v
Filter Course.status = published
          |
          v
Limit/aggregate as required
~~~

Scanning every `Student` vertex before checking ID is wasteful. Indexes and query planners remain vital in graph databases.

### 10.8. Path Explosion and High-Degree Nodes

With branching factor `b` and depth `d` on a simple tree, paths grow as:

\[
1+b+b^2+\cdots+b^d.
\]

Even with `b=100` and `d=4`, path counts skyrocket even when distinct reachable vertices are fewer. Unbounded traversals hitting **supernodes** burn RAM, CPU, and network bandwidth.

Mitigations:
- Bound traversal depth and edge types.
- Track visited vertices or apply path-uniqueness constraints.
- Filter by tenant/role/time early.
- Limit results and paginate where supported.
- Materialize frequently queried closures with clear update rules.
- Profile with `EXPLAIN` on realistic degree distributions.

**A graph database does not turn hard graph problems into magically fast queries.**

## 11. Reliable Graph Storage: Identity, Indexes, Constraints, and History

### 11.1. Node IDs Must Be Domain-Unique

In a property graph, enforce uniqueness constraints:

~~~text
(:Student) has unique studentId
(:Course)  has unique courseId
(:Lesson)  has unique lessonId
(:Topic)   has unique topicId
~~~

If two requests create `Student U42` without DB uniqueness enforcement, duplicate vertices appear and traversals return duplicated or unpredictable matches.

Use **database-level unique constraints** rather than "check-then-create" across multi-instance web workers.

### 11.2. Duplicate Edges: Multiple Records for the Same Relationship

In enrollment domains, rules may state:

\[
\forall(s,c),\quad \text{at most one active enrollment relationship}.
\]

Many graph DBs allow parallel edges between `Student U42` and `Course C7`. That is a modeling flexibility, not a business license. Clarify whether each edge represents:
- One time-bounded enrollment attempt?
- One unique current state?
- One specific payment record?
- One historical event?

If only one active enrollment may exist, enforce uniqueness or model `Enrollment` as an entity node. **Because a graph permits parallel edges does not mean your domain permits duplicates.**

### 11.3. Time-Varying Relationships

Suppose a learner switches courses:

~~~text
U42 ENROLLED_IN C7 (from=2026-09, to=2026-11)
U42 ENROLLED_IN C8 (from=2026-11, to=null)
~~~

To answer "which course was U42 taking at time X?", you cannot just overwrite one current edge and erase history. Use **temporal modeling** with interval predicates or keep history in an authoritative store.

Just like with documents: **history and current state are two distinct problems**.

### 11.4. Edges Can Cross Tenant Boundaries

In a multi-school platform, Student U42 belongs to tenant T1 and Course C7 belongs to tenant T2. Should `ENROLLED_IN` cross tenants? That answer comes from **authorization/domain policy**, not whether the graph engine lets you connect two vertices.

Clarify:
- Which edge types may cross tenants?
- Do queries filter tenant at every hop?
- Can path queries leak the existence of vertices in another tenant?
- Can aggregations leak sensitive cross-tenant metrics?

Because graph queries hop across multiple vertices, **authorizing only the starting vertex is unsafe**. Every traversed node and edge must satisfy access rules.

### 11.5. Node Indexes and Edge Indexes

Graph queries typically rely on:
- Indexes to **locate starting vertices** by ID/email/selective fields.
- Adjacency/relationship structures to traverse incident edges quickly.
- Edge-property indexes when filtering by time/type/status.
- Query planners to pick traversal order.

Without starting indexes, queries scan all vertices; without traversal limits, results explode. **Graph DBs never replace sound data-structure reasoning.**

### 11.6. Graph Mutations Still Need Transactions

Adding a `REQUIRES` edge while updating lesson status may need atomic coordination. Some graph DBs offer ACID transactions; others offer narrower atomicity/consistency.

An "insert edge without creating a cycle" operation needs:
1. Check whether a reverse path exists.
2. Guarantee that check remains valid until the write finishes.
3. Insert the edge once without duplicates.
4. Commit or roll back.

With concurrent editors, step 2 matters critically. **Check-then-write outside a transaction suffers races** even when traversal logic is spotless.

## 12. The Relational Model Remains a Strong Option

### 12.1. Why Compare Against Relational?

You cannot fairly judge document, key–value, and graph models in isolation. Relational DBs—with tables, primary keys, foreign keys, `JOIN`s, and transactions—fit vast numbers of business workloads cleanly.

Compact schema example:

~~~sql
CREATE TABLE students (
    student_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL
);

CREATE TABLE courses (
    course_id TEXT PRIMARY KEY,
    title TEXT NOT NULL
);

CREATE TABLE enrollments (
    student_id TEXT NOT NULL REFERENCES students(student_id),
    course_id TEXT NOT NULL REFERENCES courses(course_id),
    status TEXT NOT NULL,
    PRIMARY KEY (student_id, course_id)
);
~~~

This SQL illustrates the model; adjust types, constraints, and enforcement to your actual DBMS. It models many-to-many enrollments cleanly while guaranteeing pair uniqueness.

### 12.2. Finding a Student's Courses

~~~sql
SELECT c.course_id, c.title
FROM enrollments AS e
JOIN courses AS c ON c.course_id = e.course_id
WHERE e.student_id = 'U42'
  AND e.status = 'active';
~~~

With right keys and indexes, this single-step `JOIN` is natural and fast in a relational DB. **You do not need a graph DB** merely for one-hop joins.

### 12.3. Recursive Queries

Relational engines can use **recursive CTEs** or equivalent mechanisms for multi-level prerequisites depending on the DBMS:

~~~sql
-- SQL pseudocode: prerequisites reachable from L10
WITH RECURSIVE prereq(lesson_id) AS (
    SELECT required_lesson_id
    FROM lesson_requirements
    WHERE lesson_id = 'L10'

    UNION

    SELECT r.required_lesson_id
    FROM lesson_requirements AS r
    JOIN prereq AS p ON r.lesson_id = p.lesson_id
)
SELECT lesson_id FROM prereq;
~~~

This shows graph traversal is **not exclusive** to graph DBs. Watch cycle handling, depth limits, query plans, large graphs, and dialect rules (`UNION` deduplicates rows here, yet arbitrary queries must still guard against cycles/limits).

### 12.4. Transactions and Strong Constraints

Course enrollment often checks remaining seats, decrements stock, inserts a unique enrollment, records payment/credits, and commits atomically.

Relational transactions and declarative constraints shine here—though **document and graph DBs can also provide ACID**, depending on product.

Key takeaway: **choose by correctness requirements and query patterns, not SQL-vs-NoSQL slogans**.

### 12.5. Relational Engines Can Also Handle JSON or Graph Extensions

Modern relational DBs often support JSON columns, indexes inside JSON, recursive queries, materialized views, and graph extensions. Likewise, document DBs support lookups and aggregations.

Model taxonomies clarify **reasoning**, while real engines are often **multi-model**. Evaluate specific product versions and benchmarks rather than relying solely on category labels.

## 13. Comparing the Three Models by Access Patterns and Trade-Offs

### 13.1. Capability Fit Matrix

| Need | Key–value | Document | Graph |
| --- | --- | --- | --- |
| Exact-key `GET` | Very natural | Natural by document ID | Possible via node index, rarely the reason to pick graph |
| Small state with TTL | Convenient if store supports TTL | Possible if TTL supported | Possible, not core pattern |
| Reading nested object fields | Stores opaque/structured values; hard to filter inside | Very convenient | Possible via node properties without traversal |
| Field filtering/sorting | Needs secondary indexes/extensions | Core strength with indexes | Possible via property indexes |
| Multi-hop relationship traversal | Needs extra queries / manual adjacency lists | Needs references + lookups/aggregation | Direct, expressive model |
| Atomic single-counter update | If store supports | If API supports | If API supports |
| Multi-record transactions | Product-dependent | Product-dependent | Product-dependent |
| Full-text search | Tool-dependent | Index/search features | Can integrate search indexes |
| Many-to-many with edge properties | Requires manual keys/secondary indexes | Usually separate reference collections | Fits property edges naturally |
| Time-series aggregation | Not optimized by default | Possible with tailored indexes/pipelines | Often better served by dedicated time-series structures |

This table captures **representation and access fit**, not a universal speed ranking.

### 13.2. One Query Implemented Three Ways

Requirement: "Fetch all direct depth-1 prerequisites of L10."

**Key–value:**

~~~text
GET lesson:L10
  -> {"prerequisiteIds":["L03","L05"]}

GET lesson:L03
GET lesson:L05
~~~

Requires extra round-trip `GET`s for neighbor details unless embedded redundantly.

**Document:**

~~~json
{
  "_id": "L10",
  "title": "BFS",
  "prerequisiteIds": ["L03", "L05"]
}
~~~

Fetches referenced documents by ID or via lookup/aggregation if supported.

**Graph:**

~~~text
MATCH L10 -[:REQUIRES]-> (pre)
RETURN pre
~~~

Feels clean and natural when pattern matching and traversals dominate.

For **just two neighbors**, performance may barely differ; **differences grow with multi-hop depths, diverse relationship types**, and engine-specific indexing/caching.

### 13.3. Changing One Question Changes the Best Fit

If the primary workload is:
- "Fetch Lesson L10" → document or KV may suffice.
- "Fetch 20 newest lessons for Course C7" → indexed document or relational works great.
- "Find learners connected through 3 sequential relationship conditions" → graph expresses it cleanly.
- "Update seat/inventory under high contention" → authoritative DB transactions and constraints dominate.
- "Aggregate daily views" → time-series/analytics indexes or pipelines fit best.

Never choose a DB by asking **"is my data a graph?"**—almost every domain has relationships. Ask **"are multi-hop traversals our dominant access pattern?"**

### 13.4. Multi-Dimensional Evaluation

Score each option across:
1. Ease of expressing core queries.
2. Available indexes and query planners.
3. Transaction, consistency, and durability contracts.
4. Growth scalability and partitioning.
5. Operational and recovery maturity.
6. Permissions, security, and compliance.
7. App integration, SDKs, and migration cost.
8. Total cost of ownership, not just server rent.

Skip fake "KV=9/10, Graph=8/10" scorecards untethered from real measurements. Often **an existing relational DB plus solid indexing** beats operating three separate specialized engines.

### 13.5. Access Patterns and Algorithmic Complexity

| Query | Typical execution path | What inflates cost |
| --- | --- | --- |
| `GET key` | Index lookup, then fetch value | Huge values, cache misses, remote hops |
| Multi-field filter | Composite/secondary index, query plan | Low selectivity, large sorts, scans |
| Read nested document | Fetch document/projection | Oversized documents, deep arrays |
| One-hop traversal | Adjacency index or `JOIN` | High vertex degree, many candidates |
| Multi-hop traversal | BFS/DFS/pattern matching | Branching, path explosion, cross-shard hops |
| Large aggregation | Scans/indexes/partial aggregates | Record count, shard count, group cardinality |

Big-O notation like O(1), O(log n), or O(V+E) **does not measure real latency alone**; real paths pass through caches, filesystems, networks, and query engines.

## 14. Designing Course and Lesson Data with the Document Model

### 14.1. Assumed Workload

A platform has:
- 200,000 lessons.
- 10,000 courses.
- 500,000 learners.
- Most reads fetch one lesson by `lessonId` or list lessons by `courseId`.
- Each lesson has 3–10 small resources; lesson bodies can be large.
- Each instructor teaches multiple lessons.
- Progress updates frequently.

**Numbers are illustrative assumptions for analysis**, not measurements from a live system.

### 14.2. Lesson Document

~~~json
{
  "_id": "L10",
  "courseId": "C7",
  "title": "BFS và DFS",
  "status": "published",
  "authorId": "U9",
  "tags": ["graph", "search"],
  "resources": [
    {"kind": "video", "assetId": "A101"},
    {"kind": "article", "assetId": "A102"}
  ],
  "version": 3,
  "updatedAt": "2026-11-29T09:00:00Z"
}
~~~

We **do not embed the list of all learners who viewed the lesson** inside the lesson document because it grows without bound and mutates constantly.

### 14.3. Storing Progress Separately

~~~json
{
  "_id": "progress:U42:C7",
  "studentId": "U42",
  "courseId": "C7",
  "completedLessons": 12,
  "totalLessons": 20,
  "version": 8,
  "updatedAt": "2026-11-29T09:05:00Z"
}
~~~

An index or composite ID on `(studentId, courseId)` handles point lookups cleanly. Querying "all students in course C7 over 80% complete" needs secondary indexes or aggregations, plus authorization checks.

### 14.4. Author: Reference, Snapshot, or Both?

A lesson may store `authorId` alongside a UI display snapshot:

~~~json
{
  "_id": "L10",
  "authorId": "U9",
  "authorDisplayNameSnapshot": "Giảng viên Minh"
}
~~~

Define **when the snapshot updates**. If instructor renames must appear immediately everywhere, query the author document or update a synced read model. If the publication-time name has historical meaning, keep the snapshot frozen.

### 14.5. Separating Massive Blobs from Metadata

For multi-GB lecture videos, never stuff video bytes into a metadata document. Keep metadata/`assetId` in the DB and large blobs in **object storage**:

~~~text
Lesson document:
  lessonId = L10
  videoAssetId = A101

Object storage:
  asset A101 -> actual video payload
~~~

This introduces a **cross-system boundary between DB and object storage**. If upload succeeds yet inserting DB metadata fails, an orphan asset remains; if metadata commits before upload completes, users hit broken links. Use staging workflows, state machines, and cleanup/reconciliation.

### 14.6. Ordered Lesson Lists

Access pattern:

~~~text
GET /courses/C7/lessons?status=published&limit=20

Filter: courseId=C7, status=published
Sort: position ASC, lessonId ASC
Limit: 20
~~~

Evaluate an index on `(courseId, status, position, lessonId)`. If authors reorder or insert lessons in the middle frequently, design `position` keys carefully to avoid rewriting thousands of records per drag-and-drop edit.

### 14.7. Evolving Schemas by Version

Old lessons have `duration`; new ones use `durationSeconds`. Instead of letting app code guess wildly:
- Record `schemaVersion`.
- Support reading older versions during transition.
- Run checkpointed batch migrations.
- Validate new writes strictly.
- Verify indexes and queries on the new field.
- Retire the legacy version only after verification.

Schema flexibility enables gradual upgrades; **it never removes migration work**.

## 15. Designing Key-Value Storage for Sessions, Fast Reads, and Idempotency

### 15.1. Session Lookup Is a Key Query

An HTTP request brings a valid session token. The server looks up session state via an unguessable ID or secure hash of the token:

~~~text
GET session:<hash-or-session-id>

Result:
  studentId: U42
  issuedAt: ...
  expiresAt: ...
  permissionsVersion: ...
~~~

**Never place real secrets in docs or logs.** Key names and shapes here are illustrative. Auth middleware must still verify token signatures, expiry, revocation state, scopes, and security policies.

### 15.2. TTL and Business Lifecycles

With a 30-minute session TTL:
- The store returns missing once expired.
- A client holding an old token does not keep the session valid.
- If the backend caches session validation results, instant revocation depends on cache TTLs and invalidation.
- Shared devices require explicit logout policies.
- Choose sliding vs. absolute expiration deliberately.

TTL automates cleanup of **ephemeral keys** without replacing per-request security verification.

### 15.3. Progress Counters: When Key-Value Alone Falls Short

If the UI only displays completion ratios per `U42:C7`, one composite key looks simple:

~~~text
GET progress:U42:C7 -> {"completed":12,"total":20}
~~~

Yet if:
- Each lesson may count at most once,
- Instructors query all incomplete students,
- Certificate issuance requires atomic transactions,
- Per-lesson completion history is required,

then a KV counter is no longer the complete design. You need **per-completion records**, unique constraints, transactions, and aggregated read models. Design from **the full query set and correctness rules**, not just the first `GET` endpoint.

### 15.4. Caching Catalog Pages

Cache the top 20 newest lessons:

~~~text
Key:
  catalog:C7:published:first-page:v3

Value:
  [L10, L11, L12, ...]
~~~

Versioning keys avoids stale formats after deploys, though old keys linger until TTL/eviction. When publication status changes, apply **invalidation, version bumps, or refreshes**.

List caching also risks:
- Shifted pagination as new items publish.
- Varying per-student permissions.
- Missing tenant/locale/status dimensions in keys causing **data leaks or wrong pages**.

**Every factor changing the response must appear in the cache key or cache policy.**

### 15.5. Explicit Cache Consistency Contracts

Three forces compete:
- **Fast reads** via cache hits.
- **Instant freshness** after every edit.
- **Simple writes** updating only the source of truth.

One clear contract:
- DB holds authoritative truth.
- Cache holds a 60-second TTL.
- Successful updates issue best-effort invalidation.
- Business accepts bounded staleness up to the contractual window if invalidation lags, or uses version checks where stale reads are forbidden.

Never promise "cache is always strictly consistent" simply by issuing `DEL` after `UPDATE`—races, network hiccups, and concurrent reads sit in between.

## 16. Designing Graphs for Prerequisites and Learning Relationships

### 16.1. Domain and Edge Direction

Nodes:

~~~text
Student U42
Course C7
Lesson L10
Lesson L03
Topic T_graph
~~~

Edges:

~~~text
U42 -[:ENROLLED_IN]-> C7
C7  -[:CONTAINS]-> L10
C7  -[:CONTAINS]-> L03
L10 -[:REQUIRES]-> L03
L10 -[:COVERS]-> T_graph
~~~

We define **`L10 REQUIRES L03`** to mean L03 must finish before starting L10. Never confuse it with "L03 depends on L10."

### 16.2. Where Are Multi-Hop Queries Truly Used?

A **learning path** builder asks:

> To study L10, which lessons—across all prerequisite depths—must be completed in a dependency-valid order?

First collect **all reachable prerequisites**. Then apply **topological sorting** if the graph is a DAG so dependencies precede dependents. Those are two distinct steps:
1. Reachability traversal.
2. Topological ordering.

Graph DBs fetch links well, yet curriculum sequencing also weighs duration, difficulty, completion rules, and permissions—not arbitrary traversal order.

### 16.3. Cycle Detection and Content Fixes

If L10 requires L03, L03 requires L05, and L05 requires L10, no valid topological order exists. Detect cycles using DFS with visiting/visited states or Kahn's topological sort flagging cycles.

~~~text
L10 -> L03 -> L05
 ^             |
 |-------------|
~~~

An authoring pipeline should:
- Check for cycles before committing edge edits.
- Show authors the exact cycle path.
- Reject invalid graphs cleanly.
- Handle concurrent editors: two authors editing concurrently can create a cycle even though each checked an old snapshot.

### 16.4. From Graphs Back to Tables or JSON

Graphs need not be the **sole source of truth**. For example:
- Lesson metadata lives in a document DB.
- `REQUIRES` links mirror into a graph read model.
- Relational DB remains authoritative for enrollments and billing transactions.
- API aggregates views behind one endpoint rather than exposing raw multi-DB complexity to UIs.

If edges live in both documents and a graph, designate **one write authority** and a sync strategy—never let two stores accept conflicting edits independently.

### 16.5. Graph Traversal with Access Control

For "courses friends have studied," queries must enforce:
- Only shareable `FRIENDS_WITH` links.
- Publicly visible courses.
- Learners who opted into sharing progress.
- Tenant and regional boundaries where applicable.

Returning every reachable vertex **without edge- and vertex-level authorization** leaks private information.

### 16.6. Graph Recommendations Are More Than Traversals

"Courses your friends take" uses pattern matching:
- `U42 FRIENDS_WITH U9`.
- `U9 ENROLLED_IN C7`.
- `U42` not yet enrolled in `C7`.

Ranking also considers:
- Topic relevance.
- Prior completions.
- Language.
- Difficulty level.
- Content quality.
- Anti-spam and fairness rules.

Graphs generate **candidates** or **features**; they never replace ranking, quality scoring, or authorization.

### 16.7. When to Precompute Transitive Closures?

If prerequisites rarely change while millions of requests query prerequisites of L10, evaluate **materialized transitive closure**:

~~~text
prerequisiteClosure:L10 -> [L03, L05, L01, ...]
~~~

Reads become fast lookups, while editing one edge can force updating many closures. Specify:
- Acceptable propagation lag.
- Stale closure detection.
- Incremental vs. full recomputation rules.
- Cycle handling.
- Graph versioning.

This trades **fast reads for complex writes**, not a free lunch eliminating traversals.

## 17. Polyglot Persistence: Benefits and Responsibilities

### 17.1. Illustrative Architecture

~~~text
                    Learning Platform API
                            |
          +-----------------+-----------------+
          |                 |                 |
          v                 v                 v
   Document storage   Key–value storage   Graph storage
   - lesson metadata  - session/cache     - prerequisites
   - course catalog   - rate limits       - recommendations
          |                 |                 |
          +-----------------+-----------------+
                            |
                  Data workflow + events
                            |
                            v
                   Monitoring / Recovery
~~~

Systems mix models when **query patterns genuinely diverge**. At smaller scale, one relational DB with JSON/indexes/recursive CTEs plus a simple cache often costs less and works great.

### 17.2. Source of Truth vs. Derived Read Models

Suppose authoritative lesson metadata lives in a document DB while the graph mirrors nodes/edges for prerequisite traversal.

A clear boundary:
- **Source of truth:** authoritative lesson collection/transactions.
- **Derived read model:** graph projection driven by events or CDC.
- **Writes:** always pass through the authoritative API, never editing the graph separately.
- **Reads:** API queries the graph for traversals while accounting for version/staleness.

If the graph lags after a lesson turns private or gets deleted, stale graph reads can expose old items. **Never rely solely on an eventually consistent read model for sensitive access checks.**

### 17.3. Dual Writes Are a Classic Bug Source

Failure mode:

~~~text
1. Document DB write succeeds.
2. Graph DB write fails.
3. API errors out yet the document changed.
~~~

Or reversed:
1. Graph write succeeds.
2. Document write fails.
3. Both stores drift out of sync.

Two independent databases do not share **one atomic transaction**. Wrapping two calls in `try/finally` does not make them atomic.

### 17.4. Transactional Outbox and Event Projections

Where the source DB supports local transactions:

~~~text
BEGIN transaction on source DB
  update Lesson L10
  insert outbox event LessonUpdated(L10, version=4)
COMMIT

Projection worker:
  read event from outbox
  update graph/read model
  record applied checkpoint/version
~~~

The outbox commits **event publication intent** atomically with the source mutation, closing crash gaps between DB writes and queue publishes. Workers can still deliver events multiple times on retries, so projections require **idempotent handlers**, versioning, and repair jobs.

An outbox does not turn document + graph into an instantaneous cross-DB transaction. **Read models still lag**, and APIs must handle that explicitly.

### 17.5. Event Ordering and Versions

Suppose:
- Lesson L10 version 3 emits toward the graph.
- Version 4 arrives first due to worker/network reordering.
- Version 3 arrives late afterward.

Applying updates unconditionally lets version 3 **overwrite version 4**. Guard with:
- Apply only if `incoming_version > stored_version`.
- Partition ordered streams by aggregate key.
- Idempotently re-fetch latest authoritative state on receipt.
- Periodic reconciliation jobs.

Never assume an event bus preserves global ordering across all messages.

### 17.6. Recovery and Reindexing

Read models can corrupt or lose data. Plan answers for:
- Can the graph rebuild cleanly from the source of truth?
- Does event log retention cover rebuild needs?
- Are versioned snapshots/replays supported?
- What should APIs return during rebuilds?
- Can node/edge counts and checksums reconcile against source?
- Could stale reads expose revoked access?

**Rebuildability is part of polyglot design**, not an emergency afterthought.

### 17.7. When Should You Avoid Polyglot Persistence?

With 10,000 lessons, simple queries, and a small engineering team, running graph + KV + document clusters together:
- Multiplies operational staffing burden.
- Multiplies failure points and on-call load.
- Complicates consistent cross-store backup/restore.
- Makes cross-service debugging harder.
- Requires syncing schemas and permissions everywhere.
- Adds cross-service network latency.

**The best architecture meets requirements with manageable complexity**, not the longest tech-stack buzzword list.

## 18. Indexing, Hot Keys, Partitioning, and Sharding

### 18.1. Partitioning by Key

Distributed stores split data by a **partition/shard key**. KV stores often hash keys to shards; document stores shard by a field/compound key; graph placement governs cross-host edge hops.

Good shard keys:
- Spread load evenly.
- Align with frequent queries.
- Avoid concentrating traffic onto one hot shard.
- Avoid forcing critical transactions across shards needlessly.
- Scale cleanly as traffic and volume grow.

### 18.2. Hot Keys

A key like:

~~~text
global:popular_courses
~~~

may receive millions of reads/sec. If one shard owns it with no local caching or fan-out replicas, that node bottlenecks.

Mitigations:
- App-local caches or CDNs.
- Read replicas where consistency allows.
- Splitting huge values across multiple keys.
- Precomputing responses.
- Rate-limiting abusive clients.
- Scoping keys by tenant/region.

Never **shard an exact transactional counter** across sub-keys without preserving aggregation and consistency semantics.

### 18.3. Document Partitioning by Query Predicates

If queries mostly list lessons for `Course C7`, sharding by `courseId` gives locality—yet one mega-course with massive traffic or millions of lessons can overload one shard.

Sharding evenly by random `lessonId` balances writes yet forces `courseId` list queries to **scatter-gather** across all shards unless secondary routing exists. No shard key is optimal for every query.

### 18.4. Graph Partitioning Creates Network Hops

Traversal:
~~~text
Student U42 -> Course C7 -> Lesson L10 -> Topic T3
~~~

can cross multiple shards in a partitioned graph. Graph partitioning aims to co-locate frequently traversed neighbors, yet evolving graphs and diverse query paths make ideal partitioning hard.

Never apply in-RAM BFS complexity directly to forecast RPC counts on distributed graphs—each hop can cross **shards and network links**.

### 18.5. Value/Document/Node Size Hits the Network

If `GET` returns a 50 MB value, fast key indexing does not make the query cheap. Transfer time is bounded by:

\[
T_{\text{transfer,ideal}}\geq\frac{8S}{R},
\]

where `S` is payload bytes and `R` is effective throughput/bitrate. Fetching 50 MB over 100 Mb/s takes roughly 4 seconds minimum **just for wire transfer**, before serialization or queuing.

Hence **projections, offloading large blobs, and capping result sizes** matter just as much as indexes.

### 18.6. Paginating Graph Results

Querying all friends of a celebrity account can match millions of edges. Even if the engine finds them fast, **payload size and privacy** still hurt.

Always:
- Cap depth.
- Cap result counts.
- Use cursors/chunking where supported.
- Filter early by permissions and status.
- Avoid exposing raw unbounded neighborhoods publicly.

### 18.7. Partitioning Does Not Replace Consistency Design

Adding shards can force writes/transactions to coordinate across nodes. Consistency and recovery still depend on DB protocols. Never assume "sharded = eventually consistent" or "single node = strongly consistent"—verify engine protocols and configurations.

## 19. Consistency, Transactions, and Anomalies Across Models

### 19.1. Three Distinct Questions

Keep separate:

1. **Atomicity:** Do changes within a transaction commit all together or roll back together?
2. **Isolation/concurrency:** How do concurrent transactions observe and affect shared state?
3. **Consistency across replicas/read models:** Must reads see the latest write or may they observe stale copies?

"Consistency" is overloaded across contexts: ACID's C concerns **data invariants** under transactions, whereas distributed "strong vs. eventual consistency" concerns **visibility across replicas**. Never conflate them.

### 19.2. Read-Your-Writes

A student completes lesson L10. The API commits, then the UI immediately calls `GET progress` expecting L10 to appear completed.

If `GET` hits a lagging replica or async read model, the UI still shows incomplete. Mitigations:
- Read from a consistency tier matching user expectations.
- Session stickiness or read-your-writes routing where supported.
- Return freshly updated state directly in the write response with reconciliation.
- Pass version/watermark tokens so readers wait or fall back to primary when needed.

**Never promise instant updates on an eventually consistent read path** without compensation or version routing.

### 19.3. What Is Eventual Consistency?

Under eventual consistency models, once writes stop and network partitions heal, replicas **eventually converge** toward the same state. Yet by itself it:
- Promises no strict time bound on convergence.
- Promises no global read ordering.
- Resolves no semantic write conflicts automatically.
- Replaces no authentication or authorization checks.
- Guarantees no availability during every failure.

If a lesson flips to private, a lagging read model may keep serving it as public. Protect sensitive permissions at an **authoritative or freshly synced check**.

### 19.4. Lost Updates

Two workers incrementing the same counter via unsynchronized read–modify–write lose an increment—whether in KV, document, graph, or relational engines.

Fixes:
- Atomic increments.
- Version-checked conditional updates.
- Transactions with conflict handling.
- Unique event IDs + deduplication so retries never double-count.

Choose based on **business invariants**, not raw throughput alone.

### 19.5. Write Skew and Cross-Record Invariants

Suppose at least one instructor must always remain on call:

~~~text
Initial state:
  Teacher A = on_call
  Teacher B = on_call

Transaction T1:
  reads A and B, sees B on_call
  sets A off_call

Transaction T2:
  reads A and B, sees A on_call
  sets B off_call
~~~

Under isolation levels permitting write skew, both transactions commit and **zero instructors remain on call**. Checking individual records in isolation fails cross-record invariants.

You may need serializable transactions, a shared coordination/quota row, or redesigned invariants. Never assume single-document atomicity preserves invariants **spanning two documents**.

### 19.6. Consistency Is Not Durability

A transaction can look consistent in RAM yet vanish on power loss if durability config is weak. Conversely, data durably written to one replica may not yet be visible on another.

**Durability and visibility are orthogonal axes.** Specify:
- When does a write return success?
- Which failures must persisted writes survive?
- Which reads must observe that write?
- How are conflicts and retries handled?

### 19.7. Per-Operation Consistency Requirements

One app can set tailored guarantees per feature:
- Recommended courses: a few seconds stale is fine.
- Live viewer counter: approximate values suffice.
- Private document access rights: stale access grants are unacceptable.
- Payments/certificates: strict transactional correctness and permission checks required.
- Profile edits: read-your-writes matches user expectations.

No single consistency setting is optimal for every field.

### 19.8. CAP Is Not a Simplistic SQL-vs-NoSQL Label

The CAP theorem states a specific trade-off between linearizable consistency and total availability during a **network partition**. It does **not** mean every DB permanently picks two of C, A, P in all scenarios.

Never claim "document DBs are always AP, relational DBs are always CP, graph DBs are always CA." Systems expose tunable replication/read/write modes. Inspect **actual engine protocols and app requirements**.

## 20. Durability, Replicas, Backups, and Recovery

### 20.1. Define Durability by Failure Class

"Durable" can mean surviving:
- Process restart.
- Kernel reboot.
- Single disk loss.
- Single server loss.
- Entire availability zone outage.
- Accidental deletion or ransomware.

Each level demands concrete mechanisms; labeling a DB "persistent" does not guarantee all of them.

### 20.2. WAL, Snapshots, and Log-Structured Storage

Engines commonly employ:
- **Write-ahead logs (WAL):** persist recovery info before mutating pages per protocol.
- **Snapshots/checkpoints:** capture consistent state at points in time.
- **LSM-trees/logs:** organize sequential writes and compaction.
- **Replication:** ship state or logs across nodes.

These are **implementation techniques**, not exclusive properties of document, KV, or graph models.

### 20.3. `fsync`, Acknowledgments, and Power Loss

"Write succeeded" can acknowledge at very different stages:
- Buffered in application memory.
- Copied into OS page cache.
- Written to DB log per protocol.
- Flushed/synced durably to nonvolatile storage.
- Confirmed by replicas.

Never assume API success proves safe copies exist across two data centers. Inspect **write concern, durability settings, flush behavior, and failure models**.

### 20.4. Replication Does Not Replace Backups

If an admin deletes a document by mistake and replication forwards the delete, every replica loses it too. Replication improves **availability and node-fault tolerance**, not recovery from valid mistaken edits.

Sound backups require:
- Isolation from primary operational mistakes/credentials.
- Appropriate retention.
- Point-in-time recovery (PITR) where needed.
- Strict backup access control.
- Periodic live restore drills.
- Cross-store consistency checks after restores.

### 20.5. RPO and RTO

Two operational targets:

- **Recovery Point Objective (RPO):** maximum acceptable data loss window prior to failure.
- **Recovery Time Objective (RTO):** maximum acceptable time to restore service.

For example, confirmed student assignment submissions cannot be dropped on failure, shaping ack and RPO rules; a rebuildable catalog cache needs far looser RPO.

Never pick a product from "high availability" marketing without concrete RPO/RTO targets.

### 20.6. Multi-Store Restores Require Version Alignment

Restoring the document DB to 10:00 while the graph read model sits at an 11:00 snapshot leaves dangling references to nonexistent or deleted lessons. Options:
- Rebuild read models from the restored source.
- Replay event logs from aligned checkpoints.
- Mark lagging read models unavailable while reconciling.
- Gate sensitive reads on version watermarks.

**Restoring multiple stores is not just booting every DB.** The combined system state must satisfy application invariants.

### 20.7. Handling Total Cache Wipe

A KV cache can lose every key on restart cleanly if:
- The source of truth remains intact.
- Cache-miss fallback paths work.
- The backing DB survives cache warm-up traffic.
- Rate limits/backpressure guard against stampedes.
- No cache-only irreplaceable state was stored there.

If sessions or rate-limit quotas share that store, plan explicitly for cold-cache behavior and security fallbacks.

## 21. Security, Privacy, and Access Control

### 21.1. Each Model Has Different Exposure Surfaces

**Document:** Mixing public and private fields inside one document risks leaking emails, tokens, or internal flags if an endpoint returns the whole document without projections/DTOs.

**Key–value:** Embedding user IDs or emails directly inside key names leaks personal info into logs, telemetry, and dashboards even when values are encrypted.

**Graph:** Multi-hop traversals can reveal **the existence of relationships** between people or organizations even when node properties are hidden.

All three require strict authorization and data minimization.

### 21.2. Tenant Isolation

A multi-school platform holds:

~~~text
Tenant T1:
  Student U42
  Course C7

Tenant T2:
  Student U91
  Course C9
~~~

For documents:
- Every query filters `tenantId` or uses isolated partitions/namespaces.
- Unique constraints usually scope per tenant.
- Indexes align with tenant-scoped predicates.

For KV:
- Prefix keys by tenant when sharing a cluster.
- Prevent cross-tenant key access via unvalidated input concatenation or guessable IDs.

For graphs:
- Enforce tenant checks across every traversed vertex and edge.
- Never allow accidental cross-tenant links to bridge private subgraphs.

**Putting `tenantId` inside a key or document is not authorization.** Backend handlers must still verify the caller's permission for that tenant.

### 21.3. Encryption and Key Management

Safeguards often include:
- TLS in transit.
- Encryption at rest.
- Managed key lifecycle and permissions.
- Secret rotation and least privilege.
- Keeping passwords/tokens out of logs.
- Stripping personal identifiers from analytical datasets where unneeded.

Encryption at rest never stops an authorized API from **returning data the caller has no right to view**. Application authorization remains mandatory.

### 21.4. Query Injection

Never concatenate untrusted input into query strings:

~~~text
Untrusted inputs:
  courseId, studentId, search text, filter expressions
~~~

Use parameterized queries for SQL; use **bound parameters and safe query builders** for document and graph engines rather than gluing Cypher or query strings via string concatenation. Whitelist structural tokens that cannot be parameterized (field names, sort directions, allowed labels).

Graph query injection can exfiltrate whole subgraphs or mutate edges if inputs enter raw Cypher strings.

### 21.5. Authorization Before and After Search

Searching "lessons by instructor X" must not leak private drafts. Combine:
- Tenant/status/permission filters inside the search query where possible.
- Authoritative permission checks at the API tier.
- Timely search-index updates so revoked content disappears.
- Result caps and traversal depth caps.

When permission revocations take effect immediately, relying solely on an **eventually consistent search index** risks leaks; verify against fresh authority on sensitive actions.

### 21.6. Data Lifecycle: Retention and Deletion

When a student requests account deletion under policy:
- Profile documents,
- KV sessions/caches,
- Graph edges encoding personal links,
- Event logs and backups,
- Read models and search indexes

may all need governed handling. Deleting only the primary document while leaving searchable copies or derived graphs behind violates retention policies. Classify data types and deletion obligations systematically.

Equally, never wipe operational/audit logs blindly in violation of legal or incident-investigation rules; balance policies carefully per scope.

## 22. Multi-Model Schema Evolution and Migrations

### 22.1. Data Evolves Over Time

A v1 lesson only has title and duration. A year later it adds:
- Multiple languages.
- Content versions.
- Accessibility metadata.
- Skill mappings.
- Curriculum prerequisites.

Even when a DB allows schemaless documents, code must still handle old records. "Schemaless" never eliminates:
- Supplying field defaults.
- Backfilling historical rows.
- Updating indexes.
- Converting attribute units/types.
- Backfilling graph edges.
- Testing old and new queries together.

### 22.2. Expand–Migrate–Contract

Safe rollout steps:

1. **Expand:** support reading both old and new schemas.
2. **Dual-read / compatibility:** prefer the new field with safe fallback to the old one.
3. **Migrate:** backfill documents/keys/edges in checkpointed batches.
4. **Validate:** verify counts, constraints, samples, and reconciliation.
5. **Switch:** promote the new field as primary.
6. **Contract:** drop legacy paths only after all consumers upgrade and rollback safety holds.

Never deploy code requiring a new field before backfilling or guaranteeing fallbacks.

### 22.3. Throttling Large Migrations

Across 20 million documents, a full-scan unthrottled migration chokes production. Enforce:
- Batch sizing and rate limits.
- ID-based checkpoints/resumption.
- Idempotency.
- Safe coexistence with concurrent live writes.
- Monitoring replication lag and disk space.
- Pause/rollback/restart controls.

**A migration script succeeding on 100 test documents** proves nothing about safety at millions of records under live load.

### 22.4. Graph Schema Migrations

Renaming `REQUIRES` to `PREREQUISITE_OF` can either keep direction or invert edge semantics. Flipping semantics without reversing edges inverts query answers.

A careful migration:
- Documents exact old vs. new edge directions.
- Creates new edges via explicit mapping.
- Validates direction and cardinality.
- Blocks duplicates and cycles.
- Switches queries and indexes.
- Removes legacy edges only after verification.

For synced read-model graphs, update **projection workers** alongside the graph DB.

### 22.5. Cross-Service Data Contracts

If the lesson service emits `LessonUpdated v4` while the recommendation service still consumes v2:
- Version event schemas explicitly.
- Enforce backward/forward compatibility policies.
- Define optional fields and defaults cleanly.
- Run contract tests between producers and consumers.
- Route unparseable messages to dead-letter queues/retries rather than silent drops.
- Track consumer backlog and projection lag.

Read models remain reliable only when **schema evolution and failure recovery** cover the whole pipeline.

## 23. Evaluation via Benchmarks and Correctness Testing

### 23.1. Benchmarks Must Match Business Questions

"Random small-key `GET` is blazing fast" does not answer "list 20 lessons filtered by course and status, sorted by timestamp." A depth-2 traversal benchmark cannot predict depth-8 traversals hitting supernodes.

Before benchmarking:
- Pick real production queries.
- Match realistic key/degree skew and distributions.
- Simulate target concurrency.
- Use realistic dataset sizes and indexes.
- Test both cold and warm caches where relevant.
- Mix concurrent writes alongside reads.

### 23.2. Metrics to Record

| Category | Metrics | Meaning |
| --- | --- | --- |
| Latency | P50, P95, P99 per query type | Typical and tail latency |
| Throughput | Queries/sec, writes/sec | Capacity under load |
| Data | Bytes read/written, result size | Serialization/network overhead |
| Index | Keys/records examined, execution plans | Index efficiency |
| Resources | CPU, RAM, I/O, network, disk | Physical bottlenecks |
| Distribution | Shard hotspots, replication lag | Skew and staleness |
| Reliability | Error rate, timeouts, retries | Operational stability |
| Integrity | Duplicate/missing references | Data correctness |
| Recovery | Restore time, data loss window | Real RTO/RPO |

**Never tune solely for P50** while users suffer horrible P99 tail latency.

### 23.3. A Balanced Workload Benchmark

Workload mix:
- 70% `GET` lesson by ID.
- 20% list lessons by course/status.
- 8% progress updates.
- 2% prerequisite traversals (depth 1–4).

Evaluate fairly across candidates:
1. Document DB with ID and `(courseId, status, position)` indexes.
2. KV store for ID lookups plus secondary structures for lists.
3. Graph DB with unique node IDs and adjacency traversal.
4. Relational DB with tables, keys, JOINs/recursive CTEs.

Never compare engines on unequal feature subsets while ignoring the 20% lists or 8% updates—winning the 70% `GET` can still lose overall if updates or lists stall.

### 23.4. Hold Benchmark Conditions Equal

- Identical dataset or matched statistical distribution.
- Equal concurrent client counts.
- Equal payload sizes and result volumes.
- Equal freshness/consistency guarantees.
- Equivalent retry and transaction semantics.
- Consistent warm-up and observability overhead.
- Document hardware/network/storage specs.
- Verify every returned answer is valid with zero dropped writes.

Never pit a weak-durability config against a heavily synced/replicated setup and declare the former "strictly faster." **Compare equal correctness guarantees.**

### 23.5. Correctness Testing Across Queries and Constraints

For the learning platform, test:
- `GET` existing vs. missing keys.
- Tenant isolation.
- Optional, missing, and `null` document fields.
- Enrollment uniqueness.
- Concurrent progress updates.
- Author edits and snapshots.
- Graph cycle detection.
- Dangling references.
- Multi-hop traversals through high-degree nodes.
- Pagination during concurrent mutations.
- Cache invalidation on private status flips.
- Projection lag and out-of-order events.
- Version mismatches across restored source and read models.

Correctness testing is more than asserting HTTP 200—assert **business invariants and exact payloads**.

### 23.6. Fault Injection Across Multi-Store Writes

Inject faults systematically:

~~~text
1. Source DB write succeeds, outbox write fails
2. Transaction rolls back
3. Event bus unreachable
4. Projection worker crashes before applying
5. Projection worker crashes after applying, before saving checkpoint
6. Event v4 arrives before v3
7. Graph replica lags behind primary
8. Cache serves stale entry after delete
9. Source restores to an older snapshot
10. One shard loses connectivity
~~~

Specify expected outcomes and recovery for every step. Placing an **outbox inside the source DB transaction** makes step 1 roll back cleanly, while external delivery still needs retries and idempotent consumers.

### 23.7. Correctness Before Speed

A 2 ms query leaking another school's learner progress is **unacceptable**. A high-throughput system recording duplicate enrollments and skewing reports fails too.

Priority order:
1. Authorization and correctness.
2. Durability and recoverability.
3. Workload latency and throughput.
4. Cost and operational simplicity.

## 24. Common Misconceptions and Corrections

| Misconception | Why wrong or incomplete | Accurate understanding |
| --- | --- | --- |
| "Data is JSON, so we must use a document DB." | JSON is an interchange syntax | Pick DBs by queries and workload |
| "Document means plain JSON files on disk." | DBs add indexes, planners, and storage engines | Document is a logical model |
| "Schemaless means no schema needed." | Apps still depend on field/type/version contracts | Validate and migrate intentionally |
| "Embed every nested structure." | Unbounded arrays bloat docs and create write hotspots | Weigh cardinality, updates, and lifecycles |
| "References are always slower than embedding." | Indexes, caches, and query shapes decide | Benchmark real workloads |
| "Denormalization is always wrong." | Intentional snapshots/read models serve valid needs | Define authoritative sources and sync rules |
| "Document DBs only look up by ID." | Many provide secondary indexes and aggregations | Inspect actual engine capabilities |
| "Having an index makes every query fast." | Selectivity, sorts, result sizes, and plans matter | Inspect `EXPLAIN` and measure |
| "More indexes are always better." | Indexes cost disk, RAM, and write speed | Index specifically for access patterns |
| "Projections avoid all disk reads." | Depends on covering indexes and page layout | Smaller payloads ≠ zero disk I/O |
| "Million-row offset pagination is free." | Engines may scan and discard skipped rows | Use cursor/keyset pagination |
| "KV `GET` is always strict O(1)." | Cache misses, disk, network, shards, and sizes intervene | Separate average index lookup from real latency |
| "KV stores never support secondary indexes." | Many add ranges or secondary indexes | Inspect target APIs |
| "`SET` then `GET` guarantees zero data loss." | Persistence and write acks depend on configuration | Check durability contracts |
| "TTL immediately erases backups too." | Logical expiry differs from physical retention | Design lifecycle policies |
| "`GET` then `SET` counters are atomic." | Concurrent workers cause lost updates | Use atomic increments/CAS/transactions |
| "`SETNX` alone guarantees one-time payments." | Crashes after external commits still create ambiguity | Design end-to-end idempotency |
| "Caches always hold fresh truth." | Eviction, stale reads, and stampedes happen | Keep authoritative sources and miss paths |
| "Since we have a graph DB, put every link there." | Simple one-hop `JOIN`s work fine relationally | Reserve graphs where traversals dominate |
| "Graph DBs make every BFS fast." | Path explosion, supernodes, and cross-shard hops hurt | Cap depth, index, and benchmark |
| "2-hop and 10-hop queries cost about the same." | Exponential fan-out grows rapidly | Account for branching and result size |
| "`REQUIRES` edges don't need direction." | Reversing arrows reverses dependency meaning | Define explicit source and target |
| "Graphs auto-forbid cycles in prerequisites." | Most graph DBs permit arbitrary cycles | Validate and coordinate transactions |
| "Property graphs and RDF are identical." | Distinct data models and query languages | Separate LPG from RDF |
| "Graphs are just for social apps." | Dependencies, routes, and permissions are graphs | Check multi-hop needs |
| "NoSQL has no ACID." | Many engines support multi-record transactions | Verify scope and contracts |
| "Relational DBs cannot traverse graphs." | Recursive CTEs and extensions traverse hierarchies | Compare real query plans |
| "Single-document atomicity guards multiple documents." | Atomicity stops at the document boundary | Analyze cross-record invariants |
| "Checking uniqueness in app code is enough." | Check-then-insert suffers races | Enforce DB unique constraints |
| "Eventual consistency is always broken." | Bounded staleness fits many read models | Define freshness SLAs |
| "Eventually consistent means instant sync." | Network lag, conflicts, and failures delay sync | Use versions, retries, and reconciliation |
| "Replicas are backups." | Mistaken deletes replicate across nodes | Keep independent backups/PITR and test restores |
| "Having backups guarantees meeting RTO." | Restoring large DBs can take hours | Measure and drill restores |
| "Writing two DBs sequentially is a transaction." | Mid-crash splits both stores out of sync | Use outbox/reconciliation workflows |
| "An outbox guarantees global exactly-once." | Workers can redeliver messages on retries | Build idempotent consumers |
| "Graph projections always show latest state." | Lag and out-of-order delivery occur | Track versions and watermarks |
| "Sharding automatically fixes slow queries." | Hot shards and scatter-gather slow down queries | Pick shard keys matching workloads |
| "DB encryption prevents API leaks." | Authorized API bugs still expose wrong rows | Enforce app authorization and projections |
| "Tenant IDs inside keys isolate tenants automatically." | Key names are not permission checks | Validate caller access on every request |
| "A `GET` benchmark represents all traffic." | Lists, traversals, and writes behave very differently | Benchmark full workload mixes |
| "The most popular product is always best." | Team skills, costs, migrations, and invariants differ | Choose by actual requirements |

### 24.1. Product Specs Differ from Abstract Model Properties

Saying a family "excels at key lookups" or "supports indexes" describes an **access organization**, while concrete engines vary across:
- Query languages and planners.
- Index types and storage engines.
- Transaction and consistency guarantees.
- Replication and backup tooling.
- Document/record/path limits.
- ACLs, auditing, and encryption.

**Never promise speed or correctness purely from a KV/document/graph category label.** Check supported version docs and benchmark.

## 25. Project Model-Selection Workflow

### 25.1. Step 1 — State Business Requirements

Examples:
- Learners load lessons rapidly.
- Lesson completions never double-count.
- Prerequisite graphs remain acyclic.
- Sessions can be revoked cleanly.
- Private lessons never leak from stale search indexes.

**Never pick products** before specifying system guarantees.

### 25.2. Step 2 — Tabulate Access Patterns

Record:
- Input keys or filters.
- Output shape: single object, page, path, or aggregate.
- Read/write ratios and peak traffic.
- Sort, pagination, and depth needs.
- Data sizes and cardinalities.
- P95/P99 latency targets.
- Required freshness/consistency.
- Transaction, authorization, and retention needs.

Example:

| Access pattern | Priority | Natural candidates |
| --- | --- | --- |
| `GET` session by ID | Very high | KV with TTL |
| `GET` lesson by ID | Very high | Document / relational |
| `LIST` by course/status | High | Document / relational + index |
| Record unique completion | Very high correctness | Record + unique constraint / transaction |
| Traverse multi-level prerequisites | High | Graph or recursive query |
| Search titles/content | Medium | Full-text index / search |
| Weekly view statistics | Medium | Aggregation / time-series |

### 25.3. Step 3 — Sketch Entities and Relationships

For each entity or edge:
- Over what scope is the ID unique?
- Mandatory fields and versioning?
- Bounded or unbounded cardinality?
- Which attributes mutate together?
- Deletable or requires full history?
- Which authorization rules govern access?

If you do not know whether courses hold 20 or 2 million enrollments, **never embed all enrollments inside course documents**.

### 25.4. Step 4 — Define Transaction Boundaries

Which mutations must commit atomically together?
- Recording an enrollment and decrementing remaining seats.
- Marking completion and issuing a certificate.
- Switching a lesson private and hiding it from public queries.
- Saving submission metadata and scheduling grading.
- Adding a prerequisite edge without creating cycles.

When changes cross DBs, design workflows/outbox/idempotency/compensation. **Never treat separate writes as one atomic transaction.**

### 25.5. Step 5 — Trace Primary Access Paths

For each query:
1. Which index or key starts the lookup?
2. How many lookups/round-trips happen?
3. Are sorts, filters, or aggregations needed?
4. For multi-hop paths, what are depth and fan-out?
5. Are result sizes capped?
6. Must data be strictly latest?
7. Does it span multiple shards?
8. May caches serve bounded stale data?

This links data models directly to **data structures and algorithmic complexity**.

### 25.6. Step 6 — Design Failure Paths

Walk through failures:
- DB restart mid-write.
- Lagging replicas.
- Total KV cache wipe.
- Duplicate or out-of-order events.
- Slow graph projections.
- Timeouts after uncertain external commits.
- Newly revoked permissions lagging in caches.
- Source DB restored to an earlier snapshot.

Designs need clear answers for **recovery and skew**, not just happy paths.

### 25.7. Step 7 — Pick the Simplest Solution That Satisfies Requirements

Ask honestly:
- Does one relational DB with JSON, indexes, and recursive queries suffice?
- Should KV act solely as a cache or hold primary state?
- Are multi-hop traversals frequent enough to justify operating a dedicated graph DB?
- Is a separate search engine truly necessary?
- Can the team operate, back up, and monitor multiple DB clusters?

Adding more database types brings zero automatic benefit. **Operational complexity is a real design cost.**

### 25.8. Step 8 — Prototype Against Representative Workloads and Verify Correctness

Exercise realistic queries and mutations:
- Point lookups and large reads.
- List/filter/sort/pagination.
- Concurrent progress increments.
- Traversals across supernodes and cycles.
- Cache invalidation.
- Schema migrations.
- Fault injection and replica lag.
- Backup and restore rehearsals.

Evaluate latency, throughput, consistency, RAM/disk, and **exact result correctness**.

### 25.9. Step 9 — Document Trade-Offs

Sample architecture note:

~~~text
Requirements:
  GET lesson by ID
  LIST by course/status
  TRAVERSE prerequisites depth 1..5
  Public/private permission changes enforce promptly

Initial choice:
  Document DB for lesson metadata
  KV cache/sessions backed by explicit source of truth
  Prerequisite links kept in authoritative transactional store
  Add graph read model only once workload proves traversal bottleneck

Trade-offs:
  Design composite index for LIST
  Account for cache staleness and invalidation
  Future graph projection needs events, versions, and repair jobs

Monitor:
  P95/P99 lookup/list latency
  Query depth and vertex degree distributions
  Update rate and cost
  Recovery duration
~~~

Capture assumptions so **changing conditions trigger architectural re-evaluation**.

### 25.10. Step 10 — Monitor Post-Deployment

Track:
- Per-query latency and query plans.
- Document/value sizes.
- Index hit rates and write amplification.
- Node/edge counts and high-degree vertices.
- Hot keys and hot shards.
- Replication lag and projection watermarks.
- Errors, timeouts, and retries.
- Dangling references and duplicates.
- Backup freshness and restore readiness.
- Authorization denials and audit logs.

A model tuned for 10,000 records may need redesign at 10 million. **Data modeling evolves with workloads**, never "set and forget."

## 26. Practice Exercises and Solutions

### Exercise 1 — Matching Models to Operations

A system must handle three operations:

A. Look up a session from a known session ID.

B. Render title, summary, and several resources of a lesson by lesson ID.

C. Find all lessons required before L10 across multi-level `REQUIRES` edges.

Suggest suitable storage/access models.

**Solution:** A fits **key–value exact lookup** with TTL if needed; B fits **document** storage bundling co-read fields (or relational if already used); C fits **graph traversal** or recursive relational queries. You do not have to deploy three separate DBs—weigh query load, invariants, and ops complexity before choosing engines.

### Exercise 2 — Does JSON Dictate the DB?

An API returns JSON in every response, so the team concludes they must adopt a document database. Valid argument?

**Answer:** No. **JSON is an interchange format**, whereas the DB model governs schemas, indexes, queries, transactions, and storage. Relational, KV, or graph DBs can equally serialize outputs as JSON. Choose DBs from **access patterns** and requirements.

### Exercise 3 — Unambiguous Composite Keys

A developer builds keys by concatenating `studentId + courseId` with no separator. Identify the hazard and fix it.

**Answer:** Pairs `("ab", "c")` and `("a", "bc")` collide on `"abc"`. Use unambiguous encoding—such as **length-prefixed segments**, structured tuple serialization, or escaped delimiters—plus entity-type and tenant namespaces where needed.

### Exercise 4 — TTL and Authorization

A session expires after one hour. Can you rely purely on key presence to authorize all learner actions?

**Answer:** No. TTL manages session expiry per design, yet requests must still verify tokens, identities, revocation flags, scopes, and current permissions. If permissions were revoked, cached session payloads may lag; apply **revalidation/versioning/invalidation** per security needs.

### Exercise 5 — Atomic Counters

Two requests read `viewCount=20` and both issue `SET viewCount=21`. What should the count be after two views, why did it go wrong, and how do you fix it?

**Answer:** For two distinct views, expected **22**. Getting 21 is a lost update from concurrent read–modify–write. Use **atomic increments**, compare-and-swap, or suitable transactions. If view events can retry, add event IDs and deduplication.

### Exercise 6 — `None` Values vs. Cache Misses

`cache.get(key)` returns `None` when absent, yet the app also caches `None` for missing DB rows. Why is `if cached is None: query DB` suboptimal?

**Answer:** It cannot distinguish a **cached `None`** from a cache miss, querying the DB repeatedly. Use a distinct sentinel value, a `(hit, value)` tuple, or negative-cache wrapper encoding. A cache miss is a **lookup state**, not a domain value.

### Exercise 7 — Embedding

A lesson has at most three small resources always rendered with its title and edited only alongside the lesson. Favor embed or reference?

**Solution:** **Embedding** is reasonable because resources are tiny, bounded, and co-read/co-edited. Still, if each resource becomes an independently managed asset shared across many lessons, references fit better. State size and update assumptions clearly.

### Exercise 8 — Unbounded Arrays

A `Course` document embeds an array of two million enrolled student IDs. List at least three problems.

**Answer:** Huge document sizes and serialization overhead; intense write contention hotspots; awkward indexing, pagination, and per-user permissions; risk of hitting DB document-size limits; complex single-enrollment deletes/edits. Split enrollments into separate records/edges indexed by `studentId` and `courseId`.

### Exercise 9 — Composite Indexes

Frequent query:

~~~text
Filter: courseId = C7 AND status = published
Sort: position ASC, lessonId ASC
Limit: 20
~~~

Propose a candidate index.

**Solution:** A compound index on **`(courseId, status, position, lessonId)`** is a strong candidate where the engine supports combined equality filters and ordered sorts. Verify with `EXPLAIN` on realistic data; optimal field ordering and sort semantics depend on the DBMS.

### Exercise 10 — Projections

A lesson document embeds 5 MB of Markdown while the catalog page displays only title and duration. What does projection help with, and does it eliminate all disk I/O?

**Answer:** Projections cut network transfer, serialization, and app memory. They do not guarantee zero disk reads of the full document without **covering indexes or column/split physical storage** in the target engine.

### Exercise 11 — Cursor Pagination

Lessons sort by `updatedAt DESC`, and multiple lessons share identical timestamps. Why is a cursor carrying only `updatedAt` risky?

**Answer:** Pages may skip or duplicate tied records unpredictably. Add a **unique tie-breaker** like `lessonId` to both the sort order and cursor, filtering strictly along the compound keyset. Under concurrent edits, clarify snapshot consistency too.

### Exercise 12 — Single-Document Atomicity vs. Transactions

An API creates a `Submission` document and decrements remaining attempts on a `Student` document. The DB guarantees atomic single-document updates. Are those two steps atomic together?

**Answer:** No. Two documents cross two single-document boundaries; you need multi-document transactions if supported, or workflows/state machines/compensation preserving invariants. **Per-document atomicity does not compose across multiple documents.**

### Exercise 13 — Unique Constraints

Two web workers both check that `(U42, C7)` does not exist yet and then both insert. What breaks if uniqueness is checked only in code?

**Answer:** Both pass the check concurrently and insert duplicate records. Enforce a **unique constraint/index** on `(studentId, courseId)` at the authoritative store, paired with transactions or conditional upserts and clean duplicate handling.

### Exercise 14 — Edge Direction

Given `L10 REQUIRES L03` meaning L03 must precede L10, which direction must a query traverse to find lessons **dependent on L03**?

**Answer:** Traverse **incoming `REQUIRES` edges in reverse** from L03 to find lessons pointing to L03, such as L10. Following outgoing `REQUIRES` edges from L03 finds L03's own prerequisites instead.

### Exercise 15 — Reachability

Edges:

~~~text
L10 -> L05
L10 -> L07
L05 -> L01
L07 -> L01
L07 -> L03
~~~

Assuming "left requires right," what are the direct and indirect prerequisites of L10?

**Answer:** Direct: **L05, L07**. Indirect additions: **L01, L03**. Deduplicated set is `{L05, L07, L01, L03}`; L01 has two paths yet appears **once** in the prerequisite set. Queries need `DISTINCT` or visited tracking.

### Exercise 16 — Cycle Detection

An author adds `L01 REQUIRES L10` to Exercise 15's graph. Does this create a cycle?

**Answer:** Yes—path `L10 -> L05 -> L01` already existed, so adding `L01 -> L10` creates **`L10 -> L05 -> L01 -> L10`**. If the domain requires a DAG, reject the edit and synchronize checks with writes against concurrent authors.

### Exercise 17 — BFS and Shortest Paths

In an unweighted version of Exercise 15's graph, how many edges long is the shortest path from L10 to L01 found by BFS? Does plain BFS still work when edges carry varying study-hour weights?

**Answer:** Shortest hop count is **2 edges** (via L05 or L07). With unequal edge weights, BFS does not minimize total weight; use Dijkstra (for non-negative weights) with a clear cost model.

### Exercise 18 — High Vertex Degree

A `Topic` vertex links to 100,000 `Lesson` vertices. Why can "all lessons adjacent to Topic" still run slowly despite fast adjacency indexes?

**Answer:** Processing, serializing, transferring, and filtering 100,000 matches is still heavy. Indexes locate the **adjacency list** quickly rather than shrinking a 100,000-item output to O(1). Apply filters, limits, pagination, or precomputed query models.

### Exercise 19 — Graph vs. Relational

An app has an `enrollments` table and queries one student's courses with a single `JOIN`. Must you deploy a graph DB?

**Answer:** No. An indexed relational query handles that effortlessly. Graphs shine when **multi-hop traversals and path patterns** dominate workloads, still balanced against cost and invariants. Never adopt a graph DB merely because data has links.

### Exercise 20 — Hot Keys

`catalog:featured` gets 200,000 `GET`s/sec while most keys stay quiet. Suggest bottleneck mitigations and risks.

**Solution:** Add app/CDN caching, serve from read replicas if consistency allows, split oversized payloads, rate-limit abnormal bursts, or precompute responses. Track invalidation and catalog freshness carefully so multi-copy drift does not serve inconsistent prices or status across nodes.

### Exercise 21 — Picking Shard Keys

A lesson DB mostly queries by `courseId` to list lessons in a course. What query problem arises if you shard randomly by `lessonId`?

**Answer:** Queries filtering only by `courseId` trigger **scatter-gather** across many shards unless a secondary routing/index layer exists. Sharding by `courseId` improves locality yet risks hotspots on giant courses. Evaluate **data and query skew** before choosing.

### Exercise 22 — Stale Replicas and Read-Your-Writes

A student updates `displayName`, reloads their profile from a replica lagging 3 seconds behind, and still sees the old name. Name the issue and two mitigations.

**Answer:** A **stale read** caused by replication lag, violating UI read-your-writes expectations. Route subsequent reads to the primary/matching consistency level or use session/version tokens; or reflect the newly saved fields directly from the write response with reconciliation where valid. Do not merely raise cache TTLs.

### Exercise 23 — Outbox

A service updates Lesson L10 in the source DB and then publishes an event to a queue. What fails if the process crashes in between, and how does an outbox help?

**Answer:** The source updated while the event vanished, leaving graph/search read models stale. With a **transactional outbox**, the source mutation and outbox record commit in one local transaction. A worker relays events later; consumers still need idempotency and version checks against retries.

### Exercise 24 — Out-of-Order Events

The graph projection receives event v5 before v4 for Lesson L10. What goes wrong if v4 applies afterward?

**Answer:** Newer state is **overwritten by stale v4**, desynchronizing the graph from truth. Guard updates with `version > current`, partition ordered streams by key, or re-fetch latest source state idempotently, plus gap handling.

### Exercise 25 — Write Skew

Two on-call instructors both observe the other is on call and each switches themselves off call in separate transactions, leaving zero coverage. Does single-record atomicity stop this?

**Answer:** No. The invariant spans **two records**. Use serializable isolation, lock a shared schedule coordination row/constraint, or redesign updates so the second writer fails if dropping the last on-call person. Isolation and contention govern this.

### Exercise 26 — Replication vs. Backups

An admin mistakenly deletes Course C7, and the deletion replicates to three replicas. Can live synced replicas reliably restore the deleted course?

**Answer:** No. Replicas applied the deletion too. You need **backups, PITR, recovery event logs, or soft-delete/undo workflows**. Replication protects against node failures, not valid human deletions.

### Exercise 27 — Zero-Downtime Migrations

Migrating `durationMinutes` to `durationSeconds`. Order a controlled rollout.

**Solution:**
1. Expand code/schemas to read both fields.
2. Dual-write or emit the new field compatibly.
3. Backfill legacy records in checkpointed batches.
4. Validate conversions (`* 60`), queries, and indexes.
5. Switch readers/writers primarily to the new field.
6. Monitor errors and preserve rollback safety.
7. Drop the old field only once all consumers support the new one and data checks pass.

### Exercise 28 — Privacy and Graphs

An app lets students query "courses your friends are taking." Is checking only the querying student's login permissions enough?

**Answer:** No. Check **visibility permissions on every traversed edge and target vertex**, private course flags, tenant boundaries, and stale caches/read models. Reachability in a graph never grants automatic authorization to reveal every link.

### Exercise 29 — Fair Benchmarks

Team A measures 10 million warm-cache small-key `GET`s; Team B measures cold-cache multi-table JOINs/traversals on huge datasets. Can you conclude DB A beats DB B overall from P50 alone?

**Answer:** No. Queries, data, caches, hardware, and correctness guarantees differ completely. Compare **identical workload mixes, payload sizes, concurrency, indexes, and consistency/durability settings**. A benchmark answers only what it actually measures.

### Exercise 30 — Comprehensive Learning-Platform Design

Requirements:
- 500,000 students, 10,000 courses.
- Session lookup by ID on every request.
- Lesson pages co-read multiple fields together.
- Frequent per-student progress updates.
- Some lessons have multi-level prerequisites.
- Enforce unique enrollments and one-time certificates.
- Guard private data even when caches/search lag.
- Keep early operational costs low.

Propose **logical models, sources of truth, indexes, correctness controls, and scaling paths** without locking into a single brand.

**Reference solution:**

**1. Sessions:** A KV store/cache with exact lookup and TTL fits cleanly, paired with token verification, revocation, secret hashing, and fail-closed fallback rules.

**2. Lesson metadata:** Document or relational records keyed by `lessonId`, indexed on `(courseId, status, position)`. Embed small bounded resources; store massive videos in object storage referenced by asset ID.

**3. Progress:** Per-completion records keyed by `(studentId, courseId, lessonId)` with unique constraints/idempotency. Maintain summary `completedCount` transactionally or via versioned events without double-counting retries.

**4. Enrollments/certificates:** Authoritative transactional store enforcing unique constraints; protect single-issue certificates via DB IDs and state rules, never a local web-process mutex.

**5. Prerequisites:** Model directed `lesson REQUIRES lesson` edges explicitly and block cycles. Start with a relational edge table and recursive CTEs if sufficient; introduce a separate graph read model only if multi-hop traffic justifies ops cost.

**6. Authorization:** Check authoritative/fresh stores on private resources; never let lagging search indexes leak drafts. Enforce tenant and per-resource checks at the API tier.

**7. Operations:** Index per real queries, measure P95/P99/throughput, test backups/PITR and restores, monitor cache misses and lag. Scale later by adding outbox-synced caches/search/graph projections with versions and reconciliation.

**Conclusion:** Multiple valid architectures exist. Starting simple with **one transactional relational or document DB plus a compact KV cache** frequently outperforms deploying three full DB clusters on day one. Split stores only when real measurements justify sync and operational cost.

## 27. Summary

The three models highlighted in this lesson emphasize **distinct access strengths**:

- **Key–value:** Retrieves values from known keys cleanly for point lookups, sessions, caches, or atomic counters where supported. Yet it lacks automatic secondary queries, multi-key transactions, or crash durability across every configuration.
- **Document:** Packages co-read/co-edited fields and nested structures, supporting field filters and sorts when indexed properly. Decide **embed vs. reference** from cardinality, lifecycles, update rates, and transaction boundaries.
- **Graph:** Models vertices, edges, and properties cleanly for multi-hop paths and dependencies. Requires clear node identity, edge direction, uniqueness, cycle checks, entry indexes, traversal bounds, and edge-level authorization.

**No single model wins every query.** The same domain can live in SQL, documents, KV, or graphs; differences emerge in query paths, write costs, integrity enforcement, and operational trade-offs. One-hop joins suit relational well; deep traversals shine in graphs; exact-key sessions suit KV; bundled lesson views suit documents.

Every design must put **business correctness before optimization**. Distinguish:
1. Single-key/single-document atomicity vs. multi-record transactions.
2. Visibility / read-your-writes vs. crash durability.
3. Replication vs. backup/restore.
4. Caches / read models vs. authoritative sources of truth.
5. Graph reachability vs. authorized visibility.
6. Logical models vs. index, physical storage, and network costs.

For learning platforms, effective design begins with **access patterns and invariants**: who reads what, by key or filter, whether traversals span hops, how stale reads may be, what must commit together, and how failures recover.

Always ask: **"Do I know the exact key or must I filter?", "Is the output an object, a list, or a path?", "Do relationships span multiple hops?", "How will data grow and mutate?", "What holds the source of truth?", "Which indexes and transactions protect correctness?", "Is stale data allowed?", "When a store fails or lags, what will users observe?"**

Answering these questions grounds choices among **document, key–value, graph, and relational models** in concrete access needs—yielding persistent systems that are **intelligible, safe, verifiable, and ready to scale with real workloads**.