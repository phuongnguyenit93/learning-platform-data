# Transactions When Updating Multiple Related Nodes or Relationships

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — learn how Java applications access and design NoSQL document, key-value, wide-column, and graph data with MongoDB, Redis, Cassandra, and Neo4j; evaluate indexes, consistency, transactions, scalability, and error handling.  
> **Chapter:** Neo4j Foundations. This lesson focuses on **transactions when one business operation must update multiple related nodes and relationships**: committing or rolling back all changes together **within a single Neo4j database**, upholding cardinality rules, handling contention, retries, and unknown outcomes after timeouts.

An employee transfers from Team A to Team B. The graph holds `(:Employee)-[:MEMBER_OF]->(:Team)` and the `Employee` node stores `currentTeamId`. If Java deletes the old edge in transaction one, creates the new edge in transaction two, and updates the property in transaction three, the application could crash mid-way. The graph is left with zero edges, two edges, or a property pointing to the wrong team. **One business intent must share one clear commit boundary**.

Neo4j supports atomic transactions over modified nodes, relationships, and properties within the same database. However, a transaction does not infer "an employee belongs to only one team", does not turn `MERGE` into a universal edge uniqueness constraint, and **does not commit atomically alongside MongoDB, Redis, Cassandra, or email/payment calls**. This lesson separates what Neo4j guarantees from what your Java service must design explicitly.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain **ACID** inside a Neo4j transaction and why related node/relationship changes must be grouped.
2. Distinguish a single Cypher statement, auto-commit transactions, **managed transactions**, and **explicit transactions** in the Java Driver.
3. Execute multi-step operations within **the same transaction**, inspect results, and commit or roll back on missing endpoints or invariant violations.
4. Use `MATCH`/`MERGE`/`CREATE`/`DELETE`/`DETACH DELETE` intentionally alongside uniqueness constraints and business identities.
5. Distinguish **atomicity** from **correctness under concurrent writers**, understanding locks, optimistic versioning, and contention on an anchor node.
6. Write Java Driver code using `Session.executeWrite`, `executeRead`, `beginTransaction`, parameter binding, and proper session lifecycles.
7. Classify transient failures, stale versions, constraint conflicts, and **unknown commit outcomes** after lost responses; never repeat external side effects inside retryable callbacks.
8. Apply outbox/idempotency/reconciliation when workflows also update MongoDB, Redis, Cassandra, or external systems.
9. Measure and test rollbacks, race conditions, deadlocks, tenant isolation, deletions, and large transaction costs.

## 2. Motivating Problem: One Change Spanning Multiple Graph Elements

Consider a task-management graph:

```mermaid
flowchart LR
    T["Task task-104\nversion=7\nstatus=ACTIVE"] -->|"ASSIGNED_TO"| A["Project project-A"]
    B["Project project-B"]
```

Business requirement:

> Reassign `Task task-104` from project A to project B while updating `Task.version` and `Task.updatedAt`. Upon success, the Task must have **exactly one** `ASSIGNED_TO` edge pointing to a Project in the same tenant.

A broken implementation:

```text
TX1: DELETE (task)-[:ASSIGNED_TO]->(project-A)  => COMMIT
TX2: CREATE (task)-[:ASSIGNED_TO]->(project-B)  => COMMIT
TX3: SET task.version=8, task.updatedAt=now     => COMMIT
```

If TX2 fails, TX1 has already committed and cannot roll back. If TX3 fails, the graph shows the new edge while `version` stays stale. If two Java instances reassign concurrently, they can create edges to **two different projects** unless concurrency rules prevent it.

Instead:

```text
BEGIN TRANSACTION
  locate Task by (tenantId, id)
  locate target Project by (tenantId, id)
  acquire lock / satisfy version check per contract
  delete old ASSIGNED_TO edge
  create new ASSIGNED_TO edge
  update Task.version and updatedAt
  verify final outcome
COMMIT

On any error before commit => ROLLBACK all changes in TX.
```

**Core point:** Atomic commits do not replace **checking business invariants**, and "roll back on error" applies only to operations **actually inside the same transaction**.

## 3. What Does ACID Mean in Neo4j?

Neo4j is a transactional graph database. Within a supported transaction inside a single database:

| Property | Practical Meaning | Do Not Infer |
| --- | --- | --- |
| **Atomicity** | Transaction changes commit or roll back as one unit | That Redis writes or emails also roll back |
| **Consistency** | Database constraints and execution rules are enforced per engine semantics | That arbitrary domain invariants are automatically checked |
| **Isolation** | Transactions use isolation and locks to coordinate concurrency | That any `MATCH` + `SET` pairing acts like a serializable business transaction |
| **Durability** | Once commit is confirmed per DB config, state persists per Neo4j policy | That data can never be lost under catastrophic destruction, missing backups, or cross-region failure |

Neo4j generally uses **read-committed** isolation paired with write locks; never assume entire transactions run as **serializable** across separate read-then-write statements. Check your exact Neo4j version and runtime, especially when reading state in one statement and updating in another.

### 3.1. Transaction Boundaries Are the Most Important Boundary

Inside one transaction, you can:

- Create multiple nodes.
- Create or delete multiple relationships.
- Modify labels and properties.
- Delete a node along with its relationships using the right clause.
- Inspect read values and decide whether to commit or roll back.

Still, that transaction scopes **one specific Neo4j database**. If a workflow spans two independent Neo4j databases or MongoDB/Redis/Cassandra, never promise atomic commits across them merely by putting `@Transactional` on a Java method or invoking drivers sequentially.

### 3.2. ACID Does Not Make Retries Automatically Safe

A transaction can commit on the server while the connection drops before Java receives the reply. The client sees a timeout and **cannot assume rollback occurred**. If a retry submits a fresh HTTP request generating a new ID, duplicate nodes/events still happen even though each Neo4j transaction was individually atomic.

## 4. Schema and Constraints Before Writing Transactions

Graph model:

```mermaid
flowchart LR
    E["Employee\n(tenantId, id)\nversion"] -->|"MEMBER_OF"| T["Team\n(tenantId, id)"]
    K["Task\n(tenantId, id)\nversion"] -->|"ASSIGNED_TO"| P["Project\n(tenantId, id)"]
```

Business keys:

- `Task` unique by `(tenantId, id)`.
- `Project` unique by `(tenantId, id)`.
- An active Task has **exactly one** `ASSIGNED_TO` relationship per domain rules.
- Both endpoints of every edge share the same tenant (unless explicit cross-tenant authorization policies apply).

### 4.1. Node Uniqueness Constraints

```cypher
CREATE CONSTRAINT task_tenant_id IF NOT EXISTS
FOR (t:Task)
REQUIRE (t.tenantId, t.id) IS UNIQUE;

CREATE CONSTRAINT project_tenant_id IF NOT EXISTS
FOR (p:Project)
REQUIRE (p.tenantId, p.id) IS UNIQUE;
```

This syntax applies to Neo4j versions supporting composite uniqueness constraints; confirm exact edition and version in your environment. Create constraints during **schema migrations**, not on every HTTP request. Constraint creation fails if existing data contains duplicates; clean legacy data beforehand.

### 4.2. Node Constraints Do Not Enforce Relationship Cardinality

Even with unique Task and Project nodes:

```cypher
MATCH (t:Task {tenantId: "tenant-a", id: "task-104"})
MATCH (p1:Project {tenantId: "tenant-a", id: "project-A"})
MATCH (p2:Project {tenantId: "tenant-a", id: "project-B"})
CREATE (t)-[:ASSIGNED_TO]->(p1)
CREATE (t)-[:ASSIGNED_TO]->(p2);
```

Both endpoints remain unique, yet Task now holds **two** `ASSIGNED_TO` edges. If the domain allows only one, the update protocol must preserve that invariant. A constraint on `Task.id` never creates a "single outbound edge of type X" rule.

### 4.3. Seeding Test Fixtures

```cypher
MERGE (t:Task {tenantId: "tenant-a", id: "task-104"})
ON CREATE SET t.status = "ACTIVE", t.version = 7;

MERGE (a:Project {tenantId: "tenant-a", id: "project-A"})
ON CREATE SET a.name = "Project A";

MERGE (b:Project {tenantId: "tenant-a", id: "project-B"})
ON CREATE SET b.name = "Project B";

MATCH (t:Task {tenantId: "tenant-a", id: "task-104"})
MATCH (a:Project {tenantId: "tenant-a", id: "project-A"})
MERGE (t)-[:ASSIGNED_TO]->(a);
```

Run fixtures only in test environments. `MERGE` prevents duplicate pattern creation in ordinary sequential runs, yet concurrent writers and domain-unique edges still require **appropriate constraints, protocols, and concurrency tests**.

## 5. A Multi-Clause Cypher Statement Is Also a Transaction

Linking a Customer and Order while updating Order status:

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
MERGE (c)-[:PLACED]->(o)
SET o.status = "CONFIRMED",
    o.updatedAt = datetime()
RETURN o.id AS orderId, o.status AS status;
```

Clauses inside one statement run as a single transactional unit within the owning transaction. When executed standalone in auto-commit mode, the statement itself is the commit unit. When called inside an explicit or managed transaction, it joins **the open transaction** rather than committing independently.

**Crucial note:** if `MATCH` fails to find either Customer or Order, the query returns **0 records without throwing an exception**. Never equate "Cypher ran without throwing" with "endpoints existed and the edge was created". Java must check returned row counts or use `single()`/domain logic to treat missing endpoints as failures.

### 5.1. Single Statement vs. Multiple Statements

| Execution Style | Atomicity Scope | When Appropriate |
| --- | --- | --- |
| Single standalone Cypher statement | Changes inside that statement | One graph operation expressed cleanly in Cypher |
| Multiple auto-commit `session.run(...)` calls | Each statement commits separately | Only when steps are genuinely independent |
| Multiple `tx.run(...)` calls in **one** transaction | All statements share one commit/rollback | Multi-step workflows needing Java-side checks |
| `session.executeWrite(callback)` | Driver manages transaction around callback | Business flows needing commit/rollback and controlled transient retries |
| `session.beginTransaction()` | Application commits/rolls back manually | Cases needing explicit manual transaction control |

**There is no rule that "more statements is safer".** When an invariant can be expressed cleanly in one statement, that is often simpler to govern. When Java logic must inspect intermediate values and branch, use explicit/managed transactions while carefully managing locks and races.

## 6. Neo4j Java Driver: Establishing Connection Lifecycle

Examples use modern `org.neo4j.driver` APIs. Pin driver versions compatible with your Neo4j server and configure TLS, database name, and connection pools from the environment.

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

String uri = System.getenv("NEO4J_URI");
String user = System.getenv("NEO4J_USER");
String password = System.getenv("NEO4J_PASSWORD");

if (uri == null || user == null || password == null) {
    throw new IllegalStateException("Missing Neo4j configuration");
}

try (Driver driver =
        GraphDatabase.driver(uri, AuthTokens.basic(user, password))) {

    driver.verifyConnectivity();

    try (Session session = driver.session(
            SessionConfig.forDatabase("neo4j"))) {
        // Run queries/transactions inside this session scope.
    }
}
```

- `Driver` owns the connection pool and is normally instantiated **once per application lifecycle**.
- `Session` scopes a unit of work and **must not be shared across threads**.
- Pass `SessionConfig.forDatabase(...)` to avoid hitting the wrong default database in multi-database deployments.
- Never hardcode secrets, and never log passwords, URIs containing credentials, or sensitive payloads.
- `verifyConnectivity()` checks basic network reachability only; **it does not prove** queries hold permissions on specific labels or databases.

## 7. Managed Transactions: executeWrite and executeRead

The Neo4j Java Driver offers managed transaction callbacks:

```java
import java.util.Map;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

try (Session session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    String status = session.executeWrite(tx -> tx.run(
        """
        MATCH (o:Order {tenantId: $tenantId, id: $orderId})
        SET o.status = $status,
            o.updatedAt = datetime()
        RETURN o.status AS status
        """,
        Map.of(
            "tenantId", tenantId,
            "orderId", orderId,
            "status", "CONFIRMED"
        )
    ).single().get("status").asString());
}
```

The callback executes inside a driver-managed transaction. On normal return, the driver commits; if the callback throws before commit, it rolls back. On policy-eligible transient failures, the driver **may retry the entire callback**.

### 7.1. Rules for Retryable Callbacks

- Include only Neo4j operations or pure logic safe to re-run **repeatedly** inside the callback.
- Use **stable** IDs and parameters across callback retries.
- Never send emails, call payment gateways, publish to Redis, or write files inside the callback expecting them to roll back.
- If a UUID/operation ID is needed, generate it **outside** the callback and pass it in.
- Never leak unconsumed `Result` handles outside the transaction; return materialized DTOs or values.
- Distinguish application-thrown **business conflict errors** from **transient errors** eligible for driver retries; never blindly retry all errors.

### 7.2. executeRead Scopes Reads

Define a DTO to return out of the transaction rather than keeping an unconsumed `Result`:

```java
record TaskView(String id, long version, String projectId) {}
```

Explicitly map returned columns and handle optional properties:

```java
try (Session session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    TaskView view = session.executeRead(tx -> {
        var record = tx.run(
            """
            MATCH (t:Task {tenantId: $tenantId, id: $taskId})
            OPTIONAL MATCH (t)-[:ASSIGNED_TO]->(p:Project)
            RETURN t.id AS taskId,
                   t.version AS version,
                   p.id AS projectId
            """,
            Map.of("tenantId", tenantId, "taskId", taskId)
        ).single();

        return new TaskView(
            record.get("taskId").asString(),
            record.get("version").asLong(),
            record.get("projectId").isNull()
                ? null
                : record.get("projectId").asString()
        );
    });
}
```

With the rule "a Task has one project", `OPTIONAL MATCH` still returns **multiple records** if cardinality was violated earlier. `single()` detects that invalid count instead of silently choosing one edge. Never rely on `executeRead` to protect a subsequent read–modify–write happening in a **separate** transaction.

## 8. Multi-Step Managed Transaction: Reassigning a Task from Project A to B

This is our central example. Invariants:

- Task and Project B must exist and share the same `tenantId`.
- Initial `Task.version` matches the request's `expectedVersion`.
- After commit, Task has **exactly one** `ASSIGNED_TO` edge pointing to Project B.
- If Project B is missing or version changed, **no partial changes persist**.
- Each request carries a stable `operationId` to reconcile unknown commit outcomes.

### 8.1. Java Implementation in One executeWrite

```java
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.Record;

record AssignmentResult(
    String taskId, String projectId, long newVersion
) {}

final class TaskAssignments {
    private final Driver driver;
    private final String database;

    TaskAssignments(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    AssignmentResult reassign(
        String tenantId,
        String taskId,
        String targetProjectId,
        long expectedVersion
    ) {
        long expectedNext = Math.addExact(expectedVersion, 1L);
        Map<String, Object> args = Map.of(
            "tenantId", tenantId,
            "taskId", taskId,
            "projectId", targetProjectId
        );

        try (Session session = driver.session(
                SessionConfig.forDatabase(database))) {

            return session.executeWrite(tx -> {

                // Step 1: write to Task immediately to acquire a write lock
                // on the shared anchor node; increment version in DB.
                var versionRows = tx.run(
                    """
                    MATCH (t:Task {
                      tenantId: $tenantId, id: $taskId
                    })
                    SET t.version = t.version + 1
                    RETURN t.version AS newVersion
                    """, args
                ).list();

                if (versionRows.size() != 1) {
                    throw new IllegalStateException(
                        "Task not found or duplicate identity"
                    );
                }
                long newVersion = versionRows.get(0)
                    .get("newVersion").asLong();

                if (newVersion != expectedNext) {
                    throw new IllegalStateException(
                        "Stale task version"
                    );
                }

                // Step 2: Target project must exist.
                var projectRows = tx.run(
                    """
                    MATCH (p:Project {
                      tenantId: $tenantId, id: $projectId
                    })
                    RETURN p.id AS id
                    """, args
                ).list();

                if (projectRows.size() != 1) {
                    throw new IllegalStateException(
                        "Target project not found"
                    );
                }

                // Step 3: Remove all prior assignment edges.
                tx.run(
                    """
                    MATCH (t:Task {
                      tenantId: $tenantId, id: $taskId
                    })-[old:ASSIGNED_TO]->(:Project)
                    DELETE old
                    """, args
                ).consume();

                // Step 4: Create the new edge and update metadata.
                Record result = tx.run(
                    """
                    MATCH (t:Task {
                      tenantId: $tenantId, id: $taskId
                    })
                    MATCH (p:Project {
                      tenantId: $tenantId, id: $projectId
                    })
                    CREATE (t)-[:ASSIGNED_TO {
                      assignedAt: datetime()
                    }]->(p)
                    SET t.updatedAt = datetime()
                    RETURN t.id AS taskId, p.id AS projectId
                    """, args
                ).single();

                return new AssignmentResult(
                    result.get("taskId").asString(),
                    result.get("projectId").asString(),
                    newVersion
                );
            });
        }
    }
}
```

**This intentionally locks the `Task` anchor node via `SET t.version = t.version + 1` before touching relationships.** Neo4j serializes writes on that node; two writers following this protocol contend on the same `Task` lock rather than both reading old state and adding conflicting edges blindly.

If steps 2, 3, or 4 fail and throw an exception, the transaction rolls back step 1's version increment too. If `expectedVersion` mismatches in step 1, throwing rolls back as well. Never catch exceptions inside the callback and return "success", which would let the driver commit earlier partial writes.

**Precondition:** every writer updating assignments must follow this same protocol; if another service inserts `ASSIGNED_TO` edges using an uncoordinated `CREATE` without locking/checking `Task`, the invariant can still break. This example also omits authorization, an idempotency ledger, and full domain exception mapping—add those in production.

### 8.2. Why Not Just Run One MATCH Followed by MERGE on the Edge?

```cypher
MATCH (t:Task {tenantId: $tenantId, id: $taskId})
MATCH (p:Project {tenantId: $tenantId, id: $projectId})
MERGE (t)-[:ASSIGNED_TO]->(p);
```

This handles only **the edge pattern between those two endpoints**. It never deletes the old edge to project A. Even without creating duplicate edges to B, Task ends up assigned to both A and B. Contracts must distinguish "add membership" from "transfer exclusive ownership".

### 8.3. Why Increment Version Before Checking?

If Java executes:

```text
MATCH task, read version=7, read old edge
... Java processing ...
DELETE old and CREATE new
SET t.version=8
```

two concurrent writers can both read version 7 before either acquires a write lock. Checking `expectedNext` **after acquiring a write lock on the anchor** via an in-place property increment gives cleaner ordering. Still, never assume this pattern grants full serializability for arbitrary multi-node queries—test contention on your exact driver and database version.

**Caution:** if `version` can be null, `t.version + 1` breaks. Schema/migrations must initialize integer `version` on every `Task` before relying on this pattern.

## 9. Explicit Transactions: Manual Commit or Rollback

When explicit commit control is needed, the Java Driver provides `Session.beginTransaction()`.

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.Transaction;
import java.util.Map;

try (Session session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    try (Transaction tx = session.beginTransaction()) {

        var customer = tx.run(
            """
            MATCH (c:Customer {
              tenantId: $tenantId, id: $customerId
            })
            RETURN c.id AS id
            """,
            Map.of("tenantId", tenantId, "customerId", customerId)
        ).single();

        tx.run(
            """
            MATCH (c:Customer {
              tenantId: $tenantId, id: $customerId
            })
            MATCH (o:Order {
              tenantId: $tenantId, id: $orderId
            })
            MERGE (c)-[:PLACED]->(o)
            SET o.status = "CONFIRMED"
            """,
            Map.of(
                "tenantId", tenantId,
                "customerId", customerId,
                "orderId", orderId
            )
        ).consume();

        tx.commit();
    }
}
```

Key behaviors:

- `commit()` instructs the database to commit the transaction.
- If an exception is thrown and the transaction closes before `commit()`, uncommitted writes roll back per API lifecycle.
- If an error occurs **during `commit()`** or the connection drops waiting for ACK, commit state is **unknown** on the client—never assume rollback.
- With explicit transactions, the application owns any retry loop; managed transactions provide built-in transient retry support per policy.
- `consume()` ensures the statement's results finish processing inside the transaction. Never ignore `Result` and mistake when the statement completed.
- The snippet verifies Customer exists, yet the second statement must also confirm Order exists so it never reports false success. Production code should assert summary counters or `RETURN` a single row.

### 9.1. Managed vs. Explicit Transactions

| Criterion | Managed `executeWrite` | Explicit `beginTransaction` |
| --- | --- | --- |
| Multi-step Java callback | Clean, minimal boilerplate | Useful when fine-grained manual control is required |
| Who commits/rolls back? | Driver around callback | Application explicitly |
| Transient retries | Driver may retry callback | Application builds retry loop |
| Side-effect risk | Callback may re-run; keep external side effects out | Still never mix external side effects into DB transactions |
| Long interactive user flows | Never hold open long | Also never hold open waiting on users |
| Database scope | One Neo4j database | One Neo4j database |

The default choice for service APIs is **managed transactions with short, logically idempotent callbacks**, reserving explicit transactions for specific needs.

## 10. Transaction Rollback When an Endpoint Is Missing or Fails Mid-Way

A request needs three changes:

```text
Task.version: 7 -> 8
Task -[:ASSIGNED_TO]-> Project A  (delete)
Task -[:ASSIGNED_TO]-> Project B  (create)
```

If Project B does not exist:

- Assignment A must not be deleted.
- Version must not advance to 8.
- The API returns missing/conflict status per policy.
- A subsequent read observes the exact pre-transaction state.

### 10.1. Logic Failures in Callbacks Must Throw Exceptions

```java
return session.executeWrite(tx -> {
    tx.run("MATCH (t:Task {id:$id}) SET t.version = t.version + 1",
           Map.of("id", taskId)).consume();

    if (!targetIsAllowed) {
        // Throw so the whole transaction rolls back.
        throw new IllegalArgumentException(
            "Target project not authorized"
        );
    }

    // Remaining statements...
    return result;
});
```

`targetIsAllowed` must come from a trusted authorization source. In production, run permission checks upfront whenever possible, while also enforcing **final graph-dependent conditions** inside the transaction to prevent TOCTOU races.

### 10.2. Never Swallow Errors with Default Return Values

Wrong:

```java
session.executeWrite(tx -> {
    tx.run("MATCH (t:Task {id:$id}) SET t.version=t.version+1",
           Map.of("id", taskId)).consume();

    try {
        doRelatedGraphMutation(tx);
    } catch (Exception ignored) {
        return "OK"; // Error swallowed; partial first write commits.
    }
    return "OK";
});
```

If any related graph mutation fails, the callback must throw or explicitly roll back. Never return `"OK"` when only half the work succeeded.

## 11. Atomicity Alone Does Not Solve Concurrent Writers

Two concurrent requests try to move `Task task-104`:

```text
A wants to move to Project B; expectedVersion=7
B wants to move to Project C; expectedVersion=7
```

With the locked version increment/check protocol on Task, at most one writer advances from version 7 while the other hits a stale-version conflict. Without the version check—merely "delete all edges then create one edge" inside a transaction—the final graph still has one edge, yet **the losing request believes its move succeeded**, causing a **business-level lost update**.

### 11.1. Distinct Layers of Protection

| Mechanism | What It Protects | What It Does Not Protect |
| --- | --- | --- |
| Transaction atomicity | Prevents half-applied mutations in one transaction | Does not arbitrate between competing requests |
| Unique constraints | Prevents duplicate nodes on constrained keys | Does not cap outbound edge counts per domain |
| Locking / optimistic versioning | Coordinates writers on an anchor and detects stale reads | Does not protect retries of the same operation after lost ACKs |
| Operation ID / idempotency | Recognizes repeated submissions of the same intent | Does not make cross-store commits atomic |
| Outbox / reconciliation | Recovers cross-system downstream steps | Does not create distributed ACID transactions |

### 11.2. Database Locks vs. External Distributed Locks

Neo4j manages internal locks to coordinate database transactions. Adding an external Redis lock does not replace Neo4j locks and constraints: Redis leases can expire, paused workers can resume after expiry, and Redis failovers can split ownership. For graph invariants, **database-level constraints and conditional updates** must serve as the primary defense.

### 11.3. Deadlocks and Lock Acquisition Order

Two transactions updating A then B vs. B then A can wait on each other:

```text
TX1: holds write lock on Node A; wants Node B
TX2: holds write lock on Node B; wants Node A
```

Neo4j detects and resolves deadlocks by aborting one transaction per engine semantics. Applications should configure bounded retries with backoff and jitter for retryable errors, **never** retrying every exception blindly. When locking multiple known nodes, acquiring locks in a **consistent ID order** reduces contention, though actual lock order in the query plan must be verified rather than assuming input sorting guarantees it.

## 12. MERGE, CREATE, Uniqueness, and Duplicate Edges

### 12.1. MERGE on Node Identity

```cypher
MERGE (t:Task {tenantId: $tenantId, id: $taskId})
ON CREATE SET t.version = 0,
              t.status = "ACTIVE"
RETURN t.id;
```

`MERGE` matches first and creates if absent. Without a constraint, it does not guarantee race-free uniqueness; add a uniqueness constraint on `Task(tenantId,id)` and handle conflicts when concurrent writers create the same node.

### 12.2. MERGE Relationship Does Not Enforce "Single Assignment"

```cypher
MATCH (t:Task {tenantId: $tenantId, id: $taskId})
MATCH (p:Project {tenantId: $tenantId, id: $projectId})
MERGE (t)-[:ASSIGNED_TO]->(p);
```

This avoids repeating the exact same edge between those two endpoints, yet leaves edges to other Projects intact. Under races, inspect locking behavior and model constraints rather than assuming `MERGE` makes relationships unique across all endpoints.

### 12.3. CREATE Relationship Requires an Idempotency Decision

```cypher
MATCH (t:Task {tenantId: $tenantId, id: $taskId})
MATCH (p:Project {tenantId: $tenantId, id: $projectId})
CREATE (t)-[:ASSIGNED_TO]->(p);
```

Every execution intends to add a new relationship. Retrying after a timeout without operation identity creates duplicate edges. Use `CREATE` when modeling **a new edge event with its own identity**, or use `MERGE`/constraints per contract.

### 12.4. When to Introduce an Intermediate Node

When a relationship accumulates rich metadata, history, and lifecycle (such as a membership with `membershipId`, role, effective window, and approver), model:

```mermaid
flowchart LR
    E["Employee"] -->|"HAS_MEMBERSHIP"| M["Membership\nid=m-42\nversion=3"]
    M -->|"OF_TEAM"| T["Team"]
```

You can place a uniqueness constraint on `Membership(tenantId,id)` and manage membership as a first-class aggregate node. This still requires transactions, yet provides explicit identity and cleaner lifecycle management than an unkeyed edge.

## 13. Deleting Multiple Edges and Nodes in the Same Transaction

An employee offboarding workflow might require:

1. Setting `Employee.active=false`.
2. Deleting all `MEMBER_OF` edges.
3. Creating one `DeactivationEvent`/audit node.
4. Preserving historical links required for retention.

Draft single statement:

```cypher
MATCH (e:Employee {tenantId: $tenantId, id: $employeeId})
OPTIONAL MATCH (e)-[m:MEMBER_OF]->(:Team)
DELETE m
SET e.active = false,
    e.updatedAt = datetime()
CREATE (event:DeactivationEvent {
  tenantId: $tenantId,
  id: $eventId,
  employeeId: $employeeId,
  occurredAt: datetime()
})
CREATE (e)-[:HAS_EVENT]->(event)
RETURN e.id AS employeeId, event.id AS eventId;
```

**Conceptual warning:** when `OPTIONAL MATCH` matches multiple memberships, the downstream `CREATE` executes once per row—creating **multiple event nodes with the same business ID** or hitting constraint errors. Never run this raw statement when an Employee has multiple memberships. In real code, **split multi-edge deletion and single-event creation into separate statements within one transaction**, or reduce cardinality back to one row via aggregation/subquery before creating the event.

### 13.1. Safer Pattern for Multiple Edges

```cypher
// Statement 1 inside the same transaction:
MATCH (e:Employee {tenantId: $tenantId, id: $employeeId})
OPTIONAL MATCH (e)-[m:MEMBER_OF]->(:Team)
WITH e, collect(m) AS memberships
FOREACH (r IN memberships | DELETE r)
SET e.active = false, e.updatedAt = datetime()
RETURN e.id AS employeeId;
```

Once a single Employee match is confirmed, a second statement inside **the same transaction** creates one audit event using a stable `eventId`. Separating steps avoids multiplying event creation across edges. Be clear on `collect(null)` semantics and inputs; when cardinality guarantees are subtle, perform multi-statement validation inside the Java transaction.

### 13.2. DELETE and DETACH DELETE

```cypher
MATCH (e:Employee {tenantId: $tenantId, id: $employeeId})
DELETE e;
```

Deleting a node that still has relationships normally fails. To remove the node and all attached edges:

```cypher
MATCH (e:Employee {tenantId: $tenantId, id: $employeeId})
DETACH DELETE e;
```

`DETACH DELETE` **does not delete neighbor nodes**, yet wipes **every relationship** attached to Employee, potentially breaking audit history or invariants. It is not a "safe delete"—weigh hard vs. soft deletion, tenant scoping, permissions, and retention.

**Never run broad-filter `DETACH DELETE`** just to "clean up bad edges", as edges may belong to unrelated workflows.

## 14. Timeouts and Unknown Commit Outcomes

Three distinct failure points:

```mermaid
sequenceDiagram
    participant C as Client
    participant J as Java API
    participant N as Neo4j
    C->>J: Reassign Task, opId=R42
    J->>N: BEGIN + mutations
    N-->>J: Statements handled
    J->>N: COMMIT
    N->>N: Commit succeeds
    N--xJ: Commit response lost
    J-->>C: Timeout / UNKNOWN
    C->>J: Retry with same opId R42
    J->>N: Reconcile operation state
    N-->>J: Already applied / unknown / conflict
```

If an error happens **before any write is sent**, no effect occurred. If statements ran yet **never reached commit** and rolled back deterministically, no changes persisted. If an exception or disconnect happens **during commit**, clients must never treat timeouts as guaranteed rollbacks.

### 14.1. Why Version Alone Is Not Enough to Reconcile

`Task.version` advancing from 7 to 8 could mean:

- Operation R42 committed.
- Competing request R99 won.
- Another migration/service updated the version.
- A rogue writer ignored the version contract.

Seeing version 8 alone does not prove R42 ran. APIs needing exact retry replay require an operation identity/result ledger at the authoritative store.

### 14.2. Callback Retries vs. Request Retries

- **Driver-managed transaction retry:** driver re-runs the callback on transient errors per policy with identical inputs.
- **HTTP client retry:** a fresh request arrives—possibly on a different server instance—after a prior timeout.
- **Message redelivery:** a worker processes the same queue event again after missing an ACK.

All three re-execute Java code. An atomic transaction alone does not prevent **two separate valid transactions from applying the same business command twice**. Use `operationId`, constraints, and result replay.

## 15. Idempotency: Using a Stable Operation ID

Example schema for an operation ledger inside Neo4j:

```cypher
CREATE CONSTRAINT operation_tenant_id IF NOT EXISTS
FOR (op:Operation)
REQUIRE (op.tenantId, op.id) IS UNIQUE;
```

An operation record might hold:

```text
Operation:
  tenantId: tenant-a
  id: R42
  payloadHash: ...
  state: APPLIED
  resultTaskId: task-104
  resultVersion: 8
  createdAt: ...
```

Inside a business-controlled transaction:

1. Look up the operation by `(tenantId, operationId)`.
2. If already `APPLIED` with matching payload hash, **return the saved result** without re-running mutations.
3. If same ID appears with a different payload hash, return a conflict.
4. If absent, claim the operation using the constraint under a race-safe protocol.
5. Apply the Task and relationship mutations.
6. Record `Operation.state=APPLIED` and the result in **the same Neo4j transaction**.
7. Commit. On rollback, no graph effect remains and no standalone "completed" claim is left behind.

### 15.1. Merging an Operation Without Checking State Is Insufficient

```cypher
MERGE (op:Operation {tenantId: $tenantId, id: $operationId})
ON CREATE SET op.payloadHash = $payloadHash;
```

This only finds or creates the node by key—it does not determine whether downstream business mutations should run. If a retry executes `MERGE` and blindly proceeds to `CREATE` relationships, duplicates still happen. Inspect **state and payload fingerprint** before mutating.

### 15.2. Concurrent Retries Can Race on an Operation

If two Java instances see no `Operation` node and both try creating it, the uniqueness constraint blocks committing duplicates, yet one caller gets a constraint/transient error. The app must **reconcile/retry appropriately** rather than assuming "error means nothing happened".

Serialize by locking the operation node or aggregate anchor, and test two concurrent requests using the same `operationId` with differing payloads.

## 16. Outbox: Neo4j Transactions Do Not Cover MongoDB, Redis, or Cassandra

Suppose Neo4j is the source of truth for memberships while Redis caches memberships. A dangerous sequence:

```text
1. Neo4j COMMIT: Task.assignedTo = Project B
2. Java crashes
3. Redis SET cache never runs
```

Reversed:

```text
1. Redis SET cache = Project B
2. Neo4j transaction rolls back
3. Cache says B, graph still holds A
```

A standard pattern is a **transactional outbox** inside Neo4j:

```mermaid
flowchart LR
    A["Java API"] -->|"Single Neo4j transaction"| N["Update Task + Edge"]
    N --> O["Create OutboxEvent"]
    O --> W["Outbox worker"]
    W --> R["Redis cache"]
    W --> C["Cassandra projection"]
    W --> M["MongoDB read model"]
```

- Inside **one Neo4j transaction**, update the graph and insert an `OutboxEvent` with a unique `eventId`.
- A worker polls unsent events and publishes them to transport or target stores.
- If the worker crashes after publishing yet before marking sent, **it will republish**.
- Consumers must deduplicate by `eventId` and guard out-of-order delivery via `aggregateVersion` where needed.
- Never claim outbox creates distributed ACID; it delivers **intentional eventual recovery** after source-of-truth commits.

### 16.1. Agree on the Source of Truth

When MongoDB owns Orders and Neo4j is only a graph projection, **never** treat a Neo4j transaction as the commit deciding "Order was paid". Let MongoDB's outbox emit events and have idempotent consumers update Neo4j. Neo4j may lag briefly and need reconciliation/backfill.

### 16.2. Never Trigger External Side Effects Inside executeWrite

```java
// Anti-pattern:
session.executeWrite(tx -> {
    tx.run("...", params).consume();
    paymentGateway.charge(card, amount);
    return "OK";
});
```

If Neo4j retries after a transient error or the callback throws after `charge`, the customer gets billed **multiple times** while the graph commits once. Move external side effects outside database transactions, using provider idempotency keys or saga/outbox workflows with reconciliation.

## 17. Causal Consistency, Bookmarks, and Neo4j Clusters

In clusters, applications sometimes need **read-your-writes** across separate sessions or instances. The Neo4j Driver provides **bookmarks** to chain causal ordering across transactions when configured with routing topologies.

Concept:

```text
Session A: executeWrite -> commit -> bookmark B
Session B: opened with bookmark B -> executeRead
=> Driver/server coordinates reading at least as fresh as commit B
   per supported semantics and topology.
```

Keep these distinctions sharp:

- **Bookmarks** coordinate causal visibility between Neo4j sessions per driver contract.
- Bookmarks are **not** business operation IDs.
- Bookmarks do not synchronize snapshots across MongoDB or Redis.
- Bookmarks do not replace optimistic versions or locks protecting concurrent writers.
- With leader/follower routing, configure access mode, database, and topology accurately; reading a lagging follower without causal context can return stale data.

Bookmark management APIs vary by driver version; use your dependency's verified bookmark manager / session config instead of crafting raw bookmark strings.

## 18. Long Transactions, Large Graphs, and Performance

Wider transactions tend to:

- Hold more locks longer, blocking concurrent requests.
- Consume more memory for uncommitted state and intermediate sets.
- Trigger deadlocks or timeouts when concurrent jobs touch overlapping nodes.
- Increase commit, transaction log, replication, and recovery overhead.
- Explode fan-out if paired with unbounded traversals.
- Discard large amounts of work on rollback.

### 18.1. Never Mix Unbounded Queries with Bulk Mutations

Dangerous example:

```cypher
MATCH (n)-[r]->()
DELETE r;
```

This spans an enormous slice of the graph; wrapping it in one transaction does not make it "safe". Filter strictly by tenant, label, and business ID, batch by explicit ID ranges, measure modified counts, and maintain a recovery plan.

### 18.2. Batch at the Right Invariant Boundary

Migrating 10 million independent nodes can be split into small batched transactions. Yet when an invariant requires **all mutations of one aggregate** to commit atomically, never split across that aggregate just to lower latency. Choose batch units matching **atomicity requirements**.

Cypher constructs like `CALL { ... } IN TRANSACTIONS` execute in chunks on supported versions, explicitly committing **multiple independent transactions** rather than one atomic transaction over the whole dataset. Depending on command and driver, batch-transaction clauses cannot nest inside incompatible explicit transactions. Check version rules and execution modes carefully.

### 18.3. EXPLAIN and PROFILE

```cypher
EXPLAIN
MATCH (t:Task {tenantId: $tenantId, id: $taskId})
      -[:ASSIGNED_TO]->(p:Project)
RETURN p.id;
```

`EXPLAIN` shows the planned operators; `PROFILE` executes the query to gather runtime stats and **performs writes** if the query includes `CREATE`/`SET`/`DELETE`. Never run `PROFILE` on production mutations just to view plans without tight controls.

Signals to inspect:

- `NodeIndexSeek` vs. broad scans when locating endpoints.
- `Expand`/relationship traversal and intermediate row counts.
- DB hits, memory, sorting, and touched node/relationship counts.
- Java-side transaction latency p50/p95/p99, lock waits, retry counts, deadlocks, and timeouts.
- Cluster resources, logs, and transaction summaries.

A transaction updating a single Task yet scanning millions of edges first remains slow. Anchor on indexed/constrained business keys, narrow edge types, and bound traversals.

## 19. Classifying Errors in the Java Layer

| Scenario | Signal | Appropriate Action |
| --- | --- | --- |
| Missing endpoint | `MATCH` returns 0 records | Roll back; return 404 or validation error per contract |
| Stale version | Post-lock version differs from expected | Roll back; return conflict / 409 or 412 |
| Unique constraint conflict | Schema error creating duplicate node/operation | Reconcile business ID/payload; never generate new IDs blindly |
| Writers contend on Task | Lock wait, timeout, deadlock, conflict | Bounded retry on transient failures while preserving invariants |
| Syntax / type error | Bad Cypher or mistyped parameter | Fix code/schema; never retry infinitely |
| Unauthorized | Missing DB privilege or wrong tenant | Reject; never escalate privileges |
| Callback throws before commit | Driver rolls back | Never record "completed" |
| Commit timeout / connection drop | Outcome uncertain | Reconcile via operation ID / result ledger |
| Session / driver unavailable | Cannot reach database | Circuit break / backoff; return proper error status |
| Cross-store step fails after Neo4j commit | Redis/MongoDB/Cassandra out of sync | Outbox / retry / idempotency / reconciliation |
| Excessive fan-out | High rows/DB hits, p99 spike | Bound traversal, index, tune model |
| Broad delete | Many edges wiped by `DETACH DELETE` | Tighten scope, audit, restore policy |

**Never wrap everything in a single `catch (Exception)` returning `HTTP 500 + retry`.** Version conflicts are not outages; missing nodes are not network failures; commit timeouts differ from validation failures; zero-row `MATCH`es often do not throw exceptions at all.

### 19.1. Transaction Summaries Do Not Verify Business Correctness

Result counters report how many nodes/relationships were created/deleted or properties set; they never prove a domain entity has at most one assignment if a pattern touched multiple edges. Verify **post-commit graph shape** against invariants, especially in tests and reconciliation.

## 20. Testing Multi-Node and Multi-Relationship Transactions

Mocking `TransactionContext`/`Session` never verifies atomicity. Build integration tests against a Neo4j instance configured like your target environment, with constraints active and concurrent writers.

| Test Case | Action | Expected Outcome |
| --- | --- | --- |
| Task reassignment succeeds | Task A → Project B, matching version | Exactly one `ASSIGNED_TO` to B; version incremented by 1 |
| Missing target project | Task exists, Project B absent | Rollback: edge stays on A, version unchanged |
| Missing Task | Reassign non-existent ID | No stub Task created, no edge created |
| Mismatched tenant | Task in tenant A, Project in tenant B | No cross-tenant link; transaction fails |
| Stale version | `expected=7` while Task is already `8` | Existing edge untouched; conflict returned |
| Two concurrent writers | Both `expectedVersion=7`, targets B and C | At most one request commits from version 7 |
| Protocol-bypassing writer | Writer C adds edge without locking Task | Test exposes cardinality risk |
| Failure after deleting edge | Inject exception before creating new edge | Rollback: old edge remains intact |
| Failure after version bump | Inject exception before commit | Version does not stay incremented |
| Pre-existing multi-edge data | Task already holds two assignments | Transaction repairs or flags violation per policy |
| Duplicate `CREATE` | Attempt creating same node/edge twice | Constraint/idempotency blocks invalid duplicate |
| `MERGE` missing endpoint | `MATCH` returns 0 records | Never reports false success |
| Managed transaction retry | Inject transient failure | Callback never fires email/payment twice |
| Timeout during COMMIT | Drop ACK after real commit | `UNKNOWN` → reconciled via operation ID |
| Duplicate `operationId` | Two retries sharing ID and hash | Saved result replayed without re-mutating |
| `operationId` payload mismatch | Reuse ID for different target | Conflict; no overwrite |
| Neo4j + Redis failure | Graph commits, Redis unreachable | Outbox pending; worker catches up later |
| Neo4j + MongoDB lag | Delayed event arrival | Reconciled; graph not assumed globally synced |
| Deadlock | Two transactions lock A/B in opposite order | One aborts/retries; no partial graph state |
| Large graph | Task/Project is a supernode | Lock waits, fan-out, p95/p99 meet SLO |
| `DETACH DELETE` | Delete node with multiple edges | Scoped deletion; neighbor nodes intact |
| Cluster read-after-write | Session B reads with bookmark | Sees state per causal contract |

### 20.1. Barrier-Based Concurrency Test

```text
Given:
  Task task-104 version=7
  (task-104)-[:ASSIGNED_TO]->(project-A)

When:
  Writer 1 moves to project-B, expectedVersion=7
  Writer 2 moves to project-C, expectedVersion=7
  Both writers start at the same barrier

Then:
  only one writer reports success
  final.version == 8
  COUNT { (task)-[:ASSIGNED_TO]->(:Project) } == 1
  final project matches B or C per winner
  losing writer never sees its changes committed
```

Run repeatedly and track contention metrics rather than running A then B sequentially. Then introduce a third writer bypassing the protocol to prove why **protocol compliance across all writers** is mandatory.

### 20.2. Testing Mid-Transaction Rollback

```text
BEGIN
  Task.version += 1
  DELETE old ASSIGNED_TO
  THROW exception
ROLLBACK

Verify:
  version remains 7
  old edge still exists
  new edge does not exist
```

Run a fresh read query after closing/rolling back the transaction rather than inspecting in-memory Java objects.

### 20.3. Testing Unknown Commit Outcomes

Use a fault-injecting proxy in staging to drop commit responses or sever connections at controlled points. The goal is not forcing Neo4j to "always commit", but proving the API **never falsely reports unapplied** when outcomes are uncertain and never replays the same `operationId` as a brand-new mutation.

## 21. Hands-On Exercises

**Context:** A Java project-management system stores Task, Project, and Employee in Neo4j, while MongoDB holds authoritative task documents, Redis caches assignments, and Cassandra stores activity logs around query patterns. Specify which store is the source of truth for assignments before choosing transaction boundaries.

### Exercise A — Designing Graph and Invariants

Sketch:

```text
Employee (tenantId, id)
Task (tenantId, id, status, version)
Project (tenantId, id)
Employee -[:OWNS]-> Task
Task -[:ASSIGNED_TO]-> Project
```

Requirement: each Task has one assignment and at most one domain owner. Specify labels/types, business keys, constraints, and authorization rules. Explain why **node uniqueness** alone cannot forbid two `ASSIGNED_TO` edges to two Projects.

### Exercise B — Multi-Change Single Transaction

Write Cypher and Java Driver code moving a Task from A to B:

1. Locate Task by tenant + ID and check version.
2. Verify B exists within the same tenant.
3. Delete the old assignment edge.
4. Create the new edge, bump version, and set timestamp.
5. Return updated Task/version on commit; roll back if any step fails.

Explain why three separate auto-commit `session.run(...)` calls are unsafe.

### Exercise C — Managed vs. Explicit Transactions

Implement the same flow using both:

- `session.executeWrite(tx -> ...)`.
- `try (Transaction tx = session.beginTransaction())` with `tx.commit()`.

Compare lifecycles, rollback behavior, transient retries, and resource management. Inject an exception after deleting the old edge and verify version and old edge remain untouched.

### Exercise D — Concurrency and Stale Writes

Have two workers concurrently update a Task at version 7. Write a barrier test with lock/version rules. Analyze a third writer executing `MERGE (task)-[:ASSIGNED_TO]->(projectC)` outside the protocol. Propose defenses at the service layer, database privileges, or data model.

### Exercise E — Operation IDs, Unknown Commits, and Outbox

Simulate Neo4j committing an assignment and outbox event while Java loses the response. The client retries with the same `operationId`:

- How do you distinguish whether your prior attempt won vs. another writer?
- Why is inspecting `Task.version=8` alone insufficient?
- What does a unique constraint on `Operation(tenantId,id)` guarantee and not guarantee?
- If the Redis cache hasn't updated yet, which worker recovers it and can it republish?
- How do consumers use `eventId`/versions to avoid overwriting Redis with stale state?

### Exercise F — Transaction Performance

Run 100 workers updating disjoint Tasks, then repeat with 100 workers contending on **one single Task**. Measure transaction p50/p95/p99, lock waits, retries, conflicts, deadlocks, and throughput. Run `EXPLAIN`/`PROFILE` safely to check entry seeks, expansion/fan-out, and row counts. Explain why adding cluster nodes will not infinitely scale throughput on a single contended anchor.

**Grading criteria:** submissions must define explicit transaction boundaries; demonstrate multi-node/edge rollback; handle missing endpoints and stale versions; use the Java Driver properly; distinguish single-DB atomicity from multi-store eventual consistency; and include tests for concurrency, commit timeouts, and idempotent replay.

## 22. Checklist Before Taking Neo4j Transactions to Production

- [ ] Business invariants and **single-Neo4j-database scope** needing atomic commit are defined.
- [ ] Related node/relationship/property updates execute inside **one transaction** when all-or-nothing is required.
- [ ] `MATCH`/`MERGE`/`CREATE` match intent; zero-row returns and duplicate patterns are checked.
- [ ] Business keys have uniqueness constraints; `elementId` is never used as a durable ID.
- [ ] Relationship cardinality is guarded by write protocols rather than assumed from node uniqueness.
- [ ] Tenant and authorization checks cover all involved endpoints and graph actions.
- [ ] `executeWrite` callbacks are short, take stable parameters, and have no non-idempotent external side effects.
- [ ] Managed vs. explicit transactions are chosen intentionally with clear commit/rollback/retry ownership.
- [ ] Locking/optimistic versioning/anchor writes coordinate competing writers.
- [ ] Every writer adheres to the same protocol; no backdoor write paths bypass invariants.
- [ ] Validation, missing-entity, and stale-version failures throw exceptions to roll back prior writes.
- [ ] Errors are never swallowed to return success after partial work.
- [ ] Lost commit ACKs classify as `UNKNOWN` and reconcile via operation IDs / result ledgers.
- [ ] Operation IDs/fingerprints are stable, uniqueness constraints block duplicates, and retries replay saved outcomes.
- [ ] Neo4j transactions are never treated as distributed ACID across MongoDB, Redis, Cassandra, or email/payments.
- [ ] Outbox/CDC/saga/reconciliation recover downstream projections and side effects after commit.
- [ ] Bookmarks/causal consistency are used properly for cross-session read-your-writes in clusters.
- [ ] Every transaction has timeouts, selective query shapes, and no unbounded traversals.
- [ ] Migration batches respect atomicity boundaries without splitting aggregate invariants.
- [ ] `DELETE`/`DETACH DELETE` use tight filters, with impact on edges and retention verified.
- [ ] Tests cover rollbacks, races, duplicates, stale versions, transient retries, deadlocks, and unknown commits.
- [ ] Monitoring tracks transaction p95/p99, lock waits, conflicts, retries, DB hits, memory, and errors.
- [ ] Backup/restore and least-privilege policies exist; transactions never replace disaster recovery.

**Completion criteria:** When a business action must mutate **multiple related nodes or relationships**, you must be able to explain **(1)** which changes belong in the same Neo4j transaction, **(2)** why mid-flight failures never leave half-finished state, **(3)** which locks/constraints/versions protect against concurrent writers, **(4)** what happens when commit succeeds yet Java loses the reply, and **(5)** how MongoDB, Redis, Cassandra, or external systems stay synchronized afterward without promising distributed ACID. Demonstrating all five through working code, tests, and real measurements marks mastery of Neo4j transactions in Java NoSQL applications.
