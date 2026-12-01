# Choosing Between Embedding, Referencing, or Storing Relationship Edges by Model

In NoSQL, related data does not necessarily have to be organized into tables and foreign keys like in relational databases. A relationship can be represented by **an embedded object inside a document**, **a reference ID pointing to another entity**, **an association document containing two IDs**, **an edge in a graph database**, or **materialized adjacency lists** for fast reads in key–value/wide-column stores.

These options can produce identical UI views while differing vastly in performance, consistency, update mechanics, growth scaling, and deletion rules. For example, "student A is enrolled in course C" can be an ID in an array on A, a separate enrollment document, or an **ENROLLED_IN** edge. Which approach fits depends on whether the application needs to query **by student**, **by course**, **traverse multi-hop relationships**, or **mutate the state of the relationship itself**.

The goal of this lesson is to choose a relationship representation based on **data shape**, **access patterns**, **business invariants**, and **the capabilities of each NoSQL system**. Primary examples use MongoDB for the document model, Neo4j/Cypher for graphs, and key–value/wide-column models to illustrate when relationships must be stored along access paths. The syntax and guarantees of one product do not automatically carry over to another.

## 1. Distinguishing "Entity", "Child Value", and "Relationship"

Suppose we have an online learning platform:

- A **course** has display settings and a list of learning objectives.
- An **instructor** has a separate profile and can teach many courses.
- A **student** can enroll in many courses, and each course can have many students.
- Each **enrollment** has an enrollment date, status, and progress.
- One student can **follow** another student; the product may suggest acquaintances via connection hops.

These concepts are not all of the same kind:

| Data | Independent Identity? | Lifecycle / Updates | Suggested Representation |
|---|---|---|---|
| Display settings of a course | Usually no need to separate into an entity | Usually read and edited with the course | Embed in the course |
| Instructor | Has its own ID and profile | Shared across many courses; updated independently | Reference `instructorId` |
| Student–course enrollment | Can be its own business entity | Has status, progress, history | Association document or edge with properties |
| Follow relationship between two users | The relationship itself is the data to traverse | Add/remove link; may traverse multiple hops | Graph edge or adjacency model |
| Course name at certificate issuance time | Historical value, not current state | Must not auto-change when course name changes | Snapshot embedded in certificate |

**Embedding** fits when child data belongs to the same business unit and does not need an independent lifecycle. **Referencing** fits when objects are shared or have independent identities. **Relationship edges** are especially useful when the relationship carries its own attributes, link volume is large, or the application needs graph traversals.

Do not turn every nested JSON object into an independent entity; nor should you embed every related entity just to eliminate a single query.

## 2. Three Fundamental Approaches

### 2.1. Embedding

Embedding places child data inside the parent entity's document/value:

~~~javascript
{
  _id: "course-nosql",
  tenantId: "school-a",
  title: "NoSQL Fundamentals",
  settings: {
    visibility: "PUBLIC",
    language: "vi",
    allowComments: true
  },
  learningObjectives: [
    "Understand data models",
    "Design queries based on access needs"
  ]
}
~~~

**settings** and **learningObjectives** here are treated as values belonging to the course. When opening the detail page, the application reads them in a single document. If an administrator changes **allowComments**, a field in the same document can be updated.

Embedding typically provides:

- A simple read path to fetch the full aggregate.
- Fewer joins/additional queries.
- An opportunity to update multiple fields within an appropriate atomic boundary, such as a single MongoDB document.
- Child data whose lifecycle is bound to the parent document.

However, embedding can cause difficulties if arrays grow unboundedly, child objects need independent queries, multiple writers contend on the same document, or child data is widely shared across many entities.

### 2.2. Referencing

Instead of copying the entire instructor profile into every course, the course stores an ID:

~~~javascript
// courses
{
  _id: "course-nosql",
  tenantId: "school-a",
  title: "NoSQL Fundamentals",
  instructorId: "instructor-07"
}

// instructors
{
  _id: "instructor-07",
  tenantId: "school-a",
  displayName: "Instructor An",
  bio: "Teaches database systems"
}
~~~

The instructor profile is managed in **instructors**. When changing the display name, the application updates a single profile instead of modifying every course taught by that instructor.

In return, the course detail page needs a way to fetch the instructor profile: a second query, a batch query using **$in**, a **$lookup**, or a cache with a defined freshness contract. **Referencing by ID does not automatically create a foreign key constraint** in MongoDB: the application must validate IDs, permissions, and tenant boundaries, and handle instructor deletions.

### 2.3. Storing the Relationship Itself as Data (Edge / Association)

For a many-to-many relationship between students and courses:

~~~javascript
// enrollments
{
  _id: "enrollment-101",
  tenantId: "school-a",
  studentId: "student-01",
  courseId: "course-nosql",
  enrolledAt: ISODate("2026-11-14T09:00:00Z"),
  status: "ACTIVE",
  progressPercent: 35
}
~~~

This document does more than state that two objects are linked; it holds **attributes of the relationship**. Enrollment date, status, and progress belong to **the course participation instance**, not solely to the student profile or the course definition.

In a graph database, the same meaning can be represented by an edge:

~~~text
(:Student {id: "student-01"})
       |
       | [:ENROLLED_IN {
       |      enrolledAt: ...,
       |      status: "ACTIVE",
       |      progressPercent: 35
       |  }]
       v
(:Course {id: "course-nosql"})
~~~

An **association document** and a **graph edge** can both model a relationship, yet they do not share the same default API, traversal capabilities, or performance characteristics. A MongoDB collection holding **studentId, courseId** does not automatically turn into a graph with multi-hop traversal optimization like a native graph engine.

## 3. Deciding Based on Read Paths and Write Paths

Before choosing a model, list the questions the product actually needs to answer:

| Access Pattern | Input | Output | Storage Impact |
|---|---|---|---|
| Course details | `courseId` | Title, settings, objectives | Embed small, stable child values |
| Display current instructor name | `courseId` | Instructor profile | Reference to `instructor` |
| List courses of a student | `tenantId`, `studentId` | Enrolled courses, status, enrolled date | Index by `studentId` on relationship |
| List students of a course | `tenantId`, `courseId` | Current enrollments | Reverse index by `courseId` |
| Add an enrollment | `studentId`, `courseId` | No duplicates, store `enrolledAt` | Unique key/index or conditional write |
| Complete a course | `studentId`, `courseId` | Update relationship progress/status | Edge/association with properties |
| Friend-of-a-friend suggestions | `userId`, max 2–3 hops | Users reachable via follow/friend | Graph traversal or precomputed read model |
| Issue certificate | `enrollmentId` | Course name at issuance time | Historical snapshot, not auto-updated with catalog |

A **frequent read pattern** is a reason to co-locate data or create an appropriate access path. A **write invariant** is a reason to pick an atomic/conditional update boundary. When the two requirements conflict, you may need to separate the primary source and add a read model, rather than trying to satisfy every operation with one document.

## 4. Cardinality and Relationship Growth

**Cardinality** answers: how many other objects can each object link to?

~~~mermaid
flowchart LR
    A["Student"] -->|"many-to-many"| B["Course"]
    C["Course"] -->|"one-to-one or one-to-many by business rules"| D["Settings"]
    E["Instructor"] -->|"one-to-many"| F["Courses taught by instructor"]
~~~

Three cases must be distinguished:

**One-to-one (1:1):** small configuration data that only makes sense while the course exists usually suits embedding. However, if the two parts have different authorization, lifecycles, or update rates, separating documents can also make sense.

**One-to-many (1:N):** can be embedded if N is **small and bounded**. If N grows over time—such as comments, messages, or event logs—using a separate collection with indexing and pagination is usually safer.

**Many-to-many (N:M):** such as students–courses. An ID array on each side can work if the relationship is tiny, rarely changes, and is read in only one direction; however, when both sides grow large, relationship attributes are needed, and bidirectional queries are required, an **association collection / edge** is usually advantageous.

For example, with **100,000 students**, each taking an average of **8 courses**, the number of relationships is roughly:

\[
100\,000 \times 8 = 800\,000\ \text{enrollments}
\]

If a popular course has **50,000 students**, embedding all 50,000 enrollments into the course document causes the document to grow continuously and concentrates writes onto a single point. In MongoDB, there is also the **16 MiB** BSON document limit, though a design can become unsuitable long before hitting that limit.

An association collection lets each relationship be its own document, paginated independently in both directions. In a graph database, the number of edges connected to a node (**degree**) can grow large; traversals must be designed to avoid unbounded fan-out rather than assuming a graph handles nodes with millions of edges well in every query.

## 5. MongoDB Example: Embedding Child Data, Referencing Entities, Separating Relationships

### 5.1. Core Collections

~~~javascript
db.students.insertMany([
  {
    _id: "student-01",
    tenantId: "school-a",
    displayName: "Bình"
  },
  {
    _id: "student-02",
    tenantId: "school-a",
    displayName: "Chi"
  }
]);

db.instructors.insertOne({
  _id: "instructor-07",
  tenantId: "school-a",
  displayName: "Instructor An",
  bio: "Teaches database systems"
});

db.courses.insertMany([
  {
    _id: "course-nosql",
    tenantId: "school-a",
    title: "NoSQL Fundamentals",
    instructorId: "instructor-07",
    settings: { visibility: "PUBLIC", allowComments: true },
    learningObjectives: [
      "Understand data models",
      "Design queries based on access needs"
    ]
  },
  {
    _id: "course-java",
    tenantId: "school-a",
    title: "Java Fundamentals",
    instructorId: "instructor-07",
    settings: { visibility: "PUBLIC", allowComments: true },
    learningObjectives: ["Master syntax", "Write basic programs"]
  }
]);
~~~

The same instructor can be referenced by two courses. The **settings** and **learningObjectives** fields are embedded under the assumption that they are small, bounded, and mainly read alongside the course. If the product later allows millions of lessons/assets per course, you should not automatically embed all lessons/assets in the same document.

### 5.2. Association Collection With Relationship Attributes

~~~javascript
db.enrollments.insertMany([
  {
    _id: "enrollment-101",
    tenantId: "school-a",
    studentId: "student-01",
    courseId: "course-nosql",
    enrolledAt: ISODate("2026-11-14T09:00:00Z"),
    status: "ACTIVE",
    progressPercent: 35
  },
  {
    _id: "enrollment-102",
    tenantId: "school-a",
    studentId: "student-01",
    courseId: "course-java",
    enrolledAt: ISODate("2026-11-12T08:00:00Z"),
    status: "ACTIVE",
    progressPercent: 60
  },
  {
    _id: "enrollment-103",
    tenantId: "school-a",
    studentId: "student-02",
    courseId: "course-nosql",
    enrolledAt: ISODate("2026-11-13T10:00:00Z"),
    status: "PAUSED",
    progressPercent: 10
  }
]);
~~~

The sample data represents the relationships:

~~~text
student-01 -- enrollment-101 (ACTIVE, 35%) --> course-nosql
student-01 -- enrollment-102 (ACTIVE, 60%) --> course-java
student-02 -- enrollment-103 (PAUSED, 10%) --> course-nosql
~~~

Only **student-01** has an **ACTIVE** enrollment in the NoSQL course; **student-02** has a relationship that is currently paused. Defining "currently enrolled" therefore cannot just check whether **courseId** appears in an ID array.

## 6. Choosing Indexes for Relationships in Both Directions

Assuming a student–course pair has only **one enrollment record** (whose status can change), create a unique index:

~~~javascript
db.enrollments.createIndex(
  { tenantId: 1, studentId: 1, courseId: 1 },
  { unique: true, name: "uniq_tenant_student_course" }
);
~~~

This index protects uniqueness of the key tuple, even when two enrollment requests arrive simultaneously. If the application needs to store **multiple historical enrollments** for one pair, this constraint is no longer suitable; you need to define an **attemptId** or a separate history structure and choose an appropriate enforcement mechanism for "at most one ACTIVE enrollment".

Read path from student to courses:

~~~javascript
db.enrollments.createIndex(
  {
    tenantId: 1,
    studentId: 1,
    status: 1,
    enrolledAt: -1,
    _id: -1
  },
  { name: "by_student_status_time" }
);
~~~

Reverse read path from course to students:

~~~javascript
db.enrollments.createIndex(
  {
    tenantId: 1,
    courseId: 1,
    status: 1,
    enrolledAt: -1,
    _id: -1
  },
  { name: "by_course_status_time" }
);
~~~

The two indexes reflect **two different questions**. An index starting with **studentId** does not automatically optimize queries filtering only by **courseId**. Conversely, each additional index takes storage space and write overhead; keep only indexes justified by actual workloads.

### Reading the Course List of a Student

~~~javascript
db.enrollments.find(
  {
    tenantId: "school-a",
    studentId: "student-01",
    status: "ACTIVE"
  },
  { _id: 1, courseId: 1, enrolledAt: 1, progressPercent: 1 }
)
.sort({ enrolledAt: -1, _id: -1 })
.limit(20);
~~~

Based on the sample data, the results are **course-nosql** (35%) followed by **course-java** (60%).

### Reading Active Students in a Course

~~~javascript
db.enrollments.find(
  {
    tenantId: "school-a",
    courseId: "course-nosql",
    status: "ACTIVE"
  },
  { _id: 1, studentId: 1, enrolledAt: 1 }
)
.sort({ enrolledAt: -1, _id: -1 })
.limit(20);
~~~

Only **student-01** is returned because **student-02**'s enrollment is **PAUSED**.

When the relationship set is large, **paginating over the association collection** is better than loading an array of thousands of IDs to the client and slicing. Use the pair **(enrolledAt, _id)** as a stable sort key and design a cursor aligned with the sort direction; avoid deep offsets when data is large and constantly changing.

## 7. Fetching Referenced Object Details: $lookup or Two-Phase Reads

The enrollment read path only returns **courseId**, whereas the UI needs the **current title** of the course. There are two approaches:

**Two-phase read:** fetch a page of enrollments; collect the `courseId` set; query `courses` with **_id: { $in: [...] }** scoped to the tenant; merge in enrollment order on the application side. This avoids issuing one course query per row (**N+1 queries**).

**Aggregation $lookup:** join courses directly in the query after bounding the relationship set:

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
  { $limit: 20 },
  {
    $lookup: {
      from: "courses",
      let: {
        courseRef: "$courseId",
        tenantRef: "$tenantId"
      },
      pipeline: [
        {
          $match: {
            $expr: {
              $and: [
                { $eq: ["$_id", "$$courseRef"] },
                { $eq: ["$tenantId", "$$tenantRef"] }
              ]
            }
          }
        },
        { $project: { _id: 1, title: 1, instructorId: 1 } }
      ],
      as: "course"
    }
  },
  { $unwind: "$course" },
  {
    $project: {
      _id: 0,
      courseId: 1,
      courseTitle: "$course.title",
      enrolledAt: 1,
      progressPercent: 1
    }
  }
]);
~~~

Expected output:

| courseId | courseTitle | progressPercent |
|---|---|---:|
| course-nosql | NoSQL Fundamentals | 35 |
| course-java | Java Fundamentals | 60 |

**$lookup does not create a foreign key.** If an enrollment points to a deleted course, **course** will be an empty array. **$unwind** in the example drops that item from the results; when orphaned data needs to be detected, retain unmatched links—for example with **preserveNullAndEmptyArrays: true**—and run reconciliation.

Tenant filtering and authorization must be applied at both the relationship end and the target record. A seemingly valid **courseId** string does not prove the user is authorized to access that course.

## 8. When a Relationship Has Its Own Lifecycle

A relationship does not necessarily exist forever in a binary "present or absent" state. An enrollment can pass through multiple states:

~~~mermaid
flowchart LR
    A["ACTIVE"] -->|"pause"| B["PAUSED"]
    B -->|"resume"| A
    A -->|"complete"| C["COMPLETED"]
    A -->|"cancel"| D["CANCELLED"]
    B -->|"cancel"| D
~~~

Storing **status** on the association document allows changing state without modifying the entire student or course document. MongoDB example:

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

The **status: "ACTIVE"** condition enforces that transitions only occur from permitted states. The application must inspect **matchedCount/modifiedCount**, handle retries, and define whether resuming from PAUSED is allowed.

If a student can re-enroll multiple times and each attempt's history must be retained, the relationship is actually **a sequence of enrollment attempts**, not just one ID pair. In that case, model **attemptId**, timestamps, and a separate "one active attempt" constraint.

**A relationship with its own attributes** is a strong signal for storing a separate record/edge, though not an absolute rule. A tiny one-to-many relationship with simple attributes can still be embedded if it is tightly bound to the parent entity's lifecycle.

## 9. Storing Edges in a Graph Database: When Traversal Is the Primary Requirement

A graph database directly represents **nodes** and **relationships/edges**. Example with Neo4j/Cypher:

~~~cypher
MERGE (s:Student {tenantId: 'school-a', id: 'student-01'})
ON CREATE SET s.displayName = 'Bình'

MERGE (c:Course {tenantId: 'school-a', id: 'course-nosql'})
ON CREATE SET c.title = 'NoSQL Fundamentals'

MERGE (s)-[r:ENROLLED_IN]->(c)
ON CREATE SET
  r.enrolledAt = datetime('2026-11-14T09:00:00Z'),
  r.status = 'ACTIVE',
  r.progressPercent = 35;
~~~

**ENROLLED_IN** is the relationship type and **status/progressPercent** are edge properties. Cypher focuses on relationship patterns:

~~~cypher
MATCH (s:Student {tenantId: 'school-a', id: 'student-01'})
      -[r:ENROLLED_IN {status: 'ACTIVE'}]->
      (c:Course {tenantId: 'school-a'})
RETURN c.id AS courseId,
       c.title AS courseTitle,
       r.progressPercent AS progress
ORDER BY r.enrolledAt DESC
LIMIT 20;
~~~

The strength of the graph model stands out when users need to traverse from a node across multiple edges, such as "friends of people I follow", "courses popular among peers in the same group", "shortest connection path", or "entities impacted across 3 relationship hops".

~~~text
(student-01)
     |
     | FOLLOWS
     v
(student-02)
     |
     | FOLLOWS
     v
(student-03)
~~~

With a query finding users reachable within at most two hops:

~~~cypher
MATCH (me:Student {tenantId: 'school-a', id: 'student-01'})
      -[:FOLLOWS*1..2]->
      (candidate:Student {tenantId: 'school-a'})
WHERE candidate <> me
RETURN DISTINCT candidate.id AS studentId
LIMIT 50;
~~~

This is a traversal example, not a rule that every application with N:M relationships must use a graph database. If you only need **"list courses of a student"** and **"list students of a course"**, an indexed association collection is usually sufficient.

### Graph Edges Do Not Exempt You From Business Constraints

- **MERGE** describes matching or creating a pattern; do not assume concurrent write races are automatically prevented without proper constraints/locking.
- Relationships can carry properties, yet **having a status property on an edge** does not automatically guarantee state-machine validity.
- A high-degree node combined with deep traversal can cause massive fan-out; you still must bound depth, filter conditions, and result counts.
- Multi-tenant relationships require checking tenant isolation on **both nodes**, not just the starting node.
- When deleting nodes/edges, define rules for historical data and derived copies outside the graph.

**Choose a graph database because traversing links is a core operation**, not merely because a diagram has many arrows.

## 10. When Is an Array of IDs Enough?

Not every relationship needs its own collection. For example, a course has **at most 5 moderators**, changes rarely, and only needs moderator IDs when opening the management page:

~~~javascript
{
  _id: "course-nosql",
  tenantId: "school-a",
  moderatorIds: ["user-11", "user-12"]
}
~~~

MongoDB supports set-style array updates:

~~~javascript
db.courses.updateOne(
  { _id: "course-nosql", tenantId: "school-a" },
  { $addToSet: { moderatorIds: "user-13" } }
);
~~~

**$addToSet** avoids adding the same ID again if it already exists in the array. However, it **does not** check whether `user-13` exists, belongs to the same tenant, holds moderator privileges, or whether total moderators stay within 5. Enforcing a cap under concurrent writes requires conditional update expressions or a different model.

An ID array is convenient when:

- Cardinality is **small and practically bounded**.
- The relationship lacks extensive attributes of its own.
- Reads happen primarily from one side.
- Individual links do not need pagination.
- The relationship lifecycle is tightly coupled to the owning document.

Conversely, if a course has hundreds of thousands of students, a **studentIds[]** array inside the course document grows continuously, is hard to paginate, and funnels writes into one document. An association collection makes more sense.

## 11. Avoid Storing Two Directions as Two Independent Sources of Truth

Another idea is to store ID arrays on **both sides**:

~~~javascript
// student-01
{ courseIds: ["course-nosql"] }

// course-nosql
{ studentIds: ["student-01"] }
~~~

To enroll a student, the application must write two documents. If writing **student.courseIds** succeeds while updating **course.studentIds** fails, the two queries return inconsistent results.

~~~mermaid
flowchart TD
    A["Enroll student-01 in course-nosql"] --> B["Write student.courseIds"]
    B --> C{"Did writing course.studentIds succeed?"}
    C -->|Yes| D["Both directions match"]
    C -->|No| E["Bidirectional data drift"]
    E --> F["Retry/reconcile or redesign relationship source"]
~~~

Multi-document transactions can be used where MongoDB supports them, but at scale updating two unbounded arrays remains disadvantageous. Usually it is better to choose **a single primary source for the relationship**, such as **enrollments**, and then:

- Query directly by `studentId` via an index.
- Query directly by `courseId` via an index.
- Or build a read model if pre-sorted/pre-counted data is truly needed for performance, accepting explicit sync rules.

**Duplicating data is not necessarily wrong.** The problem is ambiguity over **which copy is the primary source**, when replicas refresh, and how partial failures are handled.

## 12. Key–Value Comparison: Adjacency Sets and Multi-Key Consistency

In Redis, a simple many-to-many relationship can be stored as Sets:

~~~redis
SADD student:student-01:courses course-nosql course-java
SADD course:course-nosql:students student-01 student-02

SMEMBERS student:student-01:courses
SISMEMBER course:course-nosql:students student-01
~~~

Advantage: checking membership or fetching ID lists by key is convenient. However, the system now has **two separate sets** representing one relationship. If both act as primary sources, consistency becomes complex. When one direction updates and the other fails, data drifts.

On single-node Redis, transactions/scripts exist for certain multi-key operations. In Redis Cluster, multi-key operations depend on whether keys share the same hash slot and on command restrictions. Do not assume two separate **SADD** commands form a cluster-wide transaction.

When a relationship carries **enrolledAt**, **status**, and **progressPercent**, Sets holding only IDs are no longer enough. Options include:

1. Store a **Hash/JSON** per relationship, treating Sets strictly as derived indexes.
2. Use a document or graph database as the primary source and sync Redis Sets as a cache/index.
3. Choose another key–value engine with suitable conditional write support.

**A Set containing an ID list is an adjacency list**, not equivalent to an edge with its own properties and lifecycle.

## 13. Wide-Column Comparison: One Table per Query Direction

In Cassandra, data is typically organized by **partition key** and **clustering columns** to serve known read paths.

If "active courses by student" is frequently queried, create a table:

~~~sql
-- Assumes keyspace training is configured for the environment.
CREATE TABLE training.enrollments_by_student (
  tenant_id text,
  student_id text,
  course_id text,
  enrolled_at timestamp,
  status text,
  progress_percent int,
  PRIMARY KEY ((tenant_id, student_id), course_id)
);
~~~

Query:

~~~sql
SELECT course_id, enrolled_at, status, progress_percent
FROM training.enrollments_by_student
WHERE tenant_id = 'school-a'
  AND student_id = 'student-01';
~~~

If you need "all ACTIVE students of a course", the student-keyed table cannot locate partitions from `courseId`. A second table can serve the reverse direction:

~~~sql
CREATE TABLE training.enrollments_by_course (
  tenant_id text,
  course_id text,
  student_id text,
  enrolled_at timestamp,
  status text,
  progress_percent int,
  PRIMARY KEY ((tenant_id, course_id), student_id)
);
~~~

However, **enrollments_by_student** and **enrollments_by_course** are two projections of the same relationship. You must establish primary-source rules, write/sync workflows, retries, idempotency, and reconciliation—especially when enrollment status changes.

In both illustrated tables, clustering is by **course_id** or **student_id**, not **enrolled_at**. Thus they **do not automatically optimize** "20 newest enrollments" by date; chronological ordering requires designing appropriate clustering columns or query tables. This is a hallmark of wide-column thinking: **primary key shape determines read paths**, not just table names.

A partition containing huge numbers of relationships can also grow large or hot. If a course has millions of students, evaluate bucketing/sharding, the number of partitions queried, and pagination mechanics. **Placing rows in the same partition does not automatically give them transaction semantics like a single MongoDB document.**

## 14. DynamoDB Comparison: Single Item, Multiple Items, and Adjacency Patterns

DynamoDB can store an item representing an enrollment:

~~~text
PK                 = STUDENT#student-01
SK                 = COURSE#course-nosql
tenantId           = school-a
status             = ACTIVE
progressPercent    = 35
enrolledAt         = 2026-11-14T09:00:00Z
~~~

This model suits **Querying** a student's courses by partition key. To query in reverse—"students of a course"—the system needs a **secondary index** or derived items/tables serving the reverse direction. Having a `courseId` attribute in the item does not automatically allow efficient Queries by `courseId`.

DynamoDB provides **conditional writes** and **transactions** across items within supported limits; when materializing both directions via multiple items, decide between synchronous vs. asynchronous updates, transaction limits, and retry handling. Copying a relationship into multiple items **does not make those items update together automatically**.

A sound design explicitly specifies:

- Which item is the **relationship source**.
- Which fields form the **partition key / sort key**.
- Which GSI/LSI or read model serves the reverse direction.
- Which invariants must be protected with conditional writes.
- Acceptable update lag between source and indexes/replicas.

These decisions differ from Neo4j traversals, even though both represent entities and relationships.

## 15. Reference, Snapshot, and Cache Are Three Different Kinds of "Data Duplication"

When a document stores information about another entity, define **the semantics of the copy**.

### Reference to Current Information

An enrollment stores **courseId**, and the UI reads **courses.title** at view time. If the course name changes, the new name appears.

### Point-in-Time Transaction Snapshot

A certificate must record **courseTitleAtIssue**:

~~~javascript
{
  _id: "certificate-91",
  tenantId: "school-a",
  studentId: "student-01",
  courseId: "course-nosql",
  courseTitleAtIssue: "NoSQL Fundamentals",
  issuedAt: ISODate("2026-11-14T13:00:00Z")
}
~~~

If the course is later renamed to **Applied NoSQL**, previously issued certificates must keep the old title under historical business rules. This copy **is not a cache to refresh**.

### Cache / Read Model for Read Paths

An enrollment may carry **courseTitleCache** to reduce joins on high-traffic screens:

~~~javascript
{
  _id: "enrollment-101",
  courseId: "course-nosql",
  courseTitleCache: "NoSQL Fundamentals",
  courseTitleVersion: 3
}
~~~

If this is a **cache of the current title**, lock down sync latency, versioning, invalidation, out-of-order/duplicate update handling, and the source to rebuild from. You cannot claim "always show the new title immediately" while relying on an asynchronous cache without mechanisms that meet that guarantee.

| Storage Choice | When Source Changes | Meaning |
|---|---|---|
| Reference | Subsequent reads hit primary source per consistency contract | Want current data |
| Historical snapshot | **Does not auto-update** | Preserve truth at time of occurrence |
| Cache / read model | Updated per defined sync rules | Optimize read performance |

All three options can share IDs and overlapping fields, yet **their management is completely different**.

## 16. Reading and Writing Together Is Not Enough: Know Data Ownership

Suppose the course page always displays the instructor. That does not mean embedding the entire instructor in every course, because an instructor profile:

- Has an independent identity.
- Is shared by many courses.
- Has different authorization, update, and potential deletion rules from courses.
- May also be searched by name or expertise.

If the full instructor is embedded in 500 courses, changing a name or bio requires updating 500 copies. Missing one copy creates inconsistent pages. Referencing resolves ownership; a cache or read model can optimize reads if demand is later measured.

An opposite example: **shipping address at checkout** should be snapshotted inside the order, even though the customer has a shared default address. Changing the default address after purchase must not silently alter the delivery address of past orders.

**Who owns the data, and whether it describes "current state" or "history",** is just as important as query count.

## 17. Business Invariants Define Relationship Protection Boundaries

A relationship may have invariants such as:

1. No two active enrollments exist for the same **(tenantId, studentId, courseId)** per business rules.
2. Only students and courses in the same tenant may be linked.
3. No enrollment into a **CLOSED** course.
4. **progressPercent** stays within **0–100**.
5. Status transitions must follow the state machine.

Different conditions require different mechanisms:

| Condition | Candidate Mechanism |
|---|---|
| No duplicate key tuple | Unique index/constraint or conditional create |
| Valid status/progress values | Write-time validation and state rules |
| Same tenant on both ends | Reliable checks coordinated with entity creation/deletion |
| No linking to a closed course | Conditional workflow/transaction or lifecycle state guarding races |
| No re-applying the same request | Idempotency key/record and retry handling |

MongoDB example:

~~~javascript
db.enrollments.updateOne(
  {
    tenantId: "school-a",
    studentId: "student-01",
    courseId: "course-nosql"
  },
  {
    $setOnInsert: {
      enrolledAt: ISODate("2026-11-14T09:00:00Z"),
      status: "ACTIVE",
      progressPercent: 0
    }
  },
  { upsert: true }
);
~~~

**$setOnInsert** does not modify an existing enrollment. A unique index on the key tuple remains a critical safeguard against concurrent requests. However, this command **assumes** permission, tenant, and course-status checks are enforced by an appropriate workflow. Checking "course is OPEN" prior to an upsert can race with a course-closing job; if a strict invariant forbids writing in that case, coordinate operations using an appropriate consistency mechanism.

**Do not infer relationship integrity solely from a graph or document model.** Having an edge or an ID only reflects storage shape, not who is allowed to link to whom.

## 18. Deleting Entities and Handling Orphaned Relationships

If a course is deleted while enrollments still retain **courseId**, relationships can become **orphaned**. Deleting a linked node/record must follow a policy:

| Policy | Meaning | Appropriate Example |
|---|---|---|
| **Restrict** | Forbid deletion while required links remain | Do not delete a course with active students |
| **Cascade** | Delete/cancel dependent links | Remove temporary participation cache no longer valid |
| **Soft delete / archive** | Mark entity closed, retain links needed for history | Finished course with issued certificates |
| **Detach** | Remove edge/link, keep entities on both ends | Remove a tag from a post |
| **Snapshot** | Preserve an independent historical record | Certificate needs course title at issue date |

For a course with many students, **immediate cascade deletion of all enrollments** can destroy progress and certificates. Before deleting, answer: which data carries retention obligations, which data is deleted on request, and how will historical read paths change?

A safe deletion workflow might look like:

~~~mermaid
flowchart TD
    A["Course deletion request"] --> B["Check permissions and policy"]
    B --> C["Mark DELETING / block new relationships"]
    C --> D["Clean up or transition edges/enrollments"]
    D --> E["Clean up read models, caches, search indexes"]
    E --> F["Reconcile relationship counts and replicas"]
    F --> G["Finalize per retention policy"]
~~~

For relationships with millions of records, processing may require batching and checkpoints rather than one massive transaction. If personal data deletion is required, account for derived data, archives, and backups within policy scope; deleting a single document/node does not prove every copy has been handled.

Graph databases have dedicated node/relationship deletion mechanisms—for instance, Neo4j supports **DETACH DELETE** to delete a node along with its attached relationships. Being able to execute a command **does not** mean it aligns with business policy; determine historical data and deletion obligations before using it.

## 19. Authorization and Tenant Isolation Across Relationships

In a multi-tenant system, relationships usually must be scoped to an organization:

~~~text
Student:
  tenantId = school-a
  id = student-01

Course:
  tenantId = school-b
  id = course-secret

Enrollment:
  studentId = student-01
  courseId = course-secret
~~~

If the application only checks that both IDs exist, it can accidentally link data across two tenants. A unique index on **(tenantId, studentId, courseId)** protects tuple uniqueness, **not that both endpoints belong to that tenant**.

You must:

- Derive the actor's identity and tenant from a trusted authentication context.
- Verify the target entity belongs to the same tenant or an authorized cross-tenant sharing policy.
- When reading via joins/traversals, enforce authorization constraints on **both the starting point and traversed nodes/records**.
- Reject arbitrary IDs from another tenant passed in to modify or create relationships.
- Consider the sensitivity of edge metadata (who follows whom, who joined which group).

An edge itself can **reveal sensitive information** even when nodes at both ends are public. Therefore, access control applies not only to node/document properties but also to **the existence of the relationship**.

## 20. Performance: Fewer Joins Are Not Always Cheaper, Graphs Are Not Always Faster

Options should be evaluated by **the work the system must perform**:

| Metric | Connection to the Model |
|---|---|
| Queries per request | N+1 when reading references individually; joins/batch reads can reduce this |
| Bytes transferred | Embedding large objects can bloat responses |
| Document / partition size | Unbounded link arrays make reads/writes harder |
| Number of index entries | Bidirectional indexes increase storage and write cost |
| Graph traversal fan-out | High-degree nodes create huge traversal paths |
| Write contention | Many updates hitting one document/key/node/edge |
| Sync lag | Read models may lag behind primary source |
| Delete / reconciliation cost | Relationships spread across stores are harder to clean up |
| p95/p99 latency | Measure on realistic load, not just sample data |

### Scenario A: Course Detail Page

If `settings` is small, embedding enables a single read. But if tens of thousands of lessons are embedded inside the course, every detail page needing just 5 fields can incur high read overhead and data size even with projections.

### Scenario B: Course Student List

A course has 100,000 enrollments, and the UI only wants 20 students per page. An association collection indexed by **courseId** with cursor pagination makes more sense than a giant **studentIds[]** array inside the course document.

### Scenario C: Three-Hop Friend Suggestions

A graph database expresses traversals naturally. Yet if each user has 10,000 follow edges, an unbounded three-hop traversal can expand to a massive candidate set. You need exclusion filters, depth bounds, hub avoidance, or precomputed recommendation read models before serving the UI.

### Scenario D: A Widely Replicated Field

Caching the course title across 100,000 enrollments can cut read-time joins, but renaming a course and syncing 100,000 copies is costly and prone to partial failures. Weigh rename frequency, read volume, required freshness, and update cost.

Do not conclude one model is better based solely on query count. **Write, synchronization, and data-lifecycle costs** are part of total cost of ownership.

## 21. Recognizing Three Types of "Edges" in NoSQL Design

The term **edge** is sometimes used for several related but distinct techniques:

1. **Native graph edge:** a relationship in a graph database with direction/type/properties accessed via a traversal API. E.g., Neo4j **(Student)-[:ENROLLED_IN]->(Course)**.
2. **Association document/item:** a record containing **studentId, courseId, status, enrolledAt**, queried via index/primary key. E.g., MongoDB **enrollments** or a DynamoDB item.
3. **Adjacency list:** storing the set of neighbor IDs at an ID, e.g., Redis Set **student:X:courses** or a Cassandra table keyed by **student_id**.

| Criterion | Graph Edge | Association Document | Adjacency List |
|---|---|---|---|
| Carries relationship attributes | Usually supported | Yes | May need auxiliary records |
| Direct bidirectional reads | Depends on query pattern and indexes | Needs bidirectional indexes | May need two lists/tables |
| Multi-hop traversal | Core capability of graph engine | Usually manual app/pipeline joins or loops | Usually multiple app read round-trips |
| Unique relationship constraint | Needs custom constraint/design | Unique index / conditional write | Needs key-protection rules |
| Duplicate data handling | Less need for manual adjacency copies in graph API | Joins or read models possible | Easy two-way storage, requires sync |
| Hub traversal cost | Fan-out still must be managed | Joins/filters can be costly | Many IDs/read paths |

The choice does not depend on terminology. Observe **which specific queries are well supported, which invariants the database enforces, and what price you pay as relationships grow**.

## 22. Step-by-Step Model Selection Process

~~~mermaid
flowchart TD
    A["Identify relational data"] --> B{"Do child objects have independent identity/lifecycle?"}
    B -->|"No"| C{"Small, bounded, usually read/written with parent?"}
    C -->|"Yes"| D["Prefer considering embedding"]
    C -->|"No"| E["Split into separate record/collection"]
    B -->|"Yes"| F["Reference primary source"]
    F --> G{"Many-to-many or carries own attributes?"}
    G -->|"Yes"| H["Association record or graph edge"]
    G -->|"No"| I["ID reference or bounded ID array"]
    H --> J{"Is multi-hop traversal the primary query?"}
    J -->|"Yes"| K["Evaluate graph model/engine"]
    J -->|"No"| L["Evaluate association + indexes/read models"]
    D --> M["Review growth, concurrent writes, deletion"]
    E --> M
    I --> M
    K --> M
    L --> M
    M --> N["Measure latency, fan-out, consistency"]
~~~

Complement this flowchart with business questions:

**Step 1 — List access patterns.** Read from A to B or B to A? Fetch by ID, paginate lists, filter by status, or traverse multiple hops?

**Step 2 — Identify the source of truth.** Where is the instructor profile managed? Where does enrollment status live? Which copies are strictly caches?

**Step 3 — Determine cardinality.** At most how many edges can one node have? Do links grow unboundedly over time? Are there hub nodes?

**Step 4 — Define relationship attributes and lifecycle.** Does the relationship have a start date, role, progress, weight, or multiple state transitions?

**Step 5 — Define invariants and concurrency.** Are duplicate pairs, cross-tenant links, or links to closed entities forbidden? Does the database enforce protections at the right scope?

**Step 6 — Choose the storage model.** Embedding, reference, association, graph edge, or adjacency list; techniques can be combined.

**Step 7 — Design concrete read/write paths.** Keys, indexes, traversal depth, pagination, CAS/transactions, and retries.

**Step 8 — Design updates and deletions.** Snapshot or cache? When an object is deleted, use restrict, cascade, soft delete, or detach?

**Step 9 — Measure with representative data.** p95/p99 relationship counts, fan-out, query latency, contention, read-model sync lag, and operational cost.

## 23. Common Mistakes

| Mistake | Consequence | Correct Approach |
|---|---|---|
| "Read on the same page, so embed everything" | Duplicates shared entities; arrays grow unboundedly | Evaluate identity, lifecycle, and bounds |
| "Having a reference ID creates a foreign key" | Orphaned references and cross-tenant links | Validate on write/delete, run reconciliation |
| "Many-to-many only needs arrays on both sides" | Two sources of truth drift on partial write failures | Choose a primary association/source and bidirectional indexes |
| "Graph is always better than document for N:M" | Higher system cost even for simple one-hop queries | Choose graph when traversal truly matters |
| "Store edges without relationship attributes" | Loses enrollment date, status, progress | Determine whether data belongs on edge or node |
| "MERGE/upsert replaces all constraints" | Concurrent updates, auth, and state checks still have gaps | Use unique/conditional writes/transactions and auth |
| "An ID array small today stays small forever" | Document/key becomes a hotspot at scale | Estimate p95/p99 and growth |
| "Storing both directions always improves performance" | Increases write, sync, and repair costs | Only add read models when measurably beneficial |
| "Snapshots must update when source changes" | Certificates/invoices lose history | Separate historical truth from cache |
| "Deleting a node finishes cleanup" | Links, caches, archives retain stale data | Scoped deletion workflow and policy |
| "LIMIT 20 makes traversal cheap" | May still traverse a massive candidate set | Bound fan-out/depth and measure actual work |
| "One index solves every query direction" | Reverse queries may perform large scans | Design indexes/partitions per access pattern |

## 24. Practice Exercises

### Exercise 1 — Choose Embedding or Referencing

An e-commerce system has **product**, **productDescription**, **manufacturer**, and **reviews**. Short descriptions are read with the product, a manufacturer has many products and its profile is edited separately, and reviews can grow into the millions. Classify which data suits embedding versus referencing/separate collections. Specify growth boundaries and pagination paths.

### Exercise 2 — Many-to-Many With Attributes

A user joins many groups, and a group has many users. The relationship stores **joinedAt**, **role**, and **status**. Propose a **memberships** collection, unique index, two read indexes by user/group, and rules for when a member leaves and rejoins a group.

### Exercise 3 — Reverse Reads

MongoDB currently stores **courseIds[]** in `student`, but a new admin page needs the 50 newest ACTIVE students of a course. Explain the limits of the old model, and propose an association collection with suitable indexes/sort/cursor.

### Exercise 4 — Graph Traversal

A social network product frequently asks for "friends of friends within up to three hops", while rarely needing a full profile list by ID. Compare storing native edges in a graph database against storing adjacency Sets in Redis. What should be measured for users with tens of thousands of connections?

### Exercise 5 — Current Names and Historical Snapshots

An instructor changes their display name and a course changes its title, yet issued certificates must preserve the title at issuance time. Identify the primary source, references, and snapshots. If the current name is cached in `enrollment`, what sync rules are needed?

### Exercise 6 — Orphaned Relationships

A course has 50,000 students and the system wants to delete the course. Compare **restrict**, **cascade**, **soft delete**, and **snapshot**. Explain how to block new enrollments during cleanup and how to detect records still pointing to a nonexistent course.

### Exercise 7 — Adding Links Under Concurrency

Two requests simultaneously enroll the same student in the same course. Why is **findOne then insertOne** insufficient? Write an appropriate MongoDB unique index and describe how to handle duplicate-key errors. Explain why tenant and course status must still be checked.

### Exercise 8 — Bidirectional Storage in Key–Value

A system uses Redis Sets **student:X:courses** and **course:Y:students**. Enrolling succeeds in the first Set but fails in the second. Propose a source of truth, retry/idempotency, and a reconciliation job. If using Redis Cluster, what condition must you check before attempting multi-key atomic operations?

### Exercise 9 — Wide-Column

Design Cassandra access tables for "list of courses of a student" and "list of students of a course" with pagination by enrollment timestamp. Choose partition/clustering columns for each direction, and explain wide-partition risks and data duplication across the two tables.

### Exercise 10 — Data-Driven Decision Making

A team proposes migrating all N:M relationships to a graph database. Make a list of metrics to measure: typical traversal hop counts, degree distribution, p95/p99 fan-out, relationship update rate, constraints, operational cost, read latency, and deletion requirements. From there, identify when an association collection remains sufficient.

## 25. Conclusion and How to Apply

To choose between **embedding, referencing, or storing relationship edges**, do not start with "which database is the most modern?"—start with **who owns the data, how it is read/written, and what business meaning the relationship carries**:

- **Embed** small, bounded data that shares a lifecycle and is commonly read/written with the parent entity.
- **Reference** entities with independent identities, shared across contexts, and with a clear primary update source.
- **Store associations/edges** when relationships are many-to-many, carry their own state/attributes, require bidirectional queries, or require link traversal.
- **Consider native graphs** if multi-hop traversal is a central feature, rather than defaulting to a graph for every N:M relationship.
- **Denormalize deliberately** when critical access patterns require read models, while specifying source of truth, freshness, retries, and reconciliation.

Every option should be tested through the same reasoning chain: **business requirements → cardinality and lifecycle → read/write paths → consistency boundaries → indexes/keys/traversal → updates and deletions → validating metrics**. That way, relationships in your NoSQL model match real-world operations, not just diagrams.
