# Example in Neo4j or Another Graph System with Its Corresponding Model and Language

Among NoSQL models, the **graph model** fits well when connections between entities are a central part of the data and queries. An online learning platform does not merely store students and courses: students enroll in courses, courses cover topics, courses require completing earlier courses, and learners can follow one another. Questions like "which courses are indirect prerequisites of an advanced course?" or "recommend courses based on previously studied topics" are naturally expressed as **paths across multiple relationships**.

This lesson uses **Neo4j** and the **Cypher** query language to build a running end-to-end example. The goal is to clearly see how the **data model**, **query language**, and **database management system** work together, rather than treating them as three names for the same thing.

## 1. Distinguishing the graph model, Cypher, and Neo4j

| Concept | Role | In this example |
| --- | --- | --- |
| **Property graph model** | Represents entities as vertices, connections as edges, and supplementary data as properties | Students, courses, topics, and the links between them |
| **Cypher** | Query and manipulation language for graphs using node–relationship patterns | `MATCH`, `CREATE`, `MERGE`, `WHERE`, `RETURN` |
| **Neo4j** | DBMS implementing storage, querying, indexing, transaction guarantees, and graph operations | Software executing Cypher statements on sample data |

Other graph systems may use different representations or languages—for example, **Apache TinkerPop/Gremlin** is commonly used with property graphs across Gremlin-enabled engines; **RDF** uses subject–predicate–object triples and is typically queried with **SPARQL**. These systems do not share identical semantics or syntax with Neo4j/Cypher, even though all handle connected data.

A **graph DBMS** is also not automatically better than a relational database for every workload. Consider link types, traversal depth, update frequency, scale, and business constraints. The graph model pays off when **following connections** is a frequent operation, not merely because a system has foreign keys or multiple tables.

## 2. How does a property graph represent data?

Neo4j's **labeled property graph** model comprises:

- **Node (vertex):** typically represents an entity, such as a student or course.
- **Label (node label):** categorizes a node, e.g., `:Student`, `:Course`, `:Topic`. A node can carry multiple labels.
- **Relationship (directed edge):** connects **two nodes** with a relationship type, such as `:ENROLLED_IN`, `:COVERS`, or `:PREREQUISITE_OF`.
- **Relationship type:** expresses the meaning of the connection; relationships have a source–target direction.
- **Property:** key–value pairs on nodes or relationships, such as `studentId`, `title`, `status`, `enrolledAt`.
- **Path:** a contiguous sequence of nodes and relationships, usable in prerequisite or connection-network queries.

Basic Cypher notation:

~~~cypher
(s:Student {studentId: 'U1', name: 'An'})
       -[:ENROLLED_IN {status: 'COMPLETED'}]->
(c:Course {courseId: 'C1', title: 'Java Basics'})
~~~

Here:

1. `(s:Student {...})` is a node carrying the `Student` label and properties.
2. `-[:ENROLLED_IN {...}]->` is a relationship **pointing from Student to Course**, carrying a `status` property.
3. `(c:Course {...})` is the target node.

### What does relationship direction mean?

We establish the convention:

~~~text
(Student)-[:ENROLLED_IN]->(Course)
(Course)-[:COVERS]->(Topic)
(CourseA)-[:PREREQUISITE_OF]->(CourseB)
(StudentA)-[:FOLLOWS]->(StudentB)
~~~

`(CourseA)-[:PREREQUISITE_OF]->(CourseB)` means **CourseA must be taken before CourseB**. To find prerequisites of `CourseB`, queries must traverse **against the edge direction** from B back to A.

No rule forces every graph DBMS to orient prerequisite edges this way. This is **this example's modeling contract**. Flipping direction without updating queries reverses the meaning of results.

### Node/relationship properties differ from arbitrary JSON documents

Neo4j stores properties of types supported by the DBMS. Never assume you can store an arbitrarily deeply nested JSON object directly as a property value the way a document DBMS stores documents. For nested structures, consider modeling them as nodes/relationships, serializing to JSON strings (when stored strictly as opaque payloads), or using another storage model.

**Labels and edge types** model the meaning of links; **properties** express specific attributes of a node or connection. For example, enrollment timestamp belongs to the connection between student and course, so it belongs on `ENROLLED_IN.enrolledAt`.

## 3. Problem: a graph for an online learning platform

Let us build a small graph with three entity groups:

| Node type | Identifier | Key properties |
| --- | --- | --- |
| `Student` | `studentId` | `name` |
| `Course` | `courseId` | `title`, `level` |
| `Topic` | `topicId` | `name` |

And four relationship types:

| Relationship type | Direction | Meaning |
| --- | --- | --- |
| `ENROLLED_IN` | Student → Course | Student enrolled in course; carries `status`, `enrolledAt` |
| `COVERS` | Course → Topic | Course covers a topic |
| `PREREQUISITE_OF` | Course → Course | Source course is a prerequisite of target course |
| `FOLLOWS` | Student → Student | One student follows another student |

Sample data:

**Students**

| ID | Name |
| --- | --- |
| U1 | An |
| U2 | Binh |
| U3 | Chi |

**Courses**

| ID | Title | Level |
| --- | --- | --- |
| C1 | Java Basics | beginner |
| C2 | Spring Boot | intermediate |
| C3 | Practical Neo4j | intermediate |
| C4 | Intro to NoSQL | beginner |
| C5 | Advanced Graphs | advanced |

**Topics**

| ID | Name |
| --- | --- |
| T1 | Java |
| T2 | Spring |
| T3 | NoSQL |
| T4 | Graph |

Business relationships:

~~~text
Students:
  An (U1)   ── ENROLLED_IN, COMPLETED ──> Java Basics (C1)
  An (U1)   ── ENROLLED_IN, COMPLETED ──> Intro to NoSQL (C4)
  Binh (U2) ── ENROLLED_IN, COMPLETED ──> Practical Neo4j (C3)
  Chi (U3)  ── ENROLLED_IN, IN_PROGRESS ──> Spring Boot (C2)

Courses and topics:
  C1 ── COVERS ──> Java (T1)
  C2 ── COVERS ──> Java (T1), Spring (T2)
  C3 ── COVERS ──> NoSQL (T3), Graph (T4)
  C4 ── COVERS ──> NoSQL (T3)
  C5 ── COVERS ──> Graph (T4)

Prerequisites:
  C1 ── PREREQUISITE_OF ──> C2
  C4 ── PREREQUISITE_OF ──> C3 ── PREREQUISITE_OF ──> C5

Follows:
  U1 ── FOLLOWS ──> U2 ── FOLLOWS ──> U3
~~~

This graph is small for learning syntax, yet covers real-world patterns: one-to-many, many-to-many, links between nodes of the same type, and multi-hop paths.

## 4. Initializing data with Cypher

The statements below are designed to run against a Neo4j database where you have write permissions. You can run each block in Neo4j Browser, Cypher Shell, or a compatible Cypher tool.

### 4.1. Creating identity constraints

Before using `MERGE` by business ID, declare uniqueness constraints:

~~~cypher
CREATE CONSTRAINT student_id_unique IF NOT EXISTS
FOR (s:Student)
REQUIRE s.studentId IS UNIQUE;

CREATE CONSTRAINT course_id_unique IF NOT EXISTS
FOR (c:Course)
REQUIRE c.courseId IS UNIQUE;

CREATE CONSTRAINT topic_id_unique IF NOT EXISTS
FOR (t:Topic)
REQUIRE t.topicId IS UNIQUE;
~~~

This is **Neo4j Cypher** constraint syntax. The constraints declare that ID values must be unique among nodes with the corresponding label within the database scope. In production systems, decide how missing IDs are handled and verify schema/constraint support for your exact Neo4j version and configuration.

These constraints preserve node identity integrity; they **do not automatically guarantee** that every student has only one `ENROLLED_IN` relationship per course, do not prevent prerequisite cycles, and do not validate enrollment permissions.

### 4.2. Creating nodes

Instead of writing individual `CREATE` statements, use `UNWIND` to turn list elements into input rows:

~~~cypher
UNWIND [
  {studentId: 'U1', name: 'An'},
  {studentId: 'U2', name: 'Binh'},
  {studentId: 'U3', name: 'Chi'}
] AS row
MERGE (s:Student {studentId: row.studentId})
SET s.name = row.name;

UNWIND [
  {courseId: 'C1', title: 'Java Basics', level: 'beginner'},
  {courseId: 'C2', title: 'Spring Boot', level: 'intermediate'},
  {courseId: 'C3', title: 'Practical Neo4j', level: 'intermediate'},
  {courseId: 'C4', title: 'Intro to NoSQL', level: 'beginner'},
  {courseId: 'C5', title: 'Advanced Graphs', level: 'advanced'}
] AS row
MERGE (c:Course {courseId: row.courseId})
SET c.title = row.title,
    c.level = row.level;

UNWIND [
  {topicId: 'T1', name: 'Java'},
  {topicId: 'T2', name: 'Spring'},
  {topicId: 'T3', name: 'NoSQL'},
  {topicId: 'T4', name: 'Graph'}
] AS row
MERGE (t:Topic {topicId: row.topicId})
SET t.name = row.name;
~~~

**`MERGE`** matches an existing pattern or creates it if absent. When used on IDs backed by uniqueness constraints, re-running node-creation blocks avoids creating nodes with duplicate identifiers. The `SET` clause reassigns names or levels on every run; if live data changed, re-running examples could overwrite values. Keep sample data in a dedicated learning environment.

**`CREATE`** always creates a new element without checking whether a pattern already exists the way `MERGE` does; if a constraint exists, duplicate ID creation throws an error. Choosing `CREATE` vs. `MERGE` depends on whether new entities are expected and on ingestion idempotency requirements.

### 4.3. Creating relationships between courses and topics

~~~cypher
UNWIND [
  {courseId: 'C1', topicId: 'T1'},
  {courseId: 'C2', topicId: 'T1'},
  {courseId: 'C2', topicId: 'T2'},
  {courseId: 'C3', topicId: 'T3'},
  {courseId: 'C3', topicId: 'T4'},
  {courseId: 'C4', topicId: 'T3'},
  {courseId: 'C5', topicId: 'T4'}
] AS row
MATCH (c:Course {courseId: row.courseId})
MATCH (t:Topic {topicId: row.topicId})
MERGE (c)-[:COVERS]->(t);
~~~

Here:

- `MATCH` looks up nodes by previously created IDs.
- `MERGE (c)-[:COVERS]->(t)` creates the edge if no edge of that pattern exists between that node pair.
- If a `courseId` or `topicId` does not exist, that input row produces no `MATCH` result and creates no edge. During real data ingestion, log and fail records missing target nodes.

### 4.4. Creating prerequisite links

~~~cypher
UNWIND [
  {prerequisiteId: 'C1', courseId: 'C2'},
  {prerequisiteId: 'C4', courseId: 'C3'},
  {prerequisiteId: 'C3', courseId: 'C5'}
] AS row
MATCH (p:Course {courseId: row.prerequisiteId})
MATCH (c:Course {courseId: row.courseId})
MERGE (p)-[:PREREQUISITE_OF]->(c);
~~~

Edges `C4 → C3 → C5` express: taking **C5** requires completing **C3**, and before C3 comes **C4**. This is a **transitive business requirement**, yet the stored data only needs direct edges; queries can step across multiple hops to derive indirect prerequisites.

### 4.5. Creating enrollment and follow relationships

~~~cypher
UNWIND [
  {studentId: 'U1', courseId: 'C1', status: 'COMPLETED'},
  {studentId: 'U1', courseId: 'C4', status: 'COMPLETED'},
  {studentId: 'U2', courseId: 'C3', status: 'COMPLETED'},
  {studentId: 'U3', courseId: 'C2', status: 'IN_PROGRESS'}
] AS row
MATCH (s:Student {studentId: row.studentId})
MATCH (c:Course {courseId: row.courseId})
MERGE (s)-[e:ENROLLED_IN]->(c)
SET e.status = row.status,
    e.enrolledAt = datetime('2026-11-01T08:00:00Z');

UNWIND [
  {followerId: 'U1', followedId: 'U2'},
  {followerId: 'U2', followedId: 'U3'}
] AS row
MATCH (a:Student {studentId: row.followerId})
MATCH (b:Student {studentId: row.followedId})
MERGE (a)-[:FOLLOWS]->(b);
~~~

`status` sits on the `ENROLLED_IN` relationship because it describes **a specific student with respect to a specific course**, not a global state of the student or course. One student can have completed a course while another student is still in progress.

`enrolledAt` is fixed in the sample data for reproducibility. In real applications, record actual enrollment timestamps and avoid overwriting them when re-running status update operations.

> Note: `MERGE` generally prevents duplicate patterns during sequential execution. Under concurrent writes—especially for **relationship** uniqueness—relying on `MERGE` without appropriate constraints or transaction logic is insufficient to prove duplicate edges cannot appear. Define the identifying unit of enrollment and design guarantees matching real requirements.

## 5. Basic queries: MATCH, WHERE, RETURN

In Cypher, `MATCH` describes the **graph pattern to find**, and `RETURN` selects the data to project. Read it intuitively as "find nodes and edges matching this shape".

### 5.1. Fetching An's courses

~~~cypher
MATCH (s:Student {studentId: 'U1'})-[e:ENROLLED_IN]->(c:Course)
RETURN s.name AS student,
       c.courseId AS courseId,
       c.title AS course,
       e.status AS status
ORDER BY courseId;
~~~

Expected output on sample data:

| student | courseId | course | status |
| --- | --- | --- | --- |
| An | C1 | Java Basics | COMPLETED |
| An | C4 | Intro to NoSQL | COMPLETED |

**Pattern breakdown:** `(s:Student {...})` locates student U1, `-[e:ENROLLED_IN]->` requires an outgoing enrollment edge from the student, and `(c:Course)` is the target course. Because relationship variable `e` is bound, we can read `e.status` as data belonging to that enrollment.

### 5.2. Finding courses covering the NoSQL topic

~~~cypher
MATCH (c:Course)-[:COVERS]->(t:Topic {topicId: 'T3'})
RETURN c.courseId AS courseId, c.title AS title
ORDER BY courseId;
~~~

Expected output: **C3 — Practical Neo4j** and **C4 — Intro to NoSQL**.

This is a many-to-many link: one course can cover many topics; one topic can appear in many courses. The link becomes a direct relationship with no join table needed at the graph model layer.

### 5.3. Filtering relationship properties

~~~cypher
MATCH (s:Student)-[e:ENROLLED_IN {status: 'COMPLETED'}]->(c:Course)
RETURN s.name AS student, c.title AS completedCourse
ORDER BY student, completedCourse;
~~~

Results include enrollments with `status = 'COMPLETED'`. **Enrolled** and **completed** are distinct states: an in-progress learner like Chi has `ENROLLED_IN` without having completed the course.

Another pattern using `WHERE`:

~~~cypher
MATCH (c:Course)
WHERE c.level = 'beginner'
RETURN c.courseId AS id, c.title AS title
ORDER BY id;
~~~

On sample data, `C1` and `C4` are returned. This is a property filter that does not require edge traversal; graph DBMSs also execute ordinary property filters.

## 6. Multi-hop traversal: direct and indirect prerequisites

This is the kind of query that graph models express cleanly.

### 6.1. Direct prerequisites of C5

~~~cypher
MATCH (prereq:Course)-[:PREREQUISITE_OF]->
      (target:Course {courseId: 'C5'})
RETURN prereq.courseId AS prerequisiteId,
       prereq.title AS prerequisiteTitle;
~~~

The result contains only **C3 — Practical Neo4j**, because C3 connects directly into C5.

### 6.2. All prerequisites within at most three steps

~~~cypher
MATCH (prereq:Course)-[:PREREQUISITE_OF*1..3]->
      (target:Course {courseId: 'C5'})
RETURN DISTINCT
       prereq.courseId AS prerequisiteId,
       prereq.title AS prerequisiteTitle
ORDER BY prerequisiteId;
~~~

Output:

| prerequisiteId | prerequisiteTitle |
| --- | --- |
| C3 | Practical Neo4j |
| C4 | Intro to NoSQL |

`*1..3` is a **variable-length path** pattern allowing 1 to 3 consecutive `PREREQUISITE_OF` edges in the specified direction. Since the goal is finding prerequisites of C5, the pattern runs from `prereq` **into target**.

An equivalent alternative traverses backward from C5:

~~~cypher
MATCH (target:Course {courseId: 'C5'})
      <-[:PREREQUISITE_OF*1..3]-(prereq:Course)
RETURN DISTINCT prereq.courseId AS prerequisiteId
ORDER BY prerequisiteId;
~~~

Both queries express the exact same meaning under this example's edge-direction convention.

### 6.3. Inspecting concrete paths

~~~cypher
MATCH p = (start:Course {courseId: 'C4'})
          -[:PREREQUISITE_OF*1..3]->
          (nextCourse:Course)
RETURN [n IN nodes(p) | n.courseId] AS coursePath,
       length(p) AS relationHops
ORDER BY relationHops, coursePath;
~~~

Sample paths:

~~~text
[C4, C3]      → 1 relationship
[C4, C3, C5]  → 2 relationships
~~~

`nodes(p)` returns the list of nodes along the path; the list comprehension extracts each node's `courseId`. `length(p)` is the number of relationships on the path, **not** the number of nodes.

### Limit depth to control cost

Variable-length path queries can easily generate huge results on large graphs with high branching or cycles. Be sure to:

- Bound length sensibly such as `*1..3` or `*1..5` when the domain permits.
- Anchor the start node with an ID backed by an appropriate index/constraint.
- Cap returned results/paths and avoid shipping huge full paths to the application.
- Clarify whether prerequisite cycles are permitted; for courses, they are usually **forbidden** since A cannot be a direct or indirect prerequisite of itself.

`DISTINCT` removes duplicate output rows, yet **does not eliminate traversal work already spent** exploring duplicate paths. If prerequisite chains are very deep or heavily branched, inspect execution plans and consider supporting structures.

## 7. Querying across two relationship types to recommend courses

Suppose we want to recommend to a student **courses they have not enrolled in that share topics with courses they already completed**.

Graph pattern:

~~~text
(Student)-[:ENROLLED_IN {status:'COMPLETED'}]->
   (CompletedCourse)-[:COVERS]->
      (Topic)<-[:COVERS]-
         (CandidateCourse)
~~~

Cypher:

~~~cypher
MATCH (s:Student {studentId: 'U1'})
      -[:ENROLLED_IN {status: 'COMPLETED'}]->
      (done:Course)
      -[:COVERS]->
      (t:Topic)
      <-[:COVERS]-
      (candidate:Course)
WHERE NOT EXISTS {
  MATCH (s)-[:ENROLLED_IN]->(candidate)
}
RETURN candidate.courseId AS courseId,
       candidate.title AS title,
       count(DISTINCT t) AS sharedTopicCount
ORDER BY sharedTopicCount DESC, courseId
LIMIT 5;
~~~

On the sample data, An completed C1 and C4:

- C1 covers Java; C2 also covers Java.
- C4 covers NoSQL; C3 also covers NoSQL.

Thus the **shared-topic** recommendations are **C2** and **C3** (both with 1 shared topic; ordered next by `courseId`).

Key distinctions:

- The query **excludes already-enrolled courses** via `NOT EXISTS`.
- `count(DISTINCT t)` counts distinct shared topics, avoiding double-counting across multiple paths.
- Shared-topic count is only a **basic recommendation signal**. Production course recommendations also need prerequisites, level, duration, language, access restrictions, and publication status.

This is a clean graph-pattern formulation. A relational database can implement the same logic with JOINs and subqueries, though it must specify intermediate join tables and keys explicitly rather than expressing paths directly via relationships.

## 8. Checking whether a learner is missing prerequisites

Another feature checks whether **all indirect prerequisites** of a desired course have been completed.

We temporarily cap prerequisite depth at 5 steps for this sample data:

~~~cypher
MATCH (s:Student {studentId: 'U1'})
MATCH (target:Course {courseId: 'C5'})
OPTIONAL MATCH (prereq:Course)
               -[:PREREQUISITE_OF*1..5]->
               (target)
WITH s, target, collect(DISTINCT prereq.courseId) AS requiredIds
OPTIONAL MATCH (s)-[:ENROLLED_IN {status: 'COMPLETED'}]->(done:Course)
WITH target, requiredIds, collect(DISTINCT done.courseId) AS completedIds
RETURN target.courseId AS targetId,
       requiredIds,
       completedIds,
       [id IN requiredIds WHERE NOT (id IN completedIds)] AS missingIds;
~~~

On sample data:

- Course C5 requires **C3** and indirectly **C4**.
- An completed **C1** and **C4**, yet has not completed C3.
- `missingIds` contains **C3**. Element order in collected lists should not be relied on as a contract unless the query explicitly sorts them.

`OPTIONAL MATCH` behaves like an optional join: if no matching relationship exists, newly bound variables evaluate to null while preserving prior rows. When aggregating with `collect`, verify null handling and cases where the student or course node does not exist.

**Scope warning:** because the query uses `*1..5`, it only proves prerequisite readiness along chains up to 5 steps. If the curriculum allows deeper chains, raise the bound or use a mechanism guaranteeing complete coverage. Also prevent cycles and define exactly when `COMPLETED` takes effect.

## 9. Querying social relationships and paths

Given the learner graph:

~~~text
An (U1) ──FOLLOWS──> Binh (U2) ──FOLLOWS──> Chi (U3)
~~~

### 9.1. Who does An follow directly?

~~~cypher
MATCH (a:Student {studentId: 'U1'})
      -[:FOLLOWS]->
      (b:Student)
RETURN b.studentId AS followedId, b.name AS followedName;
~~~

Output: **U2 — Binh**.

### 9.2. People followed within one or two steps

~~~cypher
MATCH (a:Student {studentId: 'U1'})
      -[:FOLLOWS*1..2]->
      (b:Student)
WHERE b <> a
RETURN DISTINCT b.studentId AS studentId, b.name AS name
ORDER BY studentId;
~~~

Output: **U2 — Binh**, **U3 — Chi**.

This is only a small social-network traversal example. In large graphs, nodes with millions of edges (**supernodes**) can cause even a short traversal to touch massive data. Hop limits are necessary yet insufficient; filters, branching factors, and intermediate result counts must also be evaluated.

### 9.3. Finding paths and what "shortest" means

In a relationship network, you may ask "is there a path between two people within a few steps?", or "which path has the fewest edges?". However, "fewest-edge shortest path" differs from "lowest-cost path" when edges carry weights.

For example, if `FOLLOWS` only means person A follows person B, traversing backward carries a different meaning. When choosing a path algorithm, define **edge direction, weights, relationship types, and length bounds** before picking a function or graph algorithm library.

Neo4j provides Cypher for pattern-based path matching; workloads like centrality, community detection, or various weighted shortest-path algorithms may require dedicated graph analytics algorithms/components. Never assume every complex graph analysis runs fast simply because data lives in a graph DBMS.

## 10. When should data sit on a node, relationship, or property?

This is the single most important design decision when translating a business problem into a property graph.

| Data | Candidate representation | Reason |
| --- | --- | --- |
| Student | `Student` node | Independent identity, many links to courses and peers |
| Course | `Course` node | Enrolled in by many learners and referenced by many courses |
| Topic | `Topic` node | Shared across courses and can connect to other topics |
| Enrollment status | Property on `ENROLLED_IN` | Depends on the student–course **pair** |
| Enrollment timestamp | Property on `ENROLLED_IN` | Belongs to the enrollment relationship |
| Course title | Property on `Course` | Describes the course |
| Prerequisites | `PREREQUISITE_OF` relationship | Needs multi-hop link traversal |

However, if **a student can re-enroll in the same course multiple times**, a single `ENROLLED_IN` relationship between two nodes may be insufficient to retain history of each attempt. You can introduce a dedicated `Enrollment` node:

~~~text
(Student)-[:HAS_ENROLLMENT]->(Enrollment)
(Enrollment)-[:FOR_COURSE]->(Course)

Enrollment:
  enrollmentId
  startedAt
  completedAt
  attemptNumber
  status
~~~

Each `Enrollment` then has its own identifier, lifecycle, and history. This illustrates the principle: **simple connections can be edges; connections with their own business lifecycle may need to become entities/nodes**.

Likewise, do not turn every string or status into a node. If `level = 'beginner'` is just a simple filter attribute, keeping it as a property on `Course` is clearer than creating `Level` nodes for every enum value.

## 11. Indexes and constraints: starting from the right node

The graph model does not eliminate the need for indexes. A query typically has two phases:

~~~text
Locate starting node via label/property
                   │
              Index/constraint
                   ▼
          Node with known ID
                   │
              Traverse edges
                   ▼
             Related nodes
~~~

For example, locating `Student` by `studentId` and then stepping across `ENROLLED_IN` edges. A uniqueness constraint on `studentId` provides an efficient lookup path for the starting node. Afterward, the graph engine traverses stored relationships.

Specific index types (range, text, full-text, point, vector, etc.) and options vary across Neo4j versions. They do not turn every query into constant-time work; queries starting from a node with huge edge counts remain expensive.

### Inspecting execution plans

For a read query, inspect its plan using:

~~~cypher
EXPLAIN
MATCH (s:Student {studentId: 'U1'})-[:ENROLLED_IN]->(c:Course)
RETURN c.title AS title;
~~~

`EXPLAIN` describes the planned strategy without running the query. `PROFILE` **executes** the query and reports runtime plan statistics; use it on read queries and safe environments, since profiling a write query also executes its mutations.

When evaluating performance, check:

- Does the DBMS locate the starting node via an index/constraint or scan many nodes?
- How many edges does each traversal step expand, especially around high-degree nodes?
- How many intermediate rows exist before `DISTINCT`, `ORDER BY`, and `LIMIT`?
- Do multi-hop queries have sensible depth bounds?
- Are data volumes, memory, caches, and latencies representative of production?

**`LIMIT 10` does not guarantee the system inspects only 10 edges**; depending on the query, the DBMS may generate or sort huge intermediate results before returning 10 rows.

## 12. Parameterizing queries and connecting from applications

In real applications, student IDs arrive from requests. Rather than concatenating strings into Cypher, **use parameters**:

~~~cypher
MATCH (s:Student {studentId: $studentId})
      -[:ENROLLED_IN]->
      (c:Course)
RETURN c.courseId AS id, c.title AS title
ORDER BY id;
~~~

When calling via a Neo4j Driver, the application passes `studentId = "U1"` separately as parameter data. This prevents ID values from being parsed as query syntax, enforces input typing, and aids execution plan reuse.

Illustration using API-style pseudocode:

~~~text
studentId = authenticatedRequest.studentId

query = """
MATCH (s:Student {studentId: $studentId})
      -[:ENROLLED_IN]->(c:Course)
RETURN c.courseId AS id, c.title AS title
"""

rows = neo4jDriver.runReadQuery(
  query,
  parameters = { studentId: studentId }
)

return rows
~~~

This is **architectural pseudocode**, not exact method names across every Neo4j Driver version. Applications must pick the official driver for their language, manage connections/sessions/transactions, and handle timeouts or retries per driver APIs.

Beyond parameterization:

1. **Never trust client-supplied user IDs** when resources are scoped to the authenticated user; authenticate and authorize before querying.
2. **Never allow clients to submit arbitrary Cypher** to a write-capable endpoint.
3. **Bound externally driven queries** by depth, relationship types, result counts, timeouts, and resource budgets per application policy.
4. **Use least-privilege DBMS accounts** matching actual read/write needs.

Cypher also supports dynamic labels/types in some versions, yet selecting edge types, labels, and query shapes from user input demands strict validation. Value parameterization alone does not protect dynamic structural elements of a query.

## 13. Transactions and consistency of a graph operation

Consider the requirement: "Student U1 enrolls in course C3 if the course exists and no duplicate enrollment exists." The operation is more than adding an edge; it must:

- Verify both student and course actually exist.
- Check course access permissions.
- Check prerequisites and re-enrollment eligibility.
- Decide whether multiple enrollments/attempts are permitted.
- Record the relationship or `Enrollment` node in the right state.

A pattern-based write example:

~~~cypher
MATCH (s:Student {studentId: $studentId})
MATCH (c:Course {courseId: $courseId})
MERGE (s)-[e:ENROLLED_IN]->(c)
ON CREATE SET
  e.status = 'IN_PROGRESS',
  e.enrolledAt = datetime();
~~~

`ON CREATE SET` sets properties only when `MERGE` newly creates the relationship, avoiding resetting `enrolledAt` on sequential reruns. However, this statement **does not check prerequisites**, does not enforce authorization, and does not automatically prevent all duplicate edges under concurrent writes without supporting guarantees.

Neo4j supports transactions to coordinate multiple mutations within the DBMS's scope. When the system must also write to external services (such as sending emails or updating another DBMS), a Neo4j transaction **does not automatically** cover external side effects. Design event publishing, retries, and idempotency at the system architecture level.

### Deleting nodes or deleting relationships

Cypher distinguishes:

~~~cypher
MATCH (a:Student {studentId: 'U1'})-[r:FOLLOWS]->
      (b:Student {studentId: 'U2'})
DELETE r;
~~~

This deletes only the follow relationship from U1 to U2; **both student nodes remain**.

When deleting a node that still has relationships, a plain delete fails because connected edges remain. Neo4j provides `DETACH DELETE` to delete a node along with all its incident relationships:

~~~cypher
// Syntax illustration only; do not run on data you need to keep.
MATCH (s:Student {studentId: 'U3'})
DETACH DELETE s;
~~~

This carries major business consequences; in production systems, evaluate permissions, retention, auditing, and ownership of connected nodes/relationships. With practice data, you can recreate the graph from initial creation scripts.

## 14. Comparing the graph model with relational or document storage

The same student–course–topic domain can be represented across different DBMS families:

| Perspective | Relational RDBMS | Document DBMS | Property graph DBMS |
| --- | --- | --- | --- |
| Students / courses | `students`, `courses` tables | Student / course documents | `Student`, `Course` nodes |
| Enrollments | `enrollments` join table | Embedded arrays or references | `ENROLLED_IN` or `Enrollment` nodes |
| Course topics | `course_topics` join table | `topicId` arrays, embedded or referenced | `COVERS` between Course and Topic |
| Prerequisites | `course_prerequisites` join table | List of prerequisite IDs | `PREREQUISITE_OF` |
| Deep queries | JOINs / recursive CTEs or app queries | Lookups, multiple reads, or aggregation | Pattern-based path matching / traversal |
| Optimization focus | Joins, indexes, constraints, SQL plans | Embedding/referencing, indexes, doc size | Start nodes, node degree, path count, depth |

For instance, finding direct prerequisites in an RDBMS can use `course_prerequisites(prerequisite_id, course_id)` joined with the courses table. Multi-level prerequisites can use a **recursive CTE** in supporting DBMSs or application logic.

In a property graph, those links are stored directly as edges, and Cypher lets you write a single multi-hop path pattern. That is a **difference in representation and query expression**, not proof that every graph query is faster than every SQL query.

### When a property graph is worth considering

- Relationships are central, multi-typed, and frequently traversed across multiple hops.
- Recommendation systems driven by user–product–topic links.
- Knowledge graphs, dependencies, configurations, social networks, or lineage/provenance.
- Questions centered on paths, neighbors, hop distances, and connectivity.

### When to evaluate carefully

- Queries mainly read single records by ID or aggregate large tables.
- Very large-scale analytics scanning, filtering, and aggregating over time.
- A few nodes hold massive edge counts and every query must expand through them.
- Domains needing strict relational operations, mature BI tooling, or well-tuned SQL.

You can **combine technologies**: an RDBMS owns transactional state while a graph DBMS serves a linked projection for recommendation queries. In that setup, define the authoritative source of truth and how the graph stays synchronized when source data changes.

## 15. Common modeling and query mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Flipping `PREREQUISITE_OF` direction inconsistently across services | Finds wrong prerequisites or dependents | Define canonical edge direction and verify with concrete examples |
| Storing `"C1,C2"` in a string property instead of edges when traversing dependencies | Hard to query multi-hop, no link integrity | Model relationships/nodes matching data lifecycle |
| Treating `ENROLLED_IN` as meaning completed | Wrong prerequisite suggestions | Store explicit `status`/`completedAt` |
| Starting every query from all nodes | Broad scans, huge intermediate results | Anchor with label + selective ID/index |
| Unbounded `*` traversal in large graphs | Path and cost explosion | Bound depth, direction, edge types, and result scope |
| Assuming `LIMIT` guarantees tiny traversal | May still generate huge intermediates before limiting | Inspect `EXPLAIN/PROFILE` plans |
| Relying on `MERGE` to guarantee uniqueness for every edge | Duplicate edges possible under concurrent writes | Use identifiers/constraints/transactions or `Enrollment` nodes |
| Using DBMS internal IDs as business IDs | Hard to preserve stable IDs across import/migration | Use dedicated business IDs with constraints |
| Storing arbitrary nested structures as properties | Incompatible with supported property types | Check supported property types; use child nodes or another store |
| Deleting nodes without handling relationships | Unexpected loss of connected data | Define delete workflows, audits, retention, and explicit scopes |
| Picking a graph DB for every problem just because relationships exist | Operational overhead with little gain | Choose DBMS based on real queries and workloads |

## 16. Self-practice exercises on the sample graph

### Exercise 1 — Identify nodes, labels, and relationships

Given:

~~~cypher
MATCH (s:Student)-[e:ENROLLED_IN]->(c:Course)
RETURN s, e, c;
~~~

Explain what `s`, `e`, and `c` represent, what the arrow direction signifies, and why `e.status` can differ for each student–course pair.

**Hint:** `s` and `c` are nodes; `e` is a relationship. Status belongs to a specific enrollment, not to the course as a whole.

### Exercise 2 — Write a topic query

Write Cypher to find courses covering topic `T4` and return `courseId`, `title`. On the sample data, which courses are returned?

**Hint:** use `(c:Course)-[:COVERS]->(t:Topic {topicId: 'T4'})`. Results are C3 and C5.

### Exercise 3 — Distinguish direct vs. indirect relationships

Is course C4 a direct or indirect prerequisite of C5? Write a query using `*1..3` to find it and explain how edge count is measured.

**Hint:** C4 is an indirect prerequisite via C3; path C4 → C3 → C5 has 2 edges.

### Exercise 4 — Recommend courses without ignoring prerequisites

The shared-topic query recommends C3 to An. Why is that insufficient to confirm An is eligible to enroll in C3? In the sample data, which courses has An completed and does An satisfy C3's direct prerequisite?

**Hint:** check `PREREQUISITE_OF`. C4 is a prerequisite of C3, and An completed C4, so An satisfies that prerequisite in the sample data.

### Exercise 5 — Re-enrolling in a course

Suppose students may retake the same course up to three times. Each attempt has its own `attemptNumber`, timestamps, and outcome. Should you keep one `ENROLLED_IN` edge or create a separate `Enrollment` node per attempt?

**Hint:** an `Enrollment` node with its own identifier models each attempt's lifecycle cleanly instead of overwriting the single state on an edge.

### Exercise 6 — Analyze execution plans

Compare:

~~~cypher
EXPLAIN
MATCH (s:Student {studentId: 'U1'})-[:FOLLOWS*1..2]->(other)
RETURN other;
~~~

against:

~~~cypher
EXPLAIN
MATCH (s:Student)-[:FOLLOWS*1..2]->(other)
RETURN other;
~~~

Which query has a much better chance of narrowing starting nodes? Why is measurement still necessary on large real datasets?

**Hint:** the query with `studentId = 'U1'` targets one specific node; total cost still depends on edge count and paths expanding from that node.

## 17. Design checklist before choosing Neo4j

A short graph design document might look like:

~~~yaml
domain: Learning Platform
graphModel: Labeled Property Graph
dbmsExample: Neo4j
queryLanguage: Cypher
nodeLabels:
  - Student
  - Course
  - Topic
relationshipTypes:
  - "Student -ENROLLED_IN-> Course"
  - "Course -COVERS-> Topic"
  - "Course -PREREQUISITE_OF-> Course"
  - "Student -FOLLOWS-> Student"
businessIds:
  Student: studentId
  Course: courseId
  Topic: topicId
criticalQueries:
  - "Get courses enrolled by student"
  - "Find direct and transitive prerequisites"
  - "Recommend courses via shared topics"
  - "Explore student follow connections"
constraints:
  - "Unique business ID per node label"
  - "No prerequisite cycles according to business rules"
  - "Define whether repeated enrollment is allowed"
queryLimits:
  - "Bound variable-length paths"
  - "Limit pages and concurrent graph requests"
consistency:
  - "Specify which dataset is authoritative"
  - "Coordinate downstream projections when applicable"
~~~

This is a **design specification template**, not a configuration file that loads directly into Neo4j. Rules without corresponding built-in constraints must be enforced by the application or appropriate mechanisms and verified with real data, transactions, and queries.

## 18. Key takeaways

The Neo4j example shows that a **property graph** represents data as nodes, relationships, and properties; **Cypher** expresses connection patterns to match in an intuitive syntax; and **Neo4j** is the DBMS storing, indexing, and executing those queries.

Three core design principles:

1. **Model connections by business meaning:** pick the right nodes, relationship types, edge directions, and properties for each element.
2. **Design from the questions you must answer:** look up nodes by stable keys, traverse edges in the right direction, cap depth, and mind path counts.
3. **Evaluate real data and operations:** constraints, concurrent updates, security, high-degree nodes, query plans, and authoritative source ownership.

When connections are central to the problem, the graph model together with Cypher expresses multi-hop traversals clearly. Real-world value is proven only when that model satisfies the system's **queries, constraints, and operational load**.
