# Referencing Shared Data and Handling Many-to-Many Relationships

In a **document-oriented NoSQL database**, a document can contain nested objects and arrays. This makes **embedding** very convenient when a group of information is read and updated as a unit. However, many business objects are **shared** across documents, or participate in **many-to-many relationships**: one student enrolls in many courses and one course has many students; one product belongs to many categories and one category contains many products.

Embedding the entire object everywhere it appears can force a single update to rewrite thousands of copies. Conversely, storing everything in separate collections and joining data on every request can make the read path slow and complex. A sound design must clearly answer: **which data has independent identity, which is a historical snapshot, whether the relationship itself has attributes, in which directions reads occur, and how large the data grows**.

This lesson uses **MongoDB** for concrete examples, with **mongosh** syntax. The principles for defining aggregates, references, relationships, and query costs also apply to other document databases, though indexes, transactions, joins, and physical limits vary by product.

## 1. Three Concepts to Distinguish

**Embedding** means placing child data inside the same document. When reading the parent document, the application already has the child data:

~~~javascript
{
  _id: "order-101",
  items: [
    { sku: "pen", titleAtPurchase: "Blue Pen", quantity: 2, unitPrice: 10000 },
    { sku: "book", titleAtPurchase: "Notebook", quantity: 1, unitPrice: 35000 }
  ]
}
~~~

**Referencing** means storing the identifier of another object. The document containing the reference does not carry the full contents of the referenced object:

~~~javascript
{
  _id: "lesson-201",
  courseId: "course-nosql",
  title: "Data Modeling"
}
~~~

**An association/edge document** is a document representing the **relationship itself** between two objects:

~~~javascript
{
  _id: "enrollment-501",
  studentId: "student-01",
  courseId: "course-nosql",
  enrolledAt: ISODate("2026-11-01T09:00:00Z"),
  status: "ACTIVE"
}
~~~

The third form is especially useful when the relationship has attributes such as start date, status, role, score, or interaction history. Rather than answering only "which courses does the student belong to?", we can also answer "when did the student enroll, and are they still active?".

| Representation | Does the Source Data Have Independent Identity? | Are Extra Queries Needed for Full Details? | Suitable Use Cases |
|---|---|---|---|
| Embedded object | Usually no independent identity needed for child objects | Usually no | Finalized line items in an order, shipping address at order time |
| Stored reference ID | Yes | Yes, if details of the referenced object are needed | Post author, category, publisher |
| Association collection | Both ends are independent; the relationship may also have identity | Yes, when both ends must be displayed | Student–course, member–group, user–role |

A reference in MongoDB is typically just an ID field defined by application convention. MongoDB **does not automatically enforce foreign keys or guarantee that the referenced object exists**, so the write, update, and delete paths must all be designed carefully.

## 2. From Business Requirements to Modeling Decisions

Suppose an online learning platform has the following requirements:

1. Each **student** can enroll in multiple **courses**.
2. Each **course** can have very many students, and the count keeps growing over time.
3. The **My Courses** page displays the courses a student is currently taking, sorted by enrollment timestamp.
4. The course administration page lists enrolled students with pagination.
5. Each **student–course** pair has only one active enrollment relationship; enrollment date and status are needed.
6. When a course title changes, the student's course list displays the new title; the student's progress or score still belongs to each enrollment per business rules.

The most important condition: **students and courses are two independent entities**. Both must be read, modified, and lifecycle-managed separately. The course title is shared information across many students.

~~~mermaid
flowchart LR
    S1["Student S1"] -->|"enrolled"| C1["Course C1"]
    S1 -->|"enrolled"| C2["Course C2"]
    S2["Student S2"] -->|"enrolled"| C1
    S3["Student S3"] -->|"enrolled"| C1
~~~

If we store full course details inside every student document, renaming course C1 requires updating every student enrolled in C1. If we store all students inside each course document, document C1 can grow unboundedly, making pagination and updates difficult. This is a clear signal to consider **references** and an **association collection**.

## 3. Identifying Access Patterns Before Choosing Whether to Embed

A many-to-many model must serve **both query directions**, while accounting for related write paths:

| Operation | Input | Required Output | Characteristics |
|---|---|---|---|
| View My Courses | tenantId, studentId, cursor | Enrolled courses sorted by enrolledAt | Read frequently; needs latest course title |
| View course students | tenantId, courseId, cursor | List of students and statuses | Fan-out can be very large |
| Enroll in course | tenantId, studentId, courseId | Create relationship if valid and not already present | Prevent duplicate enrollments under concurrency |
| Pause / re-enroll | studentId–courseId pair | Update status, keep history per contract | Needs clear state transition rules |
| Rename course | courseId, title | New title displayed everywhere live data is read | Avoid updating copies inside every student |
| Delete student / course | ID to delete | Handle existing relationships and related data | Needs deletion policy and race control |
| Count enrolled students | tenantId, courseId | Valid enrollment count | Can count directly or maintain a read model |

In the examples, **tenantId** represents the organization scope. Every user-facing query must be scoped to the tenant and permissions of the authenticated account. IDs are shown as strings for readability; applications may use ObjectId, UUID, or other IDs as long as the convention is consistent.

## 4. Three Options for Storing Many-to-Many Relationships

### Option A — Embedding a Course Array Inside Student

~~~javascript
{
  _id: "student-01",
  tenantId: "school-a",
  fullName: "An",
  courseIds: ["course-java", "course-nosql"]
}
~~~

Advantage: retrieving the list of course IDs for a student takes a single document read. If each student takes **very few** courses and reads are almost exclusively from the student side, this can be a simple approach.

Limitations: you still have to fetch course documents for current titles; finding all students in a course requires an array index/query path, and the array grows over time. If the relationship carries **enrolledAt**, **status**, or **score**, the embedded array becomes more complex. Concurrent updates and deduplication rules must be designed explicitly. Storing an array of IDs does not guarantee the referenced entities still exist.

### Option B — Embedding a Student Array Inside Course

~~~javascript
{
  _id: "course-nosql",
  tenantId: "school-a",
  title: "NoSQL Basics",
  studentIds: ["student-01", "student-02", "student-03"]
}
~~~

This option lets you inspect a course's student IDs from one document. However, a very popular course can have hundreds of thousands of enrollees. An unbounded array bloats document size, concentrates writes onto one hot course document, makes pagination difficult, and risks hitting MongoDB's document size limit.

Storing **arrays on both sides** also introduces consistency issues: succeeding on the student write while failing on the course write leaves two conflicting views. Dual arrays also amplify write volume and synchronization/cleanup work.

### Option C — Dedicated Association Collection

~~~text
students               enrollments                courses
---------              --------------------       ------------
student-01   <------   studentId                 course-java
student-02   <------   studentId                 course-nosql
                       courseId   ---------------->
                       enrolledAt
                       status
                       progress
~~~

Each enrollment is a document, for example:

~~~javascript
{
  _id: "enrollment-001",
  tenantId: "school-a",
  studentId: "student-01",
  courseId: "course-nosql",
  enrolledAt: ISODate("2026-11-12T10:00:00Z"),
  status: "ACTIVE",
  progressPercent: 25
}
~~~

Advantages: relationships can scale to many documents; easy to query by both **studentId** and **courseId** using dedicated indexes; relationship attributes have an explicit home; no need to mutate long arrays on entity documents.

In return, reading course titles or student details requires a join or follow-up query; writes spanning multiple collections may require transactions or a well-defined consistency model.

| Criterion | Array on Student | Array on Course | Enrollments Collection |
|---|---|---|---|
| Reading a student's course IDs | Convenient | Requires reverse lookup | Filter by studentId |
| Reading a course's student IDs | Requires reverse lookup | Convenient | Filter by courseId |
| Relationship grows very large | Array can grow too large | Array can grow too large | Each relationship is a separate document |
| Attributes on the relationship | Requires embedded sub-objects | Requires embedded sub-objects | Stored directly in the edge document |
| Pagination in both directions | Harder when array is large | Harder when array is large | Design dedicated indexes per direction |
| Pair uniqueness | Requires custom logic | Requires custom logic | Can enforce with a unique compound index |
| Updating shared course title | Still look up course | Course holds canonical title | Query/join to course |

For the example requirements, **the enrollments collection is the primary candidate** because relationships grow over time, carry state, and must be queried in both directions.

## 5. Illustrative Data Model in MongoDB

We use three collections:

~~~text
students
  _id, tenantId, fullName, status

courses
  _id, tenantId, title, status

enrollments
  _id, tenantId, studentId, courseId,
  enrolledAt, status, progressPercent
~~~

**students** and **courses** own independent entity data. **enrollments** owns relationship attributes. In this example, each student–course pair has **at most one current enrollment document**; when pausing and re-enrolling, the application updates the status per policy. If the domain requires storing multiple **enrollment attempts** for the same pair, you must change the relationship identity definition and unique index design rather than keeping a one-record-per-pair constraint.

### Sample Test Data

The following **mongosh** commands use synthetic data suitable for running in a test database:

~~~javascript
db.students.insertMany([
  { _id: "student-01", tenantId: "school-a", fullName: "An", status: "ACTIVE" },
  { _id: "student-02", tenantId: "school-a", fullName: "Binh", status: "ACTIVE" },
  { _id: "student-03", tenantId: "school-a", fullName: "Chi", status: "ACTIVE" }
]);

db.courses.insertMany([
  {
    _id: "course-java", tenantId: "school-a",
    title: "Java Basics", status: "PUBLISHED"
  },
  {
    _id: "course-nosql", tenantId: "school-a",
    title: "NoSQL Basics", status: "PUBLISHED"
  },
  {
    _id: "course-web", tenantId: "school-a",
    title: "Web Fundamentals", status: "PUBLISHED"
  }
]);

db.enrollments.insertMany([
  {
    _id: "enrollment-001", tenantId: "school-a",
    studentId: "student-01", courseId: "course-nosql",
    enrolledAt: ISODate("2026-11-12T10:00:00Z"),
    status: "ACTIVE", progressPercent: 25
  },
  {
    _id: "enrollment-002", tenantId: "school-a",
    studentId: "student-01", courseId: "course-java",
    enrolledAt: ISODate("2026-11-10T08:00:00Z"),
    status: "ACTIVE", progressPercent: 50
  },
  {
    _id: "enrollment-003", tenantId: "school-a",
    studentId: "student-02", courseId: "course-nosql",
    enrolledAt: ISODate("2026-11-11T12:00:00Z"),
    status: "ACTIVE", progressPercent: 10
  },
  {
    _id: "enrollment-004", tenantId: "school-a",
    studentId: "student-03", courseId: "course-nosql",
    enrolledAt: ISODate("2026-11-09T07:00:00Z"),
    status: "PAUSED", progressPercent: 30
  }
]);
~~~

In the sample data:

- An is taking **NoSQL Basics** and **Java Basics**.
- Binh is taking **NoSQL Basics**.
- Chi has an enrollment in the NoSQL course with status **PAUSED**, so Chi is not counted as an **ACTIVE** student when business logic asks for currently active learners.
- **NoSQL Basics** is a shared course document; the course title has its single authoritative source in the **courses** collection.

## 6. Indexing Both Query Directions and Preventing Duplicate Relationships

### Uniqueness Constraint for a Student–Course Pair

~~~javascript
db.enrollments.createIndex(
  { tenantId: 1, studentId: 1, courseId: 1 },
  { unique: true, name: "uniq_tenant_student_course" }
);
~~~

This unique index ensures **two documents cannot exist with the same `(tenantId, studentId, courseId)` tuple** within MongoDB's constraint scope, provided existing data is valid and the index matches deployment topology. If legacy data already contains duplicate pairs, creating the unique index will fail; clean up duplicates first.

A unique index prevents a classic race condition:

~~~text
Request A: checks that no enrollment exists
Request B: checks that no enrollment exists
Request A: inserts enrollment
Request B: inserts enrollment
~~~

Without a database-level constraint, both requests can succeed. With a unique index, only one write is allowed to create that pair; the other receives a duplicate key error to be handled according to business logic. Never rely solely on **find-then-insert** to prevent duplicates.

### Index for the "My Courses" Page

~~~javascript
db.enrollments.createIndex(
  {
    tenantId: 1,
    studentId: 1,
    status: 1,
    enrolledAt: -1,
    _id: -1
  },
  { name: "by_student_status_enrolled" }
);
~~~

The primary query filters **tenantId**, **studentId**, and **status** by equality, then sorts **enrolledAt DESC, _id DESC**. This index supports both the lookup and keyset pagination on the sort pair.

### Index for the Course Students Page

~~~javascript
db.enrollments.createIndex(
  {
    tenantId: 1,
    courseId: 1,
    status: 1,
    enrolledAt: -1,
    _id: -1
  },
  { name: "by_course_status_enrolled" }
);
~~~

This is the **reverse** read path: from one course to its enrollment records. The first index leads with **studentId**, so it is not automatically effective for queries that only know **courseId**.

Do not mechanically create indexes for every combination of fields. Every index consumes memory/storage and adds write overhead. Inspect execution plans with **explain("executionStats")** and real workload metrics, especially as datasets grow or when popular courses receive disproportionate enrollments.

## 7. Reading Relationships from Student to Course

First, if the UI only needs IDs and enrollment progress:

~~~javascript
db.enrollments
  .find(
    {
      tenantId: "school-a",
      studentId: "student-01",
      status: "ACTIVE"
    },
    {
      _id: 1,
      courseId: 1,
      enrolledAt: 1,
      progressPercent: 1
    }
  )
  .sort({ enrolledAt: -1, _id: -1 })
  .limit(10);
~~~

Ordered results:

| Position | courseId | enrolledAt (UTC) | progressPercent |
|---:|---|---|---:|
| 1 | course-nosql | 2026-11-12 10:00 | 25 |
| 2 | course-java | 2026-11-10 08:00 | 50 |

However, the UI also needs to display the **current course title**. Two common approaches exist:

**Approach 1 — Two-phase query.** Fetch the enrollments first, collect the **courseId** values for the current page, fetch the matching courses with **_id: { $in: [...] }**, then stitch them together by ID in the application and restore the sort order from the enrollment list. This approach typically keeps data volume bounded because it only joins records for the current page.

**Approach 2 — MongoDB aggregation with $lookup.** Join course details directly after filtering, sorting, and limiting enrollments:

~~~javascript
db.enrollments.aggregate([
  {
    $match: {
      tenantId: "school-a",
      studentId: "student-01",
      status: "ACTIVE"
    }
  },
  { $sort: { enrolledAt: -1, _id: -1 } },
  { $limit: 10 },
  {
    $lookup: {
      from: "courses",
      let: { targetCourseId: "$courseId", targetTenant: "$tenantId" },
      pipeline: [
        {
          $match: {
            $expr: {
              $and: [
                { $eq: ["$_id", "$$targetCourseId"] },
                { $eq: ["$tenantId", "$$targetTenant"] }
              ]
            }
          }
        },
        { $project: { _id: 1, title: 1, status: 1 } }
      ],
      as: "course"
    }
  },
  { $unwind: "$course" },
  {
    $project: {
      _id: 1,
      enrolledAt: 1,
      progressPercent: 1,
      courseId: 1,
      courseTitle: "$course.title",
      courseStatus: "$course.status"
    }
  }
]);
~~~

Expected output on the sample data:

| courseId | courseTitle | progressPercent |
|---|---|---:|
| course-nosql | NoSQL Basics | 25 |
| course-java | Java Basics | 50 |

**Why does `$limit` come before `$lookup`?** We want to determine the 10 enrollments to display first, and only then join courses for that page. Joining millions of enrollments before limiting can force the database to do unnecessary work.

**Why include the tenant check inside `$lookup`?** An ID stored in an enrollment must be treated as a reference scoped to its data boundary. Checking matching tenants acts as a defense-in-depth safeguard in multi-tenant applications, without replacing full API authentication and authorization.

**Why does `$unwind` matter?** If the referenced course no longer exists, **$lookup** returns an empty array; **$unwind** as written drops that enrollment from the output. This is a display choice with side effects. If you need to detect **orphan references**, keep the enrollment using **preserveNullAndEmptyArrays: true** and raise an alert rather than silently hiding data errors.

In production applications, measure documents scanned, payload sizes, and join latencies. **$lookup** does not make every many-to-many join free; dataset size, stage ordering, indexes, and query distribution still determine cost.

## 8. Reading in the Reverse Direction: From Course to Students

The admin page needs "the list of active students enrolled in the NoSQL course." First fetch the relationships:

~~~javascript
db.enrollments
  .find({
    tenantId: "school-a",
    courseId: "course-nosql",
    status: "ACTIVE"
  })
  .sort({ enrolledAt: -1, _id: -1 })
  .limit(10);
~~~

Based on the sample data, the result contains **student-01** and **student-02**; **student-03** does not appear because their status is **PAUSED**.

To include student names:

~~~javascript
db.enrollments.aggregate([
  {
    $match: {
      tenantId: "school-a",
      courseId: "course-nosql",
      status: "ACTIVE"
    }
  },
  { $sort: { enrolledAt: -1, _id: -1 } },
  { $limit: 10 },
  {
    $lookup: {
      from: "students",
      let: { targetId: "$studentId", targetTenant: "$tenantId" },
      pipeline: [
        {
          $match: {
            $expr: {
              $and: [
                { $eq: ["$_id", "$$targetId"] },
                { $eq: ["$tenantId", "$$targetTenant"] }
              ]
            }
          }
        },
        { $project: { _id: 1, fullName: 1 } }
      ],
      as: "student"
    }
  },
  { $unwind: "$student" },
  {
    $project: {
      _id: 1,
      studentId: 1,
      studentName: "$student.fullName",
      enrolledAt: 1,
      status: 1
    }
  }
]);
~~~

Result:

| studentId | studentName | enrolledAt (UTC) |
|---|---|---|
| student-01 | An | 2026-11-12 10:00 |
| student-02 | Binh | 2026-11-11 12:00 |

When relationships grow large, never load all students at once and paginate client-side. Use **limit** and a cursor on the pair **(enrolledAt, _id)** so each page size is bounded at the database. With descending sort, the next page fetches documents with **smaller `enrolledAt`** than the last item of the previous page, or equal `enrolledAt` with a **smaller `_id`**.

## 9. Referencing Shared Data: One Source of Truth, Many Consumers

Multiple students referencing **course-nosql** illustrates **shared data with independent identity**. A course's title, description, and status belong to the **courses** collection. When an admin renames it:

~~~javascript
db.courses.updateOne(
  { _id: "course-nosql", tenantId: "school-a" },
  { $set: { title: "Practical NoSQL" } }
);
~~~

Subsequent reads joining **courses** automatically pick up the new title instead of updating every enrollment. Note that if caches or read models store the course title, those copies still require synchronization/invalidation rules matching freshness requirements.

### When Should You Duplicate a Few Fields?

Sometimes the "My Courses" screen is read so heavily that joining becomes a significant cost. In that case, a small snapshot/cache field can be added:

~~~javascript
{
  _id: "enrollment-001",
  tenantId: "school-a",
  studentId: "student-01",
  courseId: "course-nosql",
  enrolledAt: ISODate("2026-11-12T10:00:00Z"),
  status: "ACTIVE",
  courseTitleCache: "Practical NoSQL"
}
~~~

However, **courseTitleCache** is derived data and requires an explicit contract:

- **The source of truth** is **courses.title**.
- What propagation delay is acceptable after a rename?
- How are rename events published, retried, and deduplicated?
- If a consumer misses an event, how does the system reconcile or rebuild the cache?
- When a course is deleted, how are derived fields and remaining relationships handled?

If business rules require **always displaying the latest title immediately after a change**, an asynchronous cache may not suffice. If brief staleness is acceptable, controlled duplication can lower read costs. **Denormalization requires explicit synchronization rules**, not just adding fields for fast queries.

### Distinguishing Derived Copies from Historical Snapshots

A paid order usually needs to preserve **product name and price at purchase time**:

~~~javascript
{
  _id: "order-101",
  items: [{
    productId: "product-42",
    nameAtPurchase: "Blue Pen",
    unitPriceAtPurchase: 10000,
    quantity: 2
  }]
}
~~~

Here **nameAtPurchase** and **unitPriceAtPurchase** are intentional historical data. If the product changes its name or price, past invoices **must not auto-update** to match the live catalog. Conversely, course titles in a student's course list are expected to show the latest title. Both contain "duplicated data," yet **their purpose and update rules are opposite**.

A crucial question when embedding is: **does this information describe the entity as it is right now, or its state at transaction time?**

## 10. Writing Relationships: Checking Existence, Authorization, and Uniqueness

A successful course enrollment typically requires several checks:

1. The student exists, belongs to the tenant, and is in a status eligible to enroll.
2. The course exists, belongs to the tenant, and is open for enrollment.
3. The caller is authorized to enroll that student.
4. No active relationship violates enrollment rules.
5. Retries or concurrent requests do not create duplicate relationships.

Example of creating a pair relationship with the unique index already in place:

~~~javascript
db.enrollments.updateOne(
  {
    tenantId: "school-a",
    studentId: "student-01",
    courseId: "course-web"
  },
  {
    $setOnInsert: {
      enrolledAt: ISODate("2026-11-14T10:00:00Z"),
      status: "ACTIVE",
      progressPercent: 0
    }
  },
  { upsert: true }
);
~~~

**$setOnInsert** writes those fields only when inserting; if the pair already exists, the command does not alter its status. This snippet **assumes the application already authenticated and validated the student and course beforehand**. Checking beforehand and then upserting can still race with deletion or state changes on those objects.

Under competing requests, the unique index remains essential to enforce uniqueness. On a duplicate key error, the application must distinguish "enrollment already exists" from other failures and return an idempotent state or conflict error per business rules.

### Atomicity Boundaries and Transactions

MongoDB guarantees that a write operation on **a single document** is atomic within that document. However, checking the student document, checking the course document, and inserting the enrollment span **multiple documents/collections**. That is not automatically one unified atomic operation.

If business rules strictly require the entire check-and-write sequence to observe a consistent state, consider **multi-document transactions**, provided the MongoDB deployment supports them and the application handles retries/conflicts. Using transactions does not fix ambiguous business rules. For instance, if another operation closes course registration concurrently, you must explicitly specify which condition blocks enrollment and how updating the course coordinates with writing the enrollment.

A practical design typically combines:

- **Unique index** for the pair-uniqueness invariant.
- **Conditional update** to transition state only from allowed states.
- **Transactions** when multi-document consistency is truly required, alongside conflict, retry, and failure handling.
- **Idempotency keys** or operation IDs for operations that may be retried over the network, especially when external systems like payments are involved.
- **Reconciliation** to detect broken references or missed asynchronous updates.

Do not wrap every read in a transaction solely because the model is many-to-many. Transaction scope and cost should follow business invariants.

## 11. Relationship States and History

An enrollment can transition between states:

~~~mermaid
flowchart LR
    A["ACTIVE"] -->|"pause"| B["PAUSED"]
    B -->|"resume"| A
    A -->|"complete"| C["COMPLETED"]
    A -->|"cancel"| D["CANCELLED"]
    B -->|"cancel"| D
~~~

This diagram is merely an **illustrative business rule**. Not every system allows transitioning from COMPLETED back to ACTIVE, or lets a CANCELLED enrollment re-enroll on the same document. Finalize state transition rules with the domain before defining enums and indexes.

A conditional update:

~~~javascript
db.enrollments.updateOne(
  {
    tenantId: "school-a",
    studentId: "student-01",
    courseId: "course-nosql",
    status: "ACTIVE"
  },
  {
    $set: {
      status: "PAUSED",
      pausedAt: ISODate("2026-11-14T12:00:00Z")
    }
  }
);
~~~

The filter **status: "ACTIVE"** ensures only an ACTIVE record transitions to PAUSED via this command. The application should check **matchedCount/modifiedCount** to verify the operation actually affected the intended target and state.

If **each enrollment attempt** must be stored as a separate session, a unique index on **(tenantId, studentId, courseId)** no longer fits historical records. A revised design might use a separate **attemptId** or a history collection, paired with an appropriate constraint enforcing "at most one ACTIVE enrollment per pair." Do not delete history or create duplicate enrollments without defining which record is current.

## 12. Deleting Referenced Entities: Avoiding Orphan Relationships

Suppose **course-nosql** is deleted from **courses**, yet enrollments still store **courseId: "course-nosql"**. This is an **orphan reference**: the reference remains while the target object is gone.

In a document database, choose an explicit policy:

| Policy | Meaning | Example |
|---|---|---|
| **Restrict** | Disallow deletion while active relationships exist | Do not delete a course that still has enrolled students |
| **Cascade** | Delete or cancel dependent relationships | Delete temporary session data tied to a deleted account |
| **Soft delete / archive** | Keep the entity in a retired state, hidden from normal views | Course is no longer offered, yet learning history must be kept |
| **Detach** | Remove the reference while keeping valid independent data | Remove a tag from product lists |
| **Snapshot** | Retain historical description independent of live entity | Store course title at certificate issuance time |

There is no single default policy that fits every relationship. For example, students who completed a course may need long-term certificates and progress records; deleting all enrollments when retiring a course from the catalog could destroy business history.

If you choose cascading deletion, the workflow typically needs to:

1. Mark the course as **DELETING** or block new enrollments.
2. Identify all affected enrollments and processing scope.
3. Delete/cancel via batches or transactions suited to volume and consistency needs.
4. Clean up caches, search indexes, read models, and derived data.
5. Confirm deletion complete only once mandatory steps are recorded, accounting for retry failures.

With millions of enrollments, a single transaction covering all records is usually impractical. Idempotent batch jobs, progress tracking, and write-blocking mechanisms may be needed. When personal data erasure is required, also define scope across backups/archives and secondary copies per applicable policy.

**References do not provide automatic integrity protection.** If a client inserts an enrollment directly with a nonexistent **studentId**, MongoDB will not reject it by default as a relational foreign key would. Reference checks and reconciliation are the application design's responsibility.

## 13. Multi-Tenancy and ID Correctness

In a multi-tenant application, the same short code such as **course-java** may appear in two organizations. There are two ways to structure IDs:

- **Globally unique `_id`**: every course has a distinct ID; **tenantId** remains required for authorization and access partitioning.
- **Tenant-scoped IDs**: requires a tenant-scoped key, such as a composite ID, and matching unique indexes. You cannot use duplicate **_id** values in the same MongoDB collection when `_id` is the default primary key.

Either way, never trust **courseId** from a request blindly. Scope queries by tenant and authenticated identity, and forbid linking a tenant A student's enrollment to a tenant B course.

A unique index on **tenantId, studentId, courseId** enforces uniqueness of the relationship within a tenant, but **does not prove** that the two referenced IDs actually belong to that same tenant. That check remains the responsibility of the write path and consistency layer.

When sharding in MongoDB, shard key selection affects load distribution, data placement, and where unique indexes can be enforced. Unique index rules on sharded collections depend on shard key configuration; verify your physical design before relying on an index as a cluster-wide uniqueness guarantee.

## 14. Performance Observations: Relationships Can Amplify Fan-Out

Suppose a system has **100,000 students**, each taking an average of **8 courses**, and a single course can have **50,000 students**. Using an enrollments collection, the relationship document count is roughly:

\[
100\,000 \times 8 = 800\,000\ \text{enrollments}
\]

This is an illustrative estimate when each relationship is one document. Large relationship sets remain manageable with proper partitioning and indexing, yet certain queries easily become bottlenecks:

- Reading all students of a course **without pagination** produces massive payloads.
- Issuing separate queries to fetch the course title for each enrollment causes **N+1 queries**.
- A popular course concentrates read/write traffic onto the same index keys or shard.
- Maintaining **studentCount** by incrementing a single central counter causes contention and drift on retries without idempotency rules.
- Joining multiple collections in an aggregation pipeline can consume significant memory, CPU, and I/O.

In MongoDB, inspect the execution plan of the enrollment read path:

~~~javascript
db.enrollments
  .find({
    tenantId: "school-a",
    courseId: "course-nosql",
    status: "ACTIVE"
  })
  .sort({ enrolledAt: -1, _id: -1 })
  .limit(10)
  .explain("executionStats");
~~~

Useful signals:

| Signal | Question |
|---|---|
| **winningPlan**, **IXSCAN**, **COLLSCAN**, **SORT** | Is the query using an index or scanning the collection? Is there an expensive in-memory sort stage? |
| **totalKeysExamined** | How many index keys are scanned for one page of results? |
| **totalDocsExamined** | How many actual documents must be fetched? |
| **nReturned** | Does it return the right row count and filter matches? |
| **API p95/p99 latency** | What latency do users experience under realistic load? |
| **DB commands per request** | Is an N+1 pattern happening from resolving each reference separately? |
| **Size/load distribution per key** | Is one course or tenant becoming a hotspot? |

An explain output on a tiny test dataset is insufficient to conclude production readiness. Test with cardinalities, key distributions, concurrent updates, field counts, and status ratios resembling production workloads.

## 15. When Should You Build a Read Model from Relationships?

Sometimes a dashboard frequently needs "active student count per course." You can count directly:

~~~javascript
db.enrollments.countDocuments({
  tenantId: "school-a",
  courseId: "course-nosql",
  status: "ACTIVE"
});
~~~

On the sample data, the result is **2**. At large scale and high read volume, the application might maintain a counter field like **activeEnrollmentCount** on **courses** or in a separate statistics collection.

This is a **read model** or denormalized data. It speeds up reads, but you must manage:

- Increment only when an enrollment truly transitions from non-ACTIVE to ACTIVE.
- Decrement only when it truly leaves ACTIVE.
- Retries of the same event must not double-increment or double-decrement.
- Out-of-order event processing must not leave counts permanently wrong.
- Periodic reconciliation against **enrollments** as the source of truth.
- If users demand immediate strict consistency, asynchronous updates may fall short.

Do not add a counter to courses without handling state-transition rules. Under thousands of concurrent enrollments, a single counter can also become a hot document; a sharded read model or batched aggregation may fit better if slight lag is acceptable.

## 16. Common Pitfalls When Handling Shared Data

| Pitfall | Consequence | Sound Mindset |
|---|---|---|
| Embedding full course inside every student | Renaming a course requires updating massive numbers of copies | Keep source of truth in `courses`; students/enrollments reference IDs |
| Embedding all students inside a course | Unbounded document growth and painful pagination | Use an association collection for high-cardinality relationships |
| Storing ID arrays on both sides without sync rules | One side sees the enrollment while the other does not | Designate a primary source of truth and clear derivation rules |
| Only checking existence before inserting | Two concurrent requests can create duplicate records | Unique index, conditional writes, and race handling |
| Creating references and assuming foreign keys exist | Dangling IDs pointing to missing documents | Write-side checks, deletion policies, and orphan reconciliation |
| Running `$lookup` before limiting the result set | Joining far too many records | Filter, sort, and limit by access pattern before joining when semantics allow |
| Deleting a course without handling enrollments | Orphan relationships and broken UI views | Choose restrict, soft delete, cascade, or snapshot per business rules |
| Treating course title as immutable history on every screen | Mixing live data with historical snapshots | Distinguish "current value" vs. "value at event time" |
| Indexing only by `studentId` | Reverse queries by `courseId` trigger huge scans | Design dedicated indexes for both major query directions |
| Caching shared data without defining freshness | Stale or inconsistent names displayed | Define synchronization contracts, invalidation, and lag monitoring |

## 17. A Repeatable Decision Process

~~~mermaid
flowchart TD
    A["Is data used across multiple documents?"] --> B{"Does it have independent identity?"}
    B -->|"No; belongs to one aggregate"| C["Consider embedding first"]
    B -->|"Yes"| D["Separate main entity and store reference"]
    D --> E{"Does the relationship have many items or attributes?"}
    E -->|"Few, bounded, read one-way"| F["ID array may work"]
    E -->|"Many, long-term growth, or queried both ways"| G["Association collection"]
    F --> H["Define indexes and update paths"]
    G --> H
    H --> I["Define uniqueness, authorization, transactions, and deletion"]
    I --> J["Measure queries, joins, fan-out, and consistency"]
    J -->|"Falls short"| K["Evaluate controlled read models / denormalization"]
~~~

Applying this flow requires understanding the exact semantics of the relationship. For an **authorId** field on an article, the author is a shared entity and a reference usually fits. For an **orderItems** list on an invoice, line items describe the transaction and are read with the order, so embedding usually fits. For **students–courses**, relationships grow independently, carry state, and are read in both directions, making an association collection the clear candidate.

Before finalizing a model, answer:

1. **What is the source of truth?** When a course title changes, which data source governs what is displayed?
2. **Does the relationship have its own attributes?** If so, where are they stored?
3. **Is the relationship set bounded?** If not, avoid relying on unboundedly growing arrays.
4. **Which two-way queries matter?** Are matching indexes and pagination designed?
5. **How are duplicate enrollments and concurrent writes prevented?**
6. **When one side is deleted, what policy governs the other side?**
7. **If derived data is used, what staleness and reconciliation apply?**
8. **What checks prove the design works?** ID sets, ordering, live titles, status filtering, uniqueness, and query latency.

## 18. Practice Exercises

**Exercise 1 — Shared Data.** A library has books and authors. One author can write many books; one book can have multiple authors with a display order and role (lead author, co-author). Propose the core documents, association collection, indexes, and a query to list a book's authors in display order.

**Exercise 2 — Relationship Growth.** A product belongs to multiple categories, while one category can contain millions of products. Compare embedding a **productIds** array in category, embedding a **categoryIds** array in product, and using a **product_categories** collection for two read paths: "categories of a product" and "first 20 products in a category."

**Exercise 3 — Uniqueness.** Two requests submit an enrollment for the same course at the exact same time. Explain why **findOne followed by insertOne** is insufficient; show the unique index and how the application handles duplicate key errors to avoid creating two enrollments.

**Exercise 4 — Deleting Data.** An admin wants to delete a course with 50,000 enrollments, including issued certificates. List the business questions to settle before choosing restrict, soft delete, or cascade, and explain how to detect orphan references.

**Exercise 5 — Live Titles vs. Historical Snapshots.** A course is renamed from "NoSQL Basics" to "Practical NoSQL." The "My Courses" page must show the new title, while already-issued certificates must preserve the title at the issuance date. Identify which field is a reference, which is a snapshot, and the corresponding update rules.

**Exercise 6 — Practical Queries.** Using the MongoDB dataset in this lesson, write queries to return:

- All **ACTIVE** courses for An sorted by most recent enrollment.
- The list of **ACTIVE** students in the NoSQL course.
- The count of **ACTIVE** students in the NoSQL course.
- Any enrollment considered an orphan because **courseId** does not exist in `courses` for the same tenant.

For each query, explain **which fields are filtered, which index fits, how referenced data is fetched, and what output is expected**.

In the document model, **referencing is not an absolute "opposite" of embedding**. The two techniques routinely work together: embed small data within the same aggregate, reference shared entities, and use association documents when many-to-many relationships carry independent lifecycles or attributes. Any final decision must be validated against real queries, write consistency, and behavior when data changes or is deleted.
