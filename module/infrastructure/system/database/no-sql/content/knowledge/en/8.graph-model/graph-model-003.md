# Representing Directed Relationships, Multiple Edges, and Relationship Properties

## 1. Context and learning objectives

In a graph-model NoSQL database, **nodes** describe objects and **edges (relationships)** describe how those objects relate to one another. When a problem primarily asks "How does A relate to B?", "How many times has A interacted with B?", or "Is the relationship still active?", the most important information usually lies in the **direction, multiplicity, and properties of edges**.

Consider an online learning platform:

- Learner An **follows** Binh; this does not automatically mean Binh follows An.
- An both **follows** and **mentors** Binh; the two connections carry different meanings even though they connect the same two people.
- An enrolls in the course "NoSQL Fundamentals" in the spring term, then re-enrolls in the winter term. The two enrollments have their own start dates, statuses, and outcomes.
- A course **requires** another course as a prerequisite; edge direction distinguishes "depends on" from "is depended upon by".

In these examples, a model consisting only of node identifier pairs cannot capture enough business meaning. You need a **property graph** supporting typed, directed, attributed edges; depending on the database, it may also allow **multiple parallel edges** connecting the same pair of nodes.

After this lesson, you will be able to:

1. Represent directed relationships and correctly read source/target direction.
2. Distinguish reverse-direction relationships, different relationship types, and multiple edges of the same type between two nodes.
3. Place properties accurately on edges and recognize when a relationship should become its own business node.
4. Write query patterns to retrieve a single edge, all edges, bidirectional relationships, and relationship history.
5. Design relationship identifiers, deduplication rules, lifecycles, and constraints in a NoSQL environment.

**Technical scope:** Examples use a **property graph** and **Neo4j-style Cypher** syntax for illustration. Some graph databases or product versions differ in syntax, property limits, and constraint mechanisms. Concepts of edge direction and multiplicity do not depend on a single vendor's syntax.

## 2. Directed relationships

### 2.1. An edge has a start node, end node, and relationship type

In a directed graph, an edge can be described by the tuple:

\[
e = (u,\ t,\ v)
\]

Where **u** is the source node, **v** is the target node, and **t** is the edge type. For example:

~~~text
(An:Learner) -[:FOLLOWS]-> (Binh:Learner)
~~~

The edge above means **An follows Binh**. From it, you cannot infer that **Binh follows An**.

Another statement:

~~~text
(Graph Course:Course) -[:REQUIRES]-> (NoSQL Course:Course)
~~~

means "The Graph course requires knowledge from the NoSQL course". To find which courses are impacted when the NoSQL course changes, you must traverse **against the REQUIRES direction** from the NoSQL course to the dependent courses.

### 2.2. Storage direction and traversal direction must be distinguished

In illustrative Cypher syntax:

~~~cypher
// Outgoing FOLLOWS edges from An.
MATCH (an:Learner {learnerId: 'L001'})
      -[:FOLLOWS]->(followed:Learner)
RETURN followed.learnerId, followed.name;
~~~

~~~cypher
// People with a FOLLOWS edge incoming to An.
MATCH (follower:Learner)
      -[:FOLLOWS]->(an:Learner {learnerId: 'L001'})
RETURN follower.learnerId, follower.name;
~~~

~~~cypher
// Find people connected to An by FOLLOWS in either direction.
MATCH (an:Learner {learnerId: 'L001'})
      -[:FOLLOWS]-(related:Learner)
RETURN DISTINCT related.learnerId, related.name;
~~~

The dash without an arrowhead in the last query **allows matching edges in both directions**; it does not turn stored FOLLOWS data into an undirected relationship, nor does it prove that two people actually follow each other.

### 2.3. Bidirectional relationships differ from bidirectional traversal

If the business requirement says "An and Binh follow each other", the data needs **two edges**:

~~~text
(An)   -[:FOLLOWS]-> (Binh)
(Binh) -[:FOLLOWS]-> (An)
~~~

When querying mutual relationships:

~~~cypher
MATCH (an:Learner {learnerId: 'L001'})
      -[:FOLLOWS]->(other:Learner)
      -[:FOLLOWS]->(an)
RETURN DISTINCT other.learnerId, other.name;
~~~

The two-edge pattern with opposing directions checks **whether both parties follow each other**, rather than merely checking for one edge in an arbitrary direction.

If the domain has a genuinely symmetric relationship such as "are members of the same group", there are several ways to represent it:

- Store one edge with a canonical direction, e.g., from the smaller node code to the larger node code; always traverse without direction when the question treats the relationship as symmetric.
- Store two opposite edges and enforce synchronized updates/deletes.
- Create an intermediate node representing the group or membership if the group itself has identity and a lifecycle.

No single option fits every scenario. What matters is that **stored edge direction, edge type name, and read rules remain consistent with one another**.

### 2.4. An inverse relationship does not mean duplicating data

Example:

~~~text
(Graph)-[:REQUIRES]->(NoSQL)
~~~

A system supporting reverse-edge traversal can query:

~~~cypher
MATCH (dependency:Course)-[:REQUIRES]->(target:Course {courseId:'C002'})
RETURN dependency.courseId, dependency.title;
~~~

You are not forced to create an additional inverse edge like IS_PREREQUISITE_OF in the opposite direction just to answer this question. Storing both directions as two relationship types expressing the same fact can lead to divergence if one edge is deleted while the other is not updated.

## 3. Multiple edges connecting the same pair of nodes

### 3.1. What is a multigraph?

In mathematics, a **multigraph** is a graph that allows multiple edges between the same pair of vertices. When edges are directed, you can distinguish parallel edges sharing source/target from opposite-direction edges.

For example, learners An and Binh have the relationships:

~~~text
(An)-[:FOLLOWS]->(Binh)
(An)-[:MENTORS]->(Binh)
(Binh)-[:FOLLOWS]->(An)
~~~

These are **three edges**:

- FOLLOWS from An to Binh.
- MENTORS from An to Binh.
- FOLLOWS from Binh to An.

The first two edges have **the same direction but different types**. The third edge is **in the opposite direction** to the first FOLLOWS edge.

In addition, An can enroll in the same course twice:

~~~text
(An)-[:ENROLLED_IN {enrollmentId:'ENR-101', term:'2026-Q1'}]->(NoSQL)
(An)-[:ENROLLED_IN {enrollmentId:'ENR-205', term:'2026-Q4'}]->(NoSQL)
~~~

These are **two parallel edges with the same type, same direction, same start node, and same end node**, yet they represent **two distinct business enrollments**.

### 3.2. Different cases of "multiple edges" are not the same

| Phenomenon | Example | Interpretation |
|---|---|---|
| Same node pair, **different edge types** | An FOLLOWS Binh; An MENTORS Binh | Two independent business facts |
| Same type, **opposite direction** | An FOLLOWS Binh; Binh FOLLOWS An | Two independent follow decisions |
| Same type, **same direction, multiple times** | An ENROLLED_IN NoSQL in two terms | Two different interactions/records |
| Multiple edges from one node to multiple nodes | An FOLLOWS Binh and Chi | A 1:N or N:M relationship of one type |
| Edge from a node to itself | A -[:RELATED_TO]-> A | Self-loop; valid or forbidden depending on domain |
| Two identical edges with **no distinct meaning** | Two duplicate FOLLOWS An → Binh edges | Likely a duplicate-write bug to prevent |

Some property graph databases permit multiple edges of the same type between the same two nodes, while some models or APIs restrict that. Therefore **"can hold multiple edges"** must be verified against the specific DBMS in use; do not assume all graph databases handle multi-edges identically.

### 3.3. Valid multiple edges differ from duplicate data

Consider:

~~~text
ENR-101: An enrolled in NoSQL for term Q1
ENR-205: An enrolled in NoSQL for term Q4
~~~

If the system allows retaking courses, both relationships are valid. Conversely, if the application allows only **one active FOLLOWS relationship per pair of users**, creating two edges:

~~~text
An -[:FOLLOWS {since:'2026-10-01'}]-> Binh
An -[:FOLLOWS {since:'2026-10-01'}]-> Binh
~~~

may be a bug triggered by client retries or two concurrent creation requests.

**Business rules determine what counts as a duplicate**, not merely whether two edges share the same source, type, and target. For course enrollments, the identifying key might be **enrollmentId**; for current FOLLOWS, a rule might require **(followerId, followedId)** to have at most one active relationship.

### 3.4. Illustrating a graph with multiple edges

~~~mermaid
flowchart LR
    A["An :Learner"]
    B["Binh :Learner"]
    N["NoSQL Fundamentals :Course"]

    A -->|FOLLOWS| B
    A -->|MENTORS| B
    B -->|FOLLOWS| A
    A -->|ENROLLED_IN · ENR-101| N
    A -->|ENROLLED_IN · ENR-205| N
~~~

In this diagram, each arrow is **a separate edge**. Do not collapse the two ENROLLED_IN occurrences into a single edge if the domain requires keeping history of both enrollments.

## 4. Edge properties: data belonging to the connection

### 4.1. What is an edge property?

In a property graph, an edge can contain **property name – value** pairs. For example:

~~~text
(An)-[:ENROLLED_IN {
    enrollmentId: 'ENR-205',
    term: '2026-Q4',
    enrolledAt: '2026-10-01',
    status: 'ACTIVE',
    progress: 0.25
}]->(NoSQL)
~~~

Here:

- **enrollmentId** distinguishes each enrollment occurrence.
- **term** indicates the academic term.
- **enrolledAt** indicates when participation started.
- **status** describes the state of the enrollment.
- **progress** is An's progress **within this specific enrollment**.

These fields are not properties of An alone, because An can take multiple courses or the same course in multiple terms. Nor are they properties of the NoSQL course alone, because each learner has different progress.

### 4.2. Rules for placing properties on nodes vs. edges

| Data | Should attach to | Reason |
|---|---|---|
| learnerId, name | Learner node | Describes the learner |
| courseId, title, difficulty | Course node | Describes the course |
| An's progress in NoSQL for term Q4 | ENROLLED_IN edge | Depends on the specific person, course, and enrollment |
| since when An followed Binh | FOLLOWS edge | Timestamp when the relationship formed |
| An's mentorRole toward Binh | MENTORS edge | Role within the specific relationship |
| mandatory on prerequisite relationship | REQUIRES edge | A course can have multiple prerequisites with different requirement levels |
| amount and transaction code of a transfer | TRANSFERRED_TO edge **or** Transfer node | Depends on tracing, history, and other linking needs |

Edge properties help express "**In what context does A have relationship R with B?**" without turning context-dependent attributes into global data on a single node.

### 4.3. Relationship weights and trust scores

Some problems assign **weight** or **score** to edges:

~~~text
(Skill A)-[:RELATED_TO {weight: 0.80}]->(Skill B)
(User A)-[:TRUSTS {score: 0.65}]->(User B)
~~~

Before using weights in an algorithm, define:

- Does a larger weight mean **closer**, **stronger**, **more expensive**, or **riskier**?
- What is the unit of measurement? What is the valid range?
- Can weights be negative?
- Who produces this value, and when is it updated?
- Should traversal choose the **fewest-hop path** or the **minimum total-weight path**?

A relationship with score = 0.8 does not automatically mean the "path cost" is 0.8. If an algorithm minimizes total cost, weights must carry cost semantics compatible with the chosen algorithm.

### 4.4. Data types and complex values

Depending on the DBMS, properties can be strings, numbers, booleans, dates/times, lists, or other supported types. Never assume every property graph lets you write an arbitrary deeply nested JSON object directly onto an edge.

Example in Cypher:

~~~cypher
SET r.enrolledAt = date('2026-10-01'),
    r.progress = 0.25,
    r.status = 'ACTIVE';
~~~

Complex structured attributes such as exam lists, score histories, certificate files, or payment receipts may require a **separate business node** or another storage system. An edge does not have to store the entire history of related activities.

## 5. Running example: relationships in a learning platform

### 5.1. Node and edge model

We use:

**Nodes:**

- Learner: learnerId, name.
- Course: courseId, title.

**Edges:**

- FOLLOWS: Learner → Learner, with since.
- MENTORS: Learner → Learner, with since and topic.
- ENROLLED_IN: Learner → Course, with enrollmentId, term, enrolledAt, status, progress.
- REQUIRES: Course → Course, with mandatory or minimumLevel if needed.

**Illustrative rules:**

1. Each Learner has a unique learnerId identifier.
2. Each Course has a unique courseId.
3. A Learner can follow many people and be followed by many people.
4. A pair of Learners has at most one **active** FOLLOWS edge in a given direction.
5. A Learner can have multiple ENROLLED_IN edges to the same Course if they belong to different enrollments.
6. enrollmentId identifies a single business enrollment; retries of the same enrollment must keep the same ID.
7. A course cannot be a prerequisite of itself, and the curriculum may prohibit prerequisite cycles.

Rules 4–7 are **business invariants that must be implemented**; they are not automatically guaranteed just by naming labels and edge types.

### 5.2. Creating nodes with Cypher

Example using MERGE to find or create by business identifier:

~~~cypher
MERGE (an:Learner {learnerId: 'L001'})
SET an.name = 'An';

MERGE (binh:Learner {learnerId: 'L002'})
SET binh.name = 'Binh';

MERGE (chi:Learner {learnerId: 'L003'})
SET chi.name = 'Chi';

MERGE (nosql:Course {courseId: 'C002'})
SET nosql.title = 'NoSQL Fundamentals';

MERGE (graph:Course {courseId: 'C003'})
SET graph.title = 'Graph Modeling';
~~~

Before running on real data, establish appropriate unique constraints. Example supported in modern Neo4j versions:

~~~cypher
CREATE CONSTRAINT learner_business_id IF NOT EXISTS
FOR (n:Learner)
REQUIRE n.learnerId IS UNIQUE;

CREATE CONSTRAINT course_business_id IF NOT EXISTS
FOR (n:Course)
REQUIRE n.courseId IS UNIQUE;
~~~

Using MERGE **does not by itself replace unique constraints under write contention**. Database-enforced uniqueness and specific transaction/write mechanisms must be designed explicitly.

### 5.3. Creating directed relationships with properties

~~~cypher
MATCH (an:Learner {learnerId: 'L001'})
MATCH (binh:Learner {learnerId: 'L002'})
MERGE (an)-[follow:FOLLOWS]->(binh)
ON CREATE SET follow.since = date('2026-09-15');
~~~

This statement expresses the intent of **one FOLLOWS edge from An to Binh**: when no matching relationship pattern exists, MERGE creates the edge; if one already exists, it matches the existing relationship. However, if the data already contains **multiple duplicate edges**, MERGE does not automatically clean them up. When concurrent requests try to create relationships, you must evaluate actual DBMS constraints and coordination.

Add another relationship type in the same direction:

~~~cypher
MATCH (an:Learner {learnerId: 'L001'})
MATCH (binh:Learner {learnerId: 'L002'})
MERGE (an)-[mentors:MENTORS]->(binh)
ON CREATE SET
    mentors.since = date('2026-09-20'),
    mentors.topic = 'NoSQL';
~~~

A single pair of nodes now has **two different edge types**. When asking "Who does An follow?", use only FOLLOWS; when asking "Who does An mentor?", use only MENTORS.

Add a follow relationship in the reverse direction:

~~~cypher
MATCH (an:Learner {learnerId: 'L001'})
MATCH (binh:Learner {learnerId: 'L002'})
MERGE (binh)-[follow:FOLLOWS]->(an)
ON CREATE SET follow.since = date('2026-10-01');
~~~

This is an independent FOLLOWS edge: Binh follows An starting from Binh's own timestamp.

### 5.4. Creating two parallel ENROLLED_IN edges

Example using distinct enrollmentId values to represent two study attempts:

~~~cypher
MATCH (an:Learner {learnerId: 'L001'})
MATCH (nosql:Course {courseId: 'C002'})
MERGE (an)-[e1:ENROLLED_IN {enrollmentId:'ENR-101'}]->(nosql)
ON CREATE SET
    e1.term = '2026-Q1',
    e1.enrolledAt = date('2026-01-10'),
    e1.status = 'COMPLETED',
    e1.progress = 1.0;

MATCH (an:Learner {learnerId: 'L001'})
MATCH (nosql:Course {courseId: 'C002'})
MERGE (an)-[e2:ENROLLED_IN {enrollmentId:'ENR-205'}]->(nosql)
ON CREATE SET
    e2.term = '2026-Q4',
    e2.enrolledAt = date('2026-10-01'),
    e2.status = 'ACTIVE',
    e2.progress = 0.25;
~~~

Both statements share the same start node, end node, and edge type, yet have **different enrollmentId** values, so they can create two distinct edges in a property graph that permits parallel edges.

**Limitation to note:** MERGE matches or creates a **relationship pattern between two already-bound nodes**; it does not by default guarantee global uniqueness of enrollmentId across all node pairs in the entire graph. If enrollmentId must be globally unique across the system, use an appropriate constraint/write mechanism; if direct support is unavailable, consider creating an Enrollment node with a unique business identifier.

Add a course dependency:

~~~cypher
MATCH (graph:Course {courseId:'C003'})
MATCH (nosql:Course {courseId:'C002'})
MERGE (graph)-[r:REQUIRES]->(nosql)
ON CREATE SET r.mandatory = true;
~~~

Creating a REQUIRES edge does not automatically check for cycles. If prerequisite cycles are forbidden, the application must perform cycle detection prior to writing and apply proper concurrency control.

## 6. Querying directed and multi-edge relationships with Cypher

### 6.1. Matching only one specific edge type

~~~cypher
MATCH (an:Learner {learnerId:'L001'})
      -[:FOLLOWS]->(other:Learner)
RETURN other.learnerId AS learnerId,
       other.name AS name;
~~~

This query does not retrieve MENTORS relationships. To read both types:

~~~cypher
MATCH (an:Learner {learnerId:'L001'})
      -[r:FOLLOWS|MENTORS]->(other:Learner)
RETURN other.learnerId AS learnerId,
       type(r) AS relationshipType;
~~~

If An both follows and mentors Binh, the second query can return **two rows** for Binh, one row per edge. That is the right result when listing **relationships**.

If you only want a list of unique people:

~~~cypher
MATCH (an:Learner {learnerId:'L001'})
      -[:FOLLOWS|MENTORS]->(other:Learner)
RETURN DISTINCT other.learnerId AS learnerId,
                other.name AS name;
~~~

**DISTINCT** removes duplicate rows in the query result; it does not delete or merge edges in the database.

### 6.2. Retrieving properties of each edge

~~~cypher
MATCH (an:Learner {learnerId:'L001'})
      -[enrollment:ENROLLED_IN]->(course:Course {courseId:'C002'})
RETURN enrollment.enrollmentId AS enrollmentId,
       enrollment.term AS term,
       enrollment.enrolledAt AS enrolledAt,
       enrollment.status AS status,
       enrollment.progress AS progress
ORDER BY enrollment.enrolledAt DESC;
~~~

With the sample data, the question "How many times did An take NoSQL?" returns both ENR-101 and ENR-205. Retrieving only courseId without binding a relationship variable loses the "two enrollments" distinction.

### 6.3. Counting edges vs. counting nodes are not the same

Suppose An enrolled twice in one course:

~~~cypher
MATCH (an:Learner {learnerId:'L001'})
      -[r:ENROLLED_IN]->(course:Course)
RETURN count(r) AS enrollmentCount,
       count(DISTINCT course) AS distinctCourseCount;
~~~

With the two ENROLLED_IN relationships An → NoSQL in the sample data:

| enrollmentCount | distinctCourseCount |
|---:|---:|
| 2 | 1 |

**count(r)** counts matched relationship occurrences; **count(DISTINCT course)** counts distinct course nodes. When multiple MATCH patterns are chained together, intermediate row counts can multiply, so you must control the counting unit or use subqueries.

To count unique learners currently taking course C002:

~~~cypher
MATCH (learner:Learner)-[r:ENROLLED_IN]->(course:Course {courseId:'C002'})
WHERE r.status = 'ACTIVE'
RETURN count(DISTINCT learner) AS activeLearnerCount;
~~~

This query counts **unique people**, not the number of active enrollments. If one person has two ACTIVE enrollments due to dirty data, count(DISTINCT learner) still returns one person; data integrity rules must be enforced separately.

### 6.4. Filtering by relationship properties

~~~cypher
MATCH (learner:Learner {learnerId:'L001'})
      -[r:ENROLLED_IN]->(course:Course)
WHERE r.status = 'ACTIVE'
  AND r.enrolledAt >= date('2026-09-01')
RETURN course.courseId, course.title,
       r.enrollmentId, r.enrolledAt
ORDER BY r.enrolledAt DESC;
~~~

This query depends on **edge properties**. If status were mistakenly placed on the Course node, filtering "L001's currently active courses" would become semantically wrong.

### 6.5. Traversing edges in reverse to find impact

~~~cypher
MATCH (dependent:Course)-[r:REQUIRES]->
      (required:Course {courseId:'C002'})
RETURN dependent.courseId, dependent.title,
       r.mandatory;
~~~

This pattern finds courses that have a REQUIRES edge **pointing toward** course C002. Only when multi-level indirect dependencies are needed should you expand to variable-length hops with bounds and traversal rules; a single directed edge is sufficient for direct questions.

### 6.6. Finding people who mutually follow each other and also have a mentoring relationship

~~~cypher
MATCH (a:Learner {learnerId:'L001'})
      -[:FOLLOWS]->(b:Learner)
      -[:FOLLOWS]->(a)
MATCH (a)-[mentor:MENTORS]->(b)
RETURN DISTINCT b.learnerId, b.name,
                mentor.since AS mentorSince;
~~~

The query requires **two opposite-direction FOLLOWS edges** and **one MENTORS edge from An to the partner**. This is an example of a composite relationship: the condition cannot be expressed accurately with a single `"related = true"` field.

### 6.7. Undirected patterns in queries still expose edge properties

~~~cypher
MATCH (a:Learner {learnerId:'L001'})
      -[r:FOLLOWS]-(other:Learner)
RETURN other.learnerId AS relatedLearner,
       r.since AS since;
~~~

If both An → Binh and Binh → An exist, the query can match both edges. To know **who is the follower**, you must preserve actual direction information rather than treating the two edges as a single symmetric relationship. In Cypher engines that support it, you can inspect the start and end nodes of an edge using the API's start/end node functions.

## 7. Temporal and stateful relationships

### 7.1. "Currently following" differs from "previously followed"

There are at least two ways to store FOLLOWS:

**Option A: Store only the current relationship**

~~~text
An starts following Binh  -> create FOLLOWS edge
An unfollows Binh         -> delete FOLLOWS edge
~~~

The advantage is simple current-state queries. The disadvantage: no history remains of when An previously followed Binh.

**Option B: Store relationships with validity intervals**

~~~text
(An)-[:FOLLOWS {
    relationId: 'F-101',
    validFrom: 2026-01-01,
    validTo: 2026-05-01
}]->(Binh)

(An)-[:FOLLOWS {
    relationId: 'F-205',
    validFrom: 2026-09-01,
    validTo: null
}]->(Binh)
~~~

Two edges of the same type can be valid here because they describe **two distinct follow periods**, yet the query "Who is An currently following?" must filter properly by validity time.

Example using date fields:

~~~cypher
MATCH (an:Learner {learnerId:'L001'})
      -[r:FOLLOWS]->(other:Learner)
WHERE r.validFrom <= date()
  AND (r.validTo IS NULL OR r.validTo > date())
RETURN DISTINCT other.learnerId, other.name;
~~~

The time convention in this example is **[validFrom, validTo)**: inclusive of the start date and exclusive of the end date. The business must explicitly decide whether to use timestamps or dates, timezones, and the meaning of null.

### 7.2. Preventing overlapping validity intervals

If business rules forbid two simultaneous FOLLOWS relationships between a pair of people, checking for duplicate relationId alone is insufficient. You must also prevent two time intervals from overlapping:

~~~text
F-101: [2026-01-01, 2026-06-01)
F-205: [2026-05-01, 2026-12-01)  -> overlaps during May
~~~

Overlap detection must check existing intervals and handle **concurrent write contention**. Checking in the application and then running CREATE is insufficient if two requests can both observe "none exists" before writing. You need transactions, coordination locks, constraints, or an intermediate-node design suitable for the chosen database.

### 7.3. Business time and system recording time

A relationship may require multiple timestamps:

- **occurredAt:** When the event happened in the real world.
- **recordedAt:** When the system received the information.
- **validFrom/validTo:** The interval during which the relationship is effective.
- **updatedAt:** When the stored information was last modified.

For example, an "unfollow" notification happens at 08:00, but network delay delivers it at 08:05. If only recordedAt is stored, historical point-in-time queries based on actual occurrence time can be wrong. Therefore, confirm which time axis each business question uses.

## 8. When should a relationship become a node?

### 8.1. Keep data on the edge when the link is simple enough

An edge with properties works well when:

- Input and output are two clear nodes.
- Data primarily describes the link between those two nodes.
- The relationship has relatively few properties and a simple lifecycle.
- Queries mainly traverse A → B or B → A.

For example, **FOLLOWS {since}** or **REQUIRES {mandatory}** is usually intuitive as an edge.

### 8.2. Use a business node when the link has its own lifecycle

An enrollment might contain:

- An enrollmentId code needing independent lookup.
- Separate invoices or payments.
- Lists of exams.
- An assigned instructor.
- Multiple renewals or status transitions.
- Certificate documents and reconciliation history.

In that case, an Enrollment node can be appropriate:

~~~mermaid
flowchart LR
    A["An :Learner"]
    E1["ENR-101 :Enrollment"]
    E2["ENR-205 :Enrollment"]
    C["NoSQL :Course"]
    P["PAY-9 :Payment"]
    A -->|HAS_ENROLLMENT| E1
    A -->|HAS_ENROLLMENT| E2
    E1 -->|FOR_COURSE| C
    E2 -->|FOR_COURSE| C
    P -->|PAYS_FOR| E2
~~~

In this model, Enrollment becomes an **entity with its own identity**. Instead of a single ENROLLED_IN edge carrying many properties, you have HAS_ENROLLMENT and FOR_COURSE edges linking the Enrollment node with Learner and Course.

### 8.3. Comparing the two modeling approaches

| Criterion | ENROLLED_IN edge with properties | Separate Enrollment node |
|---|---|---|
| Reading "who is taking which course" | Traverse one edge | Traverse through an intermediate node |
| Multiple enrollments in one course | Can use multiple edges if engine supports them | Create multiple Enrollment nodes with separate IDs |
| Payments linked to an enrollment | Hard to attach direct relationships to an edge in many models | Easy to link Payment → Enrollment |
| Complex change history | Requires versioning rules or supplementary events | Can link Enrollment to child event nodes |
| Model overhead | Fewer nodes and edges | Additional nodes, edges, and traversal hops |
| Independent business identity | Must manage via edge property or vendor mechanism | Managed via node property and standard constraints |

**Decision rule:** Promote a relationship to a node when it has an **independent identity and lifecycle**, multiple other objects need to reference it, or detailed history must be managed. Do not create an intermediate node just because an edge has two or three simple properties.

### 8.4. Payment example: multi-edge or transaction node?

An e-wallet records multiple money transfers:

~~~text
(Wallet A)-[:TRANSFERRED_TO {transactionId:'TX1', amount:100000}]->(Wallet B)
(Wallet A)-[:TRANSFERRED_TO {transactionId:'TX2', amount:50000}]->(Wallet B)
~~~

These two edges are two distinct transactions. Yet if each transaction links to a bank, payment method, reconciliation status, refunds, and receipts, creating a **Transfer** node with its own transactionId usually represents the business domain more completely. Consider edge volume, ledger immutability rules, and audit requirements.

## 9. Identifying and controlling multiple edges

### 9.1. Edges also need business identification

When the system allows parallel edges, knowing only (source, type, target) may not be enough to select the exact edge to update:

~~~text
An -[:ENROLLED_IN {enrollmentId:'ENR-101'}]-> NoSQL
An -[:ENROLLED_IN {enrollmentId:'ENR-205'}]-> NoSQL
~~~

A request to "Update progress for ENR-205" must match by **enrollmentId**, not just by node An and course NoSQL.

~~~cypher
MATCH (an:Learner {learnerId:'L001'})
      -[r:ENROLLED_IN {enrollmentId:'ENR-205'}]->
      (course:Course {courseId:'C002'})
SET r.progress = 0.50
RETURN r.enrollmentId, r.progress;
~~~

If an UPDATE query is under-constrained and matches both edges, the application can accidentally update multiple enrollments.

### 9.2. Internal identifiers and business identifiers

A graph database may assign an **internal identifier** to nodes/edges, which is useful for internal system processing. However, integrated applications should favor **stable business IDs** such as enrollmentId or transactionId for tracing and synchronization.

Never assume internal IDs:

- Remain unchanged across every import/export or data rebuild.
- Are unique outside the scope of the current database.
- Can be used long-term as cross-service join keys.

Business identifiers should have a clear scope (system-wide, per tenant, per course, etc.) and duplicate-prevention rules.

### 9.3. MERGE, CREATE, and unique constraints

In Cypher, **CREATE** creates a new relationship on every run. Therefore:

~~~cypher
MATCH (a:Learner {learnerId:'L001'})
MATCH (b:Learner {learnerId:'L002'})
CREATE (a)-[:FOLLOWS]->(b);
~~~

If re-run without proper guards, the snippet above can create duplicate FOLLOWS edges in the business domain.

**MERGE** matches or creates **the specified relationship pattern**, which is useful when you want a pattern reused. However, MERGE is not an automatic detector for all business duplicates across the entire system. Nor does it clean up pre-existing duplicate edges.

For edges with their own identity such as ENROLLED_IN, you must decide:

1. Which business key identifies **one enrollment**?
2. Which records can validly be created multiple times between the same two nodes?
3. Are two enrollments allowed to be ACTIVE simultaneously?
4. On retry, is the ID stable?
5. Is there a unique constraint on a relationship property or an intermediate node?

Support for **uniqueness constraints on relationship properties** varies by product, version, and edition. If strict guarantees under concurrent writes are required, verify actual product support; relying on application-only "MATCH then CREATE" logic risks TOCTOU race conditions.

### 9.4. Deleting one edge among multiple parallel edges

To remove **one** specific enrollment:

~~~cypher
MATCH (learner:Learner {learnerId:'L001'})
      -[r:ENROLLED_IN {enrollmentId:'ENR-205'}]->
      (course:Course {courseId:'C002'})
DELETE r;
~~~

If the business requires retaining history, hard deletion may be inappropriate. Instead, update status = 'CANCELLED' or a policy-defined inactive state. When deletion is genuinely needed, **select the exact relationship identity** so you do not accidentally delete every ENROLLED_IN edge between those two nodes.

Example of an overly broad statement:

~~~cypher
MATCH (learner:Learner {learnerId:'L001'})
      -[r:ENROLLED_IN]->
      (course:Course {courseId:'C002'})
DELETE r;
~~~

This statement matches and deletes **all ENROLLED_IN edges** between the two specified nodes within the matched dataset. It is only right if the business requirement truly intends to delete every enrollment link.

## 10. Avoiding row multiplication when combining multiple relationships

### 10.1. Row multiplication phenomenon

Suppose An has:

- 2 ENROLLED_IN edges to NoSQL.
- 3 HAS_BADGE edges to badges.

A query combining both edge types from An:

~~~cypher
MATCH (an:Learner {learnerId:'L001'})
      -[e:ENROLLED_IN]->(course:Course)
MATCH (an)-[b:HAS_BADGE]->(badge:Badge)
RETURN an.name, course.title, badge.name;
~~~

can produce **2 × 3 = 6 rows** for even a tiny dataset. If you then carelessly call count(e), the enrollment count gets multiplied by the badge count.

This is a consequence of **joining two relationship result sets**, not the database creating extra edges.

### 10.2. Counting each relationship type separately

One way to avoid distortion is to use subqueries or separate aggregation blocks:

~~~cypher
MATCH (an:Learner {learnerId:'L001'})
CALL {
  WITH an
  MATCH (an)-[e:ENROLLED_IN]->(:Course)
  RETURN count(e) AS enrollmentCount
}
CALL {
  WITH an
  MATCH (an)-[b:HAS_BADGE]->(:Badge)
  RETURN count(b) AS badgeCount
}
RETURN an.learnerId, enrollmentCount, badgeCount;
~~~

The example above uses subquery syntax common in certain Neo4j versions; variable-passing syntax into subqueries may differ in newer versions. The core idea is **counting over each relationship set before combining results**.

If you only need the count of distinct connected objects, use count(DISTINCT node) according to exact semantics. Do not use DISTINCT arbitrarily when the count of parallel edges itself is the information to preserve.

## 11. Query design and performance

### 11.1. Start from precisely identified nodes

Query:

~~~cypher
MATCH (learner:Learner {learnerId:'L001'})
      -[r:ENROLLED_IN]->(course:Course)
RETURN course.title, r.status;
~~~

has a clear starting point learnerId. An appropriate constraint/index on learnerId locates the starting node; the database then traverses its incident ENROLLED_IN edges.

Conversely, a query finding **all** ACTIVE ENROLLED_IN edges across the entire graph without a starting filter may have to scan a huge number of edges, even though it filters on one property.

### 11.2. High-degree nodes

A popular account may have millions of incident FOLLOWED_BY/FOLLOWS edges; a popular course may have millions of incoming ENROLLED_IN edges. Potential issues include:

- Neighbor traversal produces large intermediate results.
- Counting or sorting by edge properties becomes expensive.
- Storing unbounded history with parallel edges attaches too many edges to a single node.
- Multi-hop queries passing through a hub node can expand candidate counts very rapidly.

Depending on requirements, solutions include bounding hop depth, filtering edge types, pagination, using suitable properties and indexes, precomputing statistics, or using event nodes and dedicated history stores.

### 11.3. Do not expand all edges when only one type is needed

Example recommending courses from people An follows:

~~~cypher
MATCH (an:Learner {learnerId:'L001'})
      -[:FOLLOWS]->(other:Learner)
      -[e:ENROLLED_IN]->(course:Course)
WHERE e.status = 'ACTIVE'
RETURN course.courseId, count(DISTINCT other) AS followingLearners
ORDER BY followingLearners DESC;
~~~

The query traverses only FOLLOWS and then ENROLLED_IN, without mixing in MENTORS or REQUIRES. When multiple parallel ENROLLED_IN edges exist between the same learner and course, **count(DISTINCT other)** avoids counting one person multiple times in the metric for followed learners taking that course.

If the goal is counting **enrollment occurrences**, change the aggregation accordingly. Deciding whether to count edges or nodes is a business decision.

### 11.4. Are edge properties always indexed?

No. Placing enrolledAt or status on an edge does not automatically mean queries filtering on that field will be fast in every graph database. Support for relationship property indexes, how indexes are used, and write overhead vary by product and version.

For global time-range searches, sometimes an Enrollment node model with an index on enrolledAt is a better fit. Use query plans, expected data volume, and real access patterns to decide.

### 11.5. Questions that guide proper design

| Question | Design impact |
|---|---|
| Do we need to know the reverse direction? | Determines edge type and traversal pattern |
| Can there be multiple edges between the same two nodes? | Requires an identity for each relationship |
| Are multiple edges valid or duplicate write errors? | Uniqueness and idempotency rules |
| Does an attribute belong to the person, course, or attempt? | Where to place the property |
| Does the edge have a lifecycle, history, or child events? | Simple edge vs. Enrollment node |
| Are there global queries by relationship properties? | Indexes or supplementary read model |
| How many edges can one node accumulate? | Degree estimation, hot nodes, and pagination |
| At what point in time must data be accurate? | validFrom/validTo, recordedAt, and consistency |
| Are there concurrent writes or retries? | Atomic mechanisms and deduplication |

## 12. Invariants and guarantees in graph NoSQL systems

A clean model does not automatically guarantee valid data. Write down the **invariants** the application must uphold.

### 12.1. Direction invariants

For REQUIRES, the rule might be:

~~~text
Course A REQUIRES Course B
=> A depends on B.
=> Never create an extra reverse edge B REQUIRES A just to query the reverse direction.
~~~

If business rules forbid circular dependencies, run cycle detection before adding an edge and enforce appropriate check/write safety under concurrent editors. Checking "no path currently exists from B to A" and then creating A → B can suffer a race condition if someone else is concurrently adding links.

### 12.2. Edge multiplicity invariants

Example rules:

~~~text
Current FOLLOWS:
  at most 1 edge per (followerId, followedId)

ENROLLED_IN:
  multiple edges per (learnerId, courseId) are allowed,
  but each enrollmentId must represent exactly one enrollment
~~~

Actual enforcement guarantees depend on supported constraints, transactions, and how every write path is implemented. Without an appropriate unique constraint under concurrent writes, a MATCH-then-CREATE check can allow two concurrent requests to both create an edge.

### 12.3. State transition invariants

An enrollment might transition:

~~~text
PENDING -> ACTIVE -> COMPLETED
                  -> CANCELLED
~~~

The application might forbid transitioning from COMPLETED back to PENDING. If two processes update progress/status concurrently, use conditional state/version checks, transactions, or appropriate optimistic concurrency control rather than reading and blindly overwriting.

### 12.4. Deleting nodes and connected relationships

If a Course node is deleted, its connected ENROLLED_IN and REQUIRES relationships must be handled. Some systems provide mechanisms to delete a node along with its incident edges; for example, Neo4j has `DETACH DELETE`. Yet technical deletion does not replace business policy: do learning history, certificates, or audit logs need to be retained?

For entities with important history, **deactivating or archiving history** may be better than hard deletion. Distinguish current active data from historical records.

## 13. Distinguishing property graphs from RDF and other models

In a **property graph**, you typically have:

~~~text
(An:Learner)-[:FOLLOWS {since: date}]->(Binh:Learner)
~~~

A relationship is a typed edge object that can hold properties. Depending on the engine, multiple edges can connect the same pair of nodes.

In **RDF**, data is expressed through **subject – predicate – object** triples:

~~~text
An   follows   Binh
~~~

RDF has ways to represent metadata about statements/relationships, though it is not identical to attaching properties directly onto an edge as in a property graph. In a basic RDF model, expressing multiple occurrences of "An followed Binh during different periods" usually requires event resources or additional structures to distinguish occurrences.

This matters when migrating data between systems: you cannot automatically assume **an edge with properties and identity** maps losslessly to **a single RDF triple**, or vice versa.

## 14. Common modeling mistakes

| Mistake | Consequence | Better approach |
|---|---|---|
| Reading An FOLLOWS Binh as bidirectional | Recommends wrong followers | Preserve source, target, and direction |
| Traversing FOLLOWS undirected and concluding mutual following | Confuses one-way with mutual relationships | Check both opposing directed edges |
| Merging FOLLOWS and MENTORS into one "RELATED" edge | Loses semantics of each relationship kind | Use clear, distinct edge types |
| Collapsing two enrollments in the same course into one edge | Loses per-attempt history and status | Use multiple edges with enrollmentId or Enrollment nodes |
| Creating duplicate FOLLOWS edges on retries | Wrong counts and duplicate traversals | Design uniqueness and idempotency |
| Putting progress on the Course node | Everyone incorrectly shares progress | Place it on ENROLLED_IN / Enrollment |
| Overwriting edges without specifying enrollmentId | Accidentally updates or deletes multiple enrollments | Target the exact relationship identity |
| Counting count(r) and interpreting it as headcount | One person with multiple edges gets counted repeatedly | Use count(DISTINCT learner) for unique people |
| Using DISTINCT when transaction count is needed | Loses multiplicity information | Count edges/IDs per true requirement |
| Storing only current state when history is required | Cannot answer "as of time T" queries | Store validity intervals or historical events |
| Checking MATCH then CREATE and assuming duplicates are impossible | Race condition under concurrent writes | Use constraints/transactions or coordination points |
| Dumping entire payment history onto an edge | Edge becomes bloated, hard to link other entities | Use dedicated transaction/record nodes when needed |
| Assuming all property graphs share identical property types and unique constraints | Invalid syntax or missing guarantees | Verify exact product version capabilities |

## 15. Practice exercises: relationships between users and courses

### Exercise 1. Identify types of multi-edges

Given data:

~~~text
(An)-[:FOLLOWS]->(Binh)
(An)-[:MENTORS]->(Binh)
(Binh)-[:FOLLOWS]->(An)
(An)-[:ENROLLED_IN {enrollmentId:'E1'}]->(NoSQL)
(An)-[:ENROLLED_IN {enrollmentId:'E2'}]->(NoSQL)
~~~

Tasks:

1. Count the edges between An and Binh, pointing out different-type pairs and opposite-direction pairs.
2. Count the edges between An and NoSQL and explain why they can be valid.
3. Write the business reading of each edge without losing direction information.
4. If E1 and E2 represent identical content with two codes caused by a retry, how should the design change?

**Hint:** There are three edges between An and Binh; there are two parallel edges from An to NoSQL. E1/E2 are valid if they represent two genuine enrollments. If they came from one retried request, use a stable operation/enrollment identifier and deduplication at the write boundary.

### Exercise 2. Distinguish counting people from counting enrollments

A course has the data:

~~~text
An   -[:ENROLLED_IN {id:'E1', status:'COMPLETED'}]-> NoSQL
An   -[:ENROLLED_IN {id:'E2', status:'ACTIVE'}]-> NoSQL
Binh -[:ENROLLED_IN {id:'E3', status:'ACTIVE'}]-> NoSQL
Chi  -[:ENROLLED_IN {id:'E4', status:'ACTIVE'}]-> NoSQL
~~~

Questions:

1. How many total **enrollments** are there?
2. How many **distinct people** have ever enrolled?
3. How many **distinct people** currently have an ACTIVE enrollment?
4. Write illustrative Cypher queries for each count.

**Hint:** Total enrollments is 4, distinct people ever enrolled is 3, and people with an ACTIVE enrollment is 3. To count unique people, apply DISTINCT on the learner node. To count enrollments, count relationships or enrollmentIds according to the design.

### Exercise 3. Design temporal relationships

An followed Binh from January to April, unfollowed, and then followed again starting in September.

1. Represent this using a current edge plus event history **or** two edges with validFrom/validTo.
2. Write the rule determining "currently following on date T".
3. Identify the case where two intervals overlap.
4. Explain why "check that no ACTIVE edge exists and then CREATE" is insufficient under multiple concurrent writers.

### Exercise 4. Edge with properties or Transfer node?

In a payment application, an account can transfer money to the same recipient account multiple times. A transaction has:

~~~text
transactionId, amount, currency, createdAt,
status, bankReference, refundIds, evidenceUrl
~~~

Design two alternatives:

- Multiple TRANSFERRED_TO edges directly connecting two accounts and carrying properties.
- A Transfer node linked to the sender account, receiver account, and refund events.

Compare history querying, identification, reconciliation, deletion/anonymization, and links to refunds. Explain your choice for a system requiring auditing.

**Hint:** When a transaction has an ID, lifecycle, and multiple other objects linking to it, a Transfer node usually makes detailed relationship management easier. Direct edges can still be suitable for simple traversal paths or prepared relationship analytics models.

### Exercise 5. Read and fix a query

Suppose An has two ENROLLED_IN edges to NoSQL. Consider the query:

~~~cypher
MATCH (an:Learner {learnerId:'L001'})
      -[r:ENROLLED_IN]->(course:Course {courseId:'C002'})
SET r.status = 'CANCELLED';
~~~

1. How many edges could this query update?
2. If you only want to cancel E2, what condition must be added?
3. If history must not be deleted, should DELETE be used?

**Hint:** The query can update every matching edge between An and NoSQL. To cancel only E2, filter by enrollmentId = 'E2'. If history must be preserved, update status and validity timestamps per business rules instead of hard deleting.

## 16. Deliverables when designing relationships

After analyzing a business graph, you should produce a specification table for each relationship type:

| Specification field | Example |
|---|---|
| Name and statement | ENROLLED_IN: Learner enrolls in Course |
| Direction | Learner → Course |
| Valid source/target nodes | Learner, Course |
| Are multiple edges for the same pair allowed? | Yes, if enrollmentIds differ and they are separate study attempts |
| Edge identity | enrollmentId |
| Mandatory properties | enrolledAt, status |
| Optional properties | term, progress, completionAt |
| Uniqueness rule | enrollmentId must not be reused outside its scope |
| Temporal rule | Retain history, determine active validity status |
| Deletion rule | Cancel status instead of hard delete when auditing is required |
| Primary queries | Active courses, enrollment history, learner/attempt counts |
| Write concurrency | Mechanisms preventing retries from duplicating or overwriting old state |

**Key takeaway:** A graph edge is not merely a "connecting line". **Direction** expresses who acts on whom; **edge type** expresses what action or relationship it represents; **edge multiplicity** expresses how many independent relationships exist; and **edge properties** capture the context, state, and history of each relationship. Only when these four elements are modeled according to business rules and properly protected at write time can graph queries accurately answer both "who relates to whom" and "how, how many times, and when".
