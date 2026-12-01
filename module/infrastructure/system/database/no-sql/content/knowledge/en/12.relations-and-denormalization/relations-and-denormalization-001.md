# Representing One-to-One, One-to-Many, and Many-to-Many Relationships

## 1. Relationships Still Exist in NoSQL Databases

**NoSQL does not mean there are no relationships between data.** Systems managing users, orders, products, courses, or social networks all need to represent links between business entities. What changes is that **how relationships are stored, retrieved, and maintained** can differ from traditional relational databases.

For example, an online learning platform has:

- A user owns a set of personal preferences.
- A course consists of many lessons.
- Many students can enroll in many courses, and each course has many students.

These three scenarios correspond to:

| Relationship Type | Name | Example |
|---|---|---|
| **One-to-one (1:1)** | One-to-one | One account ↔ one personal configuration profile |
| **One-to-many (1:N)** | One-to-many | One course → many lessons |
| **Many-to-many (N:M)** | Many-to-many | Many students ↔ many courses |

In SQL, learners often think of foreign keys, unique constraints, and junction tables. In NoSQL, a relationship can be represented using **nested documents, lists of reference IDs, composite keys, association collections, dedicated read tables, or graph edges**.

Not every relationship type should use a fixed storage form. The same 1:N relationship may be an embedded array when child items are small and share the same lifecycle, yet require a separate collection when child items grow unboundedly or are updated independently.

The goal of this lesson is to know how to **choose the right representation for each relationship based on cardinality, lifecycle, access patterns, and consistency guarantees**, and implement it across common NoSQL models.

## 2. First, Define the Exact Meaning of 1, N, and M

### 2.1. Cardinality and Optionality

A relationship is not just "one" or "many"; it also has a **minimum cardinality** and a **maximum cardinality**.

For example:

- Each user has **0 or 1** supplementary profile: `User 1 → 0..1 Profile`.
- Each order has **at least 1** order line: `Order 1 → 1..N OrderItem`.
- Each student can enroll in **0..N** courses; each course can have **0..M** students.

The two rules "at most one" and "must have one" are different. A **unique index** can prevent two profiles from sharing the same `userId`; it does not by itself guarantee that every `User` has a `Profile`.

### 2.2. Relationships Have a Business Direction

A 1:N relationship is often described from parent to child:

~~~text
Course --has--> Lesson
~~~

However, the application may also query in the reverse direction:

~~~text
Lesson --belongs to--> Course
~~~

The definition "a course has many lessons" does not imply that the data must be stored as an array inside `Course`. It only describes the **business cardinality**.

In a graph database, edge direction must be explicitly defined by convention. In document or wide-column stores, access direction relates to **which key is chosen for efficient lookup**.

### 2.3. Relationships Can Carry Their Own Attributes

For example, a student enrolling in a course:

~~~text
Student --enrolls in--> Course
~~~

The relationship itself can have:

- Enrollment date.
- Status `ACTIVE`, `COMPLETED`, `CANCELLED`.
- Role `STUDENT` or `TEACHING_ASSISTANT`.
- Payment method and certificate code.
- Progress, final grade, or retake status.

When a relationship has **its own attributes, identity, and lifecycle**, an intermediate **document/edge entity** is usually more appropriate than stuffing two symmetric ID lists on both sides.

## 3. Common Ways to Represent Relationships in NoSQL

| Representation | Data Form | Best Suited When | Considerations |
|---|---|---|---|
| **Embedding** | Child object or array of children inside parent document | Children are small, bounded, share lifecycle, and are commonly read with parent | Document size, contention, and independent updates |
| **Referencing** | Store ID of related entity | Entities have independent lifecycles, are shared, or need independent queries | Extra reads, indexes, handling orphaned references |
| **ID list (adjacency list)** | `followingIds[]`, `memberIds[]` | Small link set, usually read from one side | Large arrays, edge updates, reverse queries |
| **Association / edge collection** | One document per related pair | Large N:M, relationship has attributes/state | Extra collection, bidirectional indexes, and consistency |
| **Query-driven read tables** | `lessons_by_course`, `courses_by_student` | Wide-column/key-value needing fast lookup by known key | Data duplication and multi-table synchronization |
| **Property graph edge** | `(Student)-[:ENROLLED_IN]->(Course)` | Multi-hop traversals and relationship network queries | Edge direction, selectivity, high-degree nodes, and traversal limits |

**Both reads and writes matter.** A representation optimized for "find all lessons of this course" may not be optimal for "find the course of this lesson" or "find courses containing lessons created by author X".

## 4. Principles for Choosing a Representation Before Diving Into Each Type

Answer six questions first:

1. **Lifecycle:** Should deleting the parent delete the children? Do children need to exist independently?
2. **Size:** At most how many related objects can one side have, and how many in three years?
3. **Read patterns:** Is one side usually read together with the other, or is each side queried independently?
4. **Write patterns:** Do updates to both sides need to be atomic? How many writers update concurrently?
5. **Consistency:** If one side changes first, how much lag is acceptable for the other side?
6. **Identity and authorization:** Does the relationship have its own ID, state, expiration, or access control policy?

Guiding flowchart:

~~~mermaid
flowchart TD
  A["Determine cardinality and queries"] --> B{"Do related objects share lifecycle, stay small, and remain bounded?"}
  B -->|"Yes"| C["Consider embedding"]
  B -->|"No"| D{"Does the relationship have many edges or its own metadata/lifecycle?"}
  D -->|"Yes"| E["Consider edge/association collection or graph edge"]
  D -->|"No"| F["Consider ID referencing"]
  C --> G["Evaluate concurrent updates and document limits"]
  E --> H["Design indexes for both query directions"]
  F --> H
  G --> I["Measure read, write, storage, and consistency costs"]
  H --> I
~~~

This diagram is only a thinking aid. There are cases where child data shares the same lifecycle yet is too large, or where a relationship with simple metadata still fits as properties on a graph edge. Do not decide based on a single condition alone.

---

## 5. One-to-One (1:1) Relationships

### 5.1. Business Example

An account has at most one set of preferences:

~~~text
User (userId = u1)
  └── Preferences (language, theme, digest)
~~~

The relationship can be **mandatory 1:1** if `User` and `Preferences` are created together, or **1:0..1** if the user has not configured preferences yet.

There are three common options: **embedding**, **separate documents sharing the same key**, or **referencing with a separate ID**.

### 5.2. Option A — Embed in the Main Document

~~~json
{
  "_id": "user-101",
  "displayName": "Lan",
  "email": "lan@example.test",
  "preferences": {
    "language": "vi",
    "theme": "dark",
    "weeklyDigest": true
  }
}
~~~

Pros:

- Reading the profile and preferences usually requires only one document.
- Updating several related attributes within a single document can leverage document-level atomic write guarantees if supported by the DBMS.
- No second reference is needed to query preferences.
- Deleting the `User` simultaneously removes the embedded data in the same document.

MongoDB example:

~~~javascript
db.users.updateOne(
  { _id: "user-101" },
  {
    $set: {
      "preferences.theme": "light",
      "preferences.weeklyDigest": false
    }
  }
);
~~~

This is an appropriate choice if `Preferences` is small, belongs exclusively to the `User`, and is usually loaded alongside the profile.

**Do not embed solely because the cardinality is 1:1.** If part of the data has vastly different access permissions, lifecycle, write frequency, or size compared to `User`, splitting into separate documents may make more sense.

### 5.3. Option B — Two Documents Sharing the Same Identifier

Example:

~~~json
{
  "_id": "user-101",
  "displayName": "Lan",
  "email": "lan@example.test"
}
~~~

~~~json
{
  "_id": "user-101",
  "language": "vi",
  "theme": "dark",
  "weeklyDigest": true
}
~~~

The first document belongs to the `users` collection; the second belongs to `user_preferences`. Because they are in different collections, both can use `_id = "user-101"` without conflict.

This expresses the idea: "A User is identified by key X, and that User's Preferences also have key X."

Query example:

~~~javascript
db.users.findOne({ _id: "user-101" });
db.user_preferences.findOne({ _id: "user-101" });
~~~

Pros:

- Configuration data can be accessed and updated independently.
- Different access policies or retention rules can be applied depending on the system.
- Easy to avoid loading `Preferences` when only brief profile info is needed.

Trade-offs:

- Reading both may require multiple operations or a DBMS-supported join.
- Deleting `User` does not necessarily delete `Preferences` automatically.
- Creating two documents is not inherently atomic; a `User` may exist without `Preferences` if there is no suitable transaction or workflow.

**Sharing the same ID does not automatically create a foreign key** in MongoDB or many other document DBMSs. You must manage existence checks, orphan cleanup, and creation/deletion order.

### 5.4. Option C — 1:1 Document With Its Own ID and Unique Constraint

You may want `Preferences` to have its own identifier and version:

~~~json
{
  "_id": "pref-9001",
  "userId": "user-101",
  "language": "vi",
  "theme": "dark",
  "version": 3
}
~~~

To prevent creating two `Preferences` documents for the same `User`, in MongoDB you can create:

~~~javascript
db.user_preferences.createIndex(
  { userId: 1 },
  { unique: true }
);
~~~

If every `Preferences` document **requires `userId`**, a unique index on this field ensures each `userId` value appears at most once in the collection. If `userId` is optional or can be `null`, check your index and validation policies; in MongoDB, a single-field unique index does not automatically allow unlimited documents missing the field or sharing a `null` value. Consider a **partial unique index** when business requirements include unlinked items.

A unique constraint on `userId` only guarantees **at most one `Preferences` per User ID**; it does not guarantee that the referenced `User` exists or always has `Preferences`.

### 5.5. When Should 1:1 Data Be Split?

For example, an account has a set of **sensitive credentials** or a profile updated by a different system. Even though it is logically 1:1, it should not be embedded by default inside a document frequently read for UI display. Splitting limits the scope of returned data and simplifies applying permissions.

For sensitive data, **separating collections does not replace authorization checks and encryption**. Only illustrate with non-sensitive metadata; never put real passwords, secret keys, or tokens into sample data.

### 5.6. Comparing the Three 1:1 Storage Approaches

| Criterion | Embed in User | Separate with Same `_id` | Separate with Unique `userId` |
|---|---|---|---|
| Reading both | Very convenient | May require extra read | May require extra read |
| Reading Preferences independently | Must read field inside User | Query by same ID | Query by `userId`/index |
| Lifecycle | Usually tightly coupled to User | Can be independent | Can be independent |
| Atomicity of a single update | Within document scope | Across two documents requires appropriate mechanism | Similar |
| 1:1 enforcement | Natural in embedded structure | Each `_id` is unique in collection | Requires unique index on `userId` |
| Data with different permissions/retention | Can be awkward | More flexible | More flexible |

## 6. One-to-Many (1:N) Relationships: Embed or Reference?

### 6.1. Course and Lesson Example

A course has many lessons:

~~~text
Course "nosql-basic"
  ├── Lesson "intro"
  ├── Lesson "document"
  ├── Lesson "wide-column"
  └── Lesson "graph"
~~~

A `Lesson` belongs to one `Course` under this example's rules, while a `Course` can have very many `Lesson`s. Key questions:

- At most how many lessons does each course have?
- How long are the lessons?
- Are they edited separately or always released together with the course?
- Does the API usually fetch the full lesson content along with course metadata?
- Do lessons need to be queried independently by ID?

### 6.2. Option A — Embed the Child List

For a short course where each lesson only has small metadata:

~~~json
{
  "_id": "course-nosql",
  "title": "Introduction to NoSQL",
  "chapters": [
    {
      "chapterId": "ch-1",
      "title": "Overview",
      "position": 1
    },
    {
      "chapterId": "ch-2",
      "title": "Data Modeling",
      "position": 2
    }
  ]
}
~~~

Pros:

- A single `Course` read returns the table of contents immediately.
- Content ordering lives within the same document.
- If the list is small and changes alongside `Course`, updates can be simple.

Cons:

- Growing arrays increase document size.
- Multiple people editing the table of contents concurrently can cause contention.
- Searching for a single chapter or editing independently can be harder than with separate child documents.
- Subject to DBMS document size limits.

**Embedding an array does not mean embedding the entire Lesson content.** You can embed a bounded table of contents while storing long `Lesson`s in a separate collection.

### 6.3. Option B — Each Child Is a Document Referencing the Parent

`Course` document:

~~~json
{
  "_id": "course-nosql",
  "title": "Introduction to NoSQL"
}
~~~

`Lesson` documents:

~~~json
{
  "_id": "lesson-1",
  "courseId": "course-nosql",
  "title": "Overview",
  "position": 1,
  "content": "..."
}
~~~

~~~json
{
  "_id": "lesson-2",
  "courseId": "course-nosql",
  "title": "Data Modeling",
  "position": 2,
  "content": "..."
}
~~~

This approach fits when `Lesson`:

- Has long or variable-size content.
- Is edited and published independently.
- Has its own versioning or audit history.
- Needs independent querying, pagination, or indexing.
- Has a large count that makes embedding unsuitable.

When the list of `Lesson`s is needed, the application filters by `courseId` and sorts by `position`.

MongoDB example:

~~~javascript
db.lessons.find(
  { courseId: "course-nosql" },
  { _id: 1, title: 1, position: 1 }
).sort({ position: 1, _id: 1 }).limit(50);
~~~

Create an appropriate index:

~~~javascript
db.lessons.createIndex({
  courseId: 1,
  position: 1,
  _id: 1
});
~~~

`courseId` is the equality filter key, and `position` and `_id` provide stable ordering. When two `Lesson`s share the same `position`, `_id` acts as a tie-breaker. If the business rule **forbids two Lessons from sharing the same position in a Course**, a separate constraint is needed rather than relying solely on a tie-breaker:

~~~javascript
db.lessons.createIndex(
  { courseId: 1, position: 1 },
  { unique: true }
);
~~~

Only create this unique index if the business genuinely requires each position to appear at most once. When reordering multiple `Lesson`s, you must design position swaps so that intermediate states do not violate uniqueness.

### 6.4. Option C — Parent Document Holds a List of Child IDs

~~~json
{
  "_id": "course-nosql",
  "title": "Introduction to NoSQL",
  "lessonIds": ["lesson-1", "lesson-2"]
}
~~~

Pros: reading `Course` yields an ordered list of IDs to fetch the corresponding `Lesson`s. However, as the number of `Lesson`s grows:

- The ID array can become large.
- Every lesson addition/deletion must update both `Course` and `Lesson` or enforce ownership rules.
- Dangling IDs pointing to deleted `Lesson`s can occur.
- Reverse queries ("Which Course does this Lesson belong to?") need a corresponding index/attribute.

For unbounded 1:N relationships, **placing the parent key on each child document** generally scales better than keeping all child IDs in the parent. If a fast-read table of contents is needed, you can store a **small projection** inside the parent with a clear synchronization policy.

### 6.5. Orders and Order Items: A Case Where Embedding Helps

Not every 1:N relationship should be split. For a retail order with a bounded number of items:

~~~json
{
  "_id": "order-1001",
  "customerId": "customer-42",
  "status": "CONFIRMED",
  "items": [
    {
      "lineId": "1",
      "productId": "product-8",
      "productNameAtPurchase": "Wireless Mouse",
      "unitPriceVnd": 450000,
      "quantity": 2
    },
    {
      "lineId": "2",
      "productId": "product-21",
      "productNameAtPurchase": "Mouse Pad",
      "unitPriceVnd": 150000,
      "quantity": 1
    }
  ],
  "totalVnd": 1050000
}
~~~

Line items are typically created with the order, belong to the order, and are read with the order. Embedding helps:

- Reduce the number of requests when rendering details.
- Store a snapshot of product name/price at purchase time.
- Write/update the group of fields within a single document under DBMS atomicity guarantees.

However, the `Product` catalog still has an independent lifecycle; `productId` only references the current product. You should not update `unitPriceVnd` on past orders when catalog prices change.

**A historical snapshot** is an intentional copy that differs from **a copy of current data that must stay synchronized**.

### 6.6. Unbounded One-to-Many Arrays

Consider a post that can receive millions of comments:

~~~text
Post -> Comment 1
     -> Comment 2
     -> ...
     -> Comment 1.000.000
~~~

Embedding all of them into `comments[]` can cause:

- Very large documents or exceeding size limits.
- Every new comment updating the same parent document.
- Difficulty paginating and searching by author.
- Difficulty applying independent TTL, permissions, or moderation status.
- Increased contention and operational cost.

Instead, store `Comment` separately with `postId` and an index for pagination:

~~~json
{
  "_id": "comment-9001",
  "postId": "post-101",
  "authorId": "user-5",
  "content": "Helpful article!",
  "createdAt": "2026-11-14T08:15:27Z"
}
~~~

~~~javascript
db.comments.createIndex({
  postId: 1,
  createdAt: -1,
  _id: -1
});
~~~

If a preview is needed, you can embed the **latest 3–5 comments** in `Post` as a bounded projection, while the full source of truth is the `Comment` collection. In that case, you must document how the preview is maintained and the acceptable staleness lag.

MongoDB has a **16 MiB limit per BSON document**; other NoSQL systems have their own limits. The hard limit is not a target to aim for: large documents can cause bandwidth, indexing, or contention overhead long before hitting the ceiling.

## 7. One-to-Many in Wide-Column Stores: Partitioning and Clustering

In wide-column systems like Cassandra, a 1:N relationship is often modeled using **a partition key for the parent** and **clustering keys for the children**, provided the row count and data size per partition are kept under control.

Example storing the `Lesson`s of a `Course`:

~~~sql
CREATE TABLE lessons_by_course (
    course_id text,
    lesson_position int,
    lesson_id text,
    title text,
    published_at timestamp,
    PRIMARY KEY ((course_id), lesson_position, lesson_id)
) WITH CLUSTERING ORDER BY (
    lesson_position ASC,
    lesson_id ASC
);
~~~

Query:

~~~sql
SELECT lesson_id, title, lesson_position
FROM lessons_by_course
WHERE course_id = 'course-nosql'
LIMIT 50;
~~~

In this table:

- `course_id` is the partition key; one `Course` maps to one logical partition.
- `lesson_position` and `lesson_id` are clustering columns, providing ordering within the partition.
- Querying the list of `Lesson`s for a `Course` is straightforward.

However:

- If a `Course` has a huge number of rows or heavy `Lesson` payloads, the partition can grow excessively large.
- If a `Course` is extremely popular and many writers update it concurrently, it can become a hotspot.
- If you need to query a `Lesson` by `lesson_id` without knowing `course_id`, this table is not an optimal by-ID lookup path.

You can create a separate read table:

~~~sql
CREATE TABLE lesson_by_id (
    lesson_id text PRIMARY KEY,
    course_id text,
    lesson_position int,
    title text,
    published_at timestamp
);
~~~

This is an example of **query-driven data duplication**. When a title changes, the application may have to update both tables; do not assume writing to two independent tables is atomically synchronized. You must define the source of truth, idempotency, retries, and reconciliation.

### 7.1. Bounding Partition Growth

If each `Course` has a few dozen `Lesson`s, partitioning by `course_id` is usually straightforward. But for a 1:N event stream with millions of events, consider a **time bucket**:

~~~text
Partition key = (deviceId, eventDay)
Clustering    = (occurredAt, eventId)
~~~

Time bucketing splits data into partitions with period-based lifecycles. If the current period is still too hot, hash bucketing may be needed; the trade-off is that queries must read multiple partitions and merge results. The business 1:N cardinality has not changed, but physical storage is designed to distribute load.

---

## 8. Many-to-Many (N:M) Relationships: Why Careful Design Matters

A student can enroll in many courses, and a course can have many students:

~~~mermaid
flowchart LR
  A["Student An"] --> C1["Course NoSQL"]
  A --> C2["Course Java"]
  B["Student Bình"] --> C1
  B --> C3["Course DevOps"]
  D["Student Chi"] --> C1
  D --> C2
~~~

Representation options to choose from:

1. An array of course IDs inside each `Student`.
2. An array of student IDs inside each `Course`.
3. Both sides store ID arrays.
4. An **Enrollment** collection acting as a relationship entity.
5. A pair of read-model tables, one per query direction.
6. An `ENROLLED_IN` edge in a property graph.

Which option to choose depends on **relationship volume**, bidirectional query patterns, and attributes on the relationship.

### 8.1. Option A — ID Array on One Side

Student:

~~~json
{
  "_id": "student-101",
  "displayName": "An",
  "courseIds": [
    "course-nosql",
    "course-java"
  ]
}
~~~

Pros:

- Read all courses a `Student` takes from a single document.
- Easy to implement if each `Student` has only a few links.
- Can add/remove IDs using array update operators.

MongoDB example:

~~~javascript
db.students.updateOne(
  { _id: "student-101" },
  { $addToSet: { courseIds: "course-devops" } }
);
~~~

`$addToSet` avoids adding duplicate values to the array under MongoDB element comparison rules, but it **does not check whether the Course exists**, and does not naturally store metadata like enrollment date, status, or progress.

Major drawback: finding **all Students of a Course** requires a different query path:

~~~javascript
db.students.find(
  { courseIds: "course-nosql" },
  { _id: 1, displayName: 1 }
);
~~~

You can create an index on the `courseIds` array, but large arrays and high link counts can bloat the index, make document updates heavy, and make paginating members harder.

### 8.2. Option B — ID Arrays on Both Sides

Student:

~~~json
{
  "_id": "student-101",
  "courseIds": ["course-nosql"]
}
~~~

Course:

~~~json
{
  "_id": "course-nosql",
  "studentIds": ["student-101", "student-202"]
}
~~~

Each direction has a fast-access list, but a single enrollment operation must update **both Student and Course**. If one update succeeds and the other fails, the two lists become inconsistent:

~~~text
Student.courseIds contains course-nosql
Course.studentIds does not contain student-101
~~~

Therefore, two-sided array storage requires deciding:

- Will multi-document transactions be used?
- If using asynchronous sync, which side is the source of truth?
- Can retries create duplicates or overwrite updates?
- How is data drift detected and repaired?
- Could the array on the `Course` side hold hundreds of thousands of members?

**Do not duplicate two ID arrays as two independent sources of truth** just to avoid one query, especially when cardinality is large.

### 8.3. Option C — Intermediate Enrollment Collection

A more common and flexible approach is to create one document per Student–Course relationship:

~~~json
{
  "_id": "enroll-student101-nosql",
  "studentId": "student-101",
  "courseId": "course-nosql",
  "enrolledAt": "2026-11-14T08:15:27Z",
  "status": "ACTIVE",
  "role": "STUDENT",
  "progressPercent": 35
}
~~~

In this example, `Enrollment` is a **relationship entity**. It holds attributes of the enrollment action and has its own lifecycle and queries.

This models N:M by decomposing it into two 1:N relationships:

~~~text
Student 1 ---- N Enrollment N ---- 1 Course
~~~

Each `Enrollment` belongs to one `Student` and one `Course`, while a `Student` or `Course` can be linked to many `Enrollment`s.

### 8.4. Preventing Duplicate Enrollments

If business rules specify that a `Student` has **at most one current/single Enrollment per Course** and historical re-enrollments are not needed, you can create a unique index:

~~~javascript
db.enrollments.createIndex(
  { studentId: 1, courseId: 1 },
  { unique: true }
);
~~~

Idempotent write command:

~~~javascript
db.enrollments.updateOne(
  {
    studentId: "student-101",
    courseId: "course-nosql"
  },
  {
    $setOnInsert: {
      status: "ACTIVE",
      role: "STUDENT",
      progressPercent: 0,
      enrolledAt: new Date()
    }
  },
  { upsert: true }
);
~~~

`$setOnInsert` sets values only on a new insert, without overwriting an existing `Enrollment`. With a unique index on the key pair, two concurrent requests may encounter a **duplicate-key error** in a race condition; the application must handle that case via re-read or controlled retry.

If business rules allow retaking a course multiple times and storing multi-term history, a unique index on `(studentId, courseId)` is no longer valid. In that case, you need a relationship with `attemptId` or `enrollmentId`, along with explicitly modeled rules for **one ACTIVE enrollment vs. multiple parallel enrollments**.

**A unique index guarantees no two duplicate pairs in the collection; it does not replace checking that the Student and Course exist.**

### 8.5. Indexes for Bidirectional Queries

Query **Courses of a Student**, most recently enrolled first:

~~~javascript
db.enrollments.find(
  { studentId: "student-101", status: "ACTIVE" },
  { courseId: 1, enrolledAt: 1, role: 1 }
).sort({ enrolledAt: -1, _id: -1 }).limit(20);
~~~

Matching index:

~~~javascript
db.enrollments.createIndex({
  studentId: 1,
  status: 1,
  enrolledAt: -1,
  _id: -1
});
~~~

Query **Students of a Course**:

~~~javascript
db.enrollments.find(
  { courseId: "course-nosql", status: "ACTIVE" },
  { studentId: 1, enrolledAt: 1, role: 1 }
).sort({ enrolledAt: -1, _id: -1 }).limit(50);
~~~

Index for the reverse direction:

~~~javascript
db.enrollments.createIndex({
  courseId: 1,
  status: 1,
  enrolledAt: -1,
  _id: -1
});
~~~

Align filter conditions and sort order with **actual queries**. Indexes carry storage and write costs; do not create a proliferation of indexes for unrequested combinations.

### 8.6. Fetching Target Data After Reading Enrollment

An `Enrollment` query result only contains `courseId`, not necessarily the course title. The application can:

1. Read and paginate `Enrollment`s by `Student`.
2. Fetch `Course`s by the set of `courseId`s.
3. Return results in `Enrollment` order, handling deleted or hidden `Course`s.

Or use MongoDB aggregation such as `$lookup` when appropriate:

~~~javascript
db.enrollments.aggregate([
  {
    $match: {
      studentId: "student-101",
      status: "ACTIVE"
    }
  },
  { $sort: { enrolledAt: -1, _id: -1 } },
  { $limit: 20 },
  {
    $lookup: {
      from: "courses",
      localField: "courseId",
      foreignField: "_id",
      as: "course"
    }
  },
  { $unwind: "$course" },
  {
    $project: {
      _id: 0,
      courseId: 1,
      enrolledAt: 1,
      "course.title": 1
    }
  }
]);
~~~

This example assumes `courses._id` has the same type and value as `enrollments.courseId`. `$unwind` as shown above **drops Enrollments without a matching Course**; if you need to preserve orphaned relationships for investigation, use a different rule. Also, if a `Course` has been deleted/hidden, results must comply with access control and business policies.

**Aggregation with `$lookup` does not turn MongoDB into an automatically enforced foreign-key system.** Join capabilities, performance, limits, and distribution depend on indexes, versions, and configuration.

### 8.7. When a Relationship Needs Multiple Historical Enrollments

Suppose a `Student` takes a `Course` twice:

~~~json
{
  "_id": "enrollment-001",
  "studentId": "student-101",
  "courseId": "course-nosql",
  "attemptNo": 1,
  "status": "COMPLETED",
  "enrolledAt": "2026-01-10T08:00:00Z",
  "completedAt": "2026-03-01T08:00:00Z"
}
~~~

~~~json
{
  "_id": "enrollment-002",
  "studentId": "student-101",
  "courseId": "course-nosql",
  "attemptNo": 2,
  "status": "ACTIVE",
  "enrolledAt": "2026-11-14T08:00:00Z"
}
~~~

Each enrollment is then **a separate entity**. You may need a unique index on `(studentId, courseId, attemptNo)`, while the rule "at most one ACTIVE" must be enforced via appropriate constraints or business workflows.

The Student–Course relationship remains N:M in nature, but adds multiple **relationship events/versions** over time. Do not treat all `Enrollment`s as a single simple edge if the system must retain full history.

---

## 9. Many-to-Many in the Wide-Column Model

In Cassandra, querying in both directions usually leads to **two read tables**:

- `courses_by_student`: find courses of a student.
- `students_by_course`: find students of a course.

Example:

~~~sql
CREATE TABLE courses_by_student (
    student_id text,
    course_id text,
    status text,
    enrolled_at timestamp,
    PRIMARY KEY ((student_id), course_id)
);
~~~

~~~sql
CREATE TABLE students_by_course (
    course_id text,
    student_id text,
    status text,
    enrolled_at timestamp,
    PRIMARY KEY ((course_id), student_id)
);
~~~

Query by student:

~~~sql
SELECT course_id, status, enrolled_at
FROM courses_by_student
WHERE student_id = 'student-101';
~~~

Query by course:

~~~sql
SELECT student_id, status, enrolled_at
FROM students_by_course
WHERE course_id = 'course-nosql';
~~~

The two tables duplicate `Enrollment` data in both directions. The benefit is that each query targets the exact partition key. The cost is that on enrollment/cancellation/status change, the application must **keep both tables consistent under an explicit contract**.

Cassandra does not provide **foreign key constraints** like SQL RDBMSs for this kind of relationship. Cassandra batch mechanisms should not be mistaken for SQL transactions with full read/write isolation across partitions. If strict business correctness is required, you must design source of truth, consistency levels, conditional updates/LWT according to actual capabilities, idempotency, and reconciliation workflows.

### 9.1. Watch Out for Overcrowded Courses

If a `Course` has millions of students, partitioning by `course_id` can become too large or hot. You can use bucketing:

~~~text
Partition key = (courseId, bucket)
Clustering    = studentId
bucket = stableHash(studentId) mod N
~~~

This spreads a `Course`'s links across `N` partitions, though querying "all students of a Course" must read the relevant buckets, merge, and paginate. The bucket count must be based on actual load and limits.

If the primary query is "most recently enrolled students", a table clustered by `studentId` does not directly support enrollment-time ordering; another table clustered by `enrolledAt` with a stable tie-breaker may be needed. This illustrates why **N:M cardinality alone is not enough to determine the primary key**.

### 9.2. Multiple Query-Driven Tables Are a Trade-Off

| Benefit | Cost |
|---|---|
| Reads in each direction use a clear partition key | Relationship data is duplicated |
| Clustering order can match the API | Every relationship change updates multiple tables |
| Load can be spread via suitable keys | Schema migrations changing keys/buckets are complex |
| Single-read payload can be bounded | Requires replica reconciliation and write-failure handling |

**Do not treat two read tables as two equal, independent sources of truth.** Designate one authoritative business source, or an update protocol with clear guarantees.

## 10. Relationships in the Graph Model: Edges as First-Class Citizens

A property graph stores relationships as objects with **type, direction, and properties**:

~~~cypher
(:Student {studentId: 'student-101'})
  -[:ENROLLED_IN {status: 'ACTIVE'}]->
(:Course {courseId: 'course-nosql'})
~~~

In Neo4j, this is the standard way to represent N:M. A `Student` can have many `ENROLLED_IN` edges to `Course`s; a `Course` can receive many edges from `Student`s.

### 10.1. Creating Data With Cypher

~~~cypher
CREATE CONSTRAINT student_id_unique IF NOT EXISTS
FOR (s:Student)
REQUIRE s.studentId IS UNIQUE;
~~~

~~~cypher
CREATE CONSTRAINT course_id_unique IF NOT EXISTS
FOR (c:Course)
REQUIRE c.courseId IS UNIQUE;
~~~

~~~cypher
MERGE (s1:Student {studentId: 'student-101'})
SET s1.name = 'An';

MERGE (s2:Student {studentId: 'student-202'})
SET s2.name = 'Bình';

MERGE (c1:Course {courseId: 'course-nosql'})
SET c1.title = 'Introduction to NoSQL';

MERGE (c2:Course {courseId: 'course-java'})
SET c2.title = 'Java Fundamentals';
~~~

Create edges:

~~~cypher
MATCH (an:Student {studentId: 'student-101'})
MATCH (binh:Student {studentId: 'student-202'})
MATCH (nosql:Course {courseId: 'course-nosql'})
MATCH (java:Course {courseId: 'course-java'})
MERGE (an)-[e1:ENROLLED_IN]->(nosql)
  ON CREATE SET e1.enrolledAt = datetime(),
                e1.status = 'ACTIVE'
MERGE (an)-[e2:ENROLLED_IN]->(java)
  ON CREATE SET e2.enrolledAt = datetime(),
                e2.status = 'ACTIVE'
MERGE (binh)-[e3:ENROLLED_IN]->(nosql)
  ON CREATE SET e3.enrolledAt = datetime(),
                e3.status = 'ACTIVE';
~~~

`MERGE` on an edge pattern between two fixed nodes finds or creates an edge matching the specified type and direction. In a system with multiple concurrent writers, to **prevent duplicate edges under business rules**, consider transactions, relationship identifiers, and constraints supported by the graph engine. If a user can enroll in the same `Course` multiple times, do not use this exact `MERGE` pattern to store separate historical attempts.

### 10.2. Querying Courses a Student Participates In

~~~cypher
MATCH (s:Student {studentId: 'student-101'})
      -[e:ENROLLED_IN]->(c:Course)
WHERE e.status = 'ACTIVE'
RETURN c.courseId AS courseId,
       c.title AS title,
       e.enrolledAt AS enrolledAt
ORDER BY enrolledAt DESC, courseId;
~~~

### 10.3. Querying Students of a Course

~~~cypher
MATCH (s:Student)
      -[e:ENROLLED_IN]->
      (c:Course {courseId: 'course-nosql'})
WHERE e.status = 'ACTIVE'
RETURN s.studentId AS studentId,
       s.name AS name
ORDER BY studentId;
~~~

No separate "junction table" collection is needed, because a **relationship** is already a native element of a property graph. However, if `Enrollment` needs its own identity, stores multi-attempt history, or links to other entities such as `Payment`/`Certificate`, **modeling Enrollment as a node** may be more appropriate:

~~~text
(Student)-[:HAS_ENROLLMENT]->(Enrollment)
(Enrollment)-[:FOR_COURSE]->(Course)
~~~

The query takes more hops, in exchange for `Enrollment` having its own lifecycle and relationships.

### 10.4. Graphs Do Not Eliminate Scale Limits

A `Course` with millions of edges is still a high-degree node (supernode). Traversing all members, multi-hop searches, sorting, and pagination can be resource-intensive. Graph databases excel at connected queries, but **are not automatically faster than all document or wide-column models**. You must evaluate actual queries, node degrees, and traversal depths.

---

## 11. Representing N:M in Key-Value Stores

A simple key-value store typically lacks direct joins. An N:M relationship can be represented using known lookup keys:

~~~text
student:student-101:courses
  -> [course-nosql, course-java]

course:course-nosql:students
  -> [student-101, student-202]
~~~

These are **two adjacency lists**. If the relationship grows large, the list may not fit in a single value or may incur heavy update costs. Each link can be stored under its own key:

~~~text
enrollment:student-101:course-nosql -> {
  status: "ACTIVE",
  enrolledAt: "2026-11-14T08:15:27Z"
}
~~~

However, if you only know `courseId`, finding all `Student`s in a pure key-value store may not support efficient prefix/pattern scans. In that case, you usually need secondary indexes, reverse keys, or another storage engine.

Bidirectional example:

~~~text
studentCourses:student-101:course-nosql -> enrollmentId
courseStudents:course-nosql:student-101 -> enrollmentId
~~~

Reading each direction is simple if the DBMS supports prefix/collection scans; updates/deletes must synchronize both keys and the `Enrollment` record. Atomicity guarantees depend on the key-value product and implementation.

Do not treat the key syntax above as a universal API across all key-value stores; it is a **logical modeling convention**.

## 12. Relationships and Data Duplication: Intentional Denormalization

A relationship can be represented by ID, yet to speed up reads, many NoSQL systems **duplicate a subset of attributes** from the target entity.

For example, `Enrollment` additionally stores:

~~~json
{
  "_id": "enroll-student101-nosql",
  "studentId": "student-101",
  "courseId": "course-nosql",
  "courseTitleSnapshot": "Introduction to NoSQL",
  "status": "ACTIVE",
  "enrolledAt": "2026-11-14T08:15:27Z"
}
~~~

Two distinct semantics must be separated:

1. **Snapshot:** the title is frozen at enrollment time. If `Course` is renamed, `Enrollment` keeps the old title to preserve history.
2. **Current projection:** the title is duplicated for fast display **and is expected to stay close to the current title**. When `Course` is renamed, the system must update the corresponding read model.

Both cases duplicate data, but their synchronization costs differ. Never use an ambiguous field name and update a historical snapshot from live source data.

### 12.1. Source of Truth

A clear design might specify:

~~~text
Course document:
  source of truth for current title

Enrollment document:
  source of truth for enrollment status

Enrollment.courseTitleSnapshot:
  historical copy, not auto-synced

Enrollment.courseTitleCurrent:
  if present, a projection that may lag
~~~

Not every system needs both fields. Consistent naming prevents teams from accidentally overwriting historical data.

### 12.2. Update Ordering, Retries, and Deduplication

When a `Student` enrolls in a `Course`, the business flow might look like:

~~~text
Client sends request with idempotency key
   ↓
Validate Student, Course, and enrollment eligibility
   ↓
Create/update source Enrollment
   ↓
Emit EnrollmentCreated event or update read model
   ↓
Student/Course lists reflect new data
~~~

This is a logical flow, not an automatic transaction across all steps. You must decide:

- Will a retried request reuse the same idempotency key and `Enrollment` ID?
- If `Enrollment` already exists, return the existing result or create a new attempt?
- If the source write succeeds but the projection update fails, can a worker retry it?
- When events arrive out of order, which version wins?
- When deleting an `Enrollment`, how is data removed from all indexes and read models?

**Adding replicas to accelerate reads increases the responsibility of keeping relationship state accurate.**

## 13. Transactions, Uniqueness, and Referential Integrity

### 13.1. Single-Document Atomicity Differs From Relationship Atomicity

In MongoDB, an update operation on **a single document** is atomic under the DBMS contract. However, creating a `Student` and an `Enrollment` in two separate collections **is not automatically atomic** just because they share a reference ID.

When business rules require a group of writes to succeed or fail together, consider multi-document transactions, conditional updates, or workflows with recovery mechanisms.

In other distributed systems, transaction and consistency scopes may be limited to a single item, a single partition, or wider depending on the DBMS. Never assume one product's guarantees apply to another.

### 13.2. Relationship Uniqueness

Rules must be explicitly declared:

- A `User` has at most one `Preferences`.
- A `Student` has at most one current `Enrollment` for the same `Course`.
- A `Lesson` belongs to exactly one `Course` within the same curriculum version.
- A `Follow` relationship between two `User`s is directional and cannot be duplicated under the same rule.

These rules may require:

- Unique indexes/constraints.
- Deterministic keys built from two IDs, such as `studentId#courseId`.
- Conditional writes (CAS).
- Transactions or locks when updating multiple records.
- Idempotency mechanisms on retries.

**Checking "does not exist yet" by reading before writing** is vulnerable to race conditions when two requests run concurrently. Whenever suitable unique constraints or conditional writes are available, leverage them instead of relying solely on application-level checks.

### 13.3. Referential Integrity

An `Enrollment` with `courseId = "course-nosql"` can still remain after the `Course` is deleted if the DBMS does not automatically enforce foreign keys/cascades.

Policies to choose from:

- **Restrict:** forbid deleting a `Course` if `Enrollment`s that must be kept still exist.
- **Cascade:** delete related `Enrollment`s when the `Course` is deleted, within an appropriate transaction or workflow.
- **Soft delete:** mark the `Course` inactive, keeping `Enrollment`s for auditing.
- **Archive/tombstone:** retain the `Course` ID and minimal metadata so history does not become an unexplained orphan.
- **Asynchronous cleanup:** clean up links via events with monitoring.

There is no single deletion policy "right for all data". For learning records that preserve multi-year achievements, hard-deleting a `Course` and cascading to all `Enrollment`s could destroy critical business records.

### 13.4. Deleting a Relationship Differs From Deleting an Entity

"Unfollow" usually deletes only the `FOLLOWS` edge, not the `User`.

"Drop a Course" may change `Enrollment.status = CANCELLED` instead of deleting the record to preserve payment history.

"Delete account" may trigger dedicated policies for personal data across `Enrollment`, `Progress`, `Payment`, and audit logs.

Do not apply broad cascade deletes just because a diagram shows a 1:N relationship.

## 14. Reverse Queries Are a Common Reason Designs Change

In a 1:N relationship, storing `courseId` on `Lesson` makes querying **Lessons by Course** easy. If "Course of a Lesson" is needed, the application simply reads the `Lesson` by `lessonId` to get `courseId`, provided an appropriate index exists.

In N:M, both sides are "many", so **both query directions** must be explicitly designed:

~~~text
studentId -> enrolled courseIds
courseId  -> enrolled studentIds
~~~

If the system primarily reads by `Student`, an index by `studentId` may be the primary path. If instructor dashboards frequently list `Student`s by `Course`, an index/table by `courseId` is required. And if filtering by `status` and sorting by `enrolledAt` are needed, the index must include those fields appropriately.

### 14.1. Large Result Sets Require Pagination

A `Course` with one million students cannot return all `Enrollment`s in a single response. Define:

~~~text
GET /courses/course-nosql/students?status=ACTIVE&limit=50
Sort: enrolledAt DESC, enrollmentId DESC
Cursor: (lastEnrolledAt, lastEnrollmentId)
~~~

Use a unique tie-breaker for stable ordering. A timestamp column can have multiple equal records; sorting solely by timestamp can cause pagination duplicates or skipped items.

### 14.2. Ordering Is Not an Inherent Property of a Relationship

A `Follow` network might not need chronological sorting. A list of lessons in a `Course` usually needs `position ASC`. `Enrollment`s usually need `enrolledAt DESC`. Choose sort keys based on **API semantics**, not automatically relying on IDs or physical DBMS order.

**`LIMIT 50` only caps returned rows; it does not guarantee the DBMS only reads 50 records** if an index is missing or multiple partitions must be scanned and merged.

## 15. Cases Where Embedding or ID Arrays Should Be Avoided

| Pattern Considered | Risk | Direction to Consider |
|---|---|---|
| User embeds all orders | Order count grows unboundedly; separate permissions and retention | Separate orders by `customerId`; index history |
| Post embeds millions of Comments | Document too large, write hotspot, hard to paginate | Separate `Comment`s; bounded preview |
| Course embeds all Enrollments | Popular course becomes a hot/oversized document | Intermediate `Enrollment`; partition by query |
| Student and Course both store full ID arrays | Two data sources can drift; hard to retry | Association collection as primary source |
| A Course with one million Students as one Cassandra partition | Partition oversized/hot | Bucketing or load-splitting read model |
| Graph node with millions of edges traversed unboundedly | Traversal and aggregation very expensive | Filter early, bound traversal, suitable projections/indexes |
| Only reference current Product in Order | Historical name/price changes with catalog updates | Embed snapshot at purchase time |
| Embed 30-day TTL data inside parent retained 10 years | Hard to delete separately and enforce retention | Split data or use proper field-expiration mechanism |

This table illustrates **trade-offs**. Systems reading small sets can use ID arrays very effectively; issues arise when cardinality and access patterns outgrow them.

## 16. Comparing Read, Write, Storage, and Complexity Costs

| Option | Read Cost | Write Cost | Storage | Complexity |
|---|---|---|---|---|
| Embed 1:1 | Fewer reads for both | Single document for joint updates | Minimal link metadata | Easy if shared lifecycle; hard if permissions/TTL differ |
| Reference 1:1 | May need two document reads | More independent updates | Two documents and indexes | Orphan cleanup, create/delete guarantees |
| Embed 1:N bounded | Fast parent + child reads | Same parent can become write hotspot | Larger documents | Array bounds, concurrent updates |
| Separate child with parent ID | Reads may require extra request | Independent child writes | Separate indexes and metadata | Cascade, consistency, projections |
| N:M with two ID arrays | Fast reads on each side | Both sides must update | Two copies of links | Handling data drift, large arrays |
| N:M with association collection | Good filtering & pagination with indexes | One source `Enrollment`; bidirectional indexes | One doc/edge plus indexes | Join queries, unique constraints |
| N:M with read models | Very fast for designed queries | Write amplification | Data duplicated per read direction | Sync, retries, reconciliation |
| N:M with graph edges | Natural traversal | Edge and node management | Node/edge properties, indexes | High-degree nodes, traversal, edge rules |

There are no fixed performance numbers from this table. For production decisions, measure representative workloads: cardinality distribution, link creation/deletion rate, requests per read, p95/p99 latency, index size, and eventual consistency impact.

---

## 17. Process for Designing a NoSQL Relationship From Requirements

### Step 1 — Write Down Cardinality Constraints

Example:

~~~text
A Student has 0..N Enrollments.
A Course has 0..N Enrollments.
Each Enrollment belongs to exactly one Student and one Course.
A Student can have at most one ACTIVE Enrollment
per Course (business rule).
~~~

If multiple attempts are allowed, define each attempt's identity and separate rules for `ACTIVE`.

### Step 2 — List Queries and Write Operations

| ID | Operation | Conditions and Ordering | Expected Frequency |
|---|---|---|---|
| Q1 | Courses of a Student | `studentId`, `status`, `enrolledAt DESC` | Very frequent |
| Q2 | Students of a Course | `courseId`, `status`, `enrolledAt DESC` | Frequent |
| Q3 | Fetch one Enrollment | `studentId + courseId` or `enrollmentId` | Frequent |
| W1 | Enroll in Course | idempotency, unique relationship | Frequent |
| W2 | Update progress | `enrollmentId`, version | Very frequent |
| W3 | Cancel/complete | `enrollmentId`, current status | Moderate |
| W4 | Delete/hide Course | History retention and permission policy | Rare |

### Step 3 — Choose the Source Record

If `Enrollment` has its own metadata, choosing an **`Enrollment` document** as the source can be simpler than trying to keep two ID arrays in `Student` and `Course` synchronized.

Core `Student`/`Course` data remains separate. Selected attributes can be snapshotted or fetched by ID.

### Step 4 — Design Read Paths / Indexes

For Q1, index on `(studentId, status, enrolledAt DESC, enrollmentId DESC)`.

For Q2, index on `(courseId, status, enrolledAt DESC, enrollmentId DESC)`.

For Q3, ensure appropriate identity/unique constraints aligned with retake rules. Avoid generating a brand-new ID on every retry if the same request must create only one `Enrollment`.

### Step 5 — Design Consistency

Clarify:

- Which source determines whether an `Enrollment` is valid?
- If updating an index/read table fails, how is it retried?
- Is read-model lag acceptable, and what is the maximum SLA?
- If a `Course` disappears, is `Enrollment` kept, hidden, or deleted?
- Under concurrent requests, where is the "at most one ACTIVE" constraint enforced?

### Step 6 — Check Limits and Measure

- How many students does each `Course` have at p50/p95/p99?
- Does the largest `Course` create a hotspot?
- Do queries hit a single partition/index range or fan out widely?
- What is the latency under high load and at 10x data growth?
- How many indexes/read models must each write update?
- Is pagination stable when timestamps are equal?

### Step 7 — Document the Decision

Write an ADR or brief table stating:

- Selected option and rejected alternatives.
- Core query patterns.
- Correctness and consistency guarantees.
- Read/write/storage/complexity trade-offs.
- Revisit triggers such as hot partitions, arrays exceeding thresholds, or read-model lag.

## 18. Practice Scenario: Learning Social Network

A learning network has three types of relationships:

1. Each `User` has at most one set of `Preferences`.
2. A `Post` can have millions of `Comment`s.
3. A `User` can follow many `User`s, and each `User` can be followed by very many others.

API requirements:

~~~text
GET /users/{id}/preferences
GET /posts/{id}/comments?limit=30
GET /users/{id}/following?limit=50
GET /users/{id}/followers?limit=50
POST /users/{id}/follow/{targetId}
DELETE /users/{id}/follow/{targetId}
~~~

### 18.1. Identify the Relationship Types

| Relationship | Cardinality |
|---|---|
| User – Preferences | 1:0..1 or 1:1 depending on business rules |
| Post – Comment | 1:N |
| User – User via FOLLOWS | Directed N:M |

For Follow, `A FOLLOWS B` does not imply `B FOLLOWS A`. This distinguishes it from bidirectional friendships.

### 18.2. Suggested Design

**Preferences:** embed if small and always part of the profile, or separate if permissions/write rates differ.

**Comment:** separate collection:

~~~json
{
  "_id": "comment-1001",
  "postId": "post-55",
  "authorId": "user-101",
  "content": "Helpful content",
  "createdAt": "2026-11-14T08:15:27Z"
}
~~~

**Follow:** relationship collection:

~~~json
{
  "_id": "user-101#user-202",
  "followerId": "user-101",
  "followeeId": "user-202",
  "followedAt": "2026-11-14T08:20:00Z",
  "status": "ACTIVE"
}
~~~

One design can use a unique index:

~~~javascript
db.follows.createIndex(
  { followerId: 1, followeeId: 1 },
  { unique: true }
);
~~~

Index for reading **following**:

~~~javascript
db.follows.createIndex({
  followerId: 1,
  status: 1,
  followedAt: -1,
  _id: -1
});
~~~

Index for reading **followers**:

~~~javascript
db.follows.createIndex({
  followeeId: 1,
  status: 1,
  followedAt: -1,
  _id: -1
});
~~~

Business rules:

- Prevent users from following themselves if disallowed by the product.
- Prevent two ACTIVE edges in the same direction for a pair.
- Check privacy settings, block status, and deactivated accounts.
- Unfollowing can delete the `Follow` document or update `status` per historical requirements.
- A retry of the same Follow action does not create a duplicate edge.

### 18.3. Comparison Exercise

Answer the following:

1. Why should all `Comment`s not be embedded inside `Post`?
2. Why can storing only `followingIds[]` in `User` struggle to serve the `followers` API at large user scale?
3. How do the two indexes on `Follow` serve **two different query directions**?
4. What needs to be done if `Follow` must record multiple follow–unfollow–follow cycles for historical analytics?
5. If a celebrity has 10 million followers, what additional design is needed for `followers` queries and follower count handling?
6. If a graph database is used, which direction does the `FOLLOWS` edge point and what kind of two-hop query could be written?

### 18.4. Analysis Guide

- Post–Comment is unbounded 1:N: separate `Comment`, paginate, and index by `postId`.
- User–User Follow is directed N:M: an association collection or graph edge is better than two unbounded full ID arrays.
- Two read paths are needed to support both following/followers with low SLOs.
- If retaining multi-cycle Follow history, separate **current relationship** from **follow events** or use an event entity with its own ID; do not apply the wrong unique index across all history.
- Follower counts may need aggregated counters/read models and reconciliation policies, rather than scanning all edges to count on every request.
- A celebrity is a **high-degree node/hot key** case requiring load testing, partitioning, and careful handling of high concurrent writes.

---

## 19. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "NoSQL does not support relationships." | Relationships are still represented via embedding, references, associations, keys, or graph edges. |
| "A 1:1 relationship must always be embedded." | Splitting may be required due to differing permissions, lifecycles, sizes, and update rates. |
| "A 1:N relationship must be a child array." | For large or unbounded child sets, separate child documents with a parent ID usually fit better. |
| "A N:M relationship only needs two ID arrays." | Two arrays can drift; large-scale relationships or those with metadata should consider an association collection. |
| "Sharing the same ID creates an automatic foreign key." | Many NoSQL systems do not automatically enforce existence checks or cross-document cascades. |
| "A unique index guarantees both sides of a relationship exist." | Uniqueness only prevents duplicate keys within its scope; it does not replace referential integrity. |
| "`$addToSet` is a transaction for Student and Course." | It only updates one array in one document; it does not simultaneously update Course. |
| "Duplicating data is always wrong." | Historical snapshots and read models can be deliberate choices, provided sync costs are understood. |
| "Graph edges can never be duplicated." | Business constraints and concurrent writes still need to be handled properly. |
| "Having many rows in one partition makes Cassandra spread them evenly across all nodes." | The partition key determines data grouping; clustering keys only order rows within a partition. |
| "LIMIT makes querying large relationship lists cheap." | Without indexes or when scanning/fanning out across partitions, the DBMS may still process huge amounts of data before returning a few rows. |
| "Deleting a parent must always delete all children." | You need restrict/cascade/soft-delete/archive policies aligned with history, retention, and legal requirements. |

## 20. Conclusion

Representing relationships in NoSQL requires separating two decisions:

1. **What is the business relationship?** One-to-one, one-to-many, or many-to-many; is it directional; what are min/max cardinalities; does it have its own metadata, status, and lifecycle?
2. **How should the data be stored to serve queries?** Embedded, referenced, association collection, directional read tables, or graph edges; how are indexing, pagination, transactions, and synchronization handled?

Practical principles:

- For **1:1**, embed when objects are small and share a lifecycle; split when independent permissions, updates, or retention are needed; use unique constraints when enforcing "at most one".
- For **1:N**, embed small bounded children, but for unbounded lists consider child documents with a parent ID, indexing, and pagination.
- For **N:M**, prefer an intermediate relationship model or graph edge when links are numerous, queried bidirectionally, or carry attributes; avoid creating two unsynchronized sources of truth.
- **Cardinality does not dictate the entire schema**: filter patterns, ordering, result bounds, node/partition degree, and data freshness determine query cost.
- Every copy/denormalization must have **explicit semantics**: immutable snapshot or current projection; what the source of truth is; how retries, deletes, and backfills are handled.

A good NoSQL design does not try to eliminate relationships. It ensures **relationships are clearly represented, efficiently queried, sufficiently constrained for correctness, and operable as data grows**.
