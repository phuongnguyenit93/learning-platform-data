# What Is a Data Model and Why Choosing the Right Representation Matters

> **Chapter:** Data Models  
> **Module:** DATABASE_FUNDAMENTALS

An online learning platform needs to store students, courses, lessons, enrollments, and learning progress. Learners want to view the courses they have enrolled in; instructors want to know who has completed a course; the content team wants to update lessons; analytics wants to measure monthly completion rates. If everything is dumped into a single giant list of records or a single document containing everything, the system may still run early on, but it will run into trouble as data grows, relationships multiply, and concurrent updates occur.

That is why a **data model** is needed: a way to describe the objects, attributes, relationships, and rules of data, while also determining how the system represents and manipulates that data. Choosing the right model helps an application answer the right questions, keep data consistent, and evolve smoothly with real-world requirements.

This lesson is part of the foundations of database management systems (DBMS), relational and non-relational models, table structures, keys, integrity constraints, normalization, SQL, transactions, concurrent access, indexes, and principles for selecting, connecting, and operating data systems.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what a data model is; distinguish between a **model**, a **schema**, **concrete data (instance)**, and a **DBMS**.
2. Identify entities, attributes, relationships, cardinality, and constraints in a problem domain.
3. Recognize the three design levels **conceptual – logical – physical** and understand the role of each level.
4. Compare common representations: **relational**, **document**, **key–value**, **graph**, and **wide-column**.
5. Explain the trade-offs when choosing a representation across queries, updates, integrity, scale, and operability.
6. Sketch an initial data model from business requirements.

## 1. What Is a Data Model?

A **data model** is a collection of concepts and rules used to describe data: what components the data consists of, how they relate to one another, what conditions make data valid, and how the system can manipulate it.

For example, in an online learning platform:

- **Student** has an identifier and a full name.
- **Course** has a code, a title, and lessons.
- **Enrollment** connects a student with a course, recording the enrollment date, status, and progress.
- **Business rules:** an enrollment record must link to an existing student and an existing course; progress has a value from 0 to 100%; each student has at most one enrollment *managed under this model* per course.

Those descriptions form a simple model, even before a single line of SQL or a data file exists.

### Core Components

| Component | Question It Answers | Example |
|---|---|---|
| **Entity** | What objects does the system need to record? | Student, course, enrollment |
| **Attribute** | What information does an object have? | `student_id`, `title`, `progress_percent` |
| **Relationship** | How do objects relate to one another? | A student enrolls in a course |
| **Cardinality** | How many other objects can one object relate to? | A student can enroll in many courses |
| **Identifier/Key** | How is each object distinguished? | `student_id`, `course_id` |
| **Constraint** | What data states are considered valid? | Progress within 0–100% |
| **Operations/Queries** | How does data need to be read or modified? | Find the courses a student is currently taking |

Across different systems, terms may be represented differently: in a relational system they are tables, rows, columns, and keys; in a document system they may be documents, fields, and references; in a graph system they are nodes/vertices, edges, and properties. The common thread is that **a model expresses structure and meaning**, rather than merely storing an opaque sequence of bytes without context.

### Distinguishing Model, Schema, Instance, and DBMS

| Concept | Meaning | Example |
|---|---|---|
| **Data model** | The paradigm and rules for representing data | The relational model represents data using relations; the graph model uses nodes and edges |
| **Schema** | The concrete blueprint for a system under the chosen model | The `students` table has `student_id` and `full_name` |
| **Current data (instance)** | Values stored at a given point in time | Student `HV01` has the name "An" |
| **DBMS** | Software that manages, stores, queries, and updates the database | PostgreSQL, MySQL, MongoDB, Neo4j |
| **Interchange format** | How data is encoded when transmitted or stored | JSON, CSV; the format itself does not determine the entire data model |

A JSON snippet can be used in a document database, sent over an API, or stored in a JSON column of a relational database. Therefore, **seeing data in JSON format is not enough to conclude that a system uses the document model**. Likewise, using PostgreSQL does not mean all data must be represented as a flat table; a DBMS can support multiple data types and query mechanisms.

## 2. Three Design Levels: From Business to Storage

In database design, the following modeling levels are commonly distinguished:

| Level | Focus | Example on the Learning Platform |
|---|---|---|
| **Conceptual** | Business objects and relationships, minimally tied to technology | Students enroll in courses; courses contain lessons |
| **Logical** | Representation using structures of the chosen model, defining identifiers and constraints | Tables `students`, `courses`, `enrollments` with primary and foreign keys |
| **Physical** | How the DBMS stores and accesses data in the deployment environment | Index on `student_id`; partitioning, data layout, storage configuration |

These three levels answer different questions. The **conceptual model** helps verify whether we have understood the problem correctly. The **logical model** determines the data structure used to solve the problem. **Physical design** considers how to deploy for appropriate performance and cost.

Adding an index may not require changing business rules or the list of fields an application reads. Conversely, changing from "each student enrolls at most once per course" to "can retake a course multiple times, storing each attempt separately" is a change to **business rules and the logical model**; it cannot be solved merely by adding an index.

### Example Conceptual Model Diagram

```mermaid
erDiagram
    STUDENT ||--o{ ENROLLMENT : registers
    COURSE ||--o{ ENROLLMENT : receives
    COURSE ||--o{ LESSON : contains

    STUDENT {
        string student_id
        string full_name
    }
    COURSE {
        string course_id
        string title
    }
    ENROLLMENT {
        string student_id
        string course_id
        date enrolled_at
        string status
        decimal progress_percent
    }
    LESSON {
        string lesson_id
        string course_id
        string title
    }
```

Interpretation: one student can have many enrollments; each enrollment belongs to one student and one course; one course can have many enrollments and many lessons. The notation in the diagram is one way to visualize entities and relationships. It is still necessary to verify with the business whether a course is required to have lessons, whether a lesson can appear in multiple courses, and whether retaking a course multiple times is allowed.

**Important point:** a conceptual model is a design hypothesis validated with domain stakeholders. If assumptions about multiplicity or the meaning of a relationship are wrong, no matter how powerful the chosen DBMS is, the system can still produce results that fail to meet requirements.

## 3. Why Representation Should Not Be Chosen Arbitrarily

Every representation makes some operations **easier** and other operations **more complex**. Consider the different requirements on the same platform:

| Common Requirement | What the Model Needs to Support |
|---|---|
| "List the active courses of `HV01`." | Look up by student and link to courses |
| "Enroll a student in a course without creating duplicate enrollments." | Uniqueness constraint and consistent updates |
| "Open a course page with its list of 10 lessons." | Read multiple related pieces of information as one group |
| "Check multi-level prerequisite courses." | Traverse chained relationships |
| "Retrieve login session data by session ID." | Direct access by key |
| "Aggregate completion rates by month." | Large-scale aggregation over time |

A single table holding all student, course, lesson, and enrollment information can cause data duplication. For instance, changing a course title might require updating thousands of enrollment rows; if only part of them are updated, the rows become inconsistent. Conversely, splitting data into very many entities and relationships can force some read operations to combine more sources.

The **right model** is the one that satisfies the most important requirements with trade-offs the system can accept. There is no single model that is best for every situation; even within a single product, different data groups may use different representations.

## 4. Relational Model

The relational model represents data through **relations**; in common DBMS implementations, we work with **tables**, **rows**, **columns**, **keys**, and **constraints**. Relations are logically linked via key values rather than embedding all related information into one large record.

### Representing Course Enrollments with Tables

We can design tables `students`, `courses`, and `enrollments`. Example DDL using standard SQL syntax supported by PostgreSQL:

```sql
CREATE TABLE students (
    student_id VARCHAR(12) PRIMARY KEY,
    full_name  VARCHAR(120) NOT NULL
);

CREATE TABLE courses (
    course_id VARCHAR(12) PRIMARY KEY,
    title     VARCHAR(200) NOT NULL
);

CREATE TABLE enrollments (
    student_id       VARCHAR(12) NOT NULL
                     REFERENCES students(student_id),
    course_id        VARCHAR(12) NOT NULL
                     REFERENCES courses(course_id),
    enrolled_at      TIMESTAMP NOT NULL,
    status           VARCHAR(20) NOT NULL
                     CHECK (status IN ('ACTIVE', 'COMPLETED', 'CANCELLED')),
    progress_percent DECIMAL(5,2) NOT NULL DEFAULT 0
                     CHECK (progress_percent BETWEEN 0 AND 100),
    PRIMARY KEY (student_id, course_id)
);
```

The two foreign keys ensure that every enrollment references an existing student and course in the database, provided the DBMS enforces those constraints. The composite primary key `(student_id, course_id)` expresses a business assumption: **each student–course pair has at most one enrollment record**. If later we need to store history of multiple enrollments, this model must change, for example by using a separate `enrollment_id` and appropriate constraints for each attempt.

Condensed sample data (omitting the `enrolled_at` column for display):

**Table `students`:**

| student_id | full_name |
|---|---|
| HV01 | An |
| HV02 | Bình |

**Table `courses`:**

| course_id | title |
|---|---|
| KH10 | SQL cơ bản |
| KH20 | Giao dịch và truy cập đồng thời |

**Table `enrollments`:**

| student_id | course_id | status | progress_percent |
|---|---|---|---|
| HV01 | KH10 | ACTIVE | 40.00 |
| HV01 | KH20 | ACTIVE | 10.00 |
| HV02 | KH10 | COMPLETED | 100.00 |

When displaying An's active courses, the application can use the query:

```sql
SELECT
    c.course_id,
    c.title,
    e.progress_percent
FROM enrollments AS e
JOIN courses AS c
    ON c.course_id = e.course_id
WHERE e.student_id = 'HV01'
  AND e.status = 'ACTIVE'
ORDER BY c.title;
```

The corresponding result: course `KH10` with `40%` progress and course `KH20` with `10%` progress. We do not have to copy the course title into every enrollment row: the `JOIN` operation links them based on keys.

### Strengths and Trade-offs

- **Well suited for:** data with many clear relationships, needing integrity constraints, flexible queries, joins, and consistent update transactions.
- **Considerations:** joins across multiple tables can consume resources; schema, index, and query design strongly affect performance; schema changes still require compatibility management.
- **Normalization:** separating information such as student names and course titles out of the enrollment table helps reduce duplication and update anomalies. However, splitting into as many tables as possible is not always better: integrity, query patterns, and processing cost must be balanced.

A relational DBMS can support JSON columns, specialized indexes, and other structures. **The relational model is not synonymous with "only storing numbers and text in simple tables."**

## 5. Document Model

In the document model, data is typically organized into **documents** with fields and nested structures. JSON is an easy-to-read illustration; how a DBMS stores it on disk may differ from textual JSON.

Suppose the platform's main screen needs to display **course information along with its list of lessons**. If the lesson list is reasonably small and is mostly read and managed together with the course, a document can represent a course as follows:

```json
{
  "course_id": "KH10",
  "title": "SQL cơ bản",
  "level": "beginner",
  "lessons": [
    {
      "lesson_id": "BH101",
      "title": "Bảng, hàng và cột",
      "position": 1
    },
    {
      "lesson_id": "BH102",
      "title": "Truy vấn SELECT",
      "position": 2
    }
  ]
}
```

When accessing course `KH10`, the application can retrieve a single document containing all the data needed for display. Fields can vary flexibly across different course types, within limits accepted by the application and the DBMS.

**Why not embed all enrollments into the course document?** A popular course may have hundreds of thousands of students, enrollments grow continuously, and many people update progress concurrently. If all enrollments live inside one document, the document can become too large, updates become a point of contention, and finding one student's progress across multiple courses becomes difficult. Therefore, **enrollments** can be stored in a separate collection of documents referencing `student_id` and `course_id`, or modeled differently based on query needs.

### Embedding and Referencing Are Two Key Decisions

| Representation | When It May Fit | Considerations |
|---|---|---|
| **Embed** the lesson list inside the course | The list has a reasonable bound, is usually read with the course, and shares its lifecycle | Document size, update frequency and contention, lesson reuse |
| **Reference** lessons by ID | Lessons are used across multiple courses, updated independently, or large in number | Requires extra queries or data-joining mechanisms, protecting reference validity |
| **Intentional duplication** of some fields, e.g., course title in an enrollment record | Queries frequently need that field and synchronization rules are acceptable | Data can become inconsistent when the title changes; a source of truth must be defined |

There is no rule that "the document model always embeds" or "NoSQL has no schema." Many document systems support structure validation, indexes, aggregation queries, and transactions at varying levels. **Transaction capabilities, document size limits, and cross-document constraints depend on the specific DBMS.**

## 6. Key–Value Model

In the **key–value** model, each key identifies a value. Typical operations are getting, writing, or deleting by a **known key**.

For example, an application keeping the state of a login session:

```text
Key:   session:SESS123
Value: {"student_id":"HV01","role":"student"}
```

When the application receives session ID `SESS123`, the system directly looks up the corresponding key. Some key–value stores support setting a time-to-live (**TTL**) so session records expire automatically.

This model can be a great fit when **the primary access pattern is knowing the key and fetching the value**. However, if the requirement changes to "list every student currently taking `KH10`," storing each student only under a single key will not be convenient enough without additional indexes, data structures, or appropriate query mechanisms.

In-memory session storage should not be treated as an automatic replacement for a long-term enrollment database: **durability, recovery, access control, and consistency** requirements can differ.

## 7. Graph Model

In the graph model, the focus is on **nodes/vertices** describing objects and **edges** describing relationships between objects. Nodes and edges can have properties.

Suppose to take `KH30` "Query Optimization," a student must know `KH20` "Transactions and Concurrency"; to take `KH20`, they must know `KH10` "SQL Basics." We can represent this as:

```mermaid
flowchart LR
    C30["KH30: Query Optimization"] -->|"REQUIRES"| C20["KH20: Transactions and Concurrency"]
    C20 -->|"REQUIRES"| C10["KH10: SQL Basics"]
```

The question "What **direct and indirect** prerequisite courses does `KH30` have?" is a **multi-level relationship traversal** problem. The graph model naturally expresses relationships such as prerequisites, follows, service dependencies, routes, or linked networks.

- **Well suited for:** relationships are central to the product; path traversal or multi-hop exploration is needed.
- **Considerations:** supported query patterns, scalability, operations, and integration with other data sources; not every graph system has the same transaction and constraint capabilities.
- **Not a mandatory condition:** data having relationships does not mean you must use a graph DBMS. For small problems, the relational model and recursive queries can still solve it well.

## 8. Wide-Column Model and Other Ways of Organizing Data

**Wide-column (column-family)** systems typically allow organizing data by partition key and column groups, supporting pre-designed access patterns, especially when high write throughput or distribution across many nodes is needed.

For example, learning event data can be designed by **student and month**, with records ordered by timestamp:

```text
Partition key: (student_id = HV01, month = 2026-12)

2026-12-10T09:00 | VIEW_LESSON     | BH101
2026-12-10T09:20 | COMPLETE_LESSON | BH101
2026-12-11T08:45 | VIEW_LESSON     | BH102
```

If the application frequently asks "Learning events of student `HV01` in December," this choice of partition key can support efficient queries. If instead it needs "All students who ever viewed `BH101` in any month," the current structure may require an additional query table, index, or separate aggregation pipeline.

**Do not confuse wide-column systems with columnar analytic storage.** Both contain the word "column," yet they typically use different organization methods and processing goals. Likewise, time-series, full-text search, and geospatial databases have optimizations tailored to specialized data types and queries.

This is why you must evaluate **how data is used**, not just look at how a record is displayed.

## 9. Comparing Models by Requirements

| Model | Prominent Organization | Often Suitable Access Patterns | Trade-offs to Evaluate |
|---|---|---|---|
| **Relational** | Tables, rows, columns, keys, and constraints | Linking multiple entities, flexible filtering/aggregation, business transactions | Joins, index design, and schema changes |
| **Document** | Documents with nested fields | Reading/writing a group of data often used together | Document size, duplicated data, references, and cross-document updates |
| **Key–Value** | One key maps to one value | Fetching and updating by a known key | Querying by other attributes, index organization, and data durability |
| **Graph** | Nodes and edges representing relationships | Network traversal, paths, multi-level relationships | Query tooling, operations, and integration with other data |
| **Wide-Column** | Data organized by partition key and columns | Large-scale reads/writes following pre-designed access patterns | Partition key design, off-pattern queries, load distribution |

This table is a **guide**, not a speed leaderboard. Whether a query is fast also depends on the DBMS, indexes, schema design, data size, infrastructure, load distribution, and deployment approach. Many DBMSs support more than one data type or query style; a category name cannot replace checking the capabilities of a specific product.

## 10. Choosing a Model from Business Needs: A Practical Process

Suppose you are tasked with designing data for a new training platform. A practical approach:

### Step 1. Write Down Key Questions and Operations

Write out the questions the system must answer, for example:

- Which courses is student `HV01` currently taking?
- Who completed `KH10` this week?
- When a student enrolls, are duplicate enrollments allowed?
- Can the content and lesson list of `KH10` be displayed in one operation?
- Which courses must be completed before `KH30`?
- How often are monthly enrollment count reports generated?

You must also record **write operations**, not just read queries: creating accounts, enrolling, updating progress, completing a course, editing lessons.

### Step 2. Identify Objects, Relationships, and Lifecycles

List entities, attributes, identifiers, and validity conditions. Identify **one-to-one**, **one-to-many**, **many-to-many** relationships, and edge cases. Pay attention to which objects change independently and which objects are always created or deleted together.

For example, a student can take many courses and each course has many students: this many-to-many relationship is represented by `enrollments` in the relational model. Lessons may belong to one course or be reused across multiple courses; the answer affects how they are modeled.

### Step 3. Prioritize Integrity and Consistency

Ask: what must happen **together**?

- Do not create an enrollment referencing a nonexistent student.
- Do not have two enrollments treated as the same business record.
- If the system records a payment and activates a course, define success criteria and how to handle a failure in one step.
- If two devices update progress simultaneously, define rules to prevent erroneous overwrites, recompute progress, or handle conflicts.

From there, determine requirements for **constraints**, **transactions**, **concurrent access**, and the consistency model. Not every DBMS provides the same guarantees, especially when data spans multiple entities or nodes.

### Step 4. Estimate How Data Grows

Distinguish datasets with different characteristics:

- The course catalog may be relatively small and infrequently updated.
- Enrollments grow steadily with user count.
- Lesson-view events can grow much faster.
- Prerequisite relationships may be quite small, yet require multi-level queries.
- Login sessions typically have a short lifespan.

Putting a million learning events into a course document or a single record easily creates bottlenecks. A sound model needs to consider **the size of each data unit**, update frequency, and partition limits, rather than only total system storage.

### Step 5. Propose a Viable Model for Each Requirement Group

An initial option *might* be:

| Data Group | Starting Proposal | Reason |
|---|---|---|
| Students, courses, enrollments, and results | Relational | Clear relationships and constraints, needs consistent queries and updates |
| Nested course content | Related tables or document | Need to weigh reading together versus lesson reuse |
| Short-lived login sessions | Key–value with TTL, if security/durability requirements are met | Accessed by session ID |
| Complex prerequisite relationships | Start by trying relational tables; consider a graph model when deep traversal becomes central | Avoid increasing system types before a clear need exists |
| Learning events and historical reporting | Store events appropriately and aggregate to an analytics system when needed | Volume and query patterns differ from enrollment transactions |

This is an **illustrative plan**, not a requirement that every group must have its own separate DBMS. Starting with one DBMS that meets most needs can reduce connection, operational, backup, permissioning, and data synchronization overhead. Add another technology only when the benefit has been proven.

### Step 6. Test with Real and Adversarial Scenarios

Test with sample data covering edge cases: students with identical names, renaming a course, courses with many lessons, two devices updating concurrently, re-enrolling, canceling then restoring, lessons shared across courses. Run key queries and check results, response times, and error behavior.

For instance, if the model uses composite primary key `(student_id, course_id)` while the business wants to store **two separate course attempts**, a test case "student re-enrolls in a completed course" will expose the mismatch. This is a modeling-assumption bug that cannot be fully fixed by query tuning alone.

### Step 7. Evaluate Operations and Future Changes

Check backup/recovery capabilities, monitoring, access permissions, application connectivity, team skills, schema migration tooling support, and infrastructure costs. Determine how to evolve data structures when requirements change while preserving application interfaces.

**Choosing a model is a revisable design decision**, but changing it after real data exists is usually costly: data must be migrated and reconciled, compatibility with existing features must be preserved, and operational risks must be controlled.

## 11. How Do Data Models Relate to Normalization, SQL, Indexes, and Data Warehouses?

### Normalization and Avoiding Inconsistencies

In the relational model, **normalization** aims at partitioning data according to sound dependencies to reduce unnecessary duplication and anomalies when inserting, updating, or deleting. For example, keeping a student's name in the `students` table rather than copying it into every enrollment usually makes name changes more consistent.

Sometimes **intentional denormalization** is also useful to speed up common queries. In return, you need a strategy to update duplicated data, identify the authoritative source of truth, and test consistency.

### SQL, Keys, and Constraints

SQL lets you define tables, keys, constraints, and execute queries across many relational management systems. Keys help identify and link entities; constraints help catch certain invalid states directly at the database layer. Still, a DBMS cannot automatically know every business rule if it has not been modeled or enforced.

### Transactions and Concurrency

The model affects the **scope of updates**. If one operation must modify multiple tables or multiple documents, you must verify whether the DBMS transaction mechanism supports the required consistency. If multiple users write progress simultaneously, you must define how to detect or prevent lost updates. These issues relate to the model but also depend on product features, configuration, and application code.

### Indexes and Partitioning

**Indexes** support querying by specific fields or keys; **partitioning** helps organize data to match scale and access patterns. These are typically deployment/physical-level decisions made after determining **what needs to be queried**. Choosing the wrong structure or partition key can make unexpected queries expensive, even if records look reasonable on the surface.

### Operational Data and Data Warehouses

A model serving per-second enrollment writes can differ from a model serving multi-year completion rate reports. In a data warehouse, you can use **fact tables** such as enrollments or learning activities, combined with **dimension tables** such as courses, students, and time.

For example, a report on "Number of enrollments by month and course category" requires clearly defining: is one "enrollment" a new registration event or unique learners? If a student re-enrolls, is it counted twice? **A good model must accurately reflect the meaning of the metric**; merely picking a fast storage format is not enough to guarantee accurate analytical numbers.

## 12. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "A data model is the DBMS itself." | A model is the way of organizing and understanding data; a DBMS is the software that implements and manages data. |
| "A data model is just drawing table diagrams." | A diagram is one form of expression. A model also includes rules for identifiers, relationships, constraints, and required operations. |
| "SQL is only for complex data; NoSQL is always faster." | Performance depends on queries, design, indexes, configuration, and workload. You cannot conclude from a category name. |
| "NoSQL means no structure or schema." | Data still has structure and expectations about fields, types, and semantics; these may be enforced in the DBMS, the application, or both. |
| "JSON requires using a document database." | JSON is a representation/interchange format; many DBMSs and applications handle JSON. |
| "Data with many relationships definitely requires a graph database." | Relational systems also model relationships and can traverse recursively; the choice is based on actual query patterns. |
| "A model is chosen once and never needs to change." | Needs, volume, and business rules evolve; you need strategies for migration, compatibility, and testing. |
| "Every issue can be optimized away with indexes." | Indexes cannot fix wrong business relationships, overloading too much data into one record, or misdefined metrics. |

## 13. Self-Check

**Question 1.** In an online learning system, which is the data model, which is the schema, and which is the concrete data: (a) "Each student can enroll in many courses"; (b) table `enrollments(student_id, course_id, status)`; (c) `HV01` is enrolled in `KH10`?

**Question 2.** If two students share the same name, why should `full_name` not be used as the primary key? What should be used instead?

**Question 3.** A system needs to store short-lived sessions and only retrieves them by session ID. Which model might fit? What additional requirements should be checked?

**Question 4.** A course has 300,000 students, and each student frequently updates progress. Name two risks of placing all enrollments inside a single course document.

**Question 5.** Why might the two requirements "Look up a session by key" and "Find all multi-level prerequisite courses" lead to two different representations?

**Question 6.** After one year, the platform wants to store multiple enrollments of the same student in the same course. What must be reconsidered in the `enrollments` table design in Section 4?

**Question 7.** A report asks for "New learners per month," but the database only stores course enrollment events. Can the number of enrollment rows simply be taken as the number of new learners? Why?

### Suggested Answers

1. (a) is a **rule in the conceptual model**; (b) is a **concrete logical schema**; (c) is **current data (instance)**.
2. Full names are not guaranteed unique and can change. Use a stable identifier such as `student_id`, combined with appropriate constraints.
3. **Key–value** may fit; check TTL, security, durability, recovery capability, concurrent session count, and needs for querying beyond the key.
4. The document may become too large or hit DBMS limits; many updates to the same document create contention, increasing write and synchronization overhead.
5. Accessing a single object by key differs from traversing a multi-level chain of relationships. Each model has different capabilities and trade-offs for these two query patterns.
6. The composite primary key `(student_id, course_id)` currently forbids repeating that pair. You need to model **each enrollment attempt** with its own identifier, timestamp/attempt number, and constraints to distinguish valid attempts.
7. **No.** One person can enroll in multiple courses in the same month or may have studied previously. You must define "new learner," identify the relevant first event, count unique individuals, and clarify the time window.

## Key Takeaways

- A **data model** describes entities, attributes, relationships, constraints, and how data is manipulated; a **schema** is a concrete design under that model.
- Separating the **conceptual level**, **logical level**, and **physical level** helps get business rules right before optimizing storage.
- Relational, document, key–value, graph, and wide-column models have different strengths; **there is no single best model for all problems**.
- Start with the **questions to answer**, **update operations**, **integrity rules**, **access patterns**, and **data growth rate** before choosing a model or DBMS.
- The right model makes data trustworthy, queries meaningful, and scaling, integration, and operations easier to control.
