# Conceptual, Logical, and Physical Models in the Design Process

> **Chapter:** Database Architecture  
> **Module:** DATABASE_FUNDAMENTALS

When building an online learning platform, a manager might state: "Students enroll in courses, each course has many lessons, and the system tracks each student's progress." This requirement is immediately clear from a business perspective, yet it does not specify which tables the data will consist of, what keys to use, how data is stored on disk, or which indexes are needed.

If you jump straight into creating tables or optimizing queries before clarifying the business domain, it is easy to design incorrect relationships, omit constraints, and end up refactoring the system once real data arrives. Therefore, database design typically progresses through **three modeling levels: conceptual, logical, and physical**. They build on one another sequentially while also allowing iterative refinement when new requirements emerge.

This lesson belongs to the **DATABASE_FUNDAMENTALS** module and provides the foundation for studying database management systems (DBMS), relational and non-relational models, tables, keys, integrity constraints, normalization, SQL, transactions, concurrent access, indexing, and principles for selecting, connecting, and operating data systems.

## Learning Objectives

After this lesson, you can:

1. Distinguish the **purpose**, **scope**, and **deliverables** of conceptual, logical, and physical models.
2. Translate a business description into **entities, attributes, relationships, and constraints** at the conceptual level.
3. Derive a **logical schema** from a conceptual model, including tables, primary keys, foreign keys, data types, and integrity rules.
4. Identify physical-level choices such as **indexes, storage organization, partitioning**, and how to measure their effectiveness.
5. Explain why design is iterative, requires testing with realistic data, and must account for transactions, concurrency, and operations.
6. Avoid confusing the three **data design levels** with the levels of the **DBMS architectural framework**.

## 1. Three Modeling Levels Answer Three Different Questions

| Modeling Level | Core Question | Key Participants | Typical Deliverables |
|---|---|---|---|
| **Conceptual** | What objects exist in the domain, how do they relate, and what must remain true? | Domain experts, analysts, data architects | Glossary, business rules, high-level Entity–Relationship (ER) diagram |
| **Logical** | How should those objects be represented as data structures and constraints? | Data designers, developers, DBAs | Relational/document/graph schema; tables, columns, keys, references, validity rules |
| **Physical** | How should data and access paths be implemented in a specific DBMS to meet workload and operational needs? | DBAs, data engineers, operations engineers | Indexes, storage organization, partitioning, configuration, and performance verification plans |

This process can be visualized as follows:

```mermaid
flowchart TD
    R["Business requirements and access patterns"] --> C["Conceptual model: entities, relationships, rules"]
    C --> L["Logical model: structures, keys, constraints"]
    L --> P["Physical design: indexes, storage, partitioning"]
    P --> V["Testing: business correctness, performance, operations"]
    V --> A{"Meets requirements?"}
    A -->|Yes| D["Deploy and monitor"]
    A -->|No| R
```

The arrows show the **order of reasoning**, not a strict requirement that the three areas of work remain completely isolated. For example, when a progress query is slow, the team may adjust a physical index; when realizing a student can re-enroll in the same course multiple times, they must revisit business confirmation and update the conceptual model before adjusting logical and physical designs.

### Model, Schema, and Instance Data

- **Data model:** a system of concepts for representing data—entities, relationships, constraints, or tables, documents, graphs depending on the approach.
- **Schema:** the specific design of data at a given level—for example, an `enrollments` table with columns `student_id`, `course_id`, and `status`.
- **Instance:** the actual values stored at a point in time—student `HV01` enrolled in course `KH10` on 10/12/2026.
- **DBMS:** the software that implements and manages the database, such as PostgreSQL, MySQL, or MongoDB.

Adding an enrollment row typically changes the **instance**. Adding a column to a table changes the **logical schema**. Adding an index typically changes storage organization or access paths at the **physical level**. Distinguishing these cases helps identify impact and select appropriate tests.

## 2. Running Example: Course Enrollment

Suppose the platform needs these core capabilities:

- Students can browse a catalog of courses and enroll in multiple courses.
- A course can have many students and consists of multiple ordered lessons.
- Upon enrollment, the system records the timestamp, status, and the student's completion percentage in the course.
- In the **current business version being designed**, each student has only **one enrollment record per course**; there is no re-enrollment feature keeping multiple historical attempts yet.
- Valid progress ranges from **0% to 100%**.
- A student cannot enroll in a nonexistent course or use a nonexistent student ID.
- The "My Courses" screen must quickly list active courses ordered by most recent enrollment.

These points describe both **objects and rules** as well as an important **access pattern**. We will apply them across all three levels.

## 3. Conceptual Model: Understanding the Domain Before Choosing Structures

At the **conceptual** level, the focus is on what users and the system are talking about. We do not yet need to pick PostgreSQL or MongoDB, nor decide on B-tree indexes or `VARCHAR(100)` column types.

### 3.1. Identifying Business Entities and Attributes

| Entity | Meaning | Typical Business Attributes |
|---|---|---|
| **Student** | Person participating in learning | Student code, full name |
| **Course** | Curriculum available for enrollment | Course code, title |
| **Lesson** | A content unit belonging to a course | Lesson code, title, position in course |
| **Enrollment** | Event/state of a student taking a course | Student, course, enrollment date, status, progress |

**Enrollment** should be modeled as an associative entity because the relationship "student takes course" has its own attributes: **enrollment date, status, and progress**. These attributes describe neither the student alone nor the course alone.

### 3.2. Identifying Relationships and Cardinalities

```mermaid
erDiagram
    STUDENT ||--o{ ENROLLMENT : "has enrollment"
    COURSE ||--o{ ENROLLMENT : "is enrolled in"
    COURSE ||--o{ LESSON : "contains lessons"

    STUDENT {
        string student_code "Student code"
        string full_name "Full name"
    }
    COURSE {
        string course_code "Course code"
        string title "Title"
    }
    ENROLLMENT {
        datetime enrolled_at "Enrollment timestamp"
        string status "Status"
        decimal progress_percent "Progress 0-100"
    }
    LESSON {
        string lesson_code "Lesson code"
        string title "Title"
        integer position "Position"
    }
```

How to read the diagram:

- A **student** can have **0 or many enrollments**; each enrollment belongs to **exactly 1 student**.
- A **course** can have **0 or many enrollments**; each enrollment belongs to **exactly 1 course**.
- A **course** can have **0 or many lessons** in this illustrative model; each lesson belongs to **exactly 1 course**.
- Student and course have a **many-to-many** relationship, represented through **Enrollment**.

The `||` symbol at a relationship end means one mandatory object; `o{` indicates zero or many related objects.

### 3.3. Documenting Constraints in Business Language

An ER diagram cannot express every rule. Assumptions must be explicitly written down:

1. **Identity:** each student has a stable code; each course has a stable code. Two students may share the same full name.
2. **Uniqueness:** each student–course pair has at most one enrollment record in this version.
3. **Valid references:** an enrollment must belong to an existing student and an existing course.
4. **Progress:** completion percentage lies between 0% and 100%, inclusive.
5. **Lesson ordering:** within a course, no two lessons occupy the same position.
6. **Status:** only defined statuses are allowed, e.g., `ACTIVE`, `COMPLETED`, `CANCELLED`.

One question to verify with the business owner is: **can a student re-enroll in an already completed course?** If the answer is "yes, and history of each attempt must be kept," the uniqueness rule above is no longer suitable. This illustrates that a conceptual model is not merely a neat diagram—it uncovers missing business decisions.

### Outcome of the Conceptual Step

We now have a **shared vocabulary**, a list of entities and relationships, and verifiable rules. However, we have not yet decided whether the application will store data in relational tables, JSON documents, or another model. That decision belongs to the logical level.

## 4. Logical Model: Turning Business Concepts into Data Structures

The **logical model** translates business concepts into structures representable by a chosen data model family. In this example, we choose the **relational model** because we need clear relationships between students, courses, and enrollments, along with foreign keys, uniqueness constraints, and join queries.

This choice is for illustration, not a rule that every online learning platform must use a relational DBMS.

### 4.1. Mapping Entities and Relationships to Tables

| Conceptual Object | Logical Structure | Identifiers and Links |
|---|---|---|
| Student | `students` | Primary key `student_id` |
| Course | `courses` | Primary key `course_id` |
| Lesson | `lessons` | Primary key `lesson_id`; foreign key `course_id` |
| Enrollment | `enrollments` | Primary key `enrollment_id`; foreign keys `student_id` and `course_id`; unique pair `(student_id, course_id)` |

We could choose the composite primary key `(student_id, course_id)` for `enrollments`. Here we use a dedicated `enrollment_id` to illustrate a **surrogate key**, while keeping `UNIQUE(student_id, course_id)` to enforce the business rule. A surrogate key **does not automatically replace** a business uniqueness constraint.

### 4.2. Proposed Relational Schema

```text
students(
  student_id PK,
  student_code UNIQUE,
  full_name
)

courses(
  course_id PK,
  course_code UNIQUE,
  title
)

lessons(
  lesson_id PK,
  course_id FK -> courses.course_id,
  position,
  title,
  UNIQUE(course_id, position)
)

enrollments(
  enrollment_id PK,
  student_id FK -> students.student_id,
  course_id FK -> courses.course_id,
  enrolled_at,
  status,
  progress_percent,
  UNIQUE(student_id, course_id)
)
```

At the logical level, these relationships and constraints matter more than which disk pages the DBMS places records on. We also need to agree on deletion rules for students or courses: reject deletion when enrollments exist, cascade delete, or store an inactive status? This example chooses **no automatic cascading delete** to prevent accidental loss of enrollment data.

### 4.3. Illustrative SQL DDL

The following snippet uses **PostgreSQL** as an example implementation of the logical schema; exact syntax and features may differ in other DBMSs.

```sql
CREATE TABLE students (
    student_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_code VARCHAR(20) NOT NULL UNIQUE,
    full_name    VARCHAR(150) NOT NULL
);

CREATE TABLE courses (
    course_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_code VARCHAR(20) NOT NULL UNIQUE,
    title       VARCHAR(200) NOT NULL
);

CREATE TABLE lessons (
    lesson_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    position  INTEGER NOT NULL CHECK (position > 0),
    title     VARCHAR(200) NOT NULL,
    CONSTRAINT uq_lesson_position UNIQUE (course_id, position)
);

CREATE TABLE enrollments (
    enrollment_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id       BIGINT NOT NULL REFERENCES students(student_id),
    course_id        BIGINT NOT NULL REFERENCES courses(course_id),
    enrolled_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status           VARCHAR(20) NOT NULL DEFAULT 'ACTIVE'
                     CHECK (status IN ('ACTIVE', 'COMPLETED', 'CANCELLED')),
    progress_percent NUMERIC(5,2) NOT NULL DEFAULT 0
                     CHECK (progress_percent BETWEEN 0 AND 100),
    CONSTRAINT uq_student_course UNIQUE (student_id, course_id)
);
```

Explanation of choices:

- `PRIMARY KEY` distinguishes each record; the example uses an auto-generated `BIGINT` as an internal identifier.
- `UNIQUE` on `student_code` and `course_code` prevents duplicate business codes; if codes are allowed to change, a change management process is needed.
- `FOREIGN KEY` represents relationships and helps prevent references to nonexistent records.
- `NOT NULL` requires values for mandatory columns.
- `CHECK` restricts status, lesson position, and progress to the agreed rules.
- `UNIQUE(student_id, course_id)` enforces "one enrollment per student–course pair."
- `TIMESTAMPTZ` is PostgreSQL's timezone-aware timestamp type; the application should standardize how time zones are displayed.

The syntax targets a specific DBMS because executable DDL requires concrete data types and syntax. **The logical–physical boundary is not absolute:** choosing `VARCHAR` or `BIGINT` in DDL also has storage implications, but the purpose of the schema above is to illustrate relationships, fields, and validity conditions. We will examine access and storage details in the physical step.

### 4.4. Why Not Put All Data into One Table?

A flat design like the following looks convenient for viewing reports:

| student_code | student_name | course_code | course_title | progress |
|---|---|---|---|---:|
| HV01 | An | KH10 | SQL cơ bản | 40 |
| HV01 | An | KH20 | Cơ sở dữ liệu | 20 |
| HV02 | Bình | KH10 | SQL cơ bản | 100 |

However, student names and course titles are **repeated** per enrollment. If course `KH10` is renamed and only some rows are updated, reports will show multiple titles for the same course. Similar issues include **insertion, update, and deletion anomalies**.

Splitting `students`, `courses`, and `enrollments` is a step toward **normalization**: student and course information live in their dedicated tables, while enrollments hold the relationship and participation attributes. Normalization is not a goal of "the more tables, the better"; it should be guided by **data dependencies**, business rules, and query needs.

### 4.5. Verifying the Logic with Queries

The "My Courses" feature must display active courses for a student. For example, for `student_id = 42`:

```sql
SELECT
    c.course_code,
    c.title,
    e.progress_percent,
    e.enrolled_at
FROM enrollments AS e
JOIN courses AS c ON c.course_id = e.course_id
WHERE e.student_id = 42
  AND e.status = 'ACTIVE'
ORDER BY e.enrolled_at DESC;
```

This query verifies that the logical model can **answer the business question**. Only then should we evaluate speed when `enrollments` grows to millions of rows. If the query returns correct data but takes several seconds, physical design adjustments may be needed. If the query cannot distinguish "first attempt" from "second attempt" when the business requires it, the problem lies in the logical model and business assumptions—no index can fix that.

### 4.6. What If a Non-Relational Model Is Chosen?

The logical level does not have to become tables. In a document DBMS, a course and its lesson list could be represented as nested documents:

```json
{
  "course_code": "KH10",
  "title": "SQL cơ bản",
  "lessons": [
    { "position": 1, "title": "Khái niệm cơ sở dữ liệu" },
    { "position": 2, "title": "Bảng và khóa" }
  ]
}
```

This representation can be advantageous when course content is usually **read together** and the lesson list is reasonably sized. However, if a single lesson is reused across multiple courses and edited independently, embedding all content can cause duplication. Enrollments, which grow with student count and are updated concurrently, are usually better modeled separately rather than embedded inside a course document.

Choosing a logical model depends on **access patterns**, update behavior, constraints, scale, and DBMS capabilities. The same conceptual model can be mapped to different logical models as long as business requirements are satisfied.

## 5. Physical Model: Organizing Storage and Access for a Real System

**Physical design** selects how to execute the logical model on a specific DBMS and infrastructure. The focus includes **query speed**, **write cost**, **storage capacity**, **concurrency**, **availability**, and **operability**.

Common physical decisions:

| Decision | Example | Why It Matters |
|---|---|---|
| **Indexes** | Index on `student_id`, `status`, `enrolled_at` | Enables faster filtering and sorting for matching queries |
| **Data organization** | Record layout, storage pages, compression if supported by the DBMS | Affects I/O, storage space, and access time |
| **Partitioning** | Partitioning event data by month when genuinely needed | Aids management of large datasets and can narrow scan ranges |
| **Statistics and query plans** | `EXPLAIN`, `EXPLAIN ANALYZE` | Checks which access path the DBMS actually selects |
| **Configuration and resources** | Memory, connections, storage devices, maintenance windows | Impacts latency, concurrent load, and cost |
| **Backup/recovery** | Backup policies, restore drills, recovery objectives | Keeps data recoverable after failures |

### 5.1. Designing Indexes for Actual Queries

The earlier query frequently filters by `student_id` and `status`, then sorts by `enrolled_at` descending. On PostgreSQL, we can **test** a B-tree index:

```sql
CREATE INDEX idx_enrollments_student_status_date
ON enrollments (student_id, status, enrolled_at DESC);
```

Column order is chosen to match equality filters on `student_id` and `status` and sort order by timestamp. If many queries filter only by `student_id`, the index implicitly created by `UNIQUE(student_id, course_id)` may already provide partial support. Therefore, inspect **existing indexes** to avoid creating redundant ones.

To view the estimated execution plan:

```sql
EXPLAIN
SELECT
    c.course_code,
    c.title,
    e.progress_percent,
    e.enrolled_at
FROM enrollments AS e
JOIN courses AS c ON c.course_id = e.course_id
WHERE e.student_id = 42
  AND e.status = 'ACTIVE'
ORDER BY e.enrolled_at DESC;
```

`EXPLAIN` does not execute the read query in this example; it shows the plan PostgreSQL expects to use. `EXPLAIN ANALYZE` **actually executes the query** to measure real timings, so its cost must be weighed—especially for write queries or production load. Having an index does not guarantee the optimizer will always choose it.

**Trade-off:** indexes consume disk space and must be maintained on inserts, updates, and deletes. Adding an index can speed up one query while slowing down writes. Final decisions should be based on measurements with production-like data and workload.

### 5.2. Should Enrollment Data Be Partitioned?

Suppose a new system has only a few thousand enrollments. Partitioning upfront may add complexity without solving a real bottleneck. When learning event records grow into hundreds of millions of rows, event data may need partitioning by **event time**, since reports and retention policies typically operate on time ranges.

However, "large table" does not automatically mean "must partition":

- Queries should filter on the partition key; otherwise the DBMS may have to inspect many partitions.
- Primary keys, unique constraints, and foreign keys may face restrictions or different implementation behavior depending on the DBMS and partitioning strategy.
- Partitioning affects backup plans, old-data purging, writes, and testing.

If migrating from a regular table to a partitioned table, plan data migration and minimize application impact; the approach depends on the DBMS product. Partitioning is a **physical/deployment structure** decision, though in some DBMSs it can entail **logical** changes due to constraint limitations. The three levels help classify concerns, without exempting cross-level impact checks.

### 5.3. Performance Is More Than Read Speed

In a course enrollment system, two students may enroll simultaneously; one student may also submit two near-simultaneous requests from two devices. You need a coordinated combination:

- **Logical constraint:** `UNIQUE(student_id, course_id)` explicitly forbids duplicate enrollment pairs.
- **Transactions:** related updates must have a clear success or failure boundary, avoiding partial states.
- **Concurrency handling:** the application must handle competing requests, such as one request receiving a unique-constraint violation error.
- **Physical design:** indexes and configuration affect write performance and contention under higher load.

A fast `SELECT` statement does not mean the whole system handles real load well; you must measure writes, mixed workloads, lock wait times, tail latency (e.g., p95/p99), and failure recovery.

## 6. Distinguishing the Three Design Levels from the DBMS Three-Schema Architecture

These two classifications are often confused because both mention "conceptual" and "physical."

**The three *design* levels** in this lesson:

- **Conceptual:** understanding objects and relationships from a business perspective.
- **Logical:** choosing a data model and structures, defining keys and constraints.
- **Physical:** implementing storage and access paths in a specific DBMS.

**The ANSI/SPARC three-schema architecture** is a way to explain abstraction inside a DBMS:

| Level in Three-Schema Architecture | Content |
|---|---|
| **External** | Data views tailored to specific users or applications |
| **Conceptual schema** | The overall logical schema of the database managed by the DBMS |
| **Internal** | How the DBMS organizes, stores, and accesses data |

In the three-schema architecture, the **conceptual schema** corresponds closely to the **logical design** of the database; it is not strictly identical to the **business conceptual model** in the design workflow. The business model can be discussed **before** choosing a DBMS type or defining a schema.

Both triads are related because both serve **abstraction and decoupling**, yet they answer different questions: "Through which levels do we **design** data?" versus "At which levels does a DBMS **hide** details?"

## 7. Practical Design Workflow and Checkpoints at Each Level

A pragmatic workflow for the course enrollment problem:

### Step 1 — Gather Rules and Access Patterns

Interview domain experts and users, documenting typical scenarios: new enrollment, unenrollment, re-enrollment, course renaming, viewing progress, and summary reports. Identify sensitive data, access restrictions, and expected behavior during connection errors.

**Output:** validated requirements, business rules, read/write patterns, scale estimates, and priorities.

### Step 2 — Draft the Conceptual Model

Sketch entities and relationships; specify mandatory/optional participation, one-to-many/many-to-many cardinalities, status definitions, progress bounds, and open questions.

**Checkpoint:** has the business owner confirmed "each student enrolls at most once per course"?

### Step 3 — Choose the Logical Representation

Decide on relational, document, graph, or an intentional combination. For relational models, convert many-to-many relationships into junction tables, choose keys, data types, and constraints; apply normalization principles.

**Checkpoint:** are all critical rules enforced via DBMS constraints or tested application code? Can key query patterns be expressed and return accurate results?

### Step 4 — Test the Physical Design

Generate sample data with a realistic distribution, run critical queries, inspect execution plans, test reasonable indexes, and measure before/after. Test concurrent load, recovery times, and backup procedures.

**Checkpoint:** do latency, throughput, storage usage, and cost meet requirements? Are any indexes or partitions adding overhead with negligible benefit?

### Step 5 — Plan for Change and Long-Term Operations

Document why structures were chosen and what business assumptions apply. Design safe schema migrations for new features; monitor slow queries, data growth, constraint errors, and recoverability.

**Checkpoint:** if the rule changes from "one enrollment" to "multiple attempts," does the team know which model to update first, how to migrate data, and how to protect running applications?

## 8. Examples of Classifying Changes by Level

| Requirement / Change | Level to Examine First | Explanation |
|---|---|---|
| Allow students to retake the same course and store each attempt | **Conceptual**, then **logical** | Changes the meaning and cardinality of enrollments; unique key must be revisited |
| Add a mandatory email address for students | **Conceptual/logical** | Adds business data, constraints, and usage policy; requires handling existing records |
| Decouple lessons from a single course so they can be shared across courses | **Conceptual/logical** | Relationship between courses and lessons changes |
| Add an index for the "My Courses" query | **Physical** | Preserves table meaning and query semantics while changing access paths |
| Change DBMS storage settings or memory allocation | **Physical/operational** | Does not necessarily change the logical schema |
| Report needing "monthly new students" | **Conceptual/logical**, then optimize | Must define "new," reference timestamp, and whether counting people or enrollments |
| Move data to an analytical warehouse for historical reporting | **All three levels** | Requires business/metric definitions, analytical model, and ingestion/storage design |

The fact that a change **starts** at one level does not mean the other levels are untouched. For example, a logical change may require rebuilding indexes, running data migrations, or adjusting backup plans.

## 9. Common Design Mistakes

**Mistake 1 — Creating tables before defining business relationships.**  
Result: having to change keys and migrate data upon discovering many-to-many relationships or re-enrollment needs. Fix by reviewing the conceptual model and rules with domain owners.

**Mistake 2 — Equating business object names with physical structures.**  
"Enrollment" is a concept; in a relational system it may become a table, while in another system it may be a document or an edge with properties. Separate **what data means** from **how it is stored**.

**Mistake 3 — Thinking a surrogate primary key replaces all uniqueness constraints.**  
`enrollment_id` is a primary key, yet it does not prevent two rows with the same `student_id` and `course_id`. Add constraints matching the business rules.

**Mistake 4 — Thinking indexes can fix a broken logical model.**  
Indexes can speed up queries, but they cannot recover "second attempt" data if the schema has nowhere to record it.

**Mistake 5 — Creating many indexes upfront without measurement.**  
Every index incurs write, storage, and maintenance costs. Use real access patterns and query plans to decide.

**Mistake 6 — Treating an ER diagram as a complete list of all rules.**  
Diagrams can omit temporal constraints, state transitions, viewing permissions, and complex business conditions; write them out in prose and translate them into checks.

**Mistake 7 — Treating physical design as merely "last-minute optimization."**  
Correctness comes first, yet DBMS limits, data volumes, and access patterns must be considered **early** to avoid logical designs that are impractical to run.

## 10. Self-Check Questions and Exercises

**Question 1.** Classify these three activities: (a) determining that a student can take many courses; (b) creating an `enrollments` table with two foreign keys; (c) adding an index on `(student_id, status, enrolled_at)`.

**Question 2.** Why is `enrollments` modeled as an associative entity rather than just adding a `course_id` column to `students`?

**Question 3.** Even though `enrollment_id` is already the primary key, why keep `UNIQUE(student_id, course_id)`? When must this constraint be modified?

**Question 4.** Operations added an index, yet a query still performs a full table scan. Is this definitive proof the index was created incorrectly? What should be checked?

**Question 5.** A system has 300 courses; each has lessons. Users want to reuse the same lesson across multiple courses without duplicating content. Which relationship needs revision at the conceptual and logical levels?

**Question 6.** Someone says: "In the three-schema architecture, the conceptual level is strictly the DBMS-independent business entity diagram." Is this statement accurate?

**Question 7.** A course enrollment request is submitted twice simultaneously. Which logical model element and processing mechanism must work together to prevent duplicate enrollments?

### Suggested Answers

1. (a) **Conceptual**; (b) **logical**; (c) **physical**.
2. Because a student can take many courses and each course has many students, while each enrollment has its own timestamp, status, and progress. A single `course_id` column on `students` can only directly represent one course per student.
3. The primary key identifies each row; the unique constraint protects the business rule of **one student–course pair**. If multiple attempts are allowed and history must be kept, redefine the attempt identifier and the applicable constraint.
4. **Not necessarily.** The optimizer may find a table scan cheaper when the table is small, the filter is not selective, or statistics are stale. Inspect the query plan, table size, filter predicates, existing indexes, and measurements.
5. At the conceptual level, check whether the **Course–Lesson** relationship becomes **many-to-many**. At the relational logical level, a junction table such as `course_lessons` and a constraint for lesson position within each course may be required.
6. **Not accurate.** The "conceptual schema" in the three-schema architecture describes the overall logical schema of the DBMS; the business conceptual model in design typically sits at the requirements abstraction step prior to choosing logical structures.
7. You need `UNIQUE(student_id, course_id)` at the **logical level** and write operations inside a **transaction**, properly handling unique violations or idempotency against duplicate requests. Running a `SELECT` check before `INSERT` without concurrency protection is insufficient.

## Key Takeaways

- **Conceptual:** which objects, relationships, and business rules must the system record?
- **Logical:** how are those objects represented using concrete structures, keys, and constraints of the chosen data model?
- **Physical:** on a real DBMS and infrastructure, how is data accessed, stored, and operated efficiently?
- A project should move from **understanding requirements** to **sound modeling**, then **implementation and measurement**, revisiting earlier steps whenever flawed assumptions surface.
- **Integrity, query patterns, transactions, indexes, and operations** must work together; technical tuning cannot compensate for a flawed business model.
