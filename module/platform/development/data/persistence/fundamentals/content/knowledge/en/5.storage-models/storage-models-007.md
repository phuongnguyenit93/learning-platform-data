# Graph Model and Relationship-Driven Access

## 1. When Should Data Be Viewed as a Graph?

In a Java learning platform, a course may require completing one or more other courses; those required courses may in turn have their own prerequisites. When a learner wants to know **all topics they must learn before starting a course**, the system must traverse multiple linked hops rather than reading a single record.

In other domains, the exact same access pattern appears when finding friends of friends, detecting suspicious transaction chains, tracing service dependencies, or finding paths connecting two entities in an authorization system. The common thread is that **the relationships between objects are themselves the primary data to query**.

The **graph model** represents information using **vertices/nodes** and **edges/relationships**. Instead of focusing solely on attributes of individual objects, this model explicitly captures which object connects to which, in what direction, and with what meaning.

This lesson belongs to the **Storage Models** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**. When designing persistence for Java, understanding the graph model helps select appropriate storage structures, multi-hop relationship queries, indexing, and consistency controls matching real needs.

After this lesson, learners will be able to:

- Identify nodes, edges, edge directions, labels, and properties in a graph.
- Distinguish property graphs from RDF graph data conceptually.
- Design a course prerequisite graph.
- Write single-hop and multi-hop traversal queries; understand the impact of cycles and branching factors.
- Compare graph database representations against join tables and recursive queries in relational databases.
- Map graph queries into a Java persistence layer and identify critical business constraints.

## 2. Components of a Graph

A graph is commonly denoted **G = (V, E)**, where **V** is the set of vertices and **E** is the set of edges connecting vertices.

| Component | Meaning | Example |
| --- | --- | --- |
| **Node / vertex** | An identifiable entity or event | Course **Java Persistence** |
| **Edge / relationship** | Connection between two nodes | **Java Persistence REQUIRES SQL Basics** |
| **Edge direction** | Orientation of a relationship in a directed graph | From an advanced course to its prerequisite course |
| **Label / type** | Classification of a node or edge | Node **Course**, edge **REQUIRES** |
| **Property** | Attribute on a node or edge | **courseId**, **title**, **createdAt** |
| **Path** | Sequence of nodes and edges connecting endpoints | Transactions → Java Persistence → SQL Basics |
| **Degree** | Number of edges attached to a node; in directed graphs, in-degree and out-degree | Number of direct prerequisites of a course |

Distinguish **business relationships** from **relations in the mathematical relational model**: *relationship* in a graph refers to an edge connecting two nodes, whereas a *relation* in the relational model is represented as a table. Both models can capture the same facts while organizing and querying them differently.

### 2.1. Example of a Directed Graph

Convention: **A → B** means **A requires completing B first**:

~~~mermaid
flowchart LR
    T["Data Transactions<br/>courseId: tx"] -->|REQUIRES| J["Java Persistence<br/>courseId: java-db"]
    J -->|REQUIRES| S["SQL Basics<br/>courseId: sql-basics"]
    J -->|REQUIRES| M["Data Modeling<br/>courseId: data-models"]
    M -->|REQUIRES| S
~~~

This graph states three things:

1. **tx** has direct prerequisite **java-db**.
2. **tx** has indirect prerequisites **sql-basics** and **data-models**.
3. From **tx** to **sql-basics** there is more than one path: via **java-db → sql-basics**, or via **java-db → data-models → sql-basics**.

When querying **the list of required courses**, we usually want each course to appear **once**. When querying **dependency chains**, both distinct paths are meaningful. Therefore, distinguish **returning reachable nodes** from **returning all paths**.

### 2.2. Edge Properties

An edge does not merely indicate that two nodes are connected. In a **property graph**, edges can also carry their own properties, such as:

~~~text
(:User {userId: "u1"})
  -[:MEMBER_OF {role: "editor", since: "2026-01-15"}]->
(:Team {teamId: "platform"})
~~~

Here, **role** and **since** describe **u1's membership in team platform**, not global attributes of the user or the team. When an association has its own lifecycle, status, or permissions, placing properties on the edge can be more natural than stuffing them into either endpoint node.

However, if the association becomes an entity with multiple states, revision history, and child relationships, modeling it as a separate node may be better. Design must reflect business semantics rather than merely optimizing for concise edge drawing syntax.

## 3. Common Graph Representations

Not all graph systems use the same structure or query language.

### 3.1. Property Graph

A **property graph** typically comprises:

- **Nodes** with labels and key–value properties.
- **Edges** with types, directions, and optional properties.
- Nodes linked to arbitrary numbers of other nodes of the same or different labels.

For example, a course node can be represented as:

~~~text
(:Course {
  courseId: "java-db",
  title: "Java Persistence",
  level: "intermediate"
})
~~~

Some graph DBMSs support **Cypher** or related variants for pattern-matching queries; others use different languages or APIs. The syntax below uses **Neo4j/Cypher** as a concrete example, not a universal syntax across all graph databases.

### 3.2. RDF and Triples

In the **RDF** model, data is represented as **subject – predicate – object** triples. For example:

~~~turtle
@prefix ex: <https://example.org/learning/> .

ex:tx ex:requires ex:java-db .
ex:java-db ex:requires ex:sql-basics .
~~~

RDF typically uses **IRIs** as identifiers and **SPARQL** for querying; links can also be leveraged by ontologies and semantic reasoning where supported. RDF is not identical to property graphs: edge property modeling, semantic rules, and query engines differ.

Example SPARQL query retrieving prerequisites at any depth:

~~~sparql
PREFIX ex: <https://example.org/learning/>

SELECT DISTINCT ?requiredCourse
WHERE {
  ex:tx ex:requires+ ?requiredCourse .
}
~~~

The **+** in the *property path* matches one or more steps along the **requires** relation. With real datasets, account for cycles and query cost; SPARQL path evaluation semantics do not map one-to-one with Cypher.

## 4. Designing a Course and Prerequisite Graph

For the Java learning platform problem, we use a **property graph**:

- **Course** nodes have **courseId** and **title**.
- **REQUIRES** edges point from a course to its prerequisite course.
- One course may have multiple outgoing **REQUIRES** edges.
- Many courses may share a foundational prerequisite.

### 4.1. Establishing Stable Identity

Never use display names as identifiers because names can change or collide. Instead, **courseId** is the stable identifier and **title** is a mutable property.

In Neo4j, you can create a uniqueness constraint on **Course.courseId**:

~~~cypher
CREATE CONSTRAINT course_id_unique IF NOT EXISTS
FOR (c:Course)
REQUIRE c.courseId IS UNIQUE;
~~~

**Note:** a **UNIQUE** constraint does not mean every Course node is required to have **courseId** across all Neo4j configurations and editions. Mandatory property existence and extra validations must be designed separately if required by business rules; support for specific constraint types depends on product edition/version.

### 4.2. Creating Nodes and Relationships

The Cypher snippet below uses **MERGE** to match or create nodes by identifier and create edges if the pattern does not yet exist:

~~~cypher
MERGE (sql:Course {courseId: 'sql-basics'})
  ON CREATE SET sql.title = 'SQL Basics'
MERGE (model:Course {courseId: 'data-models'})
  ON CREATE SET model.title = 'Data Modeling'
MERGE (java:Course {courseId: 'java-db'})
  ON CREATE SET java.title = 'Java Persistence'
MERGE (tx:Course {courseId: 'tx'})
  ON CREATE SET tx.title = 'Data Transactions'
MERGE (tx)-[:REQUIRES]->(java)
MERGE (java)-[:REQUIRES]->(sql)
MERGE (java)-[:REQUIRES]->(model)
MERGE (model)-[:REQUIRES]->(sql);
~~~

With this data, the graph has four Course nodes and four REQUIRES edges. **MERGE** prevents recreating identical patterns on reruns, especially alongside a uniqueness constraint on the identifying key. It **does not automatically enforce arbitrary business rules** like preventing dependency cycles across multiple courses.

If course titles must update on every run, **ON CREATE SET** is insufficient because it applies only to newly created nodes; explicitly use **SET** according to your data sync intent.

### 4.3. Distinguishing Direction and Edge Semantics

In the example, **(tx)-[:REQUIRES]->(java)** is directed. It asserts **tx requires java**; it does not mean **java requires tx**.

An undirected query may suit symmetric social graphs, but produces wrong answers in a prerequisite graph. Likewise, avoid generic edge labels like **LINKED_TO** when business meaning distinguishes **REQUIRES**, **DEPENDS_ON**, **BELONGS_TO**, or **GRANTS_ACCESS**.

## 5. Relationship Access: From Single-Hop to Multi-Hop

### 5.1. Fetching Direct Prerequisites

~~~cypher
MATCH (course:Course {courseId: $courseId})-[:REQUIRES]->(required:Course)
RETURN required.courseId AS prerequisiteId,
       required.title AS title
ORDER BY prerequisiteId;
~~~

If **courseId = 'java-db'**, the result includes **sql-basics** and **data-models**. The pattern **(a)-[:REQUIRES]->(b)** asks for target nodes connected from **a** by one outgoing REQUIRES edge.

**$courseId** is an application-supplied parameter, keeping input values separate from query syntax. Never concatenate untrusted strings into Cypher.

### 5.2. Multi-Hop Traversal with Bounded Depth

~~~cypher
MATCH (course:Course {courseId: $courseId})
      -[:REQUIRES*1..3]->(required:Course)
RETURN DISTINCT required.courseId AS prerequisiteId,
                required.title AS title
ORDER BY prerequisiteId;
~~~

In the illustrated Cypher syntax, **\*1..3** traverses from 1 up to 3 REQUIRES hops. For **courseId = 'tx'**, reachable courses are:

| prerequisiteId | Shortest distance in hops |
| --- | ---: |
| java-db | 1 |
| data-models | 2 |
| sql-basics | 2 |

**DISTINCT** removes duplicates caused by reaching the same node via multiple paths. It does not mean the query walks only one path; the database still performs work matching patterns according to its execution plan.

The bound **3** is an illustrative choice, not a universal rule. If a deeper prerequisite graph exists, this cap omits nodes; conversely, omitting an appropriate bound can let path counts explode and consume excessive resources.

### 5.3. Returning Paths Instead of Just Destinations

When you need to explain **why** a course is a prerequisite, return **path** instead of only target nodes:

~~~cypher
MATCH path = (course:Course {courseId: $courseId})
             -[:REQUIRES*1..3]->(required:Course)
RETURN [node IN nodes(path) | node.courseId] AS learningPath
ORDER BY length(path), learningPath;
~~~

Example paths to **sql-basics**:

~~~text
tx -> java-db -> sql-basics
tx -> java-db -> data-models -> sql-basics
~~~

Multiple paths to the same node are helpful in a UI explaining learning paths, yet if the system only needs one shortest path, enumerating every path wastes work. A **shortest-path** problem should use dedicated operators/algorithms matching weights, direction, and constraints supported by the DBMS.

### 5.4. Cycles, Repeated Nodes, and Path Explosion

If someone adds edge **sql-basics → tx**, the graph develops a cycle:

~~~text
tx -> java-db -> sql-basics -> tx
~~~

In prerequisite logic, this cycle is **invalid** because a learner cannot complete a circular sequence linearly. In other domains, cycles are completely normal—such as users following one another.

With average branching factor **b** and traversal depth **d**, path combinations *can* grow exponentially, roughly **b^d** in highly branching graphs. Actual counts depend on shared nodes, cycles, edge-uniqueness traversal rules, and query optimizer behavior.

Practical implications:

- Start from nodes with selective identifiers.
- Bound edge types and traversal depth where business rules permit.
- Decide explicitly whether you need **reachable nodes**, **one path**, or **all paths**.
- Do not return entire paths when the UI only needs IDs or counts.
- Watch high-degree nodes, as a node connected to millions of neighbors can become a bottleneck.

## 6. The Same Relationships in a Relational Database

Graph databases are not the only way to store connected data. In a relational database, prerequisites can use a **junction table** with two foreign keys:

~~~sql
-- PostgreSQL example
CREATE TABLE course (
    course_id TEXT PRIMARY KEY,
    title     TEXT NOT NULL
);

CREATE TABLE course_prerequisite (
    course_id       TEXT NOT NULL REFERENCES course(course_id),
    prerequisite_id TEXT NOT NULL REFERENCES course(course_id),
    PRIMARY KEY (course_id, prerequisite_id),
    CHECK (course_id <> prerequisite_id)
);
~~~

A row **('tx', 'java-db')** in **course_prerequisite** mirrors edge **tx → java-db**. Both foreign keys guarantee the courses on either end exist, and the composite primary key prevents duplicate pairs.

**CHECK (course_id <> prerequisite_id)** only prevents direct self-loops; it **cannot prevent longer cycles** like tx → java-db → sql-basics → tx. In both storage models, enforcing acyclicity requires additional logic.

### 6.1. Single-Hop Lookup with JOIN

~~~sql
SELECT prerequisite_id
FROM course_prerequisite
WHERE course_id = 'java-db';
~~~

This is a simple query; an RDBMS executes it very efficiently using the primary key or an appropriate index. **Never assume a graph database is automatically faster** for one- or two-hop queries.

### 6.2. Multi-Hop Traversal with Recursive CTE

PostgreSQL supports **WITH RECURSIVE**. The example below walks up to 3 hops while tracking visited nodes to avoid revisiting nodes along the same path:

~~~sql
WITH RECURSIVE reachable(prerequisite_id, depth, visited) AS (
    SELECT
        cp.prerequisite_id,
        1,
        ARRAY[cp.course_id, cp.prerequisite_id]
    FROM course_prerequisite AS cp
    WHERE cp.course_id = 'tx'

    UNION ALL

    SELECT
        cp.prerequisite_id,
        r.depth + 1,
        r.visited || cp.prerequisite_id
    FROM reachable AS r
    JOIN course_prerequisite AS cp
      ON cp.course_id = r.prerequisite_id
    WHERE r.depth < 3
      AND NOT (cp.prerequisite_id = ANY(r.visited))
)
SELECT DISTINCT prerequisite_id
FROM reachable
ORDER BY prerequisite_id;
~~~

The system can still retrieve the exact same nodes as the depth 1..3 Cypher query. Here **visited** is a PostgreSQL `TEXT[]` array; exact syntax is not portable verbatim across all SQL engines.

### 6.3. Where Do the Two Representations Differ?

| Criterion | Relational Tables | Property Graph |
| --- | --- | --- |
| Relationship representation | Foreign keys, junction tables | Typed, directed edges |
| Single-hop query | JOIN or junction-table lookup | Single-edge pattern |
| Variable-depth query | Recursive CTE, iteration, or specialized feature | Multi-edge pattern, traversal, or graph algorithms |
| ID constraints | PRIMARY KEY, UNIQUE | Constraint/index depending on DBMS |
| Endpoint integrity | FOREIGN KEY | Edges connect existing nodes; extra checks vary by DBMS |
| Transactions and tabular aggregation | Ubiquitous SQL/ACID, mature tooling | Depends on graph DBMS capabilities and design |
| Java ecosystem | JDBC, JPA/Hibernate, broad driver support | Product-specific drivers/APIs, e.g., Neo4j Java Driver |
| Operational cost | Low if relational DB already exists and performs well | Adds operations, migrations, monitoring, and integration overhead |

The **relational model** fits when data has stable tabular structure, rich constraints, aggregate reporting, and cross-table transactions. The **graph model** becomes compelling when business logic centers on varied connection patterns, multi-hop traversals, neighborhood exploration, or graph algorithms. Some relational databases handle graph queries effectively, and some graph databases share storage techniques with other engines. Base decisions on real queries and measurements.

## 7. Implementing the Java Persistence Layer with a Graph Database

At the persistence boundary, business logic generally does not need to know whether a query is written in Cypher or SQL. You can define a prerequisite repository interface:

~~~java
import java.util.List;

public interface CoursePrerequisiteRepository {
    List<String> findPrerequisiteIds(String courseId);
}
~~~

A concrete implementation using **Neo4j Java Driver** (Neo4j Driver 5.x style API) illustrates reading data:

~~~java
import java.util.List;

import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;

public final class Neo4jCoursePrerequisiteRepository
        implements CoursePrerequisiteRepository {

    private final Driver driver;

    public Neo4jCoursePrerequisiteRepository(Driver driver) {
        this.driver = driver;
    }

    @Override
    public List<String> findPrerequisiteIds(String courseId) {
        String cypher = """
                MATCH (c:Course {courseId: $courseId})
                      -[:REQUIRES*1..3]->(p:Course)
                RETURN DISTINCT p.courseId AS id
                ORDER BY id
                """;

        try (Session session = driver.session()) {
            return session.executeRead(tx ->
                    tx.run(
                        cypher,
                        Values.parameters("courseId", courseId)
                    ).list(row -> row.get("id").asString())
            );
        }
    }
}
~~~

Explaining the design choices:

- **Driver** should be created and shared at application scope, then closed on shutdown, because it manages connections and resources.
- **Session** is typically scoped per operation; **try-with-resources** guarantees closure.
- **executeRead** uses a managed read transaction with driver-level retry support for eligible transient errors.
- **Values.parameters** binds parameters safely, preventing Cypher injection via string concatenation.
- Results map to **List<String>** so callers receive plain data without depending directly on driver **Record** types.

In multi-database setups, configure the target database explicitly rather than relying on defaults. Read/write consistency, timeouts, and retries must match business rules—especially when immediately checking prerequisites right after writing a new edge.

**Example limitation:** the query only traverses up to three hops. If the repository contract promises *all* prerequisites, determine a safe full-depth traversal or an alternative design. Never name a method to imply completeness while silently omitting depth-4 nodes.

### 7.1. Reading Graphs and Writing Graphs Are Different Problems

When adding edge **A REQUIRES B**, the application must verify:

1. A and B exist, have valid IDs, and fall within authorized data scope.
2. A differs from B.
3. If business rules require an acyclic graph, **B cannot already reach A** via REQUIRES edges.
4. Once verified, create the edge inside a transaction with proper conflict handling.

Checking for cycles and writing across two separate transactions risks a **race condition**: two concurrent requests can each see an acyclic graph and simultaneously insert two edges forming a cycle. When acyclicity is strict, coordinate writes using DBMS-appropriate locking, serialization, or concurrency control; Java-side checks alone are insufficient.

## 8. Model Relationships Correctly Before Optimizing Queries

### 8.1. Avoid Confusing Direction, Type, and Level

Creating edge **java-db → tx** instead of **tx → java-db** makes prerequisite queries return inverted results even though the syntax runs cleanly.

If a course belongs to multiple programs, **Course -[:IN_PROGRAM]-> Program** differs from **Course -[:REQUIRES]-> Course**. Even edges between the same pair of nodes can mean different things; never treat them as interchangeable merely because they link the same nodes.

Describe every relationship type as a complete directional sentence, such as: **"Course A requires completing Course B."** This aligns query logic, Java APIs, and the data model.

### 8.2. Define Link Uniqueness

A pair of courses may allow **at most one** REQUIRES edge. Other relationships may allow multiple edges between two nodes—for example, **USER -[:PURCHASED {orderId, purchasedAt}]-> PRODUCT** because one user can buy the same product multiple times.

Using **MERGE** blindly without considering relationship identity can accidentally collapse distinct events. For events with independent identities and histories, consider modeling orders or transactions as their own nodes/events with stable IDs.

### 8.3. Design a Deletion Strategy

Deleting a course can impact many other courses referencing it via REQUIRES. Some graph databases reject deleting nodes with remaining edges unless edges are removed first, or provide detach-delete operations. That mechanism **does not guarantee** business-rule safety.

For audit data or course completion histories, consider **archived/deactivated** flags instead of physical deletion, ensuring active queries filter out deactivated records while historical data remains verifiable when needed.

## 9. Performance: What to Measure in Relationship Queries?

A graph with a few hundred nodes is trivial to query. A graph with millions of nodes and many high-degree nodes can incur steep costs even with a short query.

### 9.1. Start from Selective Entry Points

~~~cypher
MATCH (c:Course {courseId: $courseId})
      -[:REQUIRES*1..3]->(p:Course)
RETURN DISTINCT p.courseId;
~~~

Starting node **c** has a unique identifier, enabling fast lookup with an appropriate index. Conversely, starting with an unfiltered **MATCH (c:Course)** and traversing from *every* course is far more expensive.

Indexes accelerate **finding the starting point**, not traversing dense webs of edges. Inspect **depth**, **node degree**, **path counts**, **returned row counts**, and the execution plan.

### 9.2. Profiling Queries and Bounding Results

DBMSs provide query-plan tools such as **EXPLAIN** and **PROFILE** in Neo4j. When tuning, measure:

- Number of nodes/edges read or expanded.
- Whether an index is used to locate starting nodes.
- Latency and resource consumption on production-scale data.
- Intermediate row/path counts compared to final output counts.
- Effects of memory, cache, concurrent write load, and network latency.

**LIMIT** reduces returned rows, **but does not guarantee** skipping traversal or sorting work; effectiveness depends on the query and execution plan. For neighbor-listing APIs, paginate deterministically and understand the limits of paginating over mutating result sets.

### 9.3. When Should Results Be Precomputed?

If a course's full prerequisite closure is read heavily and changes rarely, consider **caching or precomputed read tables/views**. This trades read cost for update cost and cache invalidation whenever REQUIRES edges change.

If business logic requires immediate freshness after adding a link, stale caches cause bugs. Optimization choices must align with acceptable consistency, not response time alone.

## 10. Transactions, Consistency, Security, and Schema Lifecycle

A graph database remains part of the **persistence layer**, carrying standard durable-storage obligations:

**Transactions.** Creating nodes and their mandatory relationships must be atomic when business rules treat them as one unit. Users must never observe a newly created course with half its required relationships missing if the business contract forbids it.

**Constraints.** Unique IDs, valid edge types, permitted endpoint node labels, cycle prevention, edge creation permissions, and deletion rules must all be defined. Database-enforced rules vary by product; anything not declaratively enforced must be guarded in the service layer within transactions.

**Security.** Parameterized queries prevent injection; they do not replace **authorization**. In multi-tenant systems, filtering the starting node by tenant is insufficient if traversal can cross into nodes or edges owned by another tenant. Enforce scope policies across **every reachable node/edge** and restrict DB connection privileges.

**Schema evolution.** Adding node/relationship types or renaming properties affects Cypher queries, Java mappers, indexes, caches, and legacy data. Manage changes via versioned migrations, test datasets, and rollback plans.

**Operations.** Maintain backups/restores, track query latency, monitor connection errors and pool utilization, watch storage growth, and control index changes. Configuration details and guarantees depend on product and deployment topology.

## 11. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using display names as IDs | Renaming breaks links or creates duplicate nodes | Use stable identifiers and uniqueness constraints |
| Inverting REQUIRES direction | Queries return reversed dependencies | Write clear source → target sentences per edge type |
| Unbounded traversals on large graphs | Path explosion, high latency | Bound depth per business rules; pick suitable algorithms |
| Returning all paths when only node IDs are needed | Duplicate data, wasted resources | Return target nodes with DISTINCT when appropriate |
| Skipping cycle checks on prerequisite graphs | Impossible circular learning paths | Check reachability before writing; control concurrency |
| Treating MERGE as complete integrity | Merged events or violated invariants | Design explicit IDs, constraints, and transactions |
| Assuming graph DBs always beat SQL | Operational and migration overhead without payoff | Benchmark on real workloads; consider recursive CTEs |
| Validating input but forgetting traversal authz | Data leakage across related nodes | Enforce authorization across the entire traversal scope |
| Deleting nodes without handling edges and history | Broken links or lost audit history | Define archival/deletion rules before executing |

## 12. Practice Scenarios and Self-Check

**Scenario A — Prerequisites.** Using the graph from Section 2, a learner unlocks **tx**.

1. What is the direct prerequisite course? **java-db**.
2. How many distinct prerequisites exist within at most 3 hops? **Three**: **java-db**, **data-models**, **sql-basics**.
3. How many paths exist from **tx** to **sql-basics** in the diagram? **Two**.
4. If edge **sql-basics → tx** is added, how should the system respond? Under the rule *prerequisite graphs are acyclic*, reject the operation and preserve consistency under concurrent writes.
5. If only a deduplicated list of courses is needed, why use DISTINCT? Because the same course can be reached through multiple paths.

**Scenario B — Choosing a Storage Model.** An app with only customers and orders needs monthly revenue sums and status filters. A properly indexed relational model serves well; there is no automatic reason to adopt a graph database. Conversely, a system tracing arbitrary-depth dependencies across thousands of microservices, finding blast radius on outages, and analyzing connected clusters can benefit from a graph model and specialized traversal tools.

**Scenario C — Java API Design.** A Java API calls **findPrerequisiteIds("tx")** and receives three IDs. If designers add a fourth prerequisite depth level, will the API contract still return everything? With query **\*1..3**, **no**. Clarify the contract before capping traversal depth in implementation, or expose required depth in the API.

## 13. Key Takeaways

The **graph model** puts nodes and edges at the center, naturally expressing problems focused on *following relationships*. Single-hop access fetches immediate neighbors; multi-hop access finds reachable nodes or paths across chains of edges. Edge direction, edge types, cycles, and branching factor govern both correctness and query cost.

The same relationships can be stored in **junction tables inside a relational database** or **edges in a graph database**; technology selection must rest on query patterns, constraints, consistency, and operations. In Java applications, the persistence layer should expose clear business APIs, parameterize queries, manage transactions, and uphold data invariants regardless of whether storage uses SQL or a graph engine.
