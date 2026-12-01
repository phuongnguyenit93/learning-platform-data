# Intentional Data Duplication to Reduce Network Round-Trips

## 1. Context: why isn't a record always stored in just one place?

In an e-learning application, the **"My Courses"** screen must display course title, thumbnail, instructor name, progress, and last accessed timestamp. Suppose a learner has enrolled in 20 courses. If data is split into separate sets:

~~~text
Course         -> course title, image, description
Instructor     -> instructor name, avatar
Enrollment     -> which courses a learner joined
Progress       -> how many lessons completed
~~~

then the API may have to read Enrollment, look up 20 Courses, fetch Instructors, and fetch Progress for each Enrollment. Without batching or suitable joins, a single screen render can generate dozens of database requests.

Another option is maintaining a **projection tailored to that exact screen**:

~~~json
{
  "learnerId": "L001",
  "courseId": "C101",
  "courseTitle": "NoSQL Fundamentals",
  "courseThumbnail": "/assets/c101.webp",
  "instructorName": "Nguyen Minh",
  "progressPercent": 65,
  "lastAccessedAt": "2026-11-14T08:40:00Z"
}
~~~

The course title and instructor name in this projection are **intentional copies** from other entities. In return, the API can serve the list with a single query by `learnerId` without repeatedly calling the remaining datasets.

**Intentional data duplication (or denormalization)** is storing a subset of information in multiple locations, under an explicit contract, to serve specific query paths. It is a cornerstone technique of **query-driven design** in NoSQL.

Core takeaway of this lesson:

> Accept extra cost on the write and synchronization paths to reduce read counts, network round-trips, distributed joins, and wait times on the read path.

However, haphazard copying does not produce a sound system. An intentional design must identify **the authoritative data source**, which copies may lag, update rules, and how to repair discrepancies when copies drift.

## 2. "Reducing network round-trips" means reducing which costs?

### 2.1. Round-trips between application and data store

A **network round-trip** is the cycle of sending a request and waiting for its response. With a remote data service, each call incurs network transport, TLS, queuing, scheduling, processing, and wait overhead.

Suppose a page needs info for 20 courses:

~~~text
Read Enrollment list:            1 request
Read 20 individual Courses:     20 requests
Read 20 individual Progresses:  20 requests
Total:                          41 requests
~~~

If the 41 operations run **sequentially**, averaging 5 ms each, wait time alone is roughly:

\[
41 \times 5\text{ ms} = 205\text{ ms}.
\]

This is an illustrative calculation; real timings vary due to caching, result size, tail latency, node load, and concurrency. Replacing them with a single query reading a prepared projection by `learnerId` can drop application round-trips dramatically.

### 2.2. N+1 queries

An **N+1 query** occurs when fetching a set of N records and issuing one additional query per record.

~~~javascript
const enrollments = await getEnrollments(learnerId);

for (const enrollment of enrollments) {
  const course = await getCourse(enrollment.courseId);
  // A separate call for every enrollment.
}
~~~

With 100 enrollments, this snippet generates 101 reads. Parallelizing calls cuts total wait time in some cases, yet **does not reduce request count**; it can also trigger bursts of concurrent queries against the same service.

Before duplicating data, also consider **batch fetching** or coalescing IDs:

~~~javascript
const courseIds = [...new Set(enrollments.map(e => e.courseId))];
const courses = await getCoursesByIds(courseIds);
~~~

Batching is a solid choice when data can still be fetched cleanly by key sets and copy-sync overhead is not worth taking on.

### 2.3. Cross-partition communication

In distributed NoSQL systems, data is typically partitioned by key. If a screen needs records living across many partitions, the application or data service may have to hit multiple nodes and merge results.

~~~text
Partition LEARNER#L001  -> enrollment
Partition COURSE#C101   -> course metadata
Partition COURSE#C102   -> course metadata
Partition COURSE#C103   -> course metadata
Partition INSTRUCTOR#I5 -> instructor metadata
~~~

If a read model holds all display fields under `LEARNER#L001`, the read path becomes much more localized. Still, querying one partition **does not automatically mean one network packet or one physical disk read**: paging, replication, item limits, and implementation details still affect cost.

### 2.4. Fewer requests does not mean lower cost everywhere

Duplicating title, thumbnail, and instructor name across many records can:

- Increase storage consumption.
- Increase bytes transferred when reading a row.
- Increase update volume whenever those fields change.
- Increase copies that must be deleted for privacy compliance.

Therefore measure **round-trips, bytes, partitions touched, p95/p99 latency, throughput, and storage/write cost** before concluding which approach wins.

## 3. Normalization vs. denormalization: an intentional trade-off

### 3.1. Normalized model

An entity-separated model:

~~~text
Course
  courseId = C101
  title = "NoSQL Fundamentals"
  instructorId = I5

Instructor
  instructorId = I5
  displayName = "Nguyen Minh"

Enrollment
  learnerId = L001
  courseId = C101
  progress = 0.65
~~~

Advantage: **each piece of data usually has a single management source**. Changing a title updates only `Course`, not every `Enrollment`. In SQL engines with suitable indexes and JOINs, this layout can read efficiently; never assume JOINs are always slow.

In many NoSQL systems, ad-hoc joins are either unsupported compared to SQL or costly across partitions. When the application must stitch data across nodes/services itself, round-trips can become the bottleneck.

### 3.2. Denormalized model

~~~text
LearnerCourseView
  learnerId = L001
  courseId = C101
  courseTitle = "NoSQL Fundamentals"  <- copied from Course
  instructorName = "Nguyen Minh"      <- copied from Instructor
  progress = 0.65                     <- from Enrollment/Progress
~~~

Advantage: the "My Courses" screen returns from data already containing the needed fields.

Cost: when `Course.title` changes, every projection holding `title` is stale until updated. If a course has hundreds of thousands of learners, one small edit triggers massive writes.

### 3.3. Three kinds of data duplication

| Kind | Example | Purpose |
|---|---|---|
| **Field duplication** | `courseTitle` in `EnrollmentView` | Avoid reading `Course` when displaying a list |
| **Record duplication by access path** | `order_by_customer` and `order_by_store` | Read the same order via two distinct query keys |
| **Derived aggregated data** | `completedLessonCount`, `averageRating` | Avoid scanning/recomputing many records |

These three carry different update risks. A course title can be overwritten idempotently by version; incremental counters must prevent double-counting events; multi-key read models need sync and reconciliation mechanisms.

## 4. Start from query patterns, not from copying

### 4.1. Build a query matrix

Example for a learning platform:

| ID | Query | Input key | Ordering/output |
|---|---|---|---|
| Q1 | My courses | `learnerId` | 20 most recently accessed courses |
| Q2 | Course details | `courseId` | One course and contents |
| Q3 | Learners enrolled in a course | `courseId` | Paginated by join date |
| Q4 | Learner progress in a course | `learnerId + courseId` | Single status |
| Q5 | Daily activity report | `tenantId + day` | Aggregated |

A model optimizing Q2 may not optimize Q1 or Q3. You may need:

- `Course` as metadata source by `courseId`.
- `LearnerCourseView` serving Q1.
- `CourseLearnerView` serving Q3.
- Authoritative `Progress` serving Q4.
- `DailySummary` serving Q5.

This is **designing from business questions**. Never create extra tables "just in case we need them later", because every table adds writes, monitoring, security, and recovery burden.

### 4.2. Classify fields by freshness requirements

| Field | Change frequency | Recommended usage |
|---|---|---|
| Course title | Low | Safe to duplicate in views, tolerate brief lag |
| Course image | Low | Safe to duplicate URL, use appropriate caching |
| Instructor name | Low–medium | Duplicate if it eliminates significant lookups |
| Learning progress | Frequent | Can be projected, yet needs near-immediate UX updates |
| Revoked access rights | Sensitive | Verify against authoritative source / trusted auth mechanism |
| Final checkout price | Sensitive | Verify at transaction commit point |
| Available stock | High concurrency | Needs conditional reserve/deduct at authoritative source |

**A copy allowed for display does not mean that copy is authorized to make business decisions.**

### 4.3. One owner per field

Define ownership clearly:

~~~text
Course service:
  Owns Course.title and Course.thumbnail.

Instructor service:
  Owns Instructor.displayName.

Progress service:
  Owns Progress.completedLessons and Progress.version.

LearnerCourseView:
  Stores read-only projection.
  Must never edit title or progress from independent write APIs.
~~~

If two services independently update `courseTitle` from different sources, sync events overwrite one another. **Per-field single source of truth** is the bedrock of safe denormalization.

## 5. End-to-end example: the "My Courses" screen

### 5.1. Desired response

~~~json
{
  "learnerId": "L001",
  "courses": [
    {
      "courseId": "C101",
      "title": "NoSQL Fundamentals",
      "instructorName": "Nguyen Minh",
      "thumbnail": "/c101.webp",
      "progressPercent": 65,
      "lastAccessedAt": "2026-11-14T08:40:00Z"
    }
  ]
}
~~~

If the system only has separate Course, Instructor, Enrollment, and Progress stores, an API must query each one to assemble the response.

~~~mermaid
sequenceDiagram
    participant UI as Client
    participant API as Learning API
    participant E as Enrollment store
    participant C as Course store
    participant P as Progress store
    UI->>API: GET /me/courses
    API->>E: Find L001 Enrollments
    E-->>API: List of courseIds
    API->>C: Fetch Course metadata
    C-->>API: Titles, thumbnails, instructors
    API->>P: Fetch Course progress
    P-->>API: Progress values
    API-->>UI: Merge and return list
~~~

If each lookup is well-batched, this diagram can run reliably. Yet when data spans multiple services or call counts grow with course count, a dedicated read model may be needed.

### 5.2. Selectively duplicated read model

~~~json
{
  "tenantId": "T1",
  "learnerId": "L001",
  "courseId": "C101",
  "courseTitle": "NoSQL Fundamentals",
  "thumbnail": "/c101.webp",
  "instructorId": "I5",
  "instructorName": "Nguyen Minh",
  "progressPercent": 65,
  "lastAccessedAt": "2026-11-14T08:40:00Z",
  "enrollmentStatus": "ACTIVE",
  "courseVersion": 12,
  "instructorVersion": 8,
  "progressVersion": 47
}
~~~

The API can query by `learnerId` and sort by `lastAccessedAt`, provided the read model has fitting keys/indexes.

**Note:** Duplicating data does not automatically make query ordering efficient. If the sort key is `COURSE#C101`, it is not sorted by `lastAccessedAt`. You must design indexes or structures supporting "most recent first".

### 5.3. Which field updates from where?

| Field in view | Owner | Trigger |
|---|---|---|
| `courseTitle` | Course | `COURSE_RENAMED` event or source projection |
| `thumbnail` | Course | `COURSE_UPDATED` event |
| `instructorName` | Instructor | `INSTRUCTOR_PROFILE_CHANGED` event |
| `progressPercent` | Progress | `LEARNING_PROGRESS_CHANGED` event |
| `enrollmentStatus` | Enrollment | `ENROLLMENT_STATUS_CHANGED` event |

The model above is typically a **read-only read model**, maintained by projection workers. Renaming a course must go through the Course service, never by directly patching a copy in `LearnerCourseView`.

### 5.4. When must you re-read the source?

If a learner clicks "Enter Course", the system must verify current access permissions against an authoritative mechanism. A projection that has not yet received a revocation event must not grant access merely because `enrollmentStatus` still reads `ACTIVE`.

Similarly, in e-commerce, displaying prices from a read model may be informational; the order-creation step must lock pricing and reserve stock via the owning business service.

## 6. Document embedding patterns

### 6.1. Embedding groups data commonly read together

A `Course` document can embed its chapters:

~~~json
{
  "_id": "C101",
  "title": "NoSQL Fundamentals",
  "chapters": [
    {
      "chapterId": "CH01",
      "title": "Introduction",
      "lessonCount": 6
    },
    {
      "chapterId": "CH02",
      "title": "Document Modeling",
      "lessonCount": 8
    }
  ]
}
~~~

If the chapter list is routinely fetched alongside `Course`, embedding eliminates extra lookups. Data read/updated together with bounded size is usually a good candidate.

### 6.2. Do not embed unbounded subsets

An ill-considered design:

~~~json
{
  "_id": "C101",
  "title": "NoSQL Fundamentals",
  "enrollments": [
    {"learnerId": "L001", "progressPercent": 65},
    {"learnerId": "L002", "progressPercent": 40}
  ]
}
~~~

With 500,000 learners, the `enrollments` array grows unboundedly, causing:

- The document to hit size limits (e.g., MongoDB's BSON document limit).
- Massive concurrent progress updates contending on the same document.
- Course-metadata reads accidentally pulling huge unnecessary enrollment lists.
- Increasingly complex deletions, pagination, and partial updates.

A sounder pattern is **Course metadata with bounded sub-arrays**, while storing `Enrollment` separately. A read model duplicates **a few display fields** where lists are served, rather than embedding all learner history.

### 6.3. When to reference instead of embedding?

| Scenario | Consideration |
|---|---|
| Child data always read with parent, small count | Embedding may fit |
| Child data grows without bound | Reference and paginate |
| One entity shared across many places | Reference, duplicate only essential fields |
| Data changes very frequently | Avoid mass duplication; consider separate update model |
| Atomic updates needed within one document | Embed bounded parts if aligned with transaction boundary |
| Need to query by multiple distinct keys | Add dedicated read models/indexes |

There is no rule saying "always embed" or "always reference". Start from read/write patterns and the atomicity scope of the chosen DBMS.

## 7. MongoDB example: course list projection

### 7.1. Storing data

~~~javascript
// Course source.
db.courses.insertOne({
  _id: "C101",
  title: "NoSQL Fundamentals",
  instructorId: "I5",
  version: 12
});

// Per-learner read projection.
db.learnerCourseViews.insertOne({
  _id: "T1#L001#C101",
  tenantId: "T1",
  learnerId: "L001",
  courseId: "C101",
  courseTitle: "NoSQL Fundamentals",
  instructorName: "Nguyen Minh",
  progressPercent: 65,
  lastAccessedAt: new Date("2026-11-14T08:40:00Z"),
  courseVersion: 12
});
~~~

### 7.2. Reading the exact query path

~~~javascript
db.learnerCourseViews
  .find(
    { tenantId: "T1", learnerId: "L001" },
    {
      courseId: 1,
      courseTitle: 1,
      instructorName: 1,
      progressPercent: 1,
      lastAccessedAt: 1
    }
  )
  .sort({ lastAccessedAt: -1, _id: 1 })
  .limit(20);
~~~

Example supporting index:

~~~javascript
db.learnerCourseViews.createIndex({
  tenantId: 1,
  learnerId: 1,
  lastAccessedAt: -1,
  _id: 1
});
~~~

Duplication avoids lookups to Course/Instructor, yet **does not replace proper indexing, pagination, and tenant isolation**.

### 7.3. When a course is renamed

Suppose Course `C101` is renamed and version increments to 13. A projection worker can update stale projections:

~~~javascript
db.learnerCourseViews.updateMany(
  {
    tenantId: "T1",
    courseId: "C101",
    courseVersion: { $lt: 13 }
  },
  {
    $set: {
      courseTitle: "Core NoSQL",
      courseVersion: 13
    }
  }
);
~~~

This is illustrative, not a complete pipeline. In production you must handle:

- Projections missing `courseVersion` or just newly created.
- Out-of-order events.
- Multiple attributes carrying distinct source versions.
- `updateMany` affecting huge numbers of documents.
- Workers crashing mid-way leaving partial copies updated.
- Indexing `courseId` to locate affected projections quickly.

**Important:** A multi-document update command does not automatically create multi-document transactional guarantees in all configurations. If business rules demand **every copy rename simultaneously and immediately**, asynchronous duplication may not fit the requirement.

## 8. DynamoDB example: records keyed by multiple access paths

### 8.1. Same information appearing in two item types

A DynamoDB table can be designed as:

~~~text
PK               SK                  Attributes
----------------------------------------------------------------
COURSE#C101      META                title, instructorId, version
LEARNER#L001     COURSE#C101         title, progress, status
LEARNER#L001     COURSE#C102         title, progress, status
COURSE#C101      LEARNER#L001        learnerName, joinedAt, status
COURSE#C101      LEARNER#L002        learnerName, joinedAt, status
~~~

Two read paths:

1. By `LEARNER#L001` to fetch L001's course list.
2. By `COURSE#C101` to fetch C101's learner list.

This is **access-path-driven duplication**. Two items represent the same Enrollment under different primary keys, and they will not stay in sync automatically if the app writes one item and forgets the other.

### 8.2. Querying by partition key

AWS SDK for JavaScript v3 example with Document Client:

~~~javascript
import { DynamoDBClient } from "@aws-sdk/client-dynamodb";
import {
  DynamoDBDocumentClient,
  QueryCommand
} from "@aws-sdk/lib-dynamodb";

const client = DynamoDBDocumentClient.from(
  new DynamoDBClient({ region: "ap-southeast-1" })
);

const result = await client.send(new QueryCommand({
  TableName: "LearningData",
  KeyConditionExpression: "PK = :pk AND begins_with(SK, :prefix)",
  ExpressionAttributeValues: {
    ":pk": "LEARNER#L001",
    ":prefix": "COURSE#"
  },
  Limit: 20
}));
~~~

This query uses the right partition key and sort-key prefix. However, item order follows the sort key, **not automatically `lastAccessedAt`**. If you need "20 most recently accessed courses", you need a key layout or index incorporating the timestamp.

### 8.3. When two items must succeed together

DynamoDB supports multi-item transactions within API limits and scopes. If an Enrollment's status must update across two items atomically, `TransactWriteItems` may be considered.

However:

- Transactions have item-count and size limits.
- They do not cover a Redis cache, search cluster, or external service.
- Updates do not automatically become instant across all Regions under every global-table mode.
- Renaming a course across hundreds of thousands of copies cannot fit in a single transaction.

You must typically separate **business invariants requiring immediate correctness** from **descriptive projections allowed to update asynchronously**.

## 9. Cassandra/ScyllaDB example: two tables for two questions

### 9.1. Querying by customer and by store

In a retail system, customers view their 20 recent orders and stores view their 20 newest orders. An illustrative CQL model:

~~~sql
CREATE TABLE orders_by_customer_month (
    customer_id text,
    order_month text,
    ordered_at timestamp,
    order_id text,
    store_id text,
    total_minor bigint,
    status text,
    PRIMARY KEY (
        (customer_id, order_month),
        ordered_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    ordered_at DESC,
    order_id ASC
);

CREATE TABLE orders_by_store_day (
    store_id text,
    order_day date,
    ordered_at timestamp,
    order_id text,
    customer_id text,
    total_minor bigint,
    status text,
    PRIMARY KEY (
        (store_id, order_day),
        ordered_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    ordered_at DESC,
    order_id ASC
);
~~~

One order appears in both tables with the required read fields:

~~~sql
INSERT INTO orders_by_customer_month (
    customer_id, order_month, ordered_at, order_id,
    store_id, total_minor, status
) VALUES (
    'C17', '2026-11', '2026-11-14T09:00:00Z',
    'O1001', 'S5', 1590000, 'PAID'
);

INSERT INTO orders_by_store_day (
    store_id, order_day, ordered_at, order_id,
    customer_id, total_minor, status
) VALUES (
    'S5', '2026-11-14', '2026-11-14T09:00:00Z',
    'O1001', 'C17', 1590000, 'PAID'
);
~~~

Two queries:

~~~sql
SELECT order_id, total_minor, status
FROM orders_by_customer_month
WHERE customer_id = 'C17'
  AND order_month = '2026-11'
LIMIT 20;

SELECT order_id, customer_id, total_minor, status
FROM orders_by_store_day
WHERE store_id = 'S5'
  AND order_day = '2026-11-14'
LIMIT 20;
~~~

Each read path leverages its own partition key. The same data is duplicated into a second table to avoid awkward queries or wide scans on one shared table.

### 9.2. Cost when updating status

When `O1001` transitions from `PAID` to `SHIPPED`, both read tables must update `status` to display the new state. Two independent writes **do not automatically form an atomic transaction across tables/partitions**. You need an authoritative Order source, projection pipeline, or well-designed write/repair workflow.

### 9.3. Avoid unbounded partitions

Using only `customerId` as partition key lets multi-year history grow partitions too large. Adding `order_month` bounds per-partition growth, though multi-month history reads must query multiple partitions.

Similarly, an ultra-busy store can cause hot partitions even when bucketed by day; hourly buckets or auxiliary shards may be needed. That is the trade-off between **write distribution and number of partitions read**.

## 10. Read amplification and write amplification

### 10.1. Trading reads for writes

~~~text
No duplication:
  Open "My Courses":
    Fetch 20 Enrollments + look up Course/Instructor/Progress
  Change Course.title:
    Update one Course record

With duplication:
  Open "My Courses":
    Read LearnerCourseView directly
  Change Course.title:
    Update Course + update many read models
~~~

**Application-level read amplification:** access trips or read volume beyond what is strictly needed to answer one question.

**Application-level write amplification:** one source change requiring many writes across copies. This sits alongside internal write amplification inside storage engines.

### 10.2. Simple quantitative model

Suppose:

- `R`: reads of one screen.
- `N`: extra lookups needed without a read model.
- `W`: times source data changes.
- `F`: average copies updated per source change.

Extra reads without duplication:

\[
\text{ExtraReads} \approx R \times N.
\]

Projection updates with duplication:

\[
\text{ProjectionWrites} \approx W \times F.
\]

Example:

~~~text
10,000 dashboard opens/day
30 extra lookups/screen
5 course renames/day
2,000 copies affected/rename
~~~

We get:

\[
\text{ExtraReads} = 10{,}000 \times 30 = 300{,}000,
\]

\[
\text{ProjectionWrites} = 5 \times 2{,}000 = 10{,}000.
\]

You cannot just compare 300,000 to 10,000 to declare one cheaper: batch writes, index maintenance, I/O, messaging, retries, and storage differ from single GETs. Still, this lets you **formulate hypotheses to measure in practice**.

### 10.3. Query patterns dictate effectiveness

Duplicating `courseTitle` makes sense when:

- The list screen is read heavily.
- Titles change relatively rarely.
- A few seconds of update lag is acceptable.
- Affected copies can be located and updated efficiently.

Duplicating online presence of an account with millions of followers makes little sense if status flips continuously. A Presence service with per-`userId` batching/caching fits far better than updating millions of copies every minute.

## 11. Consistency: how to keep copies from drifting?

### 11.1. Authoritative source vs. lag-tolerant copies

Suppose Course `C101` renames at `t0`:

~~~text
t0  Source Course: "Core NoSQL", version 13
t1  Outbox/CDC captures change
t2  Projection worker receives event
t3  Part of LearnerCourseView updated
t4  All copies updated
~~~

Between `t0` and `t4`, two learners may see two different titles. For a course title, that is acceptable if the system defines a maximum lag target and monitors it.

For revoked permissions or account balances, acting on a lagging copy can cause severe harm. **Acceptable staleness is a business property, not something inferred from the label NoSQL.**

### 11.2. Strong reads do not automatically sync independent stores

A system may support strongly consistent reads on one item/document within its own scope. That does not mean a projection in another store has received every change. Even if a projection is up to date, two concurrent requests can still race at the source if the app uses check-then-write.

Invariants like "each seat can only be booked once" must be protected by conditional writes or properly scoped transactions **at the authoritative source**, never by reading the latest read model.

### 11.3. Duplication is not a free distributed transaction

You cannot assume updating 100,000 `EnrollmentView` rows in one transaction alongside `Course.title` comes without limits, latency, or operational risk. Databases differ in transaction capabilities regarding:

- Object count and payload size.
- Node/shard/Region scope.
- Isolation and conflict handling.
- Cost under load.
- Coordination with external systems.

If temporarily stale copies are unacceptable, revisit the architecture: keep that field in a directly read source or a narrowly scoped synchronous update path.

## 12. Designing a resilient update pipeline

### 12.1. Dual-write risks

Deceptively simple code:

~~~javascript
await courseStore.updateTitle(courseId, newTitle);
await learnerCourseViews.updateTitles(courseId, newTitle);
~~~

leaves gaps:

- Course update succeeds, projection fails.
- Process crashes before calling projection.
- Another worker processes a newer update and gets overwritten by an older event.
- Client times out and retries, emitting duplicate events.

Two calls to two independent data stores do not magically form one shared transaction.

### 12.2. Transactional outbox or CDC

~~~mermaid
flowchart LR
    A["Course API"] --> B["Course source"]
    B --> C["Outbox / CDC"]
    C --> D["Event stream"]
    D --> E["Projection worker"]
    E --> F["LearnerCourseView"]
    F --> G["Dashboard query"]
~~~

With a **transactional outbox**, when the source supports transactions, Course and outbox event are written together:

~~~text
transaction:
    UPDATE Course C101:
        title = "Core NoSQL"
        version = 13

    INSERT Outbox:
        eventId = EVT-13
        entityId = C101
        entityVersion = 13
        type = COURSE_RENAMED

commit
~~~

A worker reads events from the outbox/queue and updates the read model. **CDC** (Change Data Capture) is another way to stream committed changes from the source.

Neither mechanism automatically guarantees:

- Events are never delivered twice.
- Every event arrives in strict global order.
- Copies update instantaneously upon commit.
- Every projection write always succeeds.

Hence you still need **retries, idempotency, versioning, checkpointing, and reconciliation**.

### 12.3. Redelivered events

~~~json
{
  "eventId": "EVT-13",
  "entityId": "C101",
  "entityVersion": 13,
  "title": "Core NoSQL"
}
~~~

An **at-least-once** delivery system can send `EVT-13` twice. If the projection sets `title` conditioned on version 13, the update can be idempotent. Conversely, an event saying "increment `completedLessonCount` by 1" applied twice corrupts counts.

In pseudocode:

~~~text
onEvent(event):
    applyToProjectionOnlyIfNewerVersion(event)
    recordProcessingOutcome(event.eventId)
~~~

Checking whether `eventId` exists before writing does not by itself prevent races. If "apply an event at most once" is required, the check and update must execute atomically or the update itself must be idempotent.

### 12.4. Out-of-order events

~~~text
Course v12 -> title = "NoSQL Fundamentals"
Course v13 -> title = "Core NoSQL"
Course v14 -> title = "Advanced NoSQL"

Order worker receives: v14, v12, v13
~~~

Writing unconditionally can revert the final projection back to v13 even though the source is at v14. Correct rule:

~~~text
Apply candidate only if:
  candidate.courseVersion > stored.courseVersion.
~~~

Comparison and update must be guarded at the write point, because two workers can read the old version concurrently and write in reverse order. A GET check before an unconditional PUT still suffers check-then-write races.

### 12.5. Multiple sources with multiple versions

A projection may carry:

~~~json
{
  "courseTitle": "Core NoSQL",
  "courseVersion": 13,
  "instructorName": "Nguyen Minh",
  "instructorVersion": 8,
  "progressPercent": 65,
  "progressVersion": 47
}
~~~

Course, Instructor, and Progress evolve independently; do not share one undifferentiated version without strict conventions. A `progressVersion` 48 event must update only Progress fields, never carrying an old `courseTitle` that overwrites a newer one.

You can update each field group under its own version or rebuild the full projection from a consistent source per contract.

## 13. Deletions, revocations, and late-arriving data

### 13.1. Deletions must also propagate to copies

If Enrollment `E100` is cancelled, the system must decide:

- Hide it from active courses.
- Keep it in cancelled history.
- Revoke access to paid content.
- Update read models still showing status `ACTIVE`.

Never delete only at the source and assume projections in other stores vanish automatically.

### 13.2. Risk of "resurrecting" deleted records

~~~text
v20: Enrollment ACTIVE
v21: Enrollment CANCELLED

Worker A applies v21, hides record.
Worker B receives late v20 and writes ACTIVE back.
~~~

If the projection hard-deletes the row without keeping version history, an old event can recreate the `ACTIVE` document. Keep **tombstones/versions**, `DELETED`/`CANCELLED` states, or version-checked conditional deletes/writes.

This retention must outlive the window during which stale events can arrive; never hard-delete and discard the last version assuming it is automatically safe.

### 13.3. Personal data deletion

When a learner's profile is copied into:

~~~text
Learner profile
Course learner list
Dashboard
Search index
Cache
Exports / reports
~~~

a deletion or edit request must cover every copy within processing scope. Denormalization widens the sensitive-data footprint you must govern.

**Data minimization:** duplicate only `learnerId`, `displayName`, and avatar if the screen needs them; avoid copying email, phone, and payment details into every read model.

## 14. Distinguishing read models from caches and CQRS

### 14.1. A cache is not quite a read model

A **cache** typically holds temporary copies of results/records with TTL or eviction; on a cache miss, you fall back to the source.

A **denormalized read model** usually has its own schema, access keys, projection rules, versioning, and rebuild capability. It may be derived and rebuildable data, yet it is not merely an arbitrary ephemeral cache.

| Concept | Purpose | Risks to manage |
|---|---|---|
| Cache-aside | Cut source reads | TTL, invalidation, cache stampede |
| Denormalized read model | Optimize queries by specific keys | Sync, versioning, repair |
| Materialized view | Maintain derived results via DBMS-native mechanisms | Query scope, consistency, engine limits |
| CQRS | Separate write model from read model responsibilities | Source rules, update flows, operations |

### 14.2. CQRS does not require two databases

~~~text
Command: CompleteLesson
    |
    v
Progress source
    |
    v
LearningProgressChanged
    |
    v
LearnerDashboard projection
    |
    v
Query: GET /me/dashboard
~~~

**Command Query Responsibility Segregation (CQRS)** separates write-operation models from read-query models. It can live inside one application/one database or span multiple services; it does not mandate event sourcing or two physical stores.

### 14.3. Materialized views have concrete boundaries

Some NoSQL engines offer system-maintained materialized views or secondary indexes. They reduce custom worker effort, yet you must ask:

- Which keys and filters does the view support?
- Are updates synchronous or asynchronous?
- Under what failure modes can it drift?
- How are backfills and corrupted data repaired?
- How much does write cost increase?

Never infer strong consistency guarantees in every system simply from the name "materialized view".

## 15. When should you NOT duplicate data?

### 15.1. Fields changing too frequently with huge fan-out

If an account's online status flips every minute and the account has three million followers, duplicating that status into every follower profile floods writes.

A Presence service queried via batching/short-TTL cache is far more efficient. Slowly changing data like `displayName` can be duplicated within controlled bounds.

### 15.2. Accuracy at transaction commit time

Never use a copy with unbounded lag as the final authority for:

- Available balance or spending limit.
- Booking the last seat.
- Revoked permissions.
- Payment status before shipping goods.
- Final price confirmed with a customer.

Search/read models serve **discovery or informational display**, while the transaction step must check/write at the authoritative point with proper constraints.

### 15.3. Copies carrying excessive sensitive data

If a screen only needs name and avatar, duplicating email, home address, and payment info is needless risk. Every copy expands breach exposure, encryption overhead, auditing, and deletion scope.

### 15.4. Queries not yet validated by real usage

Before knowing how screens will filter and sort, creating many projection tables creates needless cost. Start with a simpler model, optimize batching/indexes, measure, and add read models along proven query paths.

## 16. Multi-tenancy and key scoping

Suppose two tenants both have `learnerId = L001` and `courseId = C101`. A document ID of `L001#C101` alone collides across tenants.

Full key example:

~~~text
LEARNER_VIEW#T1#L001#C101
LEARNER_VIEW#T2#L001#C101
~~~

Depending on technology, `tenantId` goes into the composite partition key or document ID. Every query must enforce the tenant derived from trusted auth context, **not merely a client-supplied parameter**.

Direct reads from read models also need authorization. Duplication must never open a shortcut bypassing the source's permission checks.

## 17. Monitoring efficiency and replica drift

### 17.1. Read-path metrics

| Metric | Meaning |
|---|---|
| DB requests / API request | Data-store calls per screen |
| Remote calls | Cross-service calls |
| Partitions touched | Data groups read |
| Payload bytes | Transfer volume |
| p50/p95/p99 latency | Real user latency |
| Error/timeout rate | Stability |
| DB CPU/IO | Data-layer resource cost |

If request count drops yet p99 stays high because one partition is huge or payloads are bloated, revisit keys and pagination.

### 17.2. Write-path metrics

| Metric | Purpose |
|---|---|
| Projection writes per source update | Measure write amplification |
| Event backlog / consumer lag | Detect slow pipelines |
| Oldest unprocessed event age | Detect stuck events |
| Retries and dead-letter queue | Surface unrepaired failures |
| SourceVersion lag | How many versions behind the projection is |
| Drift rate | Percentage of copies diverging from source |
| Projection storage size | Storage cost |
| Rebuild duration | Recoverability |

### 17.3. Defining freshness targets

Example internal contract:

~~~text
Course.title:
  99% of projections reflect changes within 30 seconds of source commit.

Progress:
  Learner screen must reflect changes near-immediately;
  while catching up, fall back to source or show syncing status.

Access control:
  Never rely on a stale projection to grant revoked permissions.
~~~

These are **illustrative design targets**, not default guarantees of any technology. Operational assurance requires measuring source commit time, worker update time, and API visibility time.

## 18. Reconciling and rebuilding read models

### 18.1. Why rebuild?

A projection may require rebuilding when:

- Schema or computation logic changes.
- New fields are added to a screen.
- An earlier worker had a bug.
- Events were lost or expired past retention.
- Partition key, storage engine, or index changes.
- Data-deletion policies change.

If a read model is treated as **rebuildable**, the source and historical data must genuinely suffice to reconstruct it. A projection built from events whose source history was purged cannot rebuild accurately without supplemental snapshots.

### 18.2. Versioning migrations

~~~text
learnerCourseViews_v1:
  courseId, title, progress

learnerCourseViews_v2:
  courseId, title, instructorName,
  progress, lastAccessedAt
~~~

Version cutover workflow:

1. Create v2 with the new schema and keys.
2. Record the source/event watermark to bridge live changes.
3. Backfill source data.
4. Ingest concurrent updates arriving during backfill.
5. Guard version ordering and handle duplicate events.
6. Reconcile missing, extra, stale, and mismatched copies.
7. Switch queries to v2 once criteria pass.
8. Keep a rollback path and retire v1 per policy.

Never do a single point scan and turn on events only after the scan finishes, because changes occurring during the gap will be lost.

### 18.3. How to reconcile

A reconciliation job can run:

~~~text
for each source entity in a controlled batch:
    expected = buildProjectionFromSource(entity)
    actual = readProjection(entity.id)
    compare business fields and versions
    record missing / extra / stale / mismatched
    repair safely if permitted
~~~

For huge datasets, combine sampling, event-watermark checks, and targeted rebuild campaigns. What matters is having **a repair path**, not merely alerting "drift detected" with no way to recover.

## 19. Practice exercises

### Exercise 1. Spotting N+1 queries

An API returns 50 posts. Each post needs author name, avatar, and comment count. Currently the API fetches 50 posts and then issues 3 extra queries per post.

Do the following:

1. Calculate total reads naively without batching.
2. Propose a batching approach to cut calls.
3. Propose a read model holding appropriately duplicated info.
4. Identify fields tolerant of a few seconds' lag vs. fields requiring source reads.

**Hint:** There could be `1 + 50 × 3 = 151` reads. If many posts share authors, deduplication/batching cuts requests before even needing to duplicate every field.

### Exercise 2. Two order read paths

A store needs:

- Customers view their 20 newest orders by `customerId`.
- Stores view orders by `storeId`.
- Detail lookup by `orderId`.
- Status transitions `PENDING → PAID → SHIPPED`.

Design the authoritative Order source and two read models; specify partition/sort keys, duplicated fields, status-change events, version rules, and reconciliation when one copy lags.

**Hint:** Authoritative status belongs to the Order source; the two read tables carry projections sharing `orderId` and `status`.

### Exercise 3. Which fields should be duplicated?

A course screen needs:

~~~text
title
thumbnail
instructorName
progressPercent
paymentStatus
accessRevoked
~~~

Classify which fields fit projections, which fast-changing fields need dedicated handling, and which fields must never use stale copies to grant access or confirm payments.

### Exercise 4. Calculating write fan-out

An instructor's name is duplicated into 80,000 read models. The instructor renames 3 times in a month. Updating every copy yields:

\[
80{,}000 \times 3 = 240{,}000.
\]

Name at least five metrics to measure before deciding whether to duplicate the name. If the screen opens 2 million times/month, could batching/caching be a competitive alternative?

### Exercise 5. Out-of-order events

~~~text
COURSE_RENAMED v11: "NoSQL 1"
COURSE_RENAMED v12: "NoSQL Fundamentals"
COURSE_RENAMED v13: "Core NoSQL"

Worker receives: v13, v11, v12
~~~

Write pseudocode applying only newer versions and explain why a GET-version-then-unconditional-PUT still suffers races between two workers.

### Exercise 6. Deleting personal data

A user requests account deletion. Name and email appear in profiles, friend lists, courses, comments, dashboards, and search indexes.

Describe how to locate copies, emit deletion events, reconcile deletions, prevent stale events from resurrecting data, and enforce access control while synchronization finishes.

### Exercise 7. Online status of a large account

An account has 3 million followers and its online status changes several times a minute. Compare:

- Duplicating status into every follower record.
- Batch reads to a Presence service.
- Short-TTL cache keyed by `userId`.

Choose based on read latency, write amplification, required freshness, and recoverability.

## 20. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Duplicating entire documents instead of needed fields | Inflated storage and deletion cost | Limit projections per query |
| Allowing two places to mutate the same field | Conflicting source values | Assign single field ownership |
| Writing source then view without recovery | Failed dual writes cause drift | Outbox/CDC, retries, reconciliation |
| Omitting event versions | Old events overwrite new state | Check versions at apply time |
| Incrementing blindly on every received event | Retries double-count | Idempotency or state recomputation |
| Hard-deleting copies without tombstones | Stale events resurrect deleted rows | Retain deletion state/versions |
| Granting permissions from stale projections | Revoked rights remain usable | Verify at source / trusted auth |
| Embedding unbounded growing sets | Oversized/hot documents or partitions | Reference, bucket, paginate |
| Duplicating without tenant scoping | Cross-tenant leaks, key collisions | Tenant-scoped keys and auth checks |
| Cutting query count without measuring payload | Network traffic may actually rise | Measure bytes and latency |
| Lacking a rebuild mechanism | Long-lived corruption after incidents | Backfill, checkpoints, reconciliation |
| Assuming materialized views are instantly consistent | Decisions made on stale views | Understand engine-specific guarantees |

## 21. Conclusion

**Intentional data duplication to reduce network round-trips** is a vital strategy in query-driven NoSQL design. Instead of always fetching scattered entities and joining at read time, a system can maintain a structure holding **fields used together** under an **appropriate access key**.

This technique reduces round-trips, N+1 lookups, read fan-out, and latency on hot screens. In return, it raises storage, write amplification, sync complexity, stale-copy risk, deletion work, and monitoring demands.

Before applying it, answer five questions:

1. **Which query is slow, and is network round-trip truly the root cause?**
2. **Which fields need duplication, and who is the authoritative owner of each field?**
3. **How much lag can copies tolerate, and which actions must check the authoritative source?**
4. **When events duplicate, arrive out of order, get lost, or records are deleted, how does the projection self-heal?**
5. **Can we measure, reconcile, and rebuild the projection when schemas or data change?**

Once these questions are addressed, duplication is no longer arbitrary copying. It becomes **an explicit contract between the write path and the read path**, letting a NoSQL system serve queries efficiently while preserving consistency boundaries and business accountability.
