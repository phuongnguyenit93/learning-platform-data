# Transactions, Relationship Updates, and Integrity Across Graph Systems

## 1. Graphs represent relationships, but what guarantees those relationships are valid?

In a graph database, applications store **vertices/nodes**, **edges/relationships**, and **properties**. Basic operations like adding a vertex, connecting an edge, changing a property, and deleting an edge look simple. Yet one small mutation can affect multiple business rules.

For example, in a collaboration system:

```text
(:User {userId: "U42"})-[:MEMBER_OF {role: "EDITOR"}]->
(:Group {groupId: "G7"})
```

When adding this relationship, the application may need to uphold several conditions:

- Both user `U42` and group `G7` exist.
- The user has permission to join the group.
- Each user–group pair has at most one active membership.
- The `EDITOR` role is granted only when group policy allows it.
- If a client retries the request after a timeout, the application does not create a duplicate membership.
- If an error occurs midway through updating multiple nodes/edges, the graph is not left half-written in an invalid state.
- If a permission-change event must be sent to another service, both systems stay reliably synchronized.

These conditions concern **transactions**, **concurrency**, and **integrity**, not merely edge-creation syntax.

**Core point:** no single transaction rule applies identically across all graph NoSQL products. Neo4j, JanusGraph, Amazon Neptune, and ArangoDB differ in modeling, APIs, constraints, isolation, and backends. As you read this lesson, distinguish *business correctness requirements* from *the guarantees a specific graph database actually provides*.

### Learning objectives

After this lesson, you will be able to:

1. Identify invariants before creating, updating, or deleting a relationship.
2. Distinguish atomicity, isolation, consistency, durability, retries, and idempotency.
3. Explain why a transaction does not automatically protect every complex graph rule.
4. Design relationship updates under concurrent requests.
5. Distinguish product-specific guarantees to verify in Neo4j, JanusGraph, Neptune, or other graph engines.
6. Build strategies for error handling, deletion, and external-system synchronization.

## 2. Five layers of integrity in a graph model

### 2.1. Identity integrity

Business identifiers must accurately distinguish entities. For example:

> Within the application scope, there must never be two `User` nodes with the same `userId = "U42"`.

A graph system may support property indexes or unique constraints. However, **creating an index for fast lookup** and **enforcing uniqueness under concurrent writes** are two distinct capabilities that must not be confused.

Using two separate statements:

```text
IF NOT EXISTS(User("U42")):
    CREATE User("U42")
```

allows two clients to both observe "does not exist" and both create nodes. That is a **check-then-create race**. You need a unique constraint or a product-guaranteed conditional write mechanism.

### 2.2. Structural integrity

The `MEMBER_OF` edge in the example runs from `User` to `Group`. The application may require:

- Source must be `User`; target must be `Group`.
- Both nodes must be valid and not deactivated.
- Self-loops must be forbidden if that relationship type disallows them.
- When deleting a node, incident edges must be handled according to policy.

Some graph engines prevent edges from existing without endpoints. Yet that **does not mean** the system automatically enforces rules on node labels, user status, authorization, or cascading deletion logic.

### 2.3. Cardinality integrity

Cardinality defines **how many relationships of a given type a node may participate in**:

| Invariant | Example | Level of handling required |
|---|---|---|
| At most one relationship per pair | A user follows another user at most once | Uniqueness by endpoint pair and edge type |
| At most one outgoing edge | Each employee has one current direct manager | Coordinate competing writes |
| At least one connected edge | An active group must have at least one admin | Validate across the full member set |
| Multiple edges between the same two nodes | A customer buys multiple times at a store | Requires an ID per event, e.g., `orderId` |
| Only one active edge at a time | A person can change managers without having two simultaneously | Manage validity intervals and history updates |

A simple uniqueness constraint cannot cover every cardinality rule. In particular, rules like "at least one" or "no two overlapping intervals" usually require business logic and concurrency control.

### 2.4. Global structural integrity

Some invariants depend on **multiple edges simultaneously**:

- A category tree must contain no cycles.
- A dependency network must remain acyclic along a given edge type.
- Every node except the root must connect to exactly one parent.
- No authorization path may cross a restricted zone.

A graph database may support path queries to **check** those conditions. Yet a query check alone does not protect the invariant when another transaction mutates the graph concurrently.

### 2.5. Cross-system integrity

When the graph stores memberships while an authorization system stores a corresponding projection, graph changes usually must trigger external events or updates.

Example:

```text
Graph: CREATE (U42)-[:MEMBER_OF]->(G7)
Broker: PUBLISH MemberJoined(U42, G7)
IAM: GRANT role for U42 in G7
```

Even when a graph database guarantees ACID for a local transaction, that transaction normally **does not span** the message broker and IAM system. Applications must define synchronization models, ordering, retries, and reconciliation.

## 3. What do transactions protect?

### 3.1. The four letters of ACID and their scope

| Property | Meaning | Questions to ask |
|---|---|---|
| **Atomicity** | A group of operations succeeds or fails as one commit unit | Can a membership node and two edges be created in one transaction? |
| **Consistency** | Data preserves valid conditions enforced by the DB or application | Which constraints are actually enforced at commit time? |
| **Isolation** | How concurrent transactions may observe or affect one another | Can two operations checking "no edge exists" both create an edge? |
| **Durability** | Committed changes survive per the durability guarantee | When is a write acknowledged, and what survives failover? |

The word "consistency" in ACID refers to preserving valid state transitions. It is not synonymous with replica read levels or "every cluster node sees the exact same state instantaneously".

### 3.2. Example of an update split across transactions

Suppose membership is modeled as a node with its own lifecycle:

```text
(User U42) --HAS_MEMBERSHIP--> (Membership U42:G7)
(Membership U42:G7) --IN_GROUP--> (Group G7)
```

Workflow:

1. Create `Membership`.
2. Connect `User` to `Membership`.
3. Connect `Membership` to `Group`.

If each step commits separately, a failure in step 2 or 3 leaves business-level orphaned nodes/edges. If the graph engine executes all three steps in **one transaction**, rollback ensures no partial intermediate state remains after failure.

Still, distinguish carefully:

- **One request containing multiple statements:** not necessarily an atomic transaction across all statements.
- **One write batch:** does not necessarily roll back every item if one fails.
- **One local transaction:** does not cover mutations in external services.
- **One committed transaction:** not guaranteed to be visible identically and instantly on every replica in every region.

### 3.3. Atomicity does not replace isolation

Suppose each employee has at most one direct manager. Initially no `REPORTS_TO` edge exists.

```text
T1: reads E1, sees no REPORTS_TO
T2: reads E1, sees no REPORTS_TO
T1: creates (E1)-[:REPORTS_TO]->(M1)
T2: creates (E1)-[:REPORTS_TO]->(M2)
```

If both transactions commit under a mechanism that does not protect that condition, the final state has two managers. Each transaction may be completely atomic, yet the **cross-transaction invariant has been broken**.

Protection mechanisms may include appropriate constraints, locking/serialization, optimistic concurrency, conditional updates on a representative record, or stronger isolation levels supported by the engine. Never assume safety merely because a transaction carries the label ACID.

### 3.4. Common concurrency anomalies

| Issue | Scenario | Consequence |
|---|---|---|
| Duplicate creation | Two requests create the same relationship | Two edges for one business link |
| Lost update | Two clients update the `role` property | One update overwrites the other |
| Write skew | Two admins concurrently demote each other | Group ends up with zero admins |
| Phantom edge | While checking "no edge exists", a new edge is inserted | Read condition is no longer true |
| Deadlock/conflict | Two transactions lock resources in opposite order | One transaction aborts/retries |
| Ambiguous commit | Client times out after sending commit | Unclear whether retry is safe |

These scenarios matter especially when the graph is updated by multiple application instances or background workers.

## 4. Neo4j example: constraining nodes and creating relationships

The statements below use **Neo4j Cypher**, not a generic NoSQL language. They illustrate combining constraints with relationship design; check documentation for your exact version and edition.

### 4.1. Setting identity constraints

Neo4j 5 syntax example:

```cypher
CREATE CONSTRAINT user_id_unique IF NOT EXISTS
FOR (u:User)
REQUIRE u.userId IS UNIQUE;

CREATE CONSTRAINT group_id_unique IF NOT EXISTS
FOR (g:Group)
REQUIRE g.groupId IS UNIQUE;
```

These are property uniqueness constraints. They prevent two nodes with the same label from sharing `userId` or `groupId`. Do not confuse this with a **property existence constraint**: requiring "every user must have an ID" and "IDs must not collide" differ in capability, edition support, and semantics.

Creating data:

```cypher
MERGE (u:User {userId: 'U42'})
ON CREATE SET u.displayName = 'An';

MERGE (g:Group {groupId: 'G7'})
ON CREATE SET g.name = 'Data Engineering';
```

`MERGE` matches or creates a pattern per Cypher semantics. It is **not a guarantee that no pattern can ever be duplicated under concurrency**. Constraints on business IDs provide an essential safeguard when multiple requests create nodes concurrently.

### 4.2. Creating relationships directly

Example linking a user to a group:

```cypher
MATCH (u:User {userId: $userId})
MATCH (g:Group {groupId: $groupId})
MERGE (u)-[r:MEMBER_OF]->(g)
ON CREATE SET
  r.joinedAt = datetime(),
  r.state = 'ACTIVE'
RETURN u.userId AS userId,
       g.groupId AS groupId,
       r.state AS state;
```

This statement illustrates matching or creating an edge in a graph. However:

- If `MATCH` fails to find either endpoint, edge creation will not run for that row.
- `MERGE` checks the specified pattern without automatically enforcing cardinality, state, or permission invariants.
- If data already contains multiple `MEMBER_OF` edges between two nodes, the query can match multiple relationships.
- If multiple concurrent transactions create edges for the same pair, uniqueness must be verified under product-supported isolation/locking and constraints.
- `ON CREATE SET` does not automatically handle a "rejoin" request when an edge already exists in `REVOKED` state.

**One successful run in development does not prove safety under thousands of concurrent writes.**

### 4.3. When a relationship has its own identity

If membership carries multiple fields such as `role`, `joinedAt`, `validTo`, and `state`, or needs history, an intermediate node can be used:

```text
(User U42)
   |
   | HAS_MEMBERSHIP
   v
(Membership {userId:"U42", groupId:"G7"})
   |
   | IN_GROUP
   v
(Group G7)
```

In Neo4j 5, uniqueness on a pair of node properties can be declared as:

```cypher
CREATE CONSTRAINT membership_pair_unique IF NOT EXISTS
FOR (m:Membership)
REQUIRE (m.userId, m.groupId) IS UNIQUE;
```

A create/update statement inside a transaction:

```cypher
MATCH (u:User {userId: $userId})
MATCH (g:Group {groupId: $groupId})
MERGE (m:Membership {
  userId: $userId,
  groupId: $groupId
})
ON CREATE SET
  m.state = 'ACTIVE',
  m.joinedAt = datetime()
MERGE (u)-[:HAS_MEMBERSHIP]->(m)
MERGE (m)-[:IN_GROUP]->(g)
RETURN m.userId, m.groupId, m.state;
```

The invariant of a unique `Membership` node by `(userId, groupId)` is clearly expressed. Still, this does not turn the graph into a relational system with foreign keys:

- Another code path could still attach stray extra edges.
- A `Membership` node could exist missing one of its links if written across broken transaction boundaries.
- Node uniqueness does not automatically guarantee exactly one `HAS_MEMBERSHIP` and `IN_GROUP` edge in all scenarios.
- Reactivating a `REVOKED` membership must be an explicit business operation with proper guards.

Choose an intermediate node when a relationship has its own lifecycle or needs independent identity. For a simple link, a direct edge model may be cleaner.

### 4.4. Transaction drivers and callbacks may be re-executed

Illustration using the Neo4j JavaScript Driver as **abbreviated pseudocode**:

```javascript
async function joinGroup(driver, userId, groupId) {
  const session = driver.session({ database: "neo4j" });

  try {
    return await session.executeWrite(async tx => {
      const result = await tx.run(
        "MATCH (u:User {userId: $userId}) " +
        "MATCH (g:Group {groupId: $groupId}) " +
        "MERGE (m:Membership {userId: $userId, groupId: $groupId}) " +
        "MERGE (u)-[:HAS_MEMBERSHIP]->(m) " +
        "MERGE (m)-[:IN_GROUP]->(g) " +
        "RETURN m",
        { userId, groupId }
      );

      if (result.records.length !== 1) {
        throw new Error("User or Group does not exist");
      }

      return result.records[0].get("m");
    });
  } finally {
    await session.close();
  }
}
```

This example focuses on **callback transaction scope**, omitting permission checks, state checks, conflict handling, and business errors needed in production.

Managed transactions in some Neo4j drivers can retry on transient errors. Therefore, callbacks must be safe to re-execute: never charge money, send emails, or publish external events directly inside the callback without idempotent design. Driver versions and retry policies must be verified in official documentation.

## 5. Updating relationships: create, modify, reassign, delete

### 5.1. Creating edges and deciding relationship identity

Two edges between the same node pair can be:

- **Invalid**, if a user may follow another user at most once.
- **Valid**, if two edges represent two separate purchases with distinct `orderId`s.

Therefore, define each relationship's identity:

```text
FOLLOWS:
    key = (followerId, followeeId)

PURCHASED:
    key = orderId

EMPLOYED_BY:
    key = (personId, companyId, validFrom)
```

These keys belong to the **business model**. Whether the database can enforce that exact key via constraints must be verified per product.

### 5.2. Modifying edge properties

Example changing a role in Neo4j:

```cypher
MATCH (u:User {userId: $userId})-[r:MEMBER_OF]->
      (g:Group {groupId: $groupId})
SET r.role = 'MODERATOR',
    r.updatedAt = datetime()
RETURN r.role;
```

This query can modify multiple relationships if the pattern matches multiple edges. To update exactly one relationship, identify the edge uniquely or enforce corresponding cardinality. If updates depend on prior values, guard against **lost updates**.

For example, two requests both read `role = 'EDITOR'`; one changes it to `MODERATOR`, while the other changes it to `VIEWER`. If the rule says "only update role if the version still matches", use conditional updates/CAS or an engine-supported locking mechanism.

### 5.3. Reassigning an edge endpoint

Org-chart graph:

```text
Before: (E1)-[:REPORTS_TO]->(M1)
After:  (E1)-[:REPORTS_TO]->(M2)
```

A manager reassignment operation typically needs to:

1. Verify `E1` and `M2` exist.
2. Verify the actor has permission to make the change.
3. Ensure `M2` is not a subordinate of `E1` if cycles are forbidden.
4. Delete or end-date the edge to `M1`.
5. Create the new edge to `M2`.
6. Record audit or version metadata if required.
7. Commit within a transaction with appropriate scope and isolation.

Deleting the old edge and creating the new edge in two separate transactions leaves a window where the employee has no manager. Creating the new edge before deleting the old one temporarily leaves two managers. Never assume changing an endpoint is just `SET`ting a property: many graph models treat endpoints as immutable identity parts of an edge.

### 5.4. Deleting edges

Neo4j Cypher:

```cypher
MATCH (u:User {userId: $userId})-[r:MEMBER_OF]->
      (g:Group {groupId: $groupId})
DELETE r;
```

When relationship history matters, physical deletion is not always appropriate. You can replace it with:

```cypher
MATCH (u:User {userId: $userId})-[r:MEMBER_OF]->
      (g:Group {groupId: $groupId})
SET r.state = 'REVOKED',
    r.revokedAt = datetime();
```

When retaining historical edges, every "current members" query must filter properly by `state` or validity timestamps. Missing that filter lets the application grant permissions from expired relationships.

### 5.5. Deleting nodes and incident edges

In Neo4j, deleting a node with attached relationships usually requires handling those relationships first. `DETACH DELETE` deletes a node along with its connected edges:

```cypher
MATCH (u:User {userId: $userId})
DETACH DELETE u;
```

However, that operation **does not automatically execute** business rules for intermediate nodes, audit tables, IAM systems, object storage, data replicas, or external events. Nor does it replace retention policies.

For deletions touching multiple related objects, pick one explicit policy:

| Policy | Purpose |
|---|---|
| Restrict | Reject deletion while dependent relationships remain |
| Detach / cascade | Delete dependent edges or nodes within a defined scope |
| Soft delete | Mark inactive while retaining history |
| Rewire | Move relationships to a target node when merging records |
| Archive | Move old data to archival storage before cleaning active data |

Each policy carries distinct consequences for authorization, history, recovery, and consistency.

## 6. Multi-edge relationship invariants

### 6.1. An employee has at most one manager

An audit query detecting invalid state:

```cypher
MATCH (e:Employee)-[r:REPORTS_TO]->(m:Employee)
WITH e, count(r) AS managerCount
WHERE managerCount > 1
RETURN e.employeeId AS employeeId, managerCount;
```

This is solely a **state-inspection tool**. It does not prevent two concurrent transactions from creating conflicting relationships.

You may need to serialize updates by `employeeId`, lock a representative node, use optimistic versioning, or apply engine-supported constraints. Always test under concurrent requests rather than sequential execution alone.

### 6.2. Preventing cycles in a hierarchy

Suppose `PARENT_OF` edges point from parent to child:

```text
A --PARENT_OF--> B --PARENT_OF--> C
```

Adding `C --PARENT_OF--> A` creates a cycle. To test whether adding `newParent --PARENT_OF--> child` introduces a cycle, check whether `child` can already reach `newParent` via `PARENT_OF` edges.

Neo4j example:

```cypher
MATCH (child:Category {categoryId: $childId})
MATCH (newParent:Category {categoryId: $parentId})
RETURN EXISTS {
  MATCH (child)-[:PARENT_OF*1..]->(newParent)
} AS wouldCreateCycle;
```

Also forbid `childId = parentId` if self-parenting is disallowed. Even so, the check query above **does not protect itself under concurrent writes**.

Two transactions can each observe their proposed edge as safe against an older graph state, yet create a cycle once both commit. This is write skew / phantom read behavior. You need protection across the relevant subgraph, such as serializing hierarchy edits or using product-appropriate locking/isolation.

### 6.3. A group must always have at least one admin

Suppose group G7 has two admins, A and B. Two concurrent requests demote them:

```text
T1: sees A and B are admins; demotes A
T2: sees A and B are admins; demotes B
```

If both commit, the group has zero admins left. This bug cannot be fixed merely by a constraint saying "role is a valid string". You must protect an invariant over **the group's entire set of edges**.

Strategies include serializing updates by group ID, locking the group before changing roles, maintaining a versioned aggregate state, or using sufficiently strong transaction isolation. Verify the actual locking/serialization guarantees of the chosen graph database.

### 6.4. Time-bounded relationships

Example:

```text
(P1)-[:EMPLOYED_BY {
  validFrom: "2025-01-01",
  validTo: "2025-12-31"
}]->(Company A)

(P1)-[:EMPLOYED_BY {
  validFrom: "2026-01-01",
  validTo: null
}]->(Company B)
```

If business rules forbid a person from holding two overlapping full-time contracts, you must check intersections across **time intervals**. A uniqueness constraint on `personId` is insufficient.

Standardize time conventions (UTC, `[from, to)` intervals, meaning of `null`), history update logic, and concurrency protection.

## 7. Idempotency and retries: avoiding duplicate side effects

### 7.1. Timeout after commit

A critical scenario:

```text
Client                         Graph DB
   |---- CREATE membership ------>|
   |                              | COMMIT succeeded
   |<------ timeout --------------| response lost
   |
   |---- RETRY CREATE ----------->|
```

The client does not know whether the command succeeded. Retrying `CREATE` with a new generated ID can create a second membership for the exact same business action. An atomic transaction can still be invoked twice as two separate transactions.

### 7.2. Defining stable business keys

For example, `joinGroup(U42, G7)` has business identity (`U42`, `G7`). You can use a membership node with a composite unique constraint, or another identity reliably enforced by the engine.

Retries must satisfy:

- Reuse the same business key rather than generating a fresh key per attempt.
- Read/write within the required consistency scope.
- Distinguish "valid duplicate retry" from "same ID with conflicting payload".
- Avoid triggering external side effects multiple times.
- Handle ambiguous commit state cleanly when the connection drops after sending commit.

**Idempotency** is a property of business effects under repeated execution. **Atomicity** is the all-or-nothing commit/rollback property of a unit of work. The two complement each other without replacing one another.

### 7.3. Classifying errors

| Error | How to handle |
|---|---|
| Unique constraint violation | Could be a retry or a data conflict; check business key and payload |
| Deadlock or transient conflict | Retry with bounded attempts and backoff per driver docs |
| Timeout before sending request | Safe to retry, though idempotency is still required since failure stage is rarely certain |
| Timeout after sending commit | Commit outcome is uncertain; read back by business key and retry safely |
| Missing endpoint / insufficient permission | Business error; do not blindly retry indefinitely |
| Partial update in external system | Requires compensation, event replay, or reconciliation per integration design |

Managed transaction callbacks can run multiple times. Keep callbacks limited to transactional database work that is safe to repeat.

## 8. Comparing guarantees across graph databases

An application using the property graph model might port query syntax across engines, yet must never assume **transaction and constraint semantics remain identical**.

### 8.1. Neo4j

Neo4j provides Cypher and transaction APIs via server/drivers. Key behaviors to verify:

- `MERGE` semantics and locking behavior when concurrent transactions create the same pattern.
- Node/relationship uniqueness, property existence, key constraints, and version/edition availability.
- Default isolation and locking mechanisms; **read committed is not serializable**.
- Transaction callbacks, retries, transient errors, and ambiguous commit outcomes.
- `DELETE`, `DETACH DELETE`, and relationship side effects.
- Causal consistency / bookmarks across multiple sessions or cluster members.

A node ID uniqueness constraint does not by itself protect "one manager per employee" or "no cycles". Complement it with appropriate modeling and concurrency control.

### 8.2. JanusGraph and backends

JanusGraph supports the TinkerPop/Gremlin graph model, typically backed by pluggable storage and indexing backends. Consistency, locking, uniqueness, transactions, and secondary-index visibility lag can depend on **JanusGraph and backend configuration**.

Transaction lifecycle pseudocode:

```text
tx = openGraphTransaction()

try:
    user = findUser(tx, userId)
    group = findGroup(tx, groupId)

    enforceBusinessInvariant(tx, user, group)
    createMembershipEdge(tx, user, group)

    commit(tx)
catch error:
    rollback(tx)
    raise error
```

This snippet is **not executable Gremlin/Java code**; it expresses control flow only. In a real JanusGraph deployment, verify graph/driver transaction APIs, storage backend isolation/locking, schema/index uniqueness enforcement, and external index synchronization.

Never assume a unique composite index automatically blocks every race across every backend. Read the consistency/locking sections for your exact version and test concurrent writes under realistic load.

### 8.3. Amazon Neptune

Amazon Neptune exposes graph APIs for supported models and languages, such as Gremlin/openCypher for property graphs and SPARQL for RDF.

When evaluating transactions and integrity in Neptune, check:

- Which query language and graph model are used.
- Whether transaction scope is per-request or session/connection-based in that API.
- Transaction isolation, write conflicts, timeouts, and retries.
- Support for uniqueness constraints or conditional mutations.
- Read consistency across writer/reader endpoints and replication.
- Language differences in openCypher/Gremlin compared to Neo4j or JanusGraph.

**Supporting the same query language does not mean sharing the same constraints, locking, or driver semantics.** Consult Neptune documentation for your exact mode, engine version, and topology.

### 8.4. ArangoDB

ArangoDB is a multi-model database supporting documents and graphs. Edges are typically stored as documents with endpoint reference properties such as `_from` and `_to`.

Questions to check in the API:

- Are edges created via the graph API or written directly to an edge collection?
- Does every write path verify endpoint existence?
- How does deleting a vertex via the graph API differ from deleting a document directly?
- What is the scope of multi-collection transactions, indexes, and isolation?
- How can unique indexes express relationship business keys?

Do not treat `_from` and `_to` attributes as a blanket guarantee that every API enforces RDBMS-like foreign-key referential integrity automatically.

### 8.5. Documentation verification checklist

| Criterion | Neo4j | JanusGraph | Neptune | ArangoDB |
|---|---|---|---|---|
| Primary language/API | Cypher | Gremlin/TinkerPop | Gremlin, openCypher, SPARQL per model | AQL/graph API |
| Transactions to verify | Server/driver transactions | Graph + storage backend | Per language/request/session mode | Per collection/graph operation |
| Unique ID protection | Neo4j constraints/indexes | Schema/index and locking config | Supported capabilities/limits | Unique indexes and APIs |
| Edge mutations | Cypher relationships | Graph traversal edge mutations | Language-specific graph mutations | Edge collections/graph operations |
| Deleting nodes & edges | `DELETE`/`DETACH DELETE` | Check graph/backend | Check mutation semantics | Check graph API vs. collection API |
| Concurrency | Isolation/locks/constraints | Backend consistency/locks | Transaction conflicts/isolation | Transactions/isolation/deployment |

This table indicates **what to verify**, without claiming any specific version always includes or lacks a feature. For critical guarantees, record the **product, version, topology, backend, API/driver, and official documentation link**.

## 9. Transaction boundaries for a real workflow

Consider an API:

```http
POST /groups/G7/members/U42
Idempotency-Key: join-G7-U42
```

Desired processing flow:

```mermaid
flowchart TD
    A["Receive join-group request"] --> B["Authenticate actor and validate input"]
    B --> C["Determine stable business key"]
    C --> D["Open graph transaction"]
    D --> E["Read User and Group"]
    E --> F{"Endpoints exist and states valid?"}
    F -->|No| X["Rollback and return error"]
    F -->|Yes| G["Apply constraints and concurrency control"]
    G --> H["Create/update membership and edges"]
    H --> I["Commit"]
    I --> J{"Commit outcome certain?"}
    J -->|Yes| K["Return result"]
    J -->|No| L["Reconcile by business key, retry safely"]
    L --> K
```

**Critical point:** "reading User and Group" followed by "checking invariants" only protects data when paired with storage mechanisms strong enough to block illegal concurrent modifications. A workflow wrapped in a transaction without proper constraints or locking can still produce invalid states.

### 9.1. When transactions are too small

Creating the node and two edges across three separate transactions can leave incomplete memberships on failure. Any "clean up later" approach requires explicit recovery design if the application accepts eventual consistency.

### 9.2. When transactions are too large

Never hold a database transaction open while:

- Calling payment gateways, email servers, or external HTTP services.
- Waiting for user confirmation.
- Running massive graph traversal algorithms.
- Importing millions of nodes/edges in one shot.
- Waiting for a message broker ACK.

Long transactions hold locks, increase contention, cause timeouts, and consume heavy resources. Split work along **boundaries that must be strictly atomic**, adding idempotency, checkpoints, and reconciliation for longer workflows.

## 10. Deleting data and merging nodes require dedicated policies

Suppose an application merges `User U42` into `User U99`. Simply running `DETACH DELETE U42` erases U42's relationships. The business may instead want to:

- Transfer certain `FOLLOWS` edges from U42 to U99.
- Merge group membership roles without creating duplicates.
- Retain audit history tied to U42.
- Avoid transferring sensitive permissions unless ownership is verified.
- Update external references pointing to U42.
- Provide rollback/recovery if the merge fails midway.

That is a **graph migration workflow**, not a simple delete command.

If edge counts are large, moving every edge in a single transaction may be infeasible. You may need a `MERGING` state blocking new writes, checkpointed batch transfers with reconciliation, and only then finalizing the merge. Concurrency blocking must rely on real database and application guarantees.

## 11. Bulk graph ingestion and batch updates

Graphs are often loaded from CSVs, streams, or upstream services. With millions of edges, avoid two extremes:

- One giant transaction causing locks, memory pressure, and timeouts.
- Writing each edge independently with no recovery strategy or integrity validation.

A typical plan:

1. Normalize business keys and create nodes under identity constraints.
2. Create edges referencing already-validated endpoint keys.
3. Track batch progress and retryable failures.
4. Use business keys/idempotency so reruns never duplicate data.
5. Validate dataset-wide invariants after import.
6. Switch data into serving status only once quality meets defined thresholds.

Read each product's **bulk loader** documentation: never assume a bulk loader enforces the exact same constraints, transaction boundaries, or synchronous index updates as regular write APIs.

### 11.1. Batches are not necessarily atomic

An API writing 10,000 edges may split work into pages or multiple transactions internally. If the 7,000th edge fails, earlier edges may already be committed. Define resume and rollback semantics according to real execution scope.

### 11.2. Secondary indexes may lag behind writes

A graph engine using an external search index may commit graph data before search results reflect the change. If an application queries that index to verify "relationship does not exist yet" before writing, index lag causes race conditions.

When uniqueness is mandatory, enforce it directly on the write path rather than relying on an asynchronously updated search index.

## 12. Synchronizing graph changes with external systems

### 12.1. Dual writes are not atomic

Two failure orders happen easily:

```text
Graph COMMIT succeeds -> event publish fails
or
Event publish succeeds -> Graph COMMIT fails
```

As a result, the graph and downstream subscribers see divergent states. A local graph transaction cannot normally roll back a message already sent to a broker.

### 12.2. Outbox, event replay, and reconciliation

If the system supports writing an **outbox event** in the same transaction as the graph mutation, a worker can publish events after commit:

```mermaid
flowchart LR
    A["Graph transaction"] --> B["Update nodes/edges"]
    A --> C["Write event in the same atomic scope if supported"]
    C --> D["Worker reads event post-commit"]
    D --> E["Publish"]
    E --> F["Consumer handles idempotently"]
```

Verify whether the graph engine allows writing the outbox **inside the exact same transaction**. An outbox alone does not guarantee end-to-end exactly-once delivery: brokers can redeliver, and consumers can process before losing an ACK. You still need business event IDs, deduplication, and reconciliation.

For sensitive operations like access-control changes, combine event-driven updates with scheduled or incident-triggered reconciliation between source graph data and external projections.

## 13. Queries to detect invalid states

An audit query does not replace constraints, yet helps surface bad data from imports, bugs, or migrations.

### 13.1. Finding duplicate node identifiers

Neo4j Cypher:

```cypher
MATCH (u:User)
WITH u.userId AS id, count(*) AS n
WHERE id IS NOT NULL AND n > 1
RETURN id, n
ORDER BY n DESC;
```

If properly scoped uniqueness constraints are active, duplicates should never appear from contract-compliant write paths. Legacy data, migrations, or misconfigurations still warrant periodic checks.

### 13.2. Finding employees with multiple managers

```cypher
MATCH (e:Employee)-[r:REPORTS_TO]->(m:Employee)
WITH e, count(r) AS managerCount
WHERE managerCount > 1
RETURN e.employeeId AS employeeId, managerCount;
```

If only active edges count, add `state` or validity-interval filters matching the application model.

### 13.3. Finding orphaned memberships

```cypher
MATCH (m:Membership)
WHERE NOT EXISTS {
  MATCH (:User)-[:HAS_MEMBERSHIP]->(m)
}
OR NOT EXISTS {
  MATCH (m)-[:IN_GROUP]->(:Group)
}
RETURN m.userId AS userId, m.groupId AS groupId;
```

This query detects intermediate nodes missing required links. If the application permits unlinked `PENDING` records, exclude valid exceptions to avoid false alerts.

### 13.4. Data containing cycles

Path queries can detect cycles per the active model, while watching path exploration cost, depth bounds, directed/undirected semantics, and combinatorial explosion. For very large graphs, use dedicated graph algorithms or controlled batch processing.

## 14. Practice exercises

### Exercise A — Follow relationships

An application has the rules:

- User IDs are unique.
- Self-follows are forbidden.
- Each `(followerId, followeeId)` pair has at most one active `FOLLOWS` relationship.
- Blocked users cannot create relationships.
- Retries after timeouts must not create duplicates.

**Questions:** which parts need unique constraints, which need authorization validation, and which need race protection? Why is reading "no edge exists" followed by `CREATE` insufficient when two requests run concurrently?

**Hint:** node ID constraints do not protect endpoint-pair uniqueness. You need a follow identity model enforceable under concurrency, alongside status and permission checks inside an appropriate transaction boundary.

### Exercise B — Reassigning a manager and preventing cycles

Initially:

```text
A --PARENT_OF--> B --PARENT_OF--> C
D --PARENT_OF--> E
```

We want to move `B` under `E`, deleting `A -> B` and adding `E -> B`.

**Tasks:** describe the transaction, cardinality and acyclicity conditions, and give a scenario where two separate transactions each look valid yet produce an invalid cycle once committed.

**Hint:** verify permissions, node existence, current parent, cycle-creating paths, and update relationships inside an appropriate transaction. Serialization/locking is needed when concurrent moves touch related nodes.

### Exercise C — A group must retain an admin

Group G7 has two admins, A and B. Two concurrent API requests demote A and B.

**Tasks:** explain why "each request runs inside a transaction" is insufficient. Propose a mechanism protecting "a group must have at least one admin" and verify it under concurrency.

**Hint:** lock a representative group state, serialize admin role mutations, or use engine-supported isolation/conditional updates. Never merely read `count(admin)` and then write.

### Exercise D — Deleting a node

An organization has 50,000 memberships, plus audit data and projections in an authorization service. An admin wants to delete the organization.

**Tasks:** compare restrict, detach, soft delete, batch cleanup, and archive. Choose how to block new memberships while cleanup runs.

**Hint:** use a `DELETING` state to reject new writes along relevant paths, followed by idempotent, checkpointed cleanup. The workflow must guard against concurrent requests and synchronize external systems.

### Exercise E — Switching graph engines

A workflow uses Neo4j Cypher, uniqueness constraints, and managed transactions. You plan to migrate to JanusGraph or Neptune.

**Tasks:** list the documentation topics to verify before concluding semantics stay intact.

**Hint:** query language, constraints, backend, transaction scope, isolation, locking, retries, endpoint/deletion semantics, replication, and concurrency testing. Never assume "both are property graphs" means identical guarantees.

## 15. Questions to answer before implementing relationship updates

For any critical graph mutation, answer explicitly:

1. **Which invariants** must hold after commit?
2. Does the invariant apply to **one node/edge**, a set of edges, or an entire subgraph?
3. Does the relationship have a stable **business key**?
4. Which **uniqueness, existence, and property constraints** can the engine enforce?
5. How many nodes/edges must change within **one transaction**?
6. Do transaction isolation and locking block races when two clients write concurrently?
7. Is retrying by business key safe if **commit succeeded yet the client lost the ACK**?
8. Should history be retained, soft-deleted, or cascade-deleted?
9. Are there events or projections **outside the graph** that must stay synchronized?
10. Which product, version, edition, storage backend, and driver are in use?
11. On failure, can invariants be re-verified and data reconciled?
12. Under higher load, how do contention, deadlocks, latency, and retry counts behave?

These questions shape transaction boundaries and data structures rather than merely picking `CREATE`/`DELETE` syntax.

## 16. Official documentation references

The following documentation portals are starting points; select the **exact version and configuration** you deploy:

- [Neo4j Cypher Manual](https://neo4j.com/docs/cypher-manual/current/) — `CREATE`, `MERGE`, transactions, constraints, locking, `DELETE`, and `DETACH DELETE`.
- [Neo4j JavaScript Driver Manual](https://neo4j.com/docs/javascript-manual/current/) — managed transactions, retries, and sessions.
- [Neo4j Operations Manual](https://neo4j.com/docs/operations-manual/current/) — operations, clustering, backup, and configuration.
- [JanusGraph Documentation](https://docs.janusgraph.org/) — transactions, schema/index, consistency, locking, and storage backends.
- [Apache TinkerPop Reference](https://tinkerpop.apache.org/docs/current/reference/) — Gremlin and graph traversal APIs.
- [Amazon Neptune User Guide](https://docs.aws.amazon.com/neptune/latest/userguide/intro.html) — graph models, query languages, transactions, and read/write semantics.
- [ArangoDB Documentation](https://docs.arangodb.com/) — graphs, edge collections, transactions, indexes, and APIs.

Product documentation changes across releases and managed services. Especially for atomicity and consistency claims, save the **exact documentation link supporting each claim** rather than inferring behavior from the label "graph NoSQL".

## 17. Conclusion

Graph databases express relationships directly, yet **a successfully stored edge does not guarantee every relationship rule is valid**. Things requiring protection include identities, edge multiplicity, endpoint labels and direction, business state, acyclicity, permissions, history, and cross-system synchronization.

A sound design begins by stating invariants, choosing transaction boundaries, verifying product constraints and isolation guarantees, and testing concurrency, timeouts, retries, and recovery. Whenever switching graph engines, re-verify every guarantee against the specific API and version.

The single most important question before adding a relationship is: **after concurrent operations, mid-flight failures, and retries, will the graph still uphold every committed business invariant?**
