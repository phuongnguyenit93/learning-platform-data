# Graph Model: Nodes, Edges, Properties, and Relationship Traversals

## 1. What Problem Does the Graph Data Model Solve?

When designing a NoSQL database, you have multiple ways to represent the same business domain. Customer and order data may fit the document model; key-based lookups may fit the key–value model. However, when the primary need is **exploring chained connections across many objects**, the **graph data model** is worth considering.

For example, an online learning platform needs to answer:

- Which learners is learner A following?
- Which courses are the people A follows taking that A has not yet enrolled in?
- Which prerequisites does a course require, including indirect prerequisites?
- If a skill in the curriculum is adjusted, which courses might be affected through the dependency chain?
- Through whom are two learners connected, within at most how many hops?

In these questions, **the relationships and paths between objects** matter just as much as the content of each object. Instead of merely storing a set of independent records, the graph model represents objects as **nodes**, connections as **edges/relationships**, and descriptive data as **properties**. Moving from one node to related nodes across one or more edges is called a **graph traversal**.

After this lesson, you will be able to identify nodes, edges, and properties from business requirements; describe relationship direction and types; distinguish breadth-first from depth-first traversal; write relationship query patterns; and recognize key design decisions when using a graph database.

> **Scope:** This article focuses on the **property graph**, a widespread model in the graph database ecosystem. Query examples use **illustrative Cypher syntax**, commonly seen in Neo4j. Specific features and syntax depend on the DBMS and version; the concepts of nodes, edges, properties, and traversals are independent of any single product.

## 2. What Components Make Up a Graph?

A mathematical graph is described by a set of vertices and a set of edges: **G = (V, E)**. When modeling business data, we typically add labels, edge types, properties, and constraints.

### 2.1. Node (Vertex): An Identifiable Object

A node represents an object such as a learner, course, skill, product, location, or account.

Example of a learner node:

~~~text
(L001: Learner)
  learnerId = "L001"
  name      = "An"
  joinedAt  = "2026-09-01"
~~~

A node typically has:

- **Business identifier:** For example, `learnerId`. This identifier should be stable and checked for uniqueness within the required scope.
- **Label:** For example, `Learner`, `Course`, `Skill` to describe the object kind. Some databases allow a node to have multiple labels.
- **Properties:** Key–value pairs such as `name`, `level`, `createdAt`.

A label is not an identifier. Two nodes sharing the `Learner` label are still two distinct learners. An internal ID assigned by the DBMS does not necessarily substitute for a business identifier when integrating or reloading data.

### 2.2. Edge (Relationship): A Connection Between Nodes

An edge connects two nodes, expressing a business fact or link. In a property graph, an edge typically has:

- **Start node** and **end node**.
- **Relationship type:** `FOLLOWS`, `ENROLLED_IN`, `REQUIRES`, `COVERS`.
- **Direction:** A following B does not mean B follows A.
- **Own properties:** For example, `enrolledAt`, `status`, or `progress` on a course enrollment relationship.

An edge can be visualized as:

~~~text
(An:Learner)-[:ENROLLED_IN {
    enrolledAt: "2026-10-01",
    progress: 0.65
}]->(NoSQL:Course)
~~~

Here, **progress = 0.65** describes **An's progress in the NoSQL course**, rather than an intrinsic property of An or of the course.

Some databases allow **multiple edges of the same type between the same pair of nodes**. Whether to permit or prevent such edges is a decision driven by business requirements and the product's constraint mechanisms.

### 2.3. Properties: Data Attached to Nodes or Edges

Properties are typically represented as key–value pairs. In the example:

| Location | Property | Meaning |
|---|---|---|
| Node Learner | learnerId | Learner identifier |
| Node Learner | name | Display name |
| Node Course | courseId, title, level | Course identifier, title, and difficulty |
| Node Skill | skillCode, name | Skill code and skill name |
| Edge ENROLLED_IN | enrolledAt, progress | Enrollment date and a learner's progress in a course |
| Edge REQUIRES | mandatory | Whether the prerequisite is mandatory or recommended |
| Edge FOLLOWS | since | Date when following began |

A property must be placed where it reflects the **true business owner**. Placing `progress` on the `Course` node is wrong if each learner has a different progress value. In practice, a relationship with a complex lifecycle or history (multiple enrollments, cancellations then re-enrollments, certificate issuance, etc.) is sometimes better modeled as a **separate event/enrollment node**, rather than cramming everything onto one edge.

### 2.4. How Do Nodes, Edges, and Properties Differ?

| Criterion | Node | Edge | Property |
|---|---|---|---|
| Purpose | Represents an entity or event | Represents a link between two nodes | Describes a node or edge |
| Has endpoints? | Not required | Yes | No |
| Queryable independently? | Usually yes | Can be matched by type/direction/properties | Usually via owning node or edge |
| Example | Course NoSQL | An ENROLLED_IN NoSQL | progress = 0.65 |
| Decisions to consider | Identity, labels, lifecycle | Direction, type, cardinality, history | Data type, requiredness, placement |

## 3. End-to-End Example: Learning Platform Graph

Suppose the system has four learners An, Binh, Chi, and Dung; three courses Java Fundamentals, NoSQL Fundamentals, and Graph Database; and several skills.

Relationship types:

- **FOLLOWS:** A learner follows another learner.
- **ENROLLED_IN:** A learner enrolls in a course.
- **REQUIRES:** A course requires completing or mastering another course beforehand.
- **COVERS:** A course teaches a skill.

Illustrative diagram:

~~~mermaid
flowchart LR
    A["An · Learner"]
    B["Binh · Learner"]
    C["Chi · Learner"]
    J["Java Fundamentals · Course"]
    N["NoSQL Fundamentals · Course"]
    G["Graph Database · Course"]
    S["Graph Traversal · Skill"]

    A -->|FOLLOWS| B
    B -->|FOLLOWS| C
    A -->|ENROLLED_IN| J
    B -->|ENROLLED_IN| N
    C -->|ENROLLED_IN| G
    G -->|REQUIRES| N
    G -->|COVERS| S
~~~

From the diagram we can read:

1. An follows Binh; Binh follows Chi. Therefore, Chi can be reached by An **across two follow hops**, though that does not mean An directly follows Chi.
2. Binh is taking NoSQL Fundamentals; An has not taken that course in the sample data. This can be a **recommendation candidate** when suggesting courses from people An follows.
3. Graph Database requires NoSQL Fundamentals. To check all prerequisites of Graph Database, we must traverse **REQUIRES edges**, potentially across multiple levels.
4. The Graph Traversal skill is covered by Graph Database. To find courses teaching this skill, we can traverse **against the direction of the COVERS edge** from the `Skill` node to `Course`.

The diagram only shows illustrative edges; it does not assert that other people or courses do not exist. In a real system, the absence of an edge might mean the relationship does not exist, has not synced yet, is not permitted to be viewed, or data is incomplete.

### 3.1. Cardinality and Relationship Rules

A graph still requires business rules similar to relational modeling:

| Relationship | Example cardinality | Rules |
|---|---|---|
| Learner FOLLOWS Learner | Many-to-many | Decide whether self-follows are allowed; whether duplicate edges must be prevented |
| Learner ENROLLED_IN Course | Many-to-many | May need statuses ACTIVE, COMPLETED, CANCELLED |
| Course REQUIRES Course | Many-to-many | Must detect dependency cycles if the curriculum forbids loops |
| Course COVERS Skill | Many-to-many | One course teaches many skills; one skill can appear in many courses |

Being **many-to-many** does not mean you must create a join table as in relational systems. Edges themselves can represent that relationship. However, if the relationship has many sub-events or is accessed as an independent object, there is still good reason to use an intermediate node.

## 4. Edge Direction, Edge Types, and Relationship Semantics

### 4.1. Edge Direction Cannot Be Ignored

A directed relationship is expressed as:

~~~text
(An)-[:FOLLOWS]->(Binh)
~~~

The true statement is **An follows Binh**. The statement **Binh follows An** cannot be inferred from this edge.

Some relationships are symmetric in business meaning, such as "is friends with." They can be represented by a single relationship type with an agreed directional convention, by two edges in opposite directions, or by another design suited to query capabilities. Most important is **consistent data rules**, especially during ingestion, updates, and deletions.

### 4.2. Edge Type Is Semantics, Not Just a Line

Between the same two objects there can be multiple distinct relationships:

~~~text
(An)-[:FOLLOWS]->(Binh)
(An)-[:MENTORS]->(Binh)
~~~

A path along `FOLLOWS` edges does not automatically answer a question about `MENTORS`. When designing a traversal, specify the **set of allowed edge types to traverse**, rather than grabbing every neighbor in the graph.

### 4.3. Query Direction vs. Storage Direction

If an edge is stored as:

~~~text
(GraphDatabase)-[:REQUIRES]->(NoSQL)
~~~

then:

- Traverse **outgoing REQUIRES** from `GraphDatabase` to `NoSQL` to find prerequisites.
- Traverse **incoming REQUIRES** from `NoSQL` to `GraphDatabase` to find courses that depend on `NoSQL`.

It is unnecessary to store a redundant `IS_PREREQUISITE_OF` edge in the opposite direction if the DBMS supports reverse-direction traversal. Duplicating both directions creates synchronization drift risks without careful management.

## 5. What Is a Graph Traversal?

**Graph traversal** is the process of starting at one or more nodes and following edges that satisfy conditions to find target nodes, edges, or paths.

A traversal is typically defined by:

1. **Start node:** For example, `Learner` with `learnerId = L001`.
2. **Direction:** Outgoing, incoming, or both.
3. **Edge types:** `FOLLOWS`, `ENROLLED_IN`, `REQUIRES`, etc.
4. **Path length:** One hop, two hops, or within 1–3 hops.
5. **Filters:** Only `ACTIVE` courses, only edges created after a timestamp, only nodes the user is authorized to view.
6. **Uniqueness/loop rules:** Are previously visited nodes/edges allowed to repeat?
7. **Output and ordering:** Return nodes, full paths, distances, top N, or a deduplicated set.

### 5.1. Single-Hop, Multi-Hop, and Neighborhoods

A **neighbor** node is a node directly connected via a qualifying edge. Traversing:

~~~text
An --FOLLOWS--> Binh --FOLLOWS--> Chi
~~~

- 1 hop from An: Binh.
- 2 hops along `FOLLOWS`: Chi.
- Within at most 2 hops: Binh and Chi.

Results can differ between **exactly two hops** and **at most two hops**, or if returning to the start node is disallowed. Two people may also be connected via multiple distinct paths, so you must decide whether to return each person once or all paths.

### 5.2. Paths, Cycles, and Length

A **path** is a sequence of nodes connected by valid edges. **Path length in hops** is the number of edges along the sequence, not the number of nodes. The path `An → Binh → Chi` has length 2.

A **cycle** occurs when a path returns to an already-visited node. For example:

~~~text
An -> Binh -> Chi -> An
~~~

If a query allows traversing unbounded cycles, the number of possibilities can explode. Therefore, when traversing cyclic relationships, define depth bounds and non-repetition rules for nodes/edges. Different DBMSs may apply different "valid path" rules: edge uniqueness, node uniqueness, or allowing repeats in specific modes.

### 5.3. Node Degree and Supernodes

The **degree** of a node is the number of incident edges. In a directed graph:

- **In-degree:** Number of incoming edges.
- **Out-degree:** Number of outgoing edges.

For example, a popular learner may have hundreds of thousands of `FOLLOWS` edges; that is a very high-degree node. Such nodes often generate vast numbers of candidates during traversal and consume heavy resources. When designing queries, never assume every node has few neighbors.

## 6. Two Common Traversal Strategies: BFS and DFS

### 6.1. Breadth-First Search (BFS)

BFS explores nodes at distance 1 first, then distance 2, distance 3, and so on from the start node. The standard data structure used is a **queue**.

Consider the graph:

~~~text
          B ---- D
         /        \
        A          F
         \        /
          C ---- E
~~~

Starting from A and visiting neighbor B before C, one possible BFS order is:

~~~text
A, B, C, D, E, F
~~~

The exact order among nodes at the same level depends on neighbor iteration order and implementation. BFS has an important property: **in an unweighted graph, BFS finds the fewest-hop path from the start node to reachable nodes**, provided every edge counts as one step and the traversal adheres to the problem's constraints.

Pseudocode:

~~~text
function BFS(start):
    queue = [(start, 0)]
    visited = {start}

    while queue is not empty:
        (current, depth) = pop_front(queue)
        process(current, depth)

        for next in outgoing_neighbors(current):
            if next not in visited:
                visited.add(next)
                push_back(queue, (next, depth + 1))
~~~

Suitable for finding people within at most 2 degrees of connection, computing hop distances, or expanding outward from closest to farthest.

### 6.2. Depth-First Search (DFS)

DFS explores deeply along one branch before backtracking to try another branch. The typical structure is a **stack** or recursive calls.

For the same graph, one possible DFS order is:

~~~text
A, B, D, F, E, C
~~~

Pseudocode:

~~~text
function DFS(start):
    stack = [start]
    visited = {}

    while stack is not empty:
        current = pop(stack)

        if current in visited:
            continue

        visited.add(current)
        process(current)

        for next in outgoing_neighbors(current):
            if next not in visited:
                push(stack, next)
~~~

DFS is often useful for exploring connected components, cycle detection (with appropriate visitation states), dependency traversal, or finding a qualifying path. **Plain DFS does not guarantee finding the fewest-edge path.**

### 6.3. Comparing BFS and DFS

| Criterion | BFS | DFS |
|---|---|---|
| Strategy | Explore level by level in increasing depth | Go deep then backtrack |
| Typical data structure | Queue | Stack or recursion |
| Fewest-hop path in unweighted graph | Yes, when implemented properly | Not guaranteed |
| Practical memory usage | Can be large if one level is very wide | Usually depends on depth and active branches; can still be large |
| Common applications | Social distance, k-hop neighborhood | Cycle detection, dependency exploration, path finding |

If a graph is represented with adjacency lists and the entire connected component is traversed, both BFS and DFS typically have time complexity **O(|V| + |E|)**, where |V| is the number of nodes and |E| is the number of edges examined. Memory depending on implementation can be **O(|V|)**. This is a foundational algorithmic result; query performance in a real database is also shaped by filters, indexes, storage access cost, parallelization, and result set size.

### 6.4. How Does Weighted Shortest Path Differ?

When each edge carries a **weight** such as cost, distance, or time, "fewest edges" is not necessarily "cheapest."

~~~text
A --(10)--> B
A --(2)--> C --(2)--> B
~~~

The path `A → B` has one edge with total weight 10. The path `A → C → B` has two edges with total weight 4.

- **BFS** fits when all edges have equal cost, or only hop count matters.
- **Dijkstra's algorithm** can find the minimum total weight path when edge weights are non-negative.
- With negative weights or special constraints, a different suitable algorithm is needed; do not assume Dijkstra handles every case.

Before searching for "the shortest path," clarify **shortest by hop count, total cost, total time, or another criterion**.

## 7. Representation and Querying with Illustrative Cypher

Cypher is a graph pattern query language. The examples below use syntax familiar from Neo4j to show how to translate business questions into relationship patterns. They are standalone examples over a small dataset and may need minor adjustments depending on your version.

### 7.1. Creating Nodes and Edges

First create learner and course nodes; use `MERGE` on business keys so scripts can be re-run without accidentally creating duplicate nodes for the same key.

~~~cypher
MERGE (an:Learner {learnerId: 'L001'})
SET an.name = 'An';

MERGE (binh:Learner {learnerId: 'L002'})
SET binh.name = 'Binh';

MERGE (chi:Learner {learnerId: 'L003'})
SET chi.name = 'Chi';

MERGE (java:Course {courseId: 'C001'})
SET java.title = 'Java Fundamentals';

MERGE (nosql:Course {courseId: 'C002'})
SET nosql.title = 'NoSQL Fundamentals';

MERGE (graph:Course {courseId: 'C003'})
SET graph.title = 'Graph Database';
~~~

Create the relationships:

~~~cypher
MATCH (an:Learner {learnerId: 'L001'})
MATCH (binh:Learner {learnerId: 'L002'})
MERGE (an)-[follow:FOLLOWS]->(binh)
SET follow.since = date('2026-09-15');

MATCH (binh:Learner {learnerId: 'L002'})
MATCH (chi:Learner {learnerId: 'L003'})
MERGE (binh)-[:FOLLOWS]->(chi);

MATCH (an:Learner {learnerId: 'L001'})
MATCH (java:Course {courseId: 'C001'})
MERGE (an)-[e:ENROLLED_IN]->(java)
SET e.enrolledAt = date('2026-10-01'),
    e.progress = 0.65;

MATCH (binh:Learner {learnerId: 'L002'})
MATCH (nosql:Course {courseId: 'C002'})
MERGE (binh)-[e:ENROLLED_IN]->(nosql)
SET e.enrolledAt = date('2026-10-03'),
    e.progress = 0.30;

MATCH (graph:Course {courseId: 'C003'})
MATCH (nosql:Course {courseId: 'C002'})
MERGE (graph)-[:REQUIRES]->(nosql);
~~~

In Cypher:

- **(n:Label)** represents a node with label `Label`.
- **-[:TYPE]->** represents a relationship of type `TYPE` directed from left to right.
- **MATCH** finds a pattern; **MERGE** matches or creates a pattern; **SET** updates properties.
- The condition **{learnerId: 'L001'}** identifies the start node. In production, use query parameters to pass input from the application rather than string concatenation.

**Note on uniqueness:** `MERGE` does not completely substitute for database-level uniqueness constraints under concurrent requests. If `learnerId` or `courseId` must be unique, define a constraint or equivalent mechanism supported by the DBMS.

Example Cypher constraint in Neo4j:

~~~cypher
CREATE CONSTRAINT learner_id_unique IF NOT EXISTS
FOR (l:Learner)
REQUIRE l.learnerId IS UNIQUE;
~~~

Similarly, a uniqueness constraint can be defined for `courseId`. Before adding a constraint to existing data, clean up duplicate records.

### 7.2. Finding Direct Relationships: One Hop

"Who is An following?"

~~~cypher
MATCH (an:Learner {learnerId: 'L001'})-[:FOLLOWS]->(other:Learner)
RETURN other.learnerId AS learnerId, other.name AS name
ORDER BY name;
~~~

The pattern **-[:FOLLOWS]->** specifies traversing only `FOLLOWS` edges directed from An to the followed person. If the question is "who follows An," reverse the arrow direction:

~~~cypher
MATCH (follower:Learner)-[:FOLLOWS]->(an:Learner {learnerId: 'L001'})
RETURN follower.learnerId, follower.name;
~~~

### 7.3. Two-Hop Traversal: Friends of Friends

~~~cypher
MATCH (an:Learner {learnerId: 'L001'})
      -[:FOLLOWS]->(:Learner)
      -[:FOLLOWS]->(candidate:Learner)
WHERE candidate <> an
RETURN DISTINCT candidate.learnerId AS learnerId,
                candidate.name AS name;
~~~

**DISTINCT** removes duplicate results if the same person is reachable along multiple paths. The predicate `candidate <> an` avoids recommending the current user themselves if the data contains cycles.

To recommend only people not already followed by An, add a condition excluding a direct edge:

~~~cypher
MATCH (an:Learner {learnerId: 'L001'})
      -[:FOLLOWS]->(:Learner)
      -[:FOLLOWS]->(candidate:Learner)
WHERE candidate <> an
  AND NOT EXISTS {
      MATCH (an)-[:FOLLOWS]->(candidate)
  }
RETURN DISTINCT candidate.learnerId, candidate.name;
~~~

### 7.4. Traversing Across Multiple Relationship Types: Course Recommendations

"Which courses are the people An follows taking that An has not enrolled in?"

~~~cypher
MATCH (an:Learner {learnerId: 'L001'})
      -[:FOLLOWS]->(friend:Learner)
      -[:ENROLLED_IN]->(course:Course)
WHERE NOT EXISTS {
    MATCH (an)-[:ENROLLED_IN]->(course)
}
RETURN course.courseId AS courseId,
       course.title AS title,
       count(DISTINCT friend) AS followingCount
ORDER BY followingCount DESC, title
LIMIT 10;
~~~

The traversal uses the chain **FOLLOWS → ENROLLED_IN**, rather than traversing every edge type. The count represents **the number of people An follows who are enrolled in that course** in the dataset. That is only an initial recommendation signal; it does not prove course quality or that the user definitely wants to take the course.

If only active enrollments should count, the model needs a status property on `ENROLLED_IN` edges and a corresponding filter.

### 7.5. Variable-Length Relationships: Multi-Level Prerequisites

"What are the direct or indirect prerequisites of the Graph Database course, up to five levels deep?"

~~~cypher
MATCH (graph:Course {courseId: 'C003'})
      -[:REQUIRES*1..5]->(prerequisite:Course)
RETURN DISTINCT prerequisite.courseId,
                prerequisite.title;
~~~

In this variable-length syntax, **\*1..5** means traversing between one and five `REQUIRES` edges. This is standard classic Cypher syntax; newer versions or query standards may offer alternative syntax.

If you want the **specific dependency paths** rather than only the set of prerequisite courses:

~~~cypher
MATCH path = (graph:Course {courseId: 'C003'})
             -[:REQUIRES*1..5]->(prerequisite:Course)
RETURN path
LIMIT 20;
~~~

Note: one node may appear at the end of many different paths. The number of **paths** can grow much faster than the number of **distinct result nodes**, especially when there are many branches and cyclic relationships.

### 7.6. Shortest Path by Hop Count

"Through how many `FOLLOWS` relationships are An and Chi connected, allowing traversal in either direction, capped at six edges?"

~~~cypher
MATCH (an:Learner {learnerId: 'L001'})
MATCH (chi:Learner {learnerId: 'L003'})
MATCH p = shortestPath((an)-[:FOLLOWS*..6]-(chi))
RETURN p, length(p) AS hops;
~~~

This is an example of **shortest path by edge count** over `FOLLOWS`, allowing both directions. If business rules require "a directed chain of people A follows," you must not drop the edge direction.

Functions, length syntax, and limits of shortest-path queries depend on the DBMS, version, and predicates. For weighted graphs, use a weighted algorithm as discussed in section 6.4.

## 8. Modeling Business Domains as Graphs

To identify nodes, edges, and properties, start from **business questions and relationship rules**, not from table names or diagram aesthetics.

### 8.1. Process for Turning Requirements into a Model

Suppose you receive the requirement: "An administrator wants to know which courses are affected if the content of NoSQL Fundamentals changes."

**Step 1 – Identify objects:** Courses are `Course` nodes identified by `courseId`.

**Step 2 – Identify relationships:** Course A **REQUIRES** course B if A depends on knowledge from B.

**Step 3 – Lock down direction:** `A → B` means "A requires B"; to find courses affected by B, traverse **incoming REQUIRES** from B to dependent courses.

**Step 4 – Lock down depth:** Account for both direct and indirect dependencies, because A may require B while B requires C.

**Step 5 – Lock down outputs:** Distinct `courseId` list, title, dependency distance, and optionally the impact path.

**Step 6 – Lock down filters:** Include archived courses? Mandatory vs. recommended prerequisites? Depth cap to avoid overly broad results?

The output can become a query like:

~~~cypher
MATCH (changed:Course {courseId: 'C002'})
MATCH (affected:Course)-[:REQUIRES*1..5]->(changed)
RETURN DISTINCT affected.courseId, affected.title;
~~~

Here we used the **reverse direction from "find prerequisites"**, even though both rely on the same `REQUIRES` edge type.

### 8.2. When Should a Relationship Be an Edge with Properties?

Use an edge with properties when the data describes the link itself. For example:

~~~text
(An)-[:ENROLLED_IN {
  enrolledAt: 2026-10-01,
  progress: 0.65,
  status: "ACTIVE"
}]->(Java)
~~~

The strength is that questions like "What is An studying?" or "Who is taking Java?" follow the edge directly. Reconsider, however, if the relationship has multiple historical versions or many related child entities.

For example, a person might enroll in the same course three times across three terms, each time with its own tuition fee, certificate, exam attempts, status, and logs. In that case, an **Enrollment node** keyed by `enrollmentId` can reflect the business domain much more clearly:

~~~text
(An)-[:HAS_ENROLLMENT]->(Enrollment E01)-[:FOR_COURSE]->(Java)
(An)-[:HAS_ENROLLMENT]->(Enrollment E02)-[:FOR_COURSE]->(Java)
~~~

Because `E01` and `E02` are two distinct enrollments, this model avoids confusing "current relationship" with "history of enrollments."

### 8.3. Should Every Attribute Become a Node?

No. For instance, course title, release date, and visibility status can usually stay properties of the `Course` node. However, **Skill** may merit its own node because:

- Many courses share the same skill.
- Users need to find all courses associated with that skill.
- Skills have their own relationships such as `PREREQUISITE_SKILL` or `RELATED_TO`.
- Skills have an independent lifecycle and management attributes.

A helpful rule of thumb: if information has **independent identity, relationships, and traversal needs**, consider making it a node; if it merely describes another object and has no meaningful independent relationships, keep it as a property.

### 8.4. Time-Bounded Relationships

Relationships such as "followed," "works at," "rents," or "enrolled in" change over time. Storing only the current edge may fail to answer "On date X, who followed whom?"

Options depending on business needs:

- Store **validFrom** and **validTo** on versioned edges if technology and data rules permit.
- Store relationship-change events as separate nodes/records.
- Maintain both a current-state graph and an event history, with synchronization rules.

Distinguish **event occurrence time**, **system ingestion time**, and **business effective time** if accurate historical queries are required. Historical capability does not appear automatically simply because data is stored in a graph.

## 9. Query-First Thinking Before Storage Design

### 9.1. Question and Traversal Matrix

| Business question | Start node | Edges and direction | Depth | Output |
|---|---|---|---|---|
| Who does An follow? | Learner An | FOLLOWS → | 1 | List of Learners |
| Who follows An? | Learner An | ← FOLLOWS | 1 | List of Learners |
| Suggest acquaintances via followed users | Learner An | FOLLOWS → FOLLOWS → | 2 | Unique Learners, not yet followed |
| Suggest courses via followed users | Learner An | FOLLOWS → ENROLLED_IN → | 2 | Courses and count of related followers |
| Prerequisites of course C | Course C | REQUIRES → | 1..K | List of prerequisite Courses |
| Courses depending on C | Course C | ← REQUIRES | 1..K | List of affected Courses |
| Courses teaching skill S | Skill S | ← COVERS | 1 | List of Courses |
| Find connection path between A and B | Learner A, Learner B | FOLLOWS in chosen direction | Bounded | Path and hop count |

The matrix helps spot missing edges or missing attributes. For example, excluding completed courses from recommendations requires knowing the status on `ENROLLED_IN`. Computing "recommendations from trusted friends" requires defining trust and its source rather than inferring it solely from edge counts.

### 9.2. Reads and Writes Must Be Considered Together

Graphs excel at relationship queries, yet every edge-modeling choice also impacts writes:

- A learner may follow/unfollow frequently. Prevent duplicate edges and decide whether to delete edges or mark them inactive.
- Modifying a course's prerequisites can impact many other traversals. Define cycle checks and change-impact validation.
- A user who cancels and re-enrolls may require preserving history; deleting the current edge can lose audit data.
- When deleting a node, decide how connected edges are handled according to policy and DBMS capabilities.

No model completely eliminates balancing read simplicity, update cost, and integrity guarantees.

## 10. Performance and Limits in Graph Traversals

### 10.1. Why Can Multi-Hop Queries Explode?

Suppose each node has on average *b* qualifying edges and we traverse to depth *k*. With high branching factors, candidate counts per level can grow roughly as b, b², ..., bᵏ before deduplication and filtering. With b = 20 and k = 4, candidates at the final level alone can reach **160,000**, even if far fewer unique nodes exist.

That is why queries like "find all paths across all relationship types with unlimited depth" are often performance hazards or semantically unclear.

### 10.2. Techniques for Controlling Traversals

1. **Pick exact start nodes:** Use business identifiers and appropriate indexes/constraints to locate the start node fast.
2. **Traverse only required edge types:** `FOLLOWS`, `REQUIRES`, etc. Add filters on status or timestamps when available.
3. **Bound hop counts:** Specify ranges like `1..2` or `1..5` per actual requirements instead of unbounded expansion.
4. **Specify node/path uniqueness:** `DISTINCT` only deduplicates results; it does not necessarily reduce prior traversal work. Where appropriate, use mechanisms that avoid revisiting during expansion.
5. **Limit and paginate results:** `LIMIT` caps returned rows, yet does not always prevent upstream work before sorting or aggregation.
6. **Watch out for supernodes:** A "celebrity" or "general category" may connect to millions of edges. Measure real degree distributions and plan for these cases.
7. **Inspect query plans:** Use `EXPLAIN`/`PROFILE` or equivalent DBMS tools to inspect intermediate row counts, edge expansions, and cost.
8. **Consider precomputation:** For repeated large-scale queries, materialize recommendation results or summary metrics with a refresh schedule.

### 10.3. Distinguishing Neighborhood Lookup from Whole-Graph Analytics

"Find courses related to course C within three hops" is a local query around a single node. "Compute centrality of every user" or "Detect major communities across the entire graph" are whole-graph analytics problems that may require specialized algorithms and execution environments.

Do not assume a graph database executes every large-scale analytical algorithm fast simply because it handles traversals well. Efficiency depends on algorithms, data, hardware, distribution, and execution mode.

## 11. Graphs Compared to Other NoSQL Data Models

| Model | Primary organization | Typically favorable queries | When multi-hop relationships become important |
|---|---|---|---|
| Key–value | Key → value | Direct fetch/update by key | Application must manually track and join data across keys unless extra features exist |
| Document | Documents with fields and nested structures | Fetching an object and co-read data | May need references, multiple queries, or dedicated graph capabilities |
| Wide-column | Rows/partitions organized by access key | Queries built around partition key and data order | Must carefully design traversal paths and partitioning since relationships may span places |
| Graph | Nodes, edges, properties | Finding neighbors, link patterns, and paths | Central focus of modeling |

For example, if the main business need is "Fetch configuration by `userId`," a key–value database can be simpler. If you need "Find accounts linked across 2–5 hops of shared devices, addresses, and money transfers," a graph model can represent the problem more directly.

In practice, an application may use multiple data systems: a transactional database for orders, a graph database for link discovery, and an analytics system for aggregated metrics. That is an architectural decision driven by requirements, not a mandatory rule for every system.

### 11.1. How Do Property Graphs and RDF Graphs Differ?

Alongside property graphs, the **RDF** model represents data as **subject – predicate – object** triples. For example:

~~~text
An       follows       Binh
Course3  requires      Course2
~~~

In RDF, the predicate expresses a relationship or property, and the object can be a resource or a literal value. RDF commonly pairs with URIs/IRIs, ontologies, and the SPARQL query language. Property graphs typically attach properties directly to nodes and edges, using pattern or traversal languages such as Cypher or Gremlin. Representing properties about a relationship itself in RDF requires additional constructs depending on the case.

The two models serve different goals and ecosystems, yet share the core idea: **relationships are data modeled and queried explicitly**.

## 12. Data Ingestion and Maintaining Relationship Consistency

When importing data from CSV, SQL, or other services into a graph database, ordering and identifier matching are critical.

### 12.1. Example Source Data Structure

File `learners.csv`:

~~~csv
learnerId,name
L001,An
L002,Binh
L003,Chi
~~~

File `follows.csv`:

~~~csv
fromLearnerId,toLearnerId,since
L001,L002,2026-09-15
L002,L003,2026-09-20
~~~

File `courses.csv`:

~~~csv
courseId,title
C001,Java Fundamentals
C002,NoSQL Fundamentals
C003,Graph Database
~~~

File `requires.csv`:

~~~csv
courseId,requiredCourseId
C003,C002
~~~

### 12.2. Recommended Ingestion Workflow

1. **Standardize identifiers:** Ensure `learnerId` and `courseId` are valid, unique, and stable. Never link records by display name.
2. **Load or sync nodes:** Create `Learner` and `Course` nodes by business key, backed by uniqueness constraints where appropriate.
3. **Load edges by both endpoints:** Match exact source and target nodes via `fromLearnerId`/`toLearnerId` or `courseId`/`requiredCourseId`.
4. **Handle missing endpoints:** Define rules to stage, reject, or log errors when an edge references a node that does not yet exist; do not silently create malformed nodes without an explicit rule.
5. **Prevent duplicate loads:** Use relationship keys or appropriate matching rules. For multi-instance enrollments, keys must distinguish `enrollmentId` or term, not merely the learner–course pair.
6. **Verify technical counts:** Record source row counts, created/updated nodes and edges, reference errors, and duplicates.
7. **Sync updates/deletes:** Define how late-arriving events, endpoint changes, soft deletes, and history are handled.

**Note:** Graph constraints only enforce what the database actually supports and has configured. For instance, "a course must not be a prerequisite of itself or form a cycle" typically requires application rules, transactions, or additional graph checks; do not assume the `REQUIRES` label automatically enforces it.

## 13. Common Mistakes

| Mistake | Why it causes problems | How to address |
|---|---|---|
| Treating nodes like tables and edges like JOINs without analyzing queries | Model becomes fragmented with unnecessary relationships | Define traversal questions first, then design meaningful labels/edge types |
| Reversing `FOLLOWS` or `REQUIRES` direction | Returns the opposite set of objects from business intent | Name edges like a clear sentence "A REQUIRES B" |
| Putting a learner's `progress` on the `Course` node | All users share one incorrect progress value | Attach it to `ENROLLED_IN` or an `Enrollment` node |
| Using a single edge for repeated enrollments | Loses history when multiple attempts must be distinguished | Model each enrollment as an entity/event node |
| Traversing all edge types with unbounded depth | Results are hard to explain and can explode exponentially | Restrict edge types, direction, hop counts, and filters |
| Forgetting cycle handling | Can loop or generate huge numbers of paths | Enforce non-repetition rules, depth bounds, and cycle detection when needed |
| Using DFS to claim shortest hop count | DFS does not guarantee minimum edge count | Use BFS or an appropriate shortest-path algorithm |
| Using BFS on graphs with heterogeneous weights | Fewer edges does not mean lower total cost | Use a weighted shortest-path algorithm |
| Treating `DISTINCT` and `LIMIT` as guarantees of a cheap query | May still generate huge intermediate rows before filtering | Inspect execution plans and prune expansion early |
| Ignoring dangling edge references or duplicate loads | Incomplete or skewed query results | Define keys, constraints, and idempotent ingestion |
| Deleting nodes/edges without considering history | Loses audit or reconciliation trail | Separate current state from history when business requires |

## 14. Practice Exercise

### Prompt: Collaboration Network in a Company

A company has employees, projects, and skills:

- Employees can **collaborate with** many other employees.
- Employees can **participate in** many projects, each participation having a role and start date.
- Each project **requires** multiple skills.
- Each employee **possesses** multiple skills at varying proficiency levels.

A manager wants to:

1. Find employees collaborating directly with employee `E001`.
2. Find employees reachable within at most two collaboration hops, excluding `E001`.
3. Find projects requiring a skill that `E001` already possesses.
4. Find a list of potentially suitable employees for a project based on required skills, without using the output as an automated hiring/selection decision.

**Tasks:**

1. Propose node labels and edge types with directions.
2. Identify two properties that belong on edges and explain why.
3. Draw a small graph of at least five nodes capable of answering questions 1–2.
4. Write a query pattern specification for question 2: start node, edge type, direction, hop count, and deduplication rules.
5. State one reason why a two-hop query may slow down as data grows and one mitigation to reduce cost.

### Suggested Solution

One approach:

~~~text
(:Employee {employeeId, name})
(:Project  {projectId, title})
(:Skill    {skillCode, name})

(Employee)-[:COLLABORATES_WITH]->(Employee)
(Employee)-[:WORKS_ON {role, since}]->(Project)
(Project)-[:REQUIRES_SKILL]->(Skill)
(Employee)-[:HAS_SKILL {level, verifiedAt}]->(Skill)
~~~

- **role** belongs on the `WORKS_ON` edge because the same person can be an engineer on project A yet tech lead on project B.
- **level** belongs on the `HAS_SKILL` edge because proficiency is **one person's level for one skill**.
- If `COLLABORATES_WITH` carries symmetric meaning, standardize how it is stored and queried bidirectionally. One option is storing a canonical direction ordered by `employeeId` and always traversing undirected when searching collaborators; another is storing paired directional edges with explicit synchronization.

Example representation assuming `COLLABORATES_WITH` edges are treated as symmetric:

~~~mermaid
graph LR
    E1["E001"] --- E2["E002"]
    E1 --- E3["E003"]
    E2 --- E4["E004"]
    E3 --- E5["E005"]
~~~

Employees one hop from `E001` are `E002` and `E003`. Employees reachable within at most two hops are `E002`, `E003`, `E004`, and `E005`, when traversing only `COLLABORATES_WITH` and excluding `E001`.

Example Cypher returning nodes within 1–2 hops on the collaboration relationship, undirected:

~~~cypher
MATCH (me:Employee {employeeId: 'E001'})
      -[:COLLABORATES_WITH*1..2]-(other:Employee)
WHERE other <> me
RETURN DISTINCT other.employeeId AS employeeId,
                other.name AS name
ORDER BY employeeId;
~~~

For question 3, clarify whether "projects requiring a skill that `E001` possesses" means **at least one overlapping skill**, or **all required skills**. The two interpretations yield different queries and outputs. Actual suitability also depends on current capacity, permissions, schedule, and employee consent.

When collaboration counts are large, a two-hop query can pass through a node with thousands of relationships, producing many intermediate paths. Mitigations include filtering edge types, capping hops, preventing repeats, applying business filters early, and inspecting execution plans.

## 15. Summary of Knowledge and Expected Deliverables

The graph model represents **entities as nodes**, **connections as edges**, and **descriptive data as properties**. It is especially effective when business questions require traversing multiple relationship levels, checking dependencies, or finding paths between objects.

When designing a graph model for a NoSQL system, prepare:

1. **Node catalog:** Labels, identifier keys, and core properties.
2. **Edge catalog:** Types, directions, cardinality, properties, existence rules, and lifecycle.
3. **Relationship diagram:** Examples clear enough for business stakeholders to validate each edge's meaning.
4. **Traversal matrix:** Start nodes, edge types/directions, depth, filters, and expected outputs.
5. **Integrity and ingestion rules:** Unique identifiers, deduplication, missing-endpoint handling, history, and cycles.
6. **Performance requirements:** Node/edge scale, node degrees, path lengths, query frequency, and result limits.

The core takeaway is to **model the true semantics of relationships before writing queries**. Once you clearly know which paths deliver business value, choosing graph structures, traversal algorithms, and storage solutions has a solid basis for evaluation and verification.
