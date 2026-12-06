# Relationship Loading Scope and the Risk of Saving an Unintended Graph

A Java developer calls `skillRepository.findById(skillId)` to fetch a skill's name, then returns the entity straight as JSON. The entity has `@Relationship(type = "REQUIRES")` pointing to prerequisite skills, which in turn reference further skills. An API that only needed a name may accidentally **load a large object graph**, consuming memory and producing huge JSON. A second risk is often more severe: code constructs an entity containing only a few fields to update a name and calls `save`, without properly distinguishing **unloaded relationships** from **intentionally deleted relationships**. Depending on the version, mapping, and graph shape, saving the entity can cascade into related nodes/relationships or synchronize relationships unintentionally.

Consequently, in Java–Neo4j, **read scope** and **write scope** are two separate contracts that must be designed independently. Querying for one node does not mean all its relationships belong in Java; saving an entity with a relationship collection does not automatically mean only one root property changes.

This lesson belongs to the **Java and Neo4j** chapter of module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. The module teaches Java access to NoSQL document (MongoDB), key–value (Redis), wide-column (Cassandra), and graph (Neo4j) systems, evaluating drivers, reads/writes, indexes, consistency, transactions, scaling, and errors. Here we dive into **Neo4j Java Driver 5.x, Spring Data Neo4j (SDN 6+/7+), Cypher, DTOs/projections, mapped relationships, and scoped save operations**. APIs may vary across versions; verify against your project, especially when distinguishing modern SDN from legacy Neo4j-OGM/older SDN.

> **Core principle:** Load only the subgraph a use case needs and write only the nodes/relationships the business operation intends to change. Never use one entity packed with `@Relationship` collections simultaneously as **read model, write command, and HTTP response** without verifying exact mapping/save behavior.

## 1. Three Scopes That Must Be Controlled Independently

When a request asks "What prerequisites does the Java skill have?", at least three boundaries apply:

1. **Query scope in Neo4j:** Which node does Cypher start from, which relationship types/directions does it traverse, how many hops deep, and how many results does it generate?
2. **Data scope in Java:** Which values does the Neo4j Driver put into `Record`; which nodes/relationships does Spring Data Neo4j map into the object graph?
3. **Write scope on save:** What does an explicit `SET`/`MERGE` change; how will `repository.save(entity)` interpret the relationships present in the object graph?

```mermaid
flowchart LR
  HTTP["GET /skills/{id}"] --> Q["Cypher MATCH / RETURN"]
  Q --> N["Queried Neo4j node + relationships"]
  N --> M["Mapping: Record / Entity / Projection"]
  M --> DTO["Small, bounded HTTP DTO"]
  W["PATCH /skills/{id}"] --> C["Explicit command updating fields & edges"]
  C --> DB["Neo4j transaction"]
  M -. "Risk: saving graph without full context" .-> DB
```

| Layer | Good Scope Example | When Scope Expands Too Far |
| --- | --- | --- |
| **Query** | One `Skill` by tenant + ID, at most 20 direct prerequisites | `*1..10` from a supernode generating millions of paths |
| **Mapping** | `SkillSummary(skillId,name)` | Entity with nested `@Relationship` collections, giant object graph |
| **Response** | Bounded list of IDs and names | JSON serializing entities with circular references |
| **Write** | `SET s.name = $name` on the exact root | `save(partialEntity)` risking syncing missing relationship collections |
| **Architecture** | Neo4j as graph projection, clear source of truth | Broad graph saves plus uncoordinated writes to other datastores |

**Loading the graph** is a runtime and performance concern; **saving the graph** is a data correctness concern. A fix that only tunes `PROFILE` will not protect `save` from deleting or writing the wrong relationships.

## 2. Exercise Data Model: A Multi-Layer Learning Path

Suppose the graph stores three node labels:

- `(:Skill {tenantId,skillId,name,active})` — skill.
- `(:Course {tenantId,courseId,title})` — course.
- `(:Learner {tenantId,learnerId})` — learner.

Relationships:

- `(Skill)-[:REQUIRES]->(Skill)`: left skill requires right skill.
- `(Course)-[:TEACHES]->(Skill)`: course teaches skill.
- `(Learner)-[:ENROLLED_IN]->(Course)`: learner enrolled in course.

```mermaid
flowchart LR
  L["Learner: u42"] -->|ENROLLED_IN| C["Course: spring101"]
  C -->|TEACHES| S["Skill: spring"]
  S -->|REQUIRES| J["Skill: java"]
  S -->|REQUIRES| H["Skill: http"]
  J -->|REQUIRES| O["Skill: oop"]
  J -->|REQUIRES| K["Skill: collections"]
  O -->|REQUIRES| T["Skill: types"]
  K -->|REQUIRES| T
```

A request needing only the name `spring` need not traverse down to `types`. A request for **one-hop** prerequisites need not follow `java` to `oop`; a request computing a **multi-hop** path must bound depth and allowed path count.

### 2.1. Preparing an Exact Node Lookup Path

```cypher
CREATE RANGE INDEX skill_lookup IF NOT EXISTS
FOR (s:Skill)
ON (s.tenantId, s.skillId);
```

This is a **range index** speeding up lookups; it **does not** enforce uniqueness by itself. When `(tenantId,skillId)` is a unique business key, use a constraint with matching semantics supported by your version/edition after cleaning any existing duplicates. `MERGE` on a node cannot replace a verified concurrency constraint.

### 2.2. Enforce Tenant Scoping on Every Access Path

Two tenants may share `skillId=java`. Querying by `skillId` alone can match multiple nodes and expand into other tenants' relationships.

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
RETURN s.skillId AS id, s.name AS name;
```

In Java, obtain `tenantId` from the **authentication/authorization context**, never trusting an unchecked query parameter. During multi-hop traversals, tenant policies must also guard **intermediate nodes**, or write paths must guarantee cross-tenant edges can never be created. Filtering only the root is insufficient for arbitrary graphs.

## 3. Native Neo4j Java Driver Does Not Auto-Load Relationships

The Neo4j Java Driver sends Cypher and receives `Record`/`Value` items for the variables in `RETURN`. A query:

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
RETURN s.name AS name;
```

returns only `name` and **never automatically queries** `REQUIRES`, `TEACHES`, or the rest of the graph. With `RETURN s`, the record carries one node value with metadata/properties per driver semantics; it **does not turn into an object graph holding neighbor nodes and relationships**.

To fetch relationships, ask for them in Cypher:

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH (s)-[r:REQUIRES]->(dep:Skill)
RETURN s, r, dep;
```

Results may repeat `s` across many records because each matching relationship produces one row. If Java materializes all `Record` rows, memory grows with **row count**, not just one root node.

### 3.1. Do Not Mistake `RETURN s` for Lazy Loading

The native driver has no automatic ORM/JPA proxy making `s.getPrerequisites()` fire hidden DB queries. A node in a `Record` exposes its returned properties; it holds no collection of adjacent nodes just because edges exist in the database. You explicitly decide when to run another query.

Spring Data Neo4j behaves differently: a Java entity can declare `@Relationship`, and framework-generated queries/mappers can pull related nodes. **Never extrapolate SDN behavior from the native driver** or vice versa.

### 3.2. A Native Query Can Still Pull "Almost the Entire Graph"

```cypher
MATCH p = (s:Skill {tenantId: $tenantId, skillId: $skillId})
          -[:REQUIRES*1..8]->(dep:Skill)
RETURN p;
```

Here the query itself asks for multi-hop `Path` values; the lack of auto-lazy-loading in the native driver **does not protect** the app from an overly broad query. Path counts can explode rapidly, especially in diamond/converging graphs. Calling `result.list()` pulls every path record into memory. The issue lies in **Cypher + result consumption**, not ORM alone.

## 4. Spring Data Neo4j: `@Relationship` Describes a Mappable Object Graph

In modern Spring Data Neo4j (SDN 6+/7+), an entity can declare relationships to other entities:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

import java.util.HashSet;
import java.util.Set;

@Node("Skill")
public class SkillEntity {
    @Id
    private String id; // Application-assigned global technical ID.

    private String tenantId;
    private String skillId;
    private String name;

    @Relationship(
        type = "REQUIRES",
        direction = Relationship.Direction.OUTGOING
    )
    private Set<SkillEntity> prerequisites = new HashSet<>();

    // Constructors/getters/setters for mapping.
}
```

A `SkillEntity` can now reference multiple `SkillEntity` objects via `prerequisites`. In Java, this creates a potentially large or cyclic object graph. With a repository:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

interface SkillRepository
        extends Neo4jRepository<SkillEntity, String> {
}
```

Inspect the **actual Cypher generated by the repository** and entity mapping behavior in **your exact SDN version**. Framework-generated queries load and persist declared relationships, yet **you must not assume `repository.findById` always loads exactly N hops across all models and versions**. Modern SDN is not Hibernate JPA: never assume a Hibernate-style `LAZY` proxy, nor pass legacy `depth` parameters from old Neo4j-OGM/SDN.

### 4.1. Why Constructors and Fields Matter

When `prerequisites` is mapped as a collection, the entity represents a **relationship state** in Java. That collection might:

- Contain all edges desired by a use case.
- Contain only a subset because a query/projection omitted the rest.
- Be empty because the application instantiated a new entity, not because the database lacks edges.
- Be replaced during mapping or business logic.

**Those four situations are not equivalent.** Specifically, an empty collection on a newly constructed entity is no mandate to wipe all edges in the database. Whenever calling `save` on a partial object graph, verify your library/version's save semantics first.

### 4.2. Bidirectional Fields in Java Are Not Two Separate Edge Types

If a model declares both:

```java
@Relationship(
    type = "REQUIRES",
    direction = Relationship.Direction.OUTGOING
)
private Set<SkillEntity> prerequisites;

@Relationship(
    type = "REQUIRES",
    direction = Relationship.Direction.INCOMING
)
private Set<SkillEntity> requiredBy;
```

those are **two viewpoints of the same relationship type** in the graph. Never assume you should store two opposing edges in Neo4j for one dependency. In Java, two fields create object reference cycles. Returning entities directly as JSON risks **infinite recursion** or huge responses; use separate DTOs.

## 5. Query Patterns That Accidentally Expand the Graph

| Code / Query Pattern | Common Intent | Actual Cost / Risk |
| --- | --- | --- |
| `repository.findAll()` | Fetch list of names | May materialize many entities and pull mapped subgraphs |
| `findById` then serialize entity | Return one skill | Can serialize mapped relationships and trigger cycles |
| `MATCH (n) RETURN n` | Quick data peek | Full-graph scan returning massive nodes |
| `MATCH p=(a)-[*1..8]->(b) RETURN p` | Find related nodes | Unconstrained types/directions/hops risking path explosion |
| Multiple 1:N `OPTIONAL MATCH` clauses | Fetch details and edges | Multiplies intermediate row cardinality |
| `RETURN collect(p)` | Gather all paths | Builds giant list on server before returning |
| Unbounded `Result.list()` | Convert results to list | Retains all records on the Java heap |
| `save(entity)` on truncated graph | Edit one property | Risks syncing missing relationships or cascading writes |
| `saveAll` on relationship-heavy entities | Quick batch write | Heavy transactions/operations, large graph mapping, hard-to-reconcile failures |

Not every pattern above is **wrong in every scenario**: export jobs read large data, and aggregates may need multiple paths. The error is lacking **business bounds, resource budgets, and clear write contracts**.

### 5.1. Estimating Scope with Four Numbers

For every query or entity method, quantify:

1. **Max root nodes** read.
2. **Fan-out** per relationship type and direction.
3. **Max depth** and intermediate path/row count.
4. **Max records and bytes** retained by Java/HTTP.

Suppose each skill averages 8 prerequisites across 5 hops; a tree-like graph produces roughly:

\[
8 + 8^2 + 8^3 + 8^4 + 8^5 = 37\,448
\]

expansions/rows intuitively. Real graphs have converging nodes, cycles, duplicate paths, and skewed degree distributions, so **never** treat that number as a precise forecast. Still, it shows "one root" does not equal "little data."

## 6. When Are `RETURN p`, `RETURN nodes(p)`, or `RETURN dep` Appropriate?

Consider a path `spring → java → collections`:

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH p = (s)-[:REQUIRES*1..3]->(dep:Skill)
RETURN p;
```

Returning `p` transfers full paths with every node and relationship along the way. If an API only needs target node IDs, shipping paths to Java is wasteful:

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH (s)-[:REQUIRES*1..3]->(dep:Skill)
WHERE dep.tenantId = $tenantId
RETURN DISTINCT dep.skillId AS id;
```

These queries return **different output units**:

- `RETURN p`: describes each path; multiple paths may reach the same target.
- `RETURN nodes(p)`: node list per path; still scales with path count.
- `RETURN dep`: one node per matching path row; target endpoints may repeat.
- `RETURN DISTINCT dep.skillId`: one ID per distinct target, though **traversal cost before DISTINCT remains**.
- `RETURN count(DISTINCT dep)`: counts distinct target nodes, yet **counting is not free** if expansion is huge.

If the UI only checks **whether a dependency path exists**, a depth-bounded existence check transfers far less data than returning all paths, though it can still burn CPU on high-fan-out roots or unreachable targets.

### 6.1. Existence Query

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
RETURN EXISTS {
  MATCH (s)-[:REQUIRES*1..3]->(dep:Skill)
  WHERE dep.tenantId = $tenantId
    AND dep.skillId = $targetId
} AS reachable;
```

This returns a boolean instead of a path list. Verify Cypher/Neo4j version support and inspect `EXPLAIN`/`PROFILE`. Note: tenant predicates on root and target **alone are not enough** if intermediate nodes can cross tenants. Enforce safe edge creation and/or path traversal checks.

## 7. `LIMIT` Does Not Bound the Entire Traversed Graph

Example:

```cypher
MATCH (root:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH (root)-[:REQUIRES*1..6]->(dep:Skill)
RETURN DISTINCT dep.skillId
ORDER BY dep.skillId
LIMIT 20;
```

Even though it outputs 20 IDs, the plan may generate, deduplicate, and sort a massive candidate set first. **`LIMIT 20` bounds output where placed; it does not promise only 20 relationships are traversed.**

Variants without blocking sorts/aggregations may stop early depending on the runtime. Do not claim "LIMIT never reduces work"—inspect the actual plan. Equally, never write acceptance checks inspecting only output length and assuming the query is cheap.

### 7.1. Bound Work Across Multiple Layers

| Layer | Limits Needed | What Those Limits Do Not Replace |
| --- | --- | --- |
| API | Max depth, max root IDs, max returned rows | Does not fix an overly broad query plan |
| Cypher | Bounded types/directions/hops; output `LIMIT` | Does not prevent a single supernode expansion step |
| Server | Transaction/query timeouts and version-supported resource guards | Timeouts do not fix bad schemas or query shapes |
| Driver | Deadlines, supported fetch/consumption policies, concurrency | Does not undo work already run on the server |
| Java | Memory budgets, max DTOs, no large graph materialization | Does not fully bound database work |
| HTTP | Response size limits, streaming, pagination | Does not give cross-page snapshot isolation |

Crucially, **max depth must be enforced in the query**, not by slicing paths after loading them into Java. Truncating a list in a controller after `repository.findAll()` is **too late**.

## 8. `EXPLAIN` and `PROFILE` to Locate Explosive Expansions

```cypher
EXPLAIN
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH (s)-[:REQUIRES*1..4]->(dep:Skill)
RETURN DISTINCT dep.skillId
LIMIT 50;

PROFILE
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH (s)-[:REQUIRES*1..4]->(dep:Skill)
RETURN DISTINCT dep.skillId
LIMIT 50;
```

- **`EXPLAIN`** shows the planned execution without running the query.
- **`PROFILE`** runs the query and reports actual metrics such as Rows and DB Hits per operator per runtime/version.
- **Never run `PROFILE` on `CREATE`/`MERGE`/`DELETE` queries in production just to inspect a plan**: write queries still execute and mutate data.
- Plans vary with statistics, indexes, parameter values, Neo4j runtime/version, and degree distributions.

| Signal | What to Inspect |
| --- | --- |
| `NodeIndexSeek` vs. `NodeByLabelScan` | Does it look up the root by a selective key? |
| `Expand(All)` | How many relationships/nodes expand from each root? |
| `Expand(Into)` | Is it checking an edge between two already-bound nodes? |
| `VarLengthExpand` / equivalent | Do intermediate rows explode per hop? |
| `Filter` | Does it discard most rows **after** expensive traversal? |
| `Distinct` / `Aggregation` | How many rows enter deduplication/grouping? |
| `Sort` / `Top` | Is it buffering a huge set to sort before `LIMIT`? |
| `CartesianProduct` | Are `MATCH` patterns accidentally disconnected? |
| `DB Hits` | Logical storage engine accesses, **not** physical disk reads |
| `Estimated Rows` vs. actual `Rows` | Do degree skew / supernodes throw off planner estimates? |

Graphs where average out-degree is small yet a few supernodes have hundreds of thousands of edges are deceptive; always profile **supernodes**, not just low-degree skills.

### 8.1. `OPTIONAL MATCH` Can Multiply Rows Even for One Root

```cypher
MATCH (c:Course {tenantId: $tenantId, courseId: $courseId})
OPTIONAL MATCH (c)-[:TEACHES]->(s:Skill)
OPTIONAL MATCH (c)<-[:ENROLLED_IN]-(u:Learner)
RETURN c.courseId, s.skillId, u.learnerId;
```

A course teaching 15 skills with 1,000 learners generates roughly **15,000 rows** when both branches match. If Java maps each row into a full Course structure, redundant duplication far exceeds "course name + learner count + 15 skills."

Fix: separate branches using **version-appropriate subqueries** or two scoped queries; if only a count is needed, never materialize learner entities. Do not assume multiple `OPTIONAL MATCH` clauses mean "lightweight extra loading."

## 9. JSON Serialization Risks on Cyclic Entities

Suppose a Java entity maps both `prerequisites` and `requiredBy`. Given `A REQUIRES B`, Java holds A pointing to B and B pointing back to A. Returning that entity directly to Jackson:

```java
@GetMapping("/skills/{id}")
public SkillEntity getSkill(@PathVariable String id) {
    return repository.findById(id).orElseThrow();
}
```

illustrates an **anti-pattern**, not production controller code. Risks:

- JSON serialization hits circular references and fails or recurses deeply without guards.
- One response can drag in multi-level entity graphs instead of a few fields.
- Huge payloads, high serialization CPU, heap spikes, and endpoint P99 breaching SLOs.
- Internal entity schema leaks over the API, including unapproved properties/relationships.
- Never assume JPA-style lazy loading; serialization tweaks cannot substitute for properly scoped queries.

### 9.1. Use Dedicated HTTP DTOs

```java
public record SkillSummary(
    String skillId,
    String name
) {}

public record PrerequisiteSummary(
    String skillId,
    String name,
    int directCount
) {}
```

Controllers should return DTOs built **from small, purposeful queries**, rather than loading a huge entity graph and slapping `@JsonIgnore` onto unwanted fields. `@JsonIgnore` may prevent serialization crashes, yet **it does not reduce what was already loaded from Neo4j**.

## 10. Spring Data Neo4j Projections and Custom Queries: Pick per Use Case

A repository can define narrow read methods:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;
import java.util.List;

interface SkillRepository extends Neo4jRepository<SkillEntity, String> {

    @Query("""
        MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
        RETURN s.skillId AS skillId, s.name AS name
        """)
    SkillNameView findSkillName(
        @Param("tenantId") String tenantId,
        @Param("skillId") String skillId
    );

    @Query("""
        MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
        MATCH (s)-[:REQUIRES]->(dep:Skill)
        WHERE dep.tenantId = $tenantId
        RETURN dep.skillId AS skillId, dep.name AS name
        ORDER BY skillId
        LIMIT $limit
        """)
    List<SkillNameView> findDirectPrerequisites(
        @Param("tenantId") String tenantId,
        @Param("skillId") String skillId,
        @Param("limit") long limit
    );
}

interface SkillNameView {
    String getSkillId();
    String getName();
}
```

This is a **directional pattern**; interface projections and alias mapping from `@Query` vary across Spring Data Neo4j/Commons versions, so test mapping in your actual project. When you need strict guarantees on fetched data, map DTOs from scalar-returning queries via the native Driver or `Neo4jClient`; never assume "projection" guarantees only two fields are loaded in every case.

### 10.1. Projections Can Reduce Load, but Measure Them

- **Closed interface projections:** can restrict read/mapped properties on supported repository queries; actual optimization depends on library version, query, and nesting.
- **Nested projections:** including `List<SkillProjection> prerequisites` can still cause Cypher/mapping to load related subgraphs; projections do not cap fan-out automatically.
- **Custom DTO queries:** returning exact scalars (ID/name) in Cypher and mapping explicitly is easier to audit for payload bounds.
- **Open projections / SpEL:** may materialize backing entities or compute values in Java depending on usage; never assume all projections shrink DB work.

In short, **inspect the actual query** and verify scope with `EXPLAIN`/`PROFILE` rather than reading only the Java return type.

## 11. Saving Entity Graphs: Why `save` Is Not a Single-Property Patch

Distinct from traversal cost, when an entity declares `@Relationship`, calling `repository.save(entity)` does not necessarily update only scalar root properties. Spring Data Neo4j handles entity state and **mapped relationships**, applying version-dependent graph save semantics.

Consider this scenario:

```text
Database before update:
  spring -[:REQUIRES]-> java
  spring -[:REQUIRES]-> http

API DTO received:
  { "name": "Spring Framework" }

Java builds SkillEntity:
  id = "t1:spring"
  name = "Spring Framework"
  prerequisites = []  // field defaults to empty collection

Repository:
  save(partialSkill)
```

**Mistake:** treating `prerequisites=[]` on a fresh object as "don't care / unchanged," when the persistence mapper may interpret it as the desired relationship state. Depending on SDN mechanics and entity load state, saving can **delete/synchronize existing relationships** or cascade writes to unexpected related entities.

Do not claim every SDN version always deletes all edges on empty collections; exact behavior depends on mapping, object state, and save paths. **That very uncertainty is why scoped patch commands must be used when updating only scalars.**

### 11.1. Danger of "Truncated" Entities and Custom Queries

A custom `@Query` may return only the root or a subset of relationships. If the application treats the returned object as **the complete graph** and calls save:

1. Unloaded relationships are absent from the Java object.
2. The mapper may not distinguish "not loaded" from "meant to be deleted" if snapshot metadata is absent.
3. Calling `save` can treat the **incomplete relationship set** as the final desired state.
4. Edges may disappear or unintended writes may fire.

Therefore: **an entity loaded for a narrow projection is never a replacement for full-graph save state**. For single-property updates, write property-only update queries. For relationship updates, define explicit **add/remove/replace** commands and postconditions.

### 11.2. Cascading Writes Across Linked Objects

If `root.prerequisites` references other `SkillEntity` objects, the ORM/mapper may inspect/persist those linked nodes and relationships per save semantics. Large or cyclic graphs inflate write work and lock durations even when the API only wanted to rename one skill. Never attach a large `root` graph and call `save` just for convenience when updating one edge.

**Define safety explicitly:** which node changes, which relationship changes, in which direction/type, inside which transaction, and whether replaying the request produces unintended side effects.

## 12. Updating One Property: Scoped Cypher Beats Saving a Partial Graph

When HTTP `PATCH /skills/{id}` only renames `name`, execute a **mutation targeting only the root node** instead of instantiating an entity with empty relationship collections and calling `save`.

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
SET s.name = $newName
RETURN s.skillId AS skillId, s.name AS name;
```

This avoids traversing `REQUIRES`, building Java object graphs, and touching relationships. If optimistic versioning guards against concurrent overwrites, check and increment version:

```cypher
MATCH (s:Skill {
  tenantId: $tenantId,
  skillId: $skillId,
  version: $expectedVersion
})
SET s.name = $newName,
    s.version = s.version + 1
RETURN s.skillId AS skillId,
       s.name AS name,
       s.version AS version;
```

When zero rows return, distinguish **missing node**, **unauthorized**, or **version conflict** per policy; never collapse all cases to `404`. Where concurrent writers must not break versioning, verify Neo4j lock/transaction semantics on the actual write path; reading in one transaction and writing in another **does not** provide CAS.

### 12.1. Java Driver: Managed Write Transaction for Specific Fields

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.TransactionConfig;
import org.neo4j.driver.Values;

import java.time.Duration;

record SkillName(String skillId, String name) {}

final class SkillPatchAdapter {
    private final Driver driver;

    SkillPatchAdapter(Driver driver) {
        this.driver = driver;
    }

    SkillName rename(
            String tenantId,
            String skillId,
            String newName) {

        try (Session session =
                 driver.session(SessionConfig.forDatabase("neo4j"))) {

            return session.executeWrite(tx -> {
                Result result = tx.run("""
                    MATCH (s:Skill {
                      tenantId: $tenantId, skillId: $skillId
                    })
                    SET s.name = $newName
                    RETURN s.skillId AS skillId, s.name AS name
                    """, Values.parameters(
                    "tenantId", tenantId,
                    "skillId", skillId,
                    "newName", newName
                ));

                if (!result.hasNext()) {
                    throw new IllegalArgumentException(
                        "Skill not found or not accessible");
                }

                var row = result.next();
                return new SkillName(
                    row.get("skillId").asString(),
                    row.get("name").asString()
                );
            }, TransactionConfig.builder()
                .withTimeout(Duration.ofSeconds(2))
                .build());
        }
    }
}
```

**Explanation:**

- `Driver` is long-lived and shared across requests; `Session` is short-lived and never shared across concurrent threads.
- `executeWrite` manages the write transaction; the callback may be **retried** on eligible transient errors. Therefore never send emails, emit events with fresh IDs, or increment business metrics inside the callback.
- The query uses **parameters** rather than concatenating input; labels/types remain developer-controlled syntax.
- Return value is a DTO holding only ID and name; no full node entities or relationships escape to JSON.
- `withTimeout` does not replace the overall HTTP deadline, pool wait time, or retry policy.
- This illustrative snippet does not handle full authorization: `tenantId` must come from auth context, and rename permissions must be verified before/during execution.
- For critical patches, add `@Version`/version CAS and request idempotency; this snippet focuses on **write scope**.

### 12.2. Renaming and Syncing Projections Outside Neo4j

If MongoDB holds the authoritative skill record and Neo4j is a read model, renaming directly in Neo4j **should not be the authoritative command**. Write the change in MongoDB with an outbox event, and let a worker update Neo4j using fixed IDs/versions. Conversely, if Neo4j is authoritative for skill relationships, define clearly what commits in Neo4j and how Redis/Cassandra/MongoDB synchronize under eventual consistency. No hidden Java transaction spans multiple datastores.

## 13. Adding One Relationship: No Need to Resave the Full Prerequisite List

Business action: skill `spring` now also requires `testing`. A risky pattern is loading all prerequisites, adding one item to the `Set`, and calling `save(root)` without controlling deep graphs or concurrent editors.

Scoped alternative:

```cypher
MATCH (root:Skill {
  tenantId: $tenantId, skillId: $skillId
})
MATCH (dep:Skill {
  tenantId: $tenantId, skillId: $requiredSkillId
})
MERGE (root)-[:REQUIRES]->(dep)
RETURN root.skillId AS skillId,
       dep.skillId AS requiredSkillId;
```

**Benefits:** the query locates **two nodes by key** and adds/keeps **one `REQUIRES` edge** between them without loading any other relationships of the root.

**Still requires safeguards:**

1. Both `root` and `dep` must belong to the authorized tenant.
2. Business keys must be protected by constraints/versions/transactions so `MATCH` never matches duplicate nodes.
3. If duplicate `REQUIRES` edges already existed between the pair, `MERGE` will not clean up historical duplicates; audit data.
4. Under concurrent writers creating a missing edge, `MERGE` alone should not be treated as an absolute uniqueness guarantee without proper locking/constraints.
5. If dependency cycles are forbidden, check whether adding the edge creates a cycle and guard against races between two writers; a separate pre-transaction `MATCH path` is insufficient.
6. `MERGE` only avoids creating a duplicate edge when the pattern already matches; it does not deduplicate external side effects like points or notifications.

### 13.1. Deleting One Specific Relationship

```cypher
MATCH (root:Skill {
  tenantId: $tenantId, skillId: $skillId
})-[r:REQUIRES]->(dep:Skill {
  tenantId: $tenantId, skillId: $requiredSkillId
})
WITH collect(r) AS matchingRelationships
FOREACH (rel IN matchingRelationships | DELETE rel)
RETURN size(matchingRelationships) AS removedCount;
```

This deletes **only matching `REQUIRES` edges** between those two nodes without deleting `root`/`dep` or wiping all other prerequisites. If duplicates existed, `removedCount` may exceed 1; decide policy before allowing parallels.

**Beware `DETACH DELETE`:** it deletes the node **and all relationships attached to it**. Never run `DETACH DELETE root` to "remove one link"—that destroys surrounding graph connections. Node deletion requires its own workflow, permissions, and data policies.

### 13.2. Updating Relationship Properties

Some edges carry attributes, e.g., `(:Learner)-[:ENROLLED_IN {status, joinedAt}]->(:Course)`. There is no need to load the learner and every enrolled course just to change one enrollment status:

```cypher
MATCH (u:Learner {
  tenantId: $tenantId, learnerId: $learnerId
})
-[enrollment:ENROLLED_IN]->
(c:Course {
  tenantId: $tenantId, courseId: $courseId
})
SET enrollment.status = $status
RETURN enrollment.status AS status;
```

This shrinks mutation scope and avoids using an entity relationship collection as the source of truth for a targeted update. If the schema allows a learner to enroll in a course multiple times historically, the **relationship business key** must be more specific than the node pair.

## 14. Replacing the Entire Relationship Set Differs from Add/Remove

Compare API intents:

| API / Intent | Scope | Appropriate Approach |
| --- | --- | --- |
| `PATCH /skills/spring/name` | One property only | `MATCH ... SET s.name` |
| `POST /skills/spring/prerequisites/testing` | Add one edge | `MATCH` 2 nodes + `MERGE` 1 relationship |
| `DELETE /skills/spring/prerequisites/testing` | Remove one edge | `MATCH` edge by type/target + `DELETE r` |
| `PUT /skills/spring/prerequisites` | **Replace entire set** | Validate full list, version, and transaction |
| `DELETE /skills/spring` | Delete node per policy | Dedicated workflow checking permissions, inbound edges, and related data |

**Full replacement `PUT`** is a destructive change that may be valid yet must be named explicitly. If a client sends an empty list, does it mean "delete all prerequisites" or did the UI send only one paginated slice? If the server cannot tell, never guess.

### 14.1. Safer Replace Workflow

A replace operation needs:

1. Confirmation that the client **truly** intends to replace the entire relationship set, not patch it.
2. `expectedVersion` / ETag so user B does not overwrite user A's changes.
3. Validation of input IDs, duplicates, size caps, tenant membership, and keys.
4. Verification that all target nodes exist before deleting old edges.
5. Executing deletions and creations in **one Neo4j write transaction** with concurrency guards and postconditions.
6. Version bump / audit or operation ID recorded within the same commit.
7. Reconciliation on response timeouts; retries must not emit arbitrary extra side effects.

A Cypher query replacing an entire collection must be reviewed for empty lists and missing targets. For instance, `UNWIND []` produces zero rows, skipping subsequent clauses; if old edges were deleted beforehand, avoid leaving half-finished state or misreporting counts. Validate preconditions and version first, apply changes only when all preconditions pass, and never construct a truncated entity graph and call `save`.

### 14.2. Why Concurrency Makes "Load Then Save" Dangerous

```text
T0: Database root has prerequisites = {java, http}.
T1: Client A reads graph: {java, http}.
T2: Client B adds testing -> {java, http, testing}.
T3: Client A changes name on stale entity and calls save;
    mapper may synchronize graph against {java, http}.
T4: testing risks being lost if save semantics replace relations.
```

This is a **mapper/version-dependent risk scenario**, not a claim that every SDN version deletes edges at T3. The key point: without **version/command scoping**, a stale object graph may misrepresent the intended change. For a single-property patch, `SET s.name` never touches the prerequisite set at all.

## 15. Domain Modeling: Separate Mapped Entities, DTOs, and Commands

A maintainable design uses three model types:

```java
// DTO for HTTP GET.
record SkillSummaryDto(String skillId, String name) {}

// DTO for PATCH, carrying only fields intended to change.
record RenameSkillCommand(
    String skillId,
    String newName,
    long expectedVersion
) {}

// DTO for an explicit relationship action.
record AddPrerequisiteCommand(
    String skillId,
    String prerequisiteSkillId,
    String operationId
) {}
```

An entity graph `SkillEntity` can serve specific domain operations, yet **must never** serve directly as a client PATCH payload. If a client sends JSON omitting `prerequisites`, never let a framework initialize an empty collection and treat that object as the final relationship state.

### 15.1. Should You Use `@Version` in Spring Data Neo4j?

Spring Data supports optimistic locking via a version property on mapped entities. When your project version supports it:

```java
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Skill")
class VersionedSkillEntity {
    @Id
    String id;

    String name;

    @Version
    Long version;
}
```

Intent: reduce **lost updates** when two requests edit the same entity based on stale state. Still:

- `@Version` does not automatically make saving partial graphs safe.
- Verify exactly when version is checked and incremented across save/mutation paths in your active SDN version.
- Custom Cypher updates **do not automatically** pass through repository optimistic-lock logic; custom Cypher must enforce precondition/version checks explicitly.
- You may need a version policy **at the aggregate root**, not only individual nodes, when editing multiple edges.
- Distinguish version conflicts from driver timeouts or permission failures.

**Versioning protects concurrency, while query scoping prevents modifying unintended data.** They complement rather than replace each other.

## 16. Java Driver 5.x: Reading Clean DTOs and Bounding Memory

With the native driver, prefer **returning use-case-specific scalars** and mapping directly to DTOs. Example endpoint returning up to 50 direct (one-hop) prerequisites:

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.TransactionConfig;
import org.neo4j.driver.Values;

import java.time.Duration;
import java.util.ArrayList;
import java.util.List;

record PrerequisiteDto(String skillId, String name) {}

final class PrerequisiteReader {
    private final Driver driver;

    PrerequisiteReader(Driver driver) {
        this.driver = driver;
    }

    List<PrerequisiteDto> findDirect(
            String tenantId,
            String skillId,
            int requestedLimit) {

        int limit = Math.max(1, Math.min(requestedLimit, 50));

        try (Session session =
                 driver.session(SessionConfig.forDatabase("neo4j"))) {

            return session.executeRead(tx -> {
                Result result = tx.run("""
                    MATCH (s:Skill {
                      tenantId: $tenantId,
                      skillId: $skillId
                    })
                    MATCH (s)-[:REQUIRES]->(dep:Skill)
                    WHERE dep.tenantId = $tenantId
                    RETURN dep.skillId AS skillId,
                           dep.name AS name
                    ORDER BY skillId
                    LIMIT $limit
                    """, Values.parameters(
                    "tenantId", tenantId,
                    "skillId", skillId,
                    "limit", limit
                ));

                List<PrerequisiteDto> rows = new ArrayList<>();
                while (result.hasNext()) {
                    var record = result.next();
                    rows.add(new PrerequisiteDto(
                        record.get("skillId").asString(),
                        record.get("name").asString("")
                    ));
                }
                return List.copyOf(rows);
            }, TransactionConfig.builder()
                .withTimeout(Duration.ofSeconds(2))
                .build());
        }
    }
}
```

**Key points:**

- The query expands **one** `REQUIRES` hop and returns two scalars.
- `LIMIT` executes on Neo4j rather than slicing a list in the controller after loading everything.
- Input is capped at 50; adjust limits per data and SLO. `LIMIT 50` still does not replace measuring graph fan-out and `ORDER BY` cost.
- `Result` is consumed **inside the transaction callback**; no live `Result` escapes past transaction/session close.
- The driver handles Bolt streaming/flow control per API; the Java loop does not cap how many relationships the server examines to sort/filter, so keep the query scope reasonable.
- `executeRead` may retry callbacks free of external side effects per policy; it does not guarantee identical results across retries if the graph changes.
- Manage the `Driver` lifecycle at the composition root; never share `Session` concurrently across requests.
- Requests still need an **overall deadline**, bulkheads, and authorization—a 2-second transaction timeout covers only part of the HTTP path.

### 16.1. When Does `Result.list()` Cause Trouble?

```java
// Contraindicated if the query can return millions of records:
var all = tx.run("""
    MATCH p = (s:Skill)-[:REQUIRES*1..8]->(dep:Skill)
    RETURN p
    """).list();
```

`list()` materializes every record into a Java collection. On large result sets, heap usage spikes, causing GC pauses or `OutOfMemoryError`. It does not "load the whole graph" when a query returns 20 rows, yet combining it with **unbounded Cypher** is a major trap.

To export huge datasets, switch to **checkpointed batch jobs, bounded streaming, or keyset pagination** instead of returning a giant `List<Path>` over HTTP. Java memory caps are only partial protection; Cypher itself must avoid overly broad traversals.

## 17. Multi-Hop Traversals in Java: Depth Must Be Enforced at the Database

An endpoint `GET /skills/{id}/prerequisites?depth=4` may let callers choose depth. **Never interpolate `depth` straight into a Cypher string** or leave it unbounded; query structure cannot be arbitrarily parameterized everywhere, especially in classic variable-length path syntax.

An illustrative pattern uses an **allowlist of fixed-depth query templates**:

```java
static String queryForDepth(int depth) {
    return switch (depth) {
        case 1 -> """
            MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
            MATCH (s)-[:REQUIRES*1..1]->(dep:Skill)
            WHERE dep.tenantId = $tenantId
            RETURN DISTINCT dep.skillId AS id LIMIT 50
            """;
        case 2 -> """
            MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
            MATCH (s)-[:REQUIRES*1..2]->(dep:Skill)
            WHERE dep.tenantId = $tenantId
            RETURN DISTINCT dep.skillId AS id LIMIT 50
            """;
        case 3 -> """
            MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
            MATCH (s)-[:REQUIRES*1..3]->(dep:Skill)
            WHERE dep.tenantId = $tenantId
            RETURN DISTINCT dep.skillId AS id LIMIT 50
            """;
        default -> throw new IllegalArgumentException(
            "Unsupported traversal depth");
    };
}
```

This **bounds input and query structure**, not automatically every path's cost. If the graph has cross-tenant intermediate nodes, add path predicates/constraints to prevent traversing across tenants. If the root is a supernode, even depth 3 with `LIMIT 50` can be expensive; profile it.

### 17.1. Why Not "Load Everything and Trim to 3 Levels in Java"?

- The server has already expanded deep hops and generated huge intermediate rows.
- The driver has already transferred massive paths/relationships over the network.
- Mappers may build deep object graphs with cycles.
- Trimming fields in the controller afterwards **does not undo** the work already spent.
- Loading cross-tenant data into objects also increases leak risk via logs or serialization bugs.

**Trim early** in the query and access pattern, not merely at the response layer.

## 18. Read-Only Projections and Versioning/Freshness When the Graph Updates

When Neo4j serves a recommendation graph synchronized asynchronously from an authoritative MongoDB source, even a tightly scoped query can return **stale data** if consumers have not yet applied recent events. This is completely different from "loading the whole graph."

Example:

```text
MongoDB commit:
  skillId=spring, version=18, added prerequisite=testing

Outbox:
  eventId=e901, version=18

Neo4j projection:
  root version=17, lacks REQUIRES testing edge yet

Java reads Neo4j:
  valid prerequisite list in the current graph,
  yet stale relative to authoritative MongoDB.
```

To communicate clearly with the UI:

- Store/display `projectionVersion`/checkpoints only when verifiable data exists.
- Set a freshness budget: can recommendations lag by a few seconds, or does the flow require immediate read-your-writes?
- When authoritative results are required, read from the source of truth or wait on a checkpoint per contract rather than simply raising timeouts.
- Neo4j bookmarks track causal order **across Neo4j sessions/transactions** per cluster capabilities; they do not apply pending MongoDB events to Neo4j.
- On event replays, use `eventId` and version to prevent projections from moving backward.

### 18.1. Separating Intra-Graph Consistency from Projection Consistency

A Neo4j transaction committing `spring REQUIRES testing` can be read back using bookmarks/causal policies within a Neo4j cluster. Yet if Neo4j has not received an upstream event from outside Neo4j, bookmarks cannot materialize unwritten data. Scoping graph queries and ensuring projection freshness are **two independent constraints**.

## 19. Retries, Timeouts, and Unknown Write Outcomes

The Java Driver provides managed transactions, yet not receiving a response **does not guarantee** the transaction failed to commit. When a network timeout hits after a write call, the client may not know whether the state persisted.

| Situation | Observation | Required Handling |
| --- | --- | --- |
| Scalar query returns empty | No matching node/edge in this read | Valid empty result; verify permissions |
| Traversal query times out | No result before deadline | Inspect plan, fan-out, indexes, concurrency; never raise timeouts endlessly |
| Connection reset after saving edge | Commit outcome may be uncertain | Look up by operation ID / business key; never blindly create another edge |
| Managed callback retried | Callback code runs again | Keep external side effects outside callbacks |
| `MERGE` hits duplicate nodes due to missing constraint | Root lookup is no longer unique | Clean data/constraints; never assume `MERGE` guarantees uniqueness alone |
| `save(partialEntity)` writes wrong scope | Edges synchronized unintentionally | Switch to scoped patches/queries; test mapper semantics |
| Serializing graph entity hits cycle | JSON crash or huge response | Separate DTOs; never return full entities |
| Deletion via `DETACH DELETE` | Attached edges wiped | Never use to remove a single relationship |
| Neo4j projection lags MongoDB | UI shows stale graph | Track checkpoints, replays, and authoritative source |
| Pool exhausted by heavy queries | P99 latency spikes / timeouts | Bulkheads, in-flight limits, query optimization |

### 19.1. Idempotency Pattern for Adding a Relationship

An operation `AddPrerequisite(skillId,depId,operationId)` needs a **stable operation ID** across submissions. `MERGE (root)-[:REQUIRES]->(dep)` avoids creating a second edge if the pattern already exists in visible state, yet it does not deduplicate notifications, audit events, or external side effects.

A stronger design:

1. Protect node uniqueness (and relationship IDs if required by the domain).
2. Record `operationId`/payload hash inside the appropriate commit boundary.
3. If a retry finds existing state, verify it matches **the exact same intent**, not a different operation.
4. Separate single-edge additions from **full-set replacements**; their idempotency semantics differ.
5. When syncing to Redis/Cassandra/MongoDB, use outbox events with consumer deduplication; Neo4j transactions do not commit across stores.

Never claim "exactly once" merely because a Java callback has a retry policy or `MERGE` looks idempotent.

## 20. Connection, Memory, Concurrency, and Query Time Bounds

When an API accidentally loads many relationships, query execution time is not the only cost. Resources tied up include:

- **Neo4j server:** traversal CPU, storage/page cache, sort/aggregation/path enumeration memory, transaction state, and connections.
- **Java Driver:** Bolt streams, buffered unconsumed records, open sessions/transactions, and connection pools.
- **Java heap:** entity graphs, `List<Record>`, DTO collections, JSON serialization buffers, and app caches.
- **HTTP gateway/client:** large response bytes, timeouts, long-lived sockets, and retry pressure.

If 100 concurrent requests each expand 50,000 relationships, trimming each response to 20 items **at the end of the controller** fails to stop the work sent to Neo4j.

### 20.1. Workload Protection Plan

| Workload | Appropriate Load | Safeguards |
| --- | --- | --- |
| View skill name | One node, few scalars | Index-anchored query, tiny DTO, short timeout |
| Direct prerequisites list | One hop, bounded response | Fixed query and limit; profile supernodes |
| 2–3 hop learning path | Bounded traversal with fan-out budget | Depth allowlist, timeout, execution plan, suitable caching |
| Tenant full-relationship export | Background job, potentially huge | Streaming, checkpoints, admission control, audit |
| Rename patch | One root, few properties | Targeted `SET` + versioning/permissions |
| Add one prerequisite | One root, one target, one edge | Targeted `MERGE`/constraints, operation ID dedup |
| Replace all prerequisites | Destructive aggregate-level mutation | Full validation, `expectedVersion`, transaction, rollback/reconcile |

Enforce an **overall deadline** from HTTP ingress to response, not just a transaction timeout. Isolate heavy traversals in separate bulkheads from point lookups and critical writes so background exports cannot starve API connection pools.

### 20.2. Do Not Rely on Connection Pools for All Backpressure

Pools cap concurrent connections to an extent, yet one long connection/transaction can still hold large resources. When a Java query returns many records and processes slowly:

- Buffered pending results can grow depending on driver/Bolt/fetch behavior.
- Long transactions/sessions hold server/driver resources.
- Making network calls to Redis/MongoDB inside the record-reading loop holds DB resources for the duration of external calls.
- Cancelling in Java does not guarantee the server did not perform work.

Map DTOs quickly and consume data within short transaction scopes, then run external work via designed pipelines. For large datasets, use bounded, checkpointed jobs/streams rather than holding one long transaction open for everything.

## 21. Test Matrix: Bounded Reads and Edge-Safe Writes

Testing that controllers return HTTP 200 is not enough. Verify **before-and-after graph state**, actual Cypher queries, record counts, and edge counts.

| Test | Data / Condition | Expectation |
| --- | --- | --- |
| Read skill summary | Root with 100 prerequisites | Query returns ID/name only; never requests 100 related nodes |
| Read one-hop prerequisites | Root with 5 edges | Returns at most limit with exact direction/type |
| Supernode root | Root with 100,000 edges | Stays within memory, deadline, and p99 budgets |
| Query depth=3 | Graph with cycles and converging paths | Blocks depth outside allowlist; distinguishes unique nodes vs. paths |
| Chained `OPTIONAL MATCH` | Course with 15 skills and 1,000 learners | Detects 15,000 rows vs. two independent lists |
| `findAll()` on large entities | 50,000 nodes with mapped relationships | Excluded from hot HTTP paths; replaced with scoped queries/projections |
| Jackson serializing bidirectional entity | `A REQUIRES B` with reverse mapping | Never returns graph entities directly; small DTOs, no recursion |
| Name patch | Root with `{java,http}` | After rename, both edges remain intact |
| Add `testing` | Root with `{java,http}` | After write, `{java,http,testing}` present without losing existing edges |
| Remove `http` | Root with `{java,http,testing}` | Only `http` edge vanishes; Skill node `http` stays |
| Partial entity save | Entity with ID/name only, empty collection | Test per SDN version: detect any unintended relationship mutations |
| Concurrent writers | A renames while B adds prerequisite | B's update is never lost; versioning/transactions follow contract |
| Replace with stale expectedVersion | B added edge before A | A hits conflict and never wipes B's new edge |
| Cross-tenant traversal | Test data edge mistakenly connects t1 to t2 | API never returns/writes t2 data; intermediate nodes checked |
| Write fails after commit before reply | Response dropped via fault injection | Unknown outcome reconciled by operation ID |
| Projection lag | Source event v18, Neo4j v17 | Never claims Neo4j matches source freshness |
| Performance regression | Skewed degrees, cold/warm cache | `PROFILE`/metrics catch rising rows/DB hits |

### 21.1. Simple Technical Test: Renaming Must Not Delete Edges

Before calling the API:

```cypher
MATCH (s:Skill {tenantId: 't1', skillId: 'spring'})
      -[:REQUIRES]->(dep:Skill)
RETURN collect(dep.skillId) AS before;
```

Suppose `before` is `["http","java"]` (order is unspecified without sorting). Call the rename endpoint:

```text
PATCH /skills/spring/name
Body: {"name":"Spring Framework"}
```

Then run:

```cypher
MATCH (s:Skill {tenantId: 't1', skillId: 'spring'})
      -[:REQUIRES]->(dep:Skill)
RETURN collect(dep.skillId) AS after;
```

Compare the **sets** of IDs: they must match. Also check duplicate edge counts when the schema allows parallel edges. If a test calling `save(partialEntity)` produces a different result, that proves the update path must change or mapper semantics must be addressed before production.

### 21.2. Testing Read Paths with Record Counts and Plans

For `GET /skills/spring`, expect Cypher returning only required scalars; `PROFILE` should show an appropriate root seek with **no unneeded traversals**. For dependency listings, seed skewed degree distributions and measure actual `Rows`, `DB Hits`, and p99 latency. If a query returns 20 items while `VarLengthExpand` produced 200,000 rows before `DISTINCT`, flag a performance risk.

### 21.3. Combining Unit Tests and Integration Tests

Unit tests can verify:

- Rejecting `depth=0` or `depth=100`, selecting only allowlisted query templates.
- Mappers converting `Record` with only `skillId/name` into DTOs without entity graphs.
- Services distinguishing `not found`, `conflict`, and `unknown outcome`.
- Patch commands carrying no empty replacement relationship collections.

However, **unit tests cannot verify** SDN-generated queries, `save` behavior on unloaded relationships, or Neo4j planner choices. Run integration tests on the target Neo4j/SDN versions with cycles, many edges, multiple tenants, and concurrent transactions.

## 22. Practice Exercise: Learning Graph API with Two Hidden Bugs

A Java learning platform stores its skill graph in Neo4j. Skills can require many prerequisites, and popular nodes have hundreds of thousands of incoming edges. The backend team implemented:

```java
// Anti-pattern: returns entity directly with unbounded relationships.
@GetMapping("/skills/{id}")
public SkillEntity read(@PathVariable String id) {
    return repository.findById(id).orElseThrow();
}

// Anti-pattern: reuses the same entity for PATCH.
@PatchMapping("/skills/{id}")
public SkillEntity patch(
        @PathVariable String id,
        @RequestBody SkillEntity input) {
    input.setId(id);
    return repository.save(input);
}
```

With `@Relationship(REQUIRES)` on `SkillEntity`, a PATCH request sends only the name. Concurrently, another user just added prerequisite `testing`.

**Questions:**

1. Identify two independent bugs in the `GET` and `PATCH` APIs above.
2. Distinguish Cypher traversal cost from SDN materialization cost and Jackson serialization cost.
3. Explain why `repository.findById` carries no contract to "load only two properties" just from its entity return signature.
4. Write Cypher returning `skillId,name` of a node by `tenantId,skillId` without requesting edges.
5. Write Cypher returning at most 20 direct prerequisites in the right `REQUIRES` direction scoped by tenant.
6. Write Java Driver 5.x `executeRead` mapping results into bounded `SkillSummaryDto` values.
7. Why can calling `Result.list()` on a multi-hop `RETURN p` query trigger `OutOfMemoryError`?
8. Compare `RETURN p`, `RETURN dep`, and `RETURN DISTINCT dep.skillId` by output unit and intermediate cost.
9. Implement `PATCH` changing only `name` via Cypher `SET`; prove graph edges stay unchanged.
10. For "add prerequisite testing," why prefer a targeted edge `MERGE` over resaving the whole collection?
11. For "replace all prerequisites," what expected version, validation, authorization, and transaction rules are needed?
12. Explain what can happen when client A saves a stale entity after client B added an edge.
13. In a bidirectional `prerequisites`/`requiredBy` model, why can returning the entity directly cause JSON loops?
14. If the graph has a cycle `spring→java→oop→spring`, how should depth limits and traversals be handled?
15. Why does `LIMIT 20` after `DISTINCT` not guarantee the server touches only 20 edges?
16. When an API returns multiplied rows from two independent `OPTIONAL MATCH` clauses, how do you detect and fix it?
17. If Neo4j is a projection from a MongoDB outbox, do Neo4j bookmarks help a consumer catch up on unprocessed events?
18. Design fault injection for a dropped response after creating an edge; how do retries avoid duplicating business effects?
19. Which metrics detect query plan regressions, high heap usage, or pool exhaustion?
20. Write a code review checklist preventing reckless use of `findAll()` or `save(partialEntity)`.

### 22.1. Solution Hints

- **GET:** use DTOs/projections with scalar-returning Cypher; look up root by tenant ID and skill ID instead of loading an entity graph just to show two fields. Bound limits, deadlines, and verify JSON exposes no cycles or extra data.
- **PATCH:** use `MATCH ... SET s.name` (or versioned mutations) so relationship collections outside the intent are not synchronized. Client JSON **is not** full graph state.
- **Add/remove:** mutate one targeted edge inside a transaction after validating target IDs and tenant. Never use `DETACH DELETE` to remove one edge.
- **Replace:** API naming must express full-set replacement; enforce preflight checks, versions, and concurrency tests. Never let UI send one paginated page of relations and let the server treat it as the entire set.
- **Traversal:** index-anchored root, proper direction/type, bounded depth; inspect `Rows` and `DB Hits` at `Expand` and `Distinct` with `PROFILE`.
- **Save:** test against your exact SDN version and entity shape because load/save semantics differ. On timeouts, reconcile by operation ID/payload rather than retrying infinitely.
- **Read model:** if Neo4j lags behind the MongoDB source, use checkpoints/versions and replays; bookmarks solve intra-Neo4j causal order within supported bounds.

## 23. Release Checklist: Controlling Graph Scope per Use Case

1. **Read or write?** Is this a display query, traversal, node patch, edge add/remove, or full replacement?
2. **Right target?** Do you need node/properties, paths, counts, or booleans? Are you returning excess entity graphs?
3. **Right anchor?** Is the root located by tenant and ID via appropriate indexes/constraints?
4. **Right relationships?** Are type, direction, depth, and intermediate nodes bounded by business rules?
5. **Cardinality?** Have you measured degree skew/supernodes, actual `Rows`, and `DB Hits` at `Expand`?
6. **Intermediate rows?** Do `OPTIONAL MATCH`, `CartesianProduct`, `DISTINCT`, or sorting inflate data?
7. **Result bounds?** Are rows/bytes limited in Cypher rather than slicing a `List` after loading?
8. **Mapping?** Does the native Driver return `Record/Value` or does SDN map `@Relationship`? Have generated queries been inspected?
9. **Lazy loading?** Is anyone assuming JPA proxies or legacy `depth` APIs that modern SDN does not guarantee?
10. **DTOs?** Does HTTP avoid returning bidirectional entities, JSON cycles, and sensitive fields?
11. **Patches?** Do updates modify only requested fields without calling `save` on incomplete entity graphs?
12. **Relations?** Are single-edge add/remove cleanly separated from full-set replacements with explicit API semantics?
13. **Concurrency?** Do versioning, transactions, and constraints protect concurrent writers?
14. **Idempotency?** Are operation IDs stable so retries never duplicate side effects or drop edges?
15. **Exceptions?** Do you distinguish empty results, version conflicts, timeouts, and unknown commit outcomes?
16. **Transactions?** Are managed callbacks free of external events/side effects that driver retries could replay?
17. **Deadlines?** Are query timeouts, overall request deadlines, memory budgets, bulkheads, and cancellations clear?
18. **Security?** Do tenant and permissions derive from auth context, checking intermediate and target nodes?
19. **Scaling?** Are heavy traversals isolated to background jobs/exports rather than exhausting API connection pools?
20. **Other datastores?** Is Neo4j authoritative or a projection of MongoDB/Cassandra/Redis; how are freshness and replays handled?
21. **Verification?** Do integration tests cover SDN save, concurrent writers, large graphs, cycles, supernodes, and tenant isolation?
22. **Operations?** Are p95/p99, graph degrees, DB hits, heap/GC, pool waits, write conflicts, and projection lag monitored?

## 24. Conclusion

**Scoped graph reads** and **scoped graph writes** are two mandatory disciplines when integrating Neo4j with Java. The native Neo4j Driver returns only what Cypher requests, yet a multi-hop `RETURN p` query or unbounded `Result.list()` can still pull massive paths into memory. With Spring Data Neo4j, `@Relationship` turns entities into object graphs; reading or saving an entity can touch related nodes/edges depending on query and mapping. Consequently, calling `repository.findById`/`findAll` or `save(partialEntity)` without verifying loaded data and save semantics endangers both performance and graph integrity.

The sound approach is **one contract per use case**: index-anchored queries returning small DTOs for reads, traversals with explicit types/directions/depths/budgets, and targeted Cypher commands modifying only intended properties or edges for writes. Measure real cost with `EXPLAIN`/`PROFILE`; separate patches, add/remove, and full replacements; enforce transactions, versioning, constraints, operation IDs, and reconciliation for unknown outcomes. In a platform combining MongoDB, Redis, Cassandra, and Neo4j, also clarify source of truth and freshness: even an efficiently loaded graph can still be stale if projections lag behind.

A reliable Java–Neo4j API does more than return right answers today; it proves it **does not accidentally load excessive relationships, does not drop edges on save, does not leak cross-tenant data, and holds up as graphs grow or faults occur**.

### Official References

- Neo4j Java Driver Manual — Sessions, transaction functions, result processing, bookmarks: https://neo4j.com/docs/java-manual/current/
- Neo4j Cypher Manual — MATCH patterns, variable-length paths, and subqueries: https://neo4j.com/docs/cypher-manual/current/patterns/
- Neo4j Cypher Manual — Execution plans, EXPLAIN, and PROFILE: https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/execution-plans/
- Spring Data Neo4j Reference — Mapping, relationships, repository methods, projections, and saving entities: https://docs.spring.io/spring-data/neo4j/reference/
- Spring Data Neo4j Javadoc — @Node and @Relationship: https://docs.spring.io/spring-data/neo4j/docs/current/api/
- Neo4j Operations Manual — Query monitoring and resource configuration: https://neo4j.com/docs/operations-manual/current/
