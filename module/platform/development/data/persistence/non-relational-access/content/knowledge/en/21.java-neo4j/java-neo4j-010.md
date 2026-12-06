# Testing Relationship Changes, Edge Deletions, and Concurrent Updates

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, a Java application accesses four NoSQL database families: MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). In Neo4j, a business action often **does more than edit node properties**—it creates, replaces, or deletes **relationships** across multiple nodes. Such changes easily break when two requests run concurrently, the driver retries a transaction, or the response is lost after the server commits.

The **Java and Neo4j** chapter frames a practical problem: *An Order can be assigned to a Courier, reassigned to another Courier, or unassigned. How do you prove that after concurrent requests run, each Order still has at most one active assignment link, no Order or Courier node is deleted by mistake, and success is never reported when transaction outcome is uncertain?*

Objectives:

1. Distinguish **node existence**, **relationship existence**, and **a relationship belonging to the proper tenant/endpoint pair**.
2. Know when to use `CREATE`, `MERGE`, `MATCH ... DELETE`, and why `DETACH DELETE` has very different consequences.
3. Test **atomicity, version conflicts, lost updates, duplicate relationships, lock contention, and rollbacks** against a real Neo4j server.
4. Write Neo4j Java Driver code using `Driver`, `Session`, `executeRead`/`executeWrite`, parameterized Cypher, and result mapping.
5. Classify **not found**, **unlinked**, **conflict**, **infrastructure failure**, and **indeterminate commit outcome**.
6. Understand Neo4j transaction boundaries when canonical Orders, caches, and read models also live in MongoDB, Redis, and Cassandra.

This lesson uses Neo4j 5.x and Neo4j Java Driver 5.x as its baseline, with Java 17 `record` and text blocks. Configuration, API names, and capabilities on Neo4j 6.x or other drivers must be verified against your deployment version. Examples running `CREATE`, `MERGE`, `DELETE`, and schema constraints **must only run in an isolated lab database**—never test deletions against production.

## 1. Define Invariants Before Writing Cypher

Suppose the graph is:

~~~mermaid
flowchart LR
    C["Customer cust-1"] -->|PLACED| O1["Order O-101 / version=0"]
    O1 -->|ASSIGNED_TO| R1["Courier rider-1"]
    O2["Order O-102 / version=0"]
    R2["Courier rider-2"]
~~~

Actions:

- `assign(O-102, rider-2)`: create assignment relationship if both Order and Courier exist.
- `reassign(O-101, rider-2)`: remove the old link to `rider-1` and create the new link to `rider-2` within **the same transaction**.
- `unassign(O-101)`: delete the `ASSIGNED_TO` edge, **preserving both nodes**.
- `confirm(O-101)` concurrently with `reassign`: if both decisions depend on version, guard conflicts so neither overwrites the other.

Verifiable invariants:

| Code | Rule |
| --- | --- |
| **I1 – Identity** | Within a tenant, at most one Order node per `(tenantId, orderId)` and one Courier per `(tenantId, courierId)` |
| **I2 – Cardinality** | An Order has **0 or 1** active `ASSIGNED_TO` relationship |
| **I3 – Authorization** | Only an Order and Courier permitted within the same tenant can be linked; callers cannot write across tenants |
| **I4 – Conditional change** | When a request supplies `expectedVersion`, only unchanged state commits; competing requests receive conflict |
| **I5 – Idempotency** | Retrying the same `operationId` and payload creates no duplicate decisions or links |
| **I6 – Deletion scope** | Unassigning deletes only the targeted edge, never deleting Order/Courier nodes or unrelated edges |
| **I7 – Durable outcome** | Never treat a timeout as a guaranteed rollback; provide a path to verify committed decisions |

**Not every invariant is enforced in Neo4j by a single `MERGE`.** You must design schemas, transaction boundaries, lock ordering, business IDs, and concurrency tests.

### 1.1. A Missing Relationship Can Be Completely Valid

An unassigned Order is not a missing Order:

~~~cypher
MATCH (o:Order {tenantId: $tenantId, orderId: $orderId})
OPTIONAL MATCH (o)-[r:ASSIGNED_TO]->(c:Courier)
RETURN o.orderId AS orderId,
       r IS NOT NULL AS assigned,
       c.courierId AS courierId;
~~~

If O-102 exists unassigned, this returns **one row** with `assigned=false`, `courierId=null`. If the Order itself does not exist, the initial `MATCH` produces **0 rows**. Java must never collapse both into "order not found."

### 1.2. A Relationship Has Its Own Identity

Two edges of the same type between the same two nodes are distinct relationships if created by two `CREATE` statements. An edge can hold properties like `assignmentId`, `operationId`, `assignedAt`, and `status`. Deleting an edge is not the same as setting an Order property to `null`, nor does it delete the Courier.

If keeping only **one active link**, the pattern may be:

~~~text
(o:Order)-[:ASSIGNED_TO {assignmentId, operationId, assignedAt}]->(c:Courier)
~~~

Long-term assignment history can live in **separate event/`AssignmentHistory` nodes** or an authoritative audit store rather than keeping old edges as active `ASSIGNED_TO` links.

## 2. Preparing Fixtures and Constraints in a Test Database

In a dedicated Neo4j database for this lesson:

~~~cypher
CREATE CONSTRAINT order_identity IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;

CREATE CONSTRAINT courier_identity IF NOT EXISTS
FOR (c:Courier)
REQUIRE (c.tenantId, c.courierId) IS UNIQUE;

CREATE CONSTRAINT assignment_decision_identity IF NOT EXISTS
FOR (d:AssignmentDecision)
REQUIRE (d.tenantId, d.operationId) IS UNIQUE;
~~~

Identity uniqueness constraints prevent creating duplicate Orders, Couriers, or Decisions with matching **business-key pairs**. Still, **uniqueness does not force every node to possess both properties**; if property existence is needed, check existence/node-key constraints supported by your edition/version. Furthermore, even if relationship property uniqueness is supported, it **does not natively enforce "each Order has at most one outgoing ASSIGNED_TO"** across endpoints.

Initial fixture:

~~~cypher
CREATE
  (o1:Order {
    tenantId: 'shop-a', orderId: 'O-101',
    status: 'NEW', version: 0
  }),
  (o2:Order {
    tenantId: 'shop-a', orderId: 'O-102',
    status: 'NEW', version: 0
  }),
  (r1:Courier {
    tenantId: 'shop-a', courierId: 'rider-1'
  }),
  (r2:Courier {
    tenantId: 'shop-a', courierId: 'rider-2'
  }),
  (o1)-[:ASSIGNED_TO {
    assignmentId: 'assignment-initial',
    operationId: 'seed-op'
  }]->(r1);
~~~

Seed the fixture **once per test run** in an isolated database/namespace, cleaning only nodes tagged with `testRunId` or spinning up a fresh database/container. Never run `MATCH (n) DETACH DELETE n` on a shared team database or production.

### 2.1. Essential Test Cases

| Subject | Initial State | Intent |
| --- | --- | --- |
| O-101 | Has one `ASSIGNED_TO -> rider-1` | Reassign, unassign, concurrent writes |
| O-102 | No `ASSIGNED_TO` | Assign, test empty relationship |
| O-missing | Order absent | Verify NotFound distinction |
| rider-2 | Courier exists, same tenant | Valid assignment |
| rider-missing | Courier absent | Verify rollback when endpoint is missing |
| rider-cross-tenant | Courier exists in another tenant | Verify authorization and tenant isolation |
| O-duplicate-edge | Two `ASSIGNED_TO` edges seeded intentionally in broken fixture | Test data integrity checks and remediation |

Keep tests isolated in **clean databases/containers** or distinct per-test IDs so results never depend on test execution order.

## 3. Driver and Transaction Boundaries in Java

The Neo4j Java Driver provides a long-lived `Driver`, `Session` per unit of work, and `TransactionContext` inside managed transactions:

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public final class Neo4jConnectionExample {
    public static void main(String[] args) {
        String uri = System.getenv("NEO4J_URI");
        String user = System.getenv("NEO4J_USER");
        String password = System.getenv("NEO4J_PASSWORD");
        if (uri == null || user == null || password == null) {
            throw new IllegalArgumentException("Neo4j config is required");
        }

        try (Driver driver = GraphDatabase.driver(
                uri, AuthTokens.basic(user, password));
             Session session = driver.session(
                 SessionConfig.forDatabase("neo4j"))) {
            boolean available = session.executeRead(tx ->
                tx.run("RETURN 1 AS ok").single()
                  .get("ok").asInt() == 1);
            System.out.println("Available: " + available);
        }
    }
}
~~~

`Driver` should be created once per application lifecycle and shared per its thread-safety contract; `Session` **must not** be shared concurrently across requests. In production, manage encryption/TLS, authentication, routing URIs, pools, timeouts, and session lifecycles per topology. The snippet above only introduces the API.

### 3.1. `executeRead` and `executeWrite`

~~~java
try (Session session =
         driver.session(SessionConfig.forDatabase("neo4j"))) {
    String status = session.executeRead(tx ->
        tx.run("""
            MATCH (o:Order {
              tenantId: $tenantId, orderId: $orderId
            })
            RETURN o.status AS status
            """, Map.of("tenantId", tenantId, "orderId", orderId))
          .single().get("status").asString());
}
~~~

This assumes **Order exists and `status` is non-null**. In normal APIs, check `hasNext()` to separate NotFound rather than catching exceptions from `single()` for control flow. `executeRead` runs a managed **read transaction**; `executeWrite` handles writes. Because the driver may **re-invoke callbacks** on eligible transient failures, callbacks must be retry-safe and **never send emails, process payments, or mutate non-idempotent Java state outside Neo4j**.

### 3.2. Put All Link-Change Steps Inside One Transaction

Avoid:

~~~java
// Two separate transactions leaving a gap and partial outcome:
deleteOldAssignmentInNeo4j(orderId);
createNewAssignmentInNeo4j(orderId, courierId);
~~~

If the app crashes after the first call, the Order is left unassigned; if another thread creates a link in between, the second call can leave two links. **One managed write transaction** ensures all Neo4j mutations in that transaction commit or roll back atomically—provided all statements actually execute inside the same `tx`.

Do not confuse this with a transaction **spanning MongoDB/Redis/Cassandra/Neo4j**: Neo4j transactions never wrap external stores.

## 4. Creating Links: `CREATE`, `MERGE`, and Endpoint Conditions

To assign O-102 to rider-2, match both **exact nodes** before creating the edge:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
MATCH (c:Courier {
  tenantId: $tenantId, courierId: $courierId
})
CREATE (o)-[r:ASSIGNED_TO {
  assignmentId: $assignmentId,
  operationId: $operationId,
  assignedAt: datetime()
}]->(c)
RETURN o.orderId AS orderId,
       c.courierId AS courierId;
~~~

If either Order or Courier is absent, one `MATCH` yields zero rows and `CREATE` does not run. **Never use `MERGE` across the whole node–relationship pattern when you do not want to implicitly create missing Orders/Couriers.** Identities must come from authoritative source/business validation, never synthesized from parameters.

### 4.1. Why Plain `CREATE` Is Insufficient

~~~text
Request A: MATCH O-102, MATCH rider-2 -> CREATE edge A
Request B: MATCH O-102, MATCH rider-2 -> CREATE edge B

Two separate ASSIGNED_TO edges can exist
between the same Order and Courier.
~~~

`CREATE` always intends to create a new edge. If invariant I2 requires at most one assignment per Order, enforce **serialization/locking and state checks inside the transaction** rather than running unguarded `CREATE` hoping the server prevents duplicates.

### 4.2. MERGE Helps on Retries, but Has Concurrency Limits

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
MATCH (c:Courier {
  tenantId: $tenantId, courierId: $courierId
})
MERGE (o)-[r:ASSIGNED_TO]->(c)
ON CREATE SET r.assignmentId = $assignmentId,
              r.assignedAt = datetime()
RETURN r.assignmentId AS assignmentId;
~~~

`MERGE` matches a pattern or creates it if absent. Run **sequentially**, repeating the same pattern avoids creating duplicate edges. Still, **never assume `MERGE` on a relationship guarantees endpoint uniqueness under every race** without supporting constraints and transaction/lock guards.

If an Order already links to `rider-1`, a new `MERGE` to `rider-2` will still create an **additional** link, because it checks only the pattern to `rider-2`, not invariant I2 across **all outgoing `ASSIGNED_TO` links**.

### 4.3. Never Put Changing Values Inside a MERGE Pattern When Seeking Idempotency

Avoid:

~~~cypher
MERGE (o)-[:ASSIGNED_TO {
  assignmentId: randomUUID(),
  assignedAt: datetime()
}]->(c);
~~~

`randomUUID()` and `datetime()` differ on every run, so the pattern never matches prior runs. When using `MERGE`, match strictly on **stable business identity** and set timestamps/IDs in `ON CREATE SET`. Even then, for workflows reassigning Couriers under a single-link invariant, `MERGE` alone is insufficient.

## 5. Deleting a Relationship Without Deleting Nodes

To unassign O-101 from rider-1:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})-[r:ASSIGNED_TO]->(c:Courier {
  tenantId: $tenantId, courierId: $courierId
})
DELETE r;
~~~

`DELETE r` removes only the matched relationship. Order `o` and Courier `c` remain intact. However, a bare `MATCH ... DELETE r` **gives no clear signal** when the relationship is absent, nor distinguishes a missing Order from a missing Courier.

### 5.1. Separating Missing Root Node from Missing Edge

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
OPTIONAL MATCH (o)-[r:ASSIGNED_TO]->(c:Courier {
  tenantId: $tenantId, courierId: $courierId
})
WITH o, collect(r) AS edges
FOREACH (edge IN edges | DELETE edge)
RETURN o.orderId AS orderId,
       size(edges) AS deletedEdges;
~~~

When the Order exists without an edge to that Courier, `collect(null)` produces `[]`, `FOREACH` deletes nothing, and the query still returns **one row with `deletedEdges=0`**. If the Order does not exist, the leading `MATCH` yields **0 rows**. If two duplicate edges to that Courier existed erroneously, both are deleted and `deletedEdges=2` returns.

This expresses **state-idempotent unlinking** when the business contract is "afterward, no link exists from this Order to this Courier." If the contract says "only the currently assigned courier may unassign" or enforces versioning, returning success on `deletedEdges=0` can be wrong. Define explicitly whether zero edges means **no-op**, **AlreadyUnassigned**, **Conflict**, or **IntegrityError**.

### 5.2. Reading Deletion Outcomes in Java

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;
import java.util.OptionalLong;

OptionalLong unlinkCourier(
        Driver driver, String tenantId,
        String orderId, String courierId) {
    String query = """
        MATCH (o:Order {
          tenantId: $tenantId, orderId: $orderId
        })
        OPTIONAL MATCH (o)-[r:ASSIGNED_TO]->(c:Courier {
          tenantId: $tenantId, courierId: $courierId
        })
        WITH o, collect(r) AS edges
        FOREACH (edge IN edges | DELETE edge)
        RETURN size(edges) AS deletedEdges
        """;

    try (Session session =
             driver.session(SessionConfig.forDatabase("neo4j"))) {
        return session.executeWrite(tx -> {
            var result = tx.run(query, Map.of(
                "tenantId", tenantId,
                "orderId", orderId,
                "courierId", courierId));
            if (!result.hasNext()) return OptionalLong.empty();
            long deleted = result.single()
                .get("deletedEdges").asLong();
            return OptionalLong.of(deleted);
        });
    }
}
~~~

In this example, `OptionalLong.empty()` means **Order not found for tenant + ID**, while `OptionalLong.of(0)` means **Order exists, target edge absent**. **Never** use `OptionalLong.of(0)` to hide Neo4j exceptions: exceptions must propagate and be classified.

**Important limitation:** this example illustrates idempotent edge deletion only; it **does not** enforce versioning or serialization against concurrent assignment writes. If I2/I4 must hold during races between `unlink` and `assign`, both paths must follow the **same locking/versioning protocol** shown next.

### 5.3. Summary Counters and Their Scope

The Neo4j Driver provides `ResultSummary.counters()`; after consuming results, you can inspect `relationshipsDeleted()`, `relationshipsCreated()`, `nodesDeleted()`, and `propertiesSet()`.

~~~java
var summary = tx.run("""
    MATCH (o:Order {
      tenantId: $tenantId, orderId: $orderId
    })-[r:ASSIGNED_TO]->(:Courier)
    DELETE r
    """, Map.of("tenantId", tenantId, "orderId", orderId))
    .consume();

int removed = summary.counters().relationshipsDeleted();
~~~

Counters reflect database work done by that statement, **not business success by themselves**: `removed=0` might mean the Order did not exist or had no edge. In multi-statement transactions, one statement's counters do not summarize other statements, and if the transaction subsequently rolls back, observed counters never persisted.

### 5.4. `DELETE` and `DETACH DELETE` Are Very Different

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
DETACH DELETE o;
~~~

`DETACH DELETE o` **deletes both the Order node and every relationship attached to it**. It is **not equivalent** to unassigning a courier. For `DELETE /orders/{id}/assignment`, use `DELETE relationship`, never `DETACH DELETE Order`. Deleting an Order involves retention, audits, customer graphs, projection sync, and separate permissions.

### 5.5. Never Use Internal IDs as API Identities

Neo4j provides `elementId(r)` for entity references within supported semantics, yet **never treat it as a permanent business key** across migrations or recreates. Use an explicit `assignmentId` or `(tenantId, operationId)` backed by constraints/ownership checks for targeted deletions.

If an Order kept historical assignments as `ASSIGNED_TO`, running `MATCH (o)-[r:ASSIGNED_TO]->() DELETE r` wipes all of them. That is only valid when the design defines `ASSIGNED_TO` strictly as the **active** link to replace; audit history belongs in separate node/edge types or an event store.

## 6. Concurrent Updates: Why Read-Then-Write Loses Decisions

Suppose Order O-101 has `version=0` and is assigned to `rider-1`:

~~~text
Request A                          Request B
GET current Courier = rider-1      GET current Courier = rider-1
wants rider-2                      wants rider-3
DELETE old; CREATE rider-2         DELETE old; CREATE rider-3

Possible outcomes:
  - Rider-2 or Rider-3 gets overwritten unpredictably.
  - Two ASSIGNED_TO edges exist if transactions fail to enforce I2.
  - One request reports success even though its decision was overwritten.
~~~

Splitting "read current relation" and "replace relation" across two transactions widens the race window. Even within one transaction, **without an explicit serialization point across writers**, two transactions can evaluate predicates against concurrent state before edges are created. Design a concurrency protocol rather than trusting HTTP response arrival order.

### 6.1. Optimistic Concurrency via Business Version

Each request supplies the Order's `expectedVersion`. Requirement: **only one request presenting version 0 may advance to version 1**; the loser receives a conflict and re-evaluates against fresh state.

Flow:

~~~text
Order O-101 / version=0
        |
        +--> Request A(expected=0, rider-2)
        |
        +--> Request B(expected=0, rider-3)

Neo4j transactions A/B serialize mutations on the same Order
        |
        +--> One transaction observes new version = 1 -> commit
        |
        +--> Other transaction observes version != 1
                   -> throw conflict -> rollback
~~~

A bare `MATCH (o) WHERE o.version = $expected SET ...` may **fail as an atomic CAS proof** if the predicate evaluated before another writer committed without lock-revalidation guarantees. When correctness depends on races, know **when locks are acquired**, verify conditions after serialization, and test on your real Neo4j version.

### 6.2. Neo4j Write Lock on Order as the Serialization Point

An illustrative technique in Neo4j 5 is **incrementing the Order node's version right at the start of the transaction**:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
SET o.version = o.version + 1
RETURN o.version AS newVersion;
~~~

`SET o.version = o.version + 1` mutates the property based on its current value, acquiring Neo4j's node write lock to prevent lost updates. The transaction holds that write lock until commit/rollback. For two writers targeting the same Order, version increments serialize per server locking; once the second writer acquires the lock and reads the incremented version, it detects its expected snapshot is stale.

This is a **real lock-acquiring mutation**, not a dummy `MATCH`. It is only valid when:

1. `version` exists as a valid integer on every writable Order.
2. **All write paths modifying assignments under the same invariant** pass through this serialization point (or an equivalent one).
3. Version comparison happens **inside the same transaction, after the write acquired the lock**.
4. On version mismatch, the code **throws an exception to roll back the increment**, never returning normally with a bumped version despite a failed assignment.
5. Other paths updating `status`/links without following the protocol would still break rules, so unify ownership.

**Never** replace this with `SET o.version = $expectedVersion + 1` independent of current state and call it atomic CAS. The point is serializing writes on the guarded node first, then verifying conditions before proceeding.

### 6.3. Why Rollback Is Mandatory on Mismatch

~~~text
Node version=5, client expectedVersion=3
SET o.version = o.version + 1 -> version=6 (holds write lock)
6 != 3 + 1

If callback returns normally -> commits version=6 (WRONG).
If callback THROWS -> rolls back, version stays 5 (RIGHT).
~~~

Likewise, if the target Courier does not exist, the entire transaction must roll back the version bump and any intermediate edge edits. That is why a real multi-step transaction is mandatory—never separate `session.run` auto-commit calls.

## 7. Deleting Old Links and Creating the New Link as One Decision

After holding the write lock on Order and verifying version, Cypher can remove any existing `ASSIGNED_TO` edges and create the new one:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
MATCH (c:Courier {
  tenantId: $tenantId, courierId: $courierId
})
OPTIONAL MATCH (o)-[old:ASSIGNED_TO]->()
WITH o, c, collect(old) AS oldEdges
FOREACH (edge IN oldEdges | DELETE edge)
CREATE (o)-[fresh:ASSIGNED_TO {
  assignmentId: $assignmentId,
  operationId: $operationId,
  assignedAt: datetime()
}]->(c)
RETURN o.orderId AS orderId,
       c.courierId AS courierId,
       o.version AS version,
       size(oldEdges) AS removedPreviousLinks;
~~~

`OPTIONAL MATCH` preserves the Order when no edge exists; `collect(old)` evaluates to `[]` and `FOREACH` deletes nothing. If the Order had two erroneous edges, both are removed before creating the new edge; **log/alert if `removedPreviousLinks > 1`** since that indicates prior data corruption requiring audit.

**Note:** `OPTIONAL MATCH (o)-[old:ASSIGNED_TO]->()` removes **all** outgoing `ASSIGNED_TO` edges, even if one pointed to a non-Courier node. That is an intentional cleanup choice when the invariant says all outgoing `ASSIGNED_TO` links from an Order represent active assignments; to target only valid types, add the target label and schema conditions while flagging unexpected edges.

### 7.1. Same Transaction: Never Commit "Deleted Old, Failed to Create New"

~~~text
BEGIN transaction
  update/lock Order version
  verify expectedVersion
  MATCH target Courier
  DELETE old relationship(s)
  CREATE new relationship
  verify exactly one created to requested target
COMMIT
~~~

If the delete ran yet creation failed or an exception was thrown before commit, all changes in the **Neo4j transaction** roll back together. Two separate auto-commit calls destroy that boundary.

### 7.2. Never Send Emails or Process Payments Inside Callbacks

`executeWrite` managed transactions may retry callbacks on transient errors. If the lambda both creates an edge and makes an HTTP notification call, a retry sends it twice; if the final attempt rolls back, the sent notification cannot be recalled.

Commit the Neo4j decision first (or write an outbox record per the authoritative source), then emit events/side effects keyed by `operationId` to idempotent consumers. **Neo4j commits never commit MongoDB/Redis/Cassandra together.**

## 8. Java Driver: Implementing Reassign with In-Transaction Version Locking

This adapter runs inside **one write transaction**: bumping version to serialize writers, checking version post-lock, locating Courier, deleting old links, creating the new link, and persisting `AssignmentDecision` with `operationId` in **the same Neo4j transaction**.

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;
import java.util.UUID;

record AssignmentResult(
    String orderId,
    String courierId,
    long newVersion,
    int replacedLinks,
    String operationId
) {}

final class Neo4jAssignmentAdapter {
    private final Driver driver;
    private final String database;

    Neo4jAssignmentAdapter(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    AssignmentResult reassign(
            String tenantId, String orderId, String courierId,
            long expectedVersion, String operationId) {

        if (expectedVersion < 0 || expectedVersion == Long.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid version");
        }
        if (operationId == null || operationId.isBlank()) {
            throw new IllegalArgumentException("Operation ID required");
        }
        String assignmentId = UUID.randomUUID().toString();
        long wantedVersion = expectedVersion + 1L;

        Map<String, Object> args = Map.of(
            "tenantId", tenantId,
            "orderId", orderId,
            "courierId", courierId,
            "wantedVersion", wantedVersion,
            "assignmentId", assignmentId,
            "operationId", operationId
        );

        try (Session session =
                 driver.session(SessionConfig.forDatabase(database))) {
            return session.executeWrite(tx -> {
                Result locked = tx.run("""
                    MATCH (o:Order {
                      tenantId: $tenantId, orderId: $orderId
                    })
                    SET o.version = o.version + 1
                    RETURN o.version AS version
                    """, args);

                if (!locked.hasNext()) {
                    throw new IllegalArgumentException("ORDER_NOT_FOUND");
                }
                long afterLock = locked.single().get("version").asLong();
                if (afterLock != wantedVersion) {
                    // Transaction MUST roll back the version bump.
                    throw new IllegalStateException("VERSION_CONFLICT");
                }

                Result changed = tx.run("""
                    MATCH (o:Order {
                      tenantId: $tenantId, orderId: $orderId
                    })
                    MATCH (c:Courier {
                      tenantId: $tenantId, courierId: $courierId
                    })
                    OPTIONAL MATCH (o)-[old:ASSIGNED_TO]->()
                    WITH o, c, collect(old) AS oldEdges
                    FOREACH (edge IN oldEdges | DELETE edge)
                    CREATE (o)-[:ASSIGNED_TO {
                      assignmentId: $assignmentId,
                      operationId: $operationId,
                      assignedAt: datetime()
                    }]->(c)
                    CREATE (d:AssignmentDecision {
                      tenantId: $tenantId,
                      operationId: $operationId,
                      orderId: $orderId,
                      courierId: $courierId,
                      assignmentId: $assignmentId,
                      version: o.version,
                      outcome: 'APPLIED'
                    })
                    RETURN o.orderId AS orderId,
                           c.courierId AS courierId,
                           o.version AS version,
                           size(oldEdges) AS oldCount
                    """, args);

                if (!changed.hasNext()) {
                    // Both version increment and any other edits
                    // must roll back when Courier is missing.
                    throw new IllegalArgumentException("COURIER_NOT_FOUND");
                }
                Record row = changed.single();
                return new AssignmentResult(
                    row.get("orderId").asString(),
                    row.get("courierId").asString(),
                    row.get("version").asLong(),
                    row.get("oldCount").asInt(),
                    operationId
                );
            });
        }
    }
}
~~~

**Conditions for this example to hold:**

- Constraints from Section 2 exist beforehand, and `version` is always a valid integer. If `version` is null, adding 1 yields null/mapping errors; enforce via migrations/validation rather than defaulting null to 0.
- All writers sharing the Courier-assignment invariant use the **Order serialization point** and version check; an outside writer running raw `CREATE` still breaks I2.
- Both `tx.run` calls execute inside **the same transaction**. Exceptions after the version bump or when Courier is missing roll back the entire transaction.
- `assignmentId` is created **before the callback**: driver retries for transient errors do not generate fresh IDs per attempt. Caller-supplied `operationId` must stay fixed across retries of **the same intent**.
- This code **does not yet turn duplicate operation ID retries into success**. It records the decision ledger for reconciliation, yet if the first transaction committed and its response dropped, a resent request hits `VERSION_CONFLICT`. Callers must **query the ledger** as in Section 9.
- When two writers contend on the same Order, deadlocks/transient write errors can occur; managed transactions retry per policy, yet never retry infinitely or swallow business `VERSION_CONFLICT`.

### 8.1. Proof Why Two Requests with the Same expectedVersion Cannot Both Win

Assume `version=0`:

~~~text
T1: SET version = version + 1 -> 1; holds lock
T2: waits for Order lock

T1: sees 1 == expected(0)+1
    DELETE old, CREATE new, CREATE decision, COMMIT
T2: acquires lock, SET version = version + 1 -> 2
    sees 2 != expected(0)+1
    THROWS -> ROLLBACK T2

Outcome: Order.version=1, exactly 1 ASSIGNED_TO from T1.
~~~

If T1 rolled back prior to commit, T2 could win; the guarantee is that **no two transactions succeed with the same expectedVersion** under the tested failure model, not which specific request wins.

### 8.2. Why Not Catch Conflict Inside the Callback and Return?

Wrong:

~~~java
return session.executeWrite(tx -> {
    long value = tx.run(lockAndIncrementCypher, params)
        .single().get("version").asLong();
    if (value != expectedVersion + 1L) {
        return "CONFLICT";  // WRONG: callback returns -> may COMMIT bump.
    }
    return "APPLIED";
});
~~~

Once `version` was incremented, returning normally commits the incremented version even though no Courier was assigned. **Throw an exception** to roll back, or use an atomic conditional statement that performs zero mutations on mismatch and is proven under your locking protocol.

### 8.3. Does Not Imply Serializable Across All Resources

Serializing on Order guards writers **acquiring that Order's lock**. It does not guard separate invariants such as "a Courier may hold at most 10 Orders" when different Orders assign to the same Courier concurrently. Enforcing Courier quotas requires locking **a Courier counter/lock**, establishing deterministic lock ordering to avoid deadlocks, or redesigning decision ownership.

## 9. Idempotency Ledger: Distinguishing Duplicate Requests from Version Conflicts

In Section 8, every successful assignment writes:

~~~text
(AssignmentDecision {
  tenantId: 'shop-a',
  operationId: 'op-123',
  orderId: 'O-101',
  courierId: 'rider-2',
  assignmentId: '...',
  version: 1,
  outcome: 'APPLIED'
})
~~~

A unique constraint on `(tenantId, operationId)` blocks saving two decisions with the same key. Still, **one unique ID is not enough**: verify the recorded decision matches **the same order, courier, operation type, and critical payload fields**. If the same ID is reused for a different payload, reject with conflict.

### 9.1. Looking Up a Decision by Operation ID

~~~cypher
MATCH (d:AssignmentDecision {
  tenantId: $tenantId, operationId: $operationId
})
RETURN d.orderId AS orderId,
       d.courierId AS courierId,
       d.assignmentId AS assignmentId,
       d.version AS version,
       d.outcome AS outcome;
~~~

A service can execute:

1. **Pre-check** the decision by operation ID at request start. If found, verify payload matches and return the **recorded decision** without creating new edges.
2. If absent, run the assignment transaction creating the decision **in the same commit**.
3. If the transaction fails with `VERSION_CONFLICT` or a unique-constraint violation, **re-read the decision ID**: if present and payload matches, it was a post-commit retry or concurrent duplicate ID—return the stored decision. If absent, preserve the business conflict.
4. If the commit response was lost / connection dropped, return **Indeterminate** (or pending + lookup endpoint) instead of claiming rollback. Reconciliation reads must use causal consistency/read freshness appropriate to the topology.

### 9.2. Guarding Against TOCTOU and Reused Operation IDs Across Orders

The initial pre-check is not a lock. Two concurrent requests with the same op ID can both read "not found" and race to create the decision. Unique constraints + transactions enforce uniqueness; the losing writer **re-reads the decision** to tell a valid duplicate retry from misused operation IDs.

If an op ID collides across two different Orders in the same tenant, the unique constraint fails one transaction, rolling back its edits. Never catch constraint errors and return success blindly without comparing payloads.

### 9.3. An Old Decision Does Not Mean the Current Assignment Is Still the Same

Suppose:

~~~text
op-A: assign O-101 -> rider-2, version 1, APPLIED
op-B: assign O-101 -> rider-3, version 2, APPLIED
Retry op-A:
  ledger for op-A still records APPLIED v1,
  yet current active link is rider-3.
~~~

"Command `op-A` succeeded earlier" is **historical decision state**, not "the current Courier is rider-2." Never use old dedup results to overwrite the link back to rider-2. If the API also returns current state, read **both the decision and current Order state** with clear version numbers.

### 9.4. Never Promise Exactly-Once Across All Failure Domains

Neo4j transactions plus a unique decision ledger support **idempotent recovery within a durable graph**, yet you must still evaluate durability/replicas/backups, driver commit ambiguity, cluster routing, and external side effects outside Neo4j. Ledgers do not survive total unbacked DB loss, nor roll back notifications/payments sent to external systems.

For strict workflows, define RPO/RTO and test post-commit response loss; clarify which store is authoritative for each decision. **At-least-once delivery + idempotent processing** is a practical recovery strategy, not a claim of physical system-wide exactly-once execution.

## 10. Designing Integration Tests Against a Real Neo4j Server

Mocking Java `Driver`/`TransactionContext` checks Cypher selection and status mapping, yet **cannot prove** Neo4j executes `MERGE`, `DELETE`, node locks, and rollbacks as intended. Test against a compatible Neo4j server, such as a dedicated Neo4j test container or isolated staging database.

A solid test fixture needs:

- Neo4j version/edition and driver version **pinned** to match your target environment—never floating `"latest"` images.
- Dedicated test-only database with unique constraints applied and verified.
- Unique per-test `tenantId`/`orderId`/`operationId` values so tests stay order-independent.
- Seeded records created and cleaned strictly within test scope—never `DETACH DELETE` across a shared database.
- Assertions checking **actual nodes, relationships, version properties, and decision ledgers**, not just API responses.
- Timeouts on futures/threads to catch deadlocks or hangs while preserving stack traces on failure.
- Broken-data tests: intentionally seeded duplicate `ASSIGNED_TO` edges, Orders missing `version`, cross-tenant edges, and conflicts.

### 10.1. Test Layers

| Layer | What It Verifies | Limitations |
| --- | --- | --- |
| **Domain unit tests** | Validation, authorization checks, state machines, error mapping | Does not prove Cypher locking/transactions |
| **Single-node Neo4j integration test** | Cypher syntax, constraints, edge creation/deletion, rollbacks, optimistic concurrency | Does not simulate cluster failover |
| **Concurrent integration test** | Two or more writers contending on one Order; final version/edge count | Requires race coordination and postcondition checks |
| **Fault-injection test** | Lost ACKs, client restarts, transaction rollbacks, deadlocks, transient errors | Must trigger faults at exact windows to be meaningful |
| **Cluster/topology test** | Leader switches, routing/bookmarks, retries, durable outcomes | A single container cannot substitute |
| **Load test** | p95/p99, lock waits, hot Orders, query plans, connection pools | Does not prove correctness without invariant checks |

All tests in this lesson are **implementation patterns**, not a pre-executed test suite. Content authoring runs at STEP 4; academic validation and execution against live environments belong to subsequent verification steps.

### 10.2. Conditions to Assert After Every Operation

A successful `reassign` should be verified via:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
OPTIONAL MATCH (o)-[r:ASSIGNED_TO]->(c:Courier)
RETURN o.orderId AS orderId,
       o.version AS version,
       count(r) AS assignmentCount,
       collect(c.courierId) AS courierIds;
~~~

Example after first reassignment to rider-2:

~~~text
orderId         O-101
version         1
assignmentCount 1
courierIds      ["rider-2"]
~~~

Asserting only REST `200 OK` misses two lingering `ASSIGNED_TO` edges or a double version bump. Asserting only `count(r)=1` misses assigning the wrong Courier. Asserting only version misses keeping both old and new links.

### 10.3. Testing No-Op Deletions and Node Survival

Assertions when deleting an assignment:

~~~text
Before: Order O-101 -> rider-1
DELETE relationship for exact endpoint pair
After:
  Order O-101 still exists
  Courier rider-1 still exists
  ASSIGNED_TO from Order to rider-1 = 0
  Other PLACED/HISTORY relationships remain untouched
~~~

Repeating the delete on the now-absent edge:

~~~text
deletedEdges = 0
Order still exists
Does not throw merely because the relationship is gone
~~~

This tests **state-idempotent deletion** when the API defines no-op. If the contract requires "delete only if `expectedVersion` matches," tests must go through the locked/versioned delete path rather than the simple `unlinkCourier` example in Section 5.

## 11. JUnit: Two Concurrent Requests Mutating the Same Order—Only One Commits

Controlled race test using `CountDownLatch`. Assume the fixture seeded **Order O-race-1 with version=0**, two distinct Couriers, and a `Neo4jAssignmentAdapter` connected to the test database. Each worker opens **its own Session** inside the adapter.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

class AssignmentConcurrencyTest {
    private Neo4jAssignmentAdapter adapter; // Initialized in test fixture.

    @Test
    void onlyOneWriterWithSameExpectedVersionCanCommit()
            throws Exception {
        String tenant = "shop-a";
        String orderId = "O-race-1";
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            Future<Boolean> a = pool.submit(() -> {
                start.await();
                try {
                    adapter.reassign(
                        tenant, orderId, "rider-1", 0L,
                        "op-" + UUID.randomUUID());
                    return true;
                } catch (IllegalStateException conflict) {
                    if ("VERSION_CONFLICT".equals(conflict.getMessage())) {
                        return false;
                    }
                    throw conflict;
                }
            });

            Future<Boolean> b = pool.submit(() -> {
                start.await();
                try {
                    adapter.reassign(
                        tenant, orderId, "rider-2", 0L,
                        "op-" + UUID.randomUUID());
                    return true;
                } catch (IllegalStateException conflict) {
                    if ("VERSION_CONFLICT".equals(conflict.getMessage())) {
                        return false;
                    }
                    throw conflict;
                }
            });

            start.countDown();
            int winners = (a.get(10, TimeUnit.SECONDS) ? 1 : 0)
                        + (b.get(10, TimeUnit.SECONDS) ? 1 : 0);
            assertEquals(1, winners);
        } finally {
            pool.shutdownNow();
        }

        // Must also query real Neo4j to assert:
        // Order.version == 1
        // exactly one outgoing ASSIGNED_TO
        // target is rider-1 or rider-2 (matching the winner)
        // exactly one AssignmentDecision for this race.
    }
}
~~~

Setup for `Neo4jAssignmentAdapter`/`Driver`/fixture must be wired by the test harness beforehand. JUnit will not inject unconfigured fields automatically. `CountDownLatch` launches both tasks close together, though it **cannot guarantee 100% overlap inside the critical section**; to force exact interleavings, add barriers/instrumentation at targeted points or run repeated stress rounds with fresh seeds.

### 11.1. Never Conclude Correctness Solely from Winning Future Count

Add an independent database verification step, e.g.:

~~~java
record GraphState(long version, long links, String courierId) {}

GraphState loadGraphState(
        org.neo4j.driver.Driver driver,
        String tenantId, String orderId) {
    try (var session = driver.session(
            org.neo4j.driver.SessionConfig.forDatabase("neo4j"))) {
        return session.executeRead(tx -> {
            var result = tx.run("""
                MATCH (o:Order {
                  tenantId: $tenantId, orderId: $orderId
                })
                OPTIONAL MATCH (o)-[r:ASSIGNED_TO]->(c)
                RETURN o.version AS version,
                       count(r) AS links,
                       collect(c.courierId) AS courierIds
                """, java.util.Map.of(
                    "tenantId", tenantId, "orderId", orderId));
            var row = result.single();
            long count = row.get("links").asLong();
            var ids = row.get("courierIds")
                .asList(value -> value.asString());
            if (count == 1 && ids.size() != 1) {
                throw new IllegalStateException(
                    "Assignment target has no Courier business ID");
            }
            return new GraphState(
                row.get("version").asLong(),
                count,
                count == 1 ? ids.get(0) : null);
        });
    }
}
~~~

Post-race assertions:

~~~java
GraphState state = loadGraphState(driver, "shop-a", "O-race-1");
assertEquals(1L, state.version());
assertEquals(1L, state.links());
assertTrue(
    "rider-1".equals(state.courierId()) ||
    "rider-2".equals(state.courierId()));
~~~

When running multiple rounds/futures, seed a fresh `orderId` each time and reuse the fixture's Driver. Never leave an Order at version 1 for the next run expecting `expectedVersion=0` to win.

### 11.2. Tests Must Not Mask Conflicts with Unbounded Retries

When two writers submit version 0, a `VERSION_CONFLICT` is a **valid, expected outcome** of optimistic concurrency. Never blindly retry the loser with version 1 when business rules may forbid overwriting the winner's decision.

Only retry after the service **re-reads state and confirms business rules** still allow it. If a dispatcher already assigned the Order to rider-1, the rider-2 request should surface the conflict rather than silently overwriting it.

## 12. Testing Races Between Edge Deletion and Reassignment

Another frequently overlooked race:

~~~text
Initial Order: ASSIGNED_TO -> rider-1, version=4

Request A: unassign expectedVersion=4
Request B: reassign rider-2 expectedVersion=4
~~~

If `unassign` runs an unguarded `MATCH ... DELETE r` while `reassign` locks Order, you can see:

- A deletes the link B just created, depending on MATCH/DELETE timing.
- A deletes the old edge and reports success right before B creates the new edge.
- Version reflects B while A altered the graph without bumping version.
- Unassignment leaves no decision ledger entry, so retries may later delete the wrong new link.

**You cannot protect I4 by locking only one of the two write paths.** Both `unassign` and `reassign` must share the same locking/versioning protocol on Order.

### 12.1. Conditional Unassign Flow

~~~text
BEGIN Neo4j write transaction
  MATCH Order by tenant and ID
  SET Order.version = Order.version + 1  // serialize writers
  ASSERT newVersion == expectedVersion + 1
  MATCH Order
  OPTIONAL MATCH Order-[r:ASSIGNED_TO]->()
  DELETE all active r for unassignment in same transaction
  CREATE AssignmentDecision(
      operationId, action="UNASSIGN", version, orderId)
COMMIT
~~~

If another request already changed the link, version mismatch => **throw and roll back**, preserving the competing request's edge. If no active edge existed, choose one of two explicit contracts:

- **No-op:** return AlreadyUnassigned, roll back the version bump, and record no mutation decision.
- **Record unassign decision:** still commit the version bump and UNASSIGN decision if "confirming unassignment" is an audited command.

These two options differ semantically. If `UNASSIGN` is a critical audited action, the second fits; if the API merely ensures no edge exists, the first avoids needless version bumps. Write tests matching your chosen contract.

### 12.2. Testing Both Operations with the Same expectedVersion

1. Seed Order version 4 linked to rider-1.
2. Use a latch to launch `unassign(version=4)` and `reassign(rider-2, version=4)` concurrently.
3. Assert **exactly one** mutation committed per the CAS protocol.
4. If unassign won: version 5, link count 0.
5. If reassign won: version 5, link count 1 to rider-2.
6. Loser: `VERSION_CONFLICT`; no separate decision, edge change, or version bump left behind.

If both responses return success and final state happens to have one edge, **the test still fails**: the rule is that only one writer with `expectedVersion=4` succeeds, not merely inspecting final edge count.

### 12.3. Never Use Response Order to Decide Who Won

Request A may commit in Neo4j first yet return its HTTP response after Request B due to scheduling/network jitter. Rely strictly on **committed version/decision IDs** and transaction outcomes, never application log timestamps or HTTP arrival order.

### 12.4. Never Read-Then-Delete Without Concurrency Checks

~~~java
// Insufficient for "delete only if Courier is still rider-1":
String previous = readCourier(orderId);
unlinkCourier(orderId, previous);
~~~

This spans two transactions with a time-of-check-to-time-of-use (TOCTOU) gap. Even inside one `executeWrite`, without a serialization point and write-time condition, you must still verify isolation and interleavings. Use a **unified version/lock protocol** or a thoroughly tested atomic conditional write.

## 13. Testing Rollback When a Step After DELETE Fails

Neo4j transactions ensure a group of mutations **within Neo4j** never commits halfway. Test this explicitly instead of taking docs on faith.

### 13.1. Rollback Because Courier Does Not Exist

In the Section 8 adapter:

~~~text
Order O-101: version=0, ASSIGNED_TO -> rider-1
reassign(O-101, courierId="missing-rider", expectedVersion=0)

1. Lock/version query bumps version to 1 inside transaction.
2. MATCH missing Courier yields zero rows.
3. Adapter throws "COURIER_NOT_FOUND".
4. Transaction rolls back.

Afterward:
  Order.version remains 0.
  Old edge -> rider-1 remains intact.
  No AssignmentDecision exists for this operation.
~~~

The test must query Neo4j **after the callback fails with an exception** and assert all three postconditions above. Asserting only the exception can miss code accidentally running two separate transactions and leaving a dangling version bump.

### 13.2. Rollback After Deleting Old / Creating New Link

In a test environment, deliberately throw an exception after sending mutations in the same transaction:

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

void simulateRollback(Driver driver, String tenant, String orderId) {
    try (Session session =
             driver.session(SessionConfig.forDatabase("neo4j"))) {
        session.executeWrite(tx -> {
            tx.run("""
                MATCH (o:Order {
                  tenantId: $tenant, orderId: $orderId
                })-[r:ASSIGNED_TO]->()
                DELETE r
                """, java.util.Map.of(
                    "tenant", tenant, "orderId", orderId)
            ).consume();

            // Intentional fault: callback must not commit.
            throw new IllegalStateException("TEST_ROLLBACK");
        });
    }
}
~~~

After the exception, the prior relationship must **still exist**. `Result.consume()` confirms the server executed the statement inside the transaction, not that the transaction committed. Add a second test **creating a new edge then throwing**, verifying no edge exists after rollback.

### 13.3. Cypher and Constraint Failures Must Also Be Tested

Failure modes:

- `AssignmentDecision` unique constraint violation when two requests share an operation ID.
- Wrong property type on `version` or `courierId`.
- Insufficient database/label/relationship permissions.
- Schema constraint drift across deployment versions.

Failures before commit roll back per driver/server semantics. By contrast, a **network timeout after commit already happened** differs from an error guaranteed to roll back: reconcile by querying the decision for `operationId`.

### 13.4. Testing the Missing-Order Path

When `MATCH Order` returns no row, the lock query runs nothing, the adapter reports `ORDER_NOT_FOUND`, and **zero mutations happen**. Never switch to `OPTIONAL MATCH` creating a blank node just to avoid exceptions, and never let `MERGE` auto-create a missing Order when the use case updates an existing Order.

## 14. Uniqueness Constraints and Detecting Duplicate Edges

A graph can hold two relationships of the same type between one pair of nodes. Broken fixture example:

~~~cypher
MATCH (o:Order {
  tenantId: 'shop-a', orderId: 'O-101'
})
MATCH (c:Courier {
  tenantId: 'shop-a', courierId: 'rider-1'
})
CREATE (o)-[:ASSIGNED_TO {assignmentId: 'dup-A'}]->(c),
       (o)-[:ASSIGNED_TO {assignmentId: 'dup-B'}]->(c);
~~~

Then detect violations:

~~~cypher
MATCH (o:Order {tenantId: $tenantId})
OPTIONAL MATCH (o)-[r:ASSIGNED_TO]->()
WITH o, count(r) AS assignedCount
WHERE assignedCount > 1
RETURN o.orderId AS violatedOrder,
       assignedCount
ORDER BY assignedCount DESC;
~~~

Any Order with `assignedCount > 1` violates I2. To run audit checks safely without impacting production, execute under read-only roles scoped to appropriate tenants/tests; on large graphs, bound query resources and inspect scan plans.

### 14.1. MERGE Does Not Enforce at Most One Edge Across Arbitrary Couriers

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
MATCH (c:Courier {
  tenantId: $tenantId, courierId: $courierId
})
MERGE (o)-[:ASSIGNED_TO]->(c);
~~~

If `ASSIGNED_TO -> rider-1` already exists and a request passes `rider-2`, `MERGE` ensures an edge **to `rider-2`** exists without removing `rider-1`. Even without duplicate edges to the same Courier, the invariant "at most one link per Order" is violated.

### 14.2. Which Constraints Help, and Which Do Not?

| Constraint / Check | What It Enforces | What It Does Not Solve |
| --- | --- | --- |
| Unique `Order(tenantId,orderId)` | Prevents two Orders with the same identity tuple | Does not bound outgoing relationship count |
| Unique `Courier(tenantId,courierId)` | Prevents two Couriers sharing identity | Does not prevent one Order linking to two Couriers |
| Unique `AssignmentDecision(tenantId,operationId)` | One decision node per operation ID | Does not verify identical payloads or external retries |
| Relationship property uniqueness (if supported by edition/version) | Protects an edge identity property | Does not lock all outgoing edges by Order endpoint |
| Version/lock protocol on Order | Serializes compliant writers | Non-compliant writers or cross-store failover issues |
| Integration concurrency tests | Exposes races and checks postconditions on test topology | Not formal proof for untested faults |

Maintaining **one active link** requires enforcing I2 across every write path: assign, reassign, unassign, bulk migrations, admin tools, and event consumers. Fixing only one REST controller is insufficient.

### 14.3. Duplicate Edges May Be Historical Data, Not Only Race Bugs

If the system needs to track every Courier ever assigned to an Order, use `(:AssignmentEvent)` or a distinct `ASSIGNED_HISTORY` relationship type with `operationId`/timestamps. Never store every historical assignment as `ASSIGNED_TO` and rely on `LIMIT 1` on reads. `LIMIT 1` cannot identify **who is currently assigned** without temporal/version rules and masks data integrity violations.

## 15. Tenant Safety and Deletion Scope Boundaries

When linking endpoints, verify both belong to the authorized tenant:

~~~cypher
MATCH (o:Order {
  tenantId: $authorizedTenantId, orderId: $orderId
})
MATCH (c:Courier {
  tenantId: $authorizedTenantId, courierId: $courierId
})
CREATE (o)-[:ASSIGNED_TO]->(c);
~~~

`$authorizedTenantId` must come from a **verified authentication context**, never an unchecked client-supplied tenant ID. Parameter binding prevents value injection; it never replaces authorization.

### 15.1. Cross-Tenant Links May Already Exist in Legacy Data

An anomalous fixture:

~~~text
Order O-101 tenant=shop-a
    --ASSIGNED_TO-->
Courier rider-x tenant=shop-b
~~~

If an API filters only Order by `shop-a` and traverses all `ASSIGNED_TO` edges, clients could view a Courier from another tenant. On read paths:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
OPTIONAL MATCH (o)-[:ASSIGNED_TO]->(c:Courier)
WHERE c.tenantId = o.tenantId
RETURN o.orderId AS orderId,
       c.courierId AS courierId;
~~~

Binding `WHERE` to `OPTIONAL MATCH` keeps the root Order while **suppressing cross-tenant targets**. However, it silently **hides** invalid cross-tenant links from the API; run separate integrity audits to detect and remediate bad edges rather than assuming all links are clean.

### 15.2. Delete the Exact Edge, Never All Courier Relationships

Wrong:

~~~cypher
MATCH (c:Courier {courierId: $courierId})-[r]-()
DELETE r;
~~~

This wipes **every relationship** attached to that Courier, not just the authorized Order assignment. Replace with a pattern anchored on the **tenant-scoped Order + ID**, exact edge type, and exact direction:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})-[r:ASSIGNED_TO]->(c:Courier {
  tenantId: $tenantId, courierId: $courierId
})
DELETE r;
~~~

Other business edges like `(Courier)-[:COVERS]->(Area)` or `(Customer)-[:PLACED]->(Order)` must remain completely untouched. Assert this in integration tests.

### 15.3. Never Return False 404 on Connectivity Failures

When a query completes cleanly and finds no Order in the authorized tenant, returning NotFound matches the API contract. When a query times out, Neo4j is unreachable, or driver mapping fails, **never turn it into NotFound** just to avoid throwing exceptions. When Neo4j is a projection from MongoDB, a missing link can also reflect **replication/projection lag**, not a business unassignment.

## 16. Retries, Timeouts, Deadlocks, and Indeterminate Commit Outcomes

The Neo4j Java Driver supports managed transaction callbacks. Under `session.executeWrite(tx -> ...)`, the driver can **re-invoke the callback** on eligible transient errors per policy. This helps survive routing/cluster blips, yet means **the callback is a replayable unit**.

### 16.1. Three Outcome Categories to Separate

| Category | Examples | Handling |
| --- | --- | --- |
| **Business conflict** | Stale `expectedVersion`, Courier ineligible | Never retry blindly; reload state and apply business rules |
| **Definite pre-commit / rollback error** | Java validation fails, Cypher error inside tx, code explicitly throws | Classify and verify no unintended mutations persisted |
| **Infrastructure / commit ambiguity** | Connection lost, timeout, leader failover after sending commit | Cannot assume commit or rollback; reconcile via `operationId` / decision ledger |

When the driver throws an exception, never infer from **the missing ACK** that Neo4j rolled back. A transaction committed on the server whose response dropped in transit is a normal distributed-system reality.

### 16.2. External Side Effects Must Never Run Inside Callbacks

Avoid:

~~~java
session.executeWrite(tx -> {
    tx.run(createAssignmentCypher, params).consume();
    emailSender.sendAssignmentEmail(orderId); // WRONG
    return true;
});
~~~

If the callback retries, emails go out **multiple times**. If the final attempt rolls back, sent emails cannot be undone. To notify after decisions:

1. Record a **decision/event** in the same authoritative transaction when supported by the model.
2. Have a publisher/consumer process events carrying stable `operationId`.
3. Deliver notifications using idempotency/unique delivery keys.
4. Track delivery state and reconcile failures rather than sending inside transaction callbacks.

Not all email providers guarantee exactly-once delivery; accept at-least-once where needed and design UX deduplication per contract.

### 16.3. Handling Timeouts After `executeWrite`

Workflow:

~~~text
Java sends operationId=op-123
        |
        v
Neo4j runs inside managed transaction
        |
        +--> ACK succeeds -> return APPLIED(version)
        |
        +--> Conflict -> read back decision, classify
        |
        +--> Network timeout / Unknown outcome
                |
                v
            LOOKUP AssignmentDecision(op-123)
                |
                +--> Found + matching payload -> previously APPLIED
                +--> Found + differing payload -> OPERATION_ID_REUSED
                +--> Not yet visible -> INDETERMINATE until enough
                                     evidence confirms no commit
~~~

Not seeing the ledger immediately after a network failure **is not automatic proof of failure** if reading a lagging replica or during a leader election. Query with **appropriate causal/read freshness** or wait/reconcile within a bounded deadline. Never swap operation IDs and re-submit mutations while the outcome is unknown.

### 16.4. Deadlocks and Lock Contention

When transactions mutate multiple Orders/Couriers, two writers acquiring locks in opposite orders can deadlock or wait long:

~~~text
T1: lock Order A -> wait for Order B
T2: lock Order B -> wait for Order A
~~~

Neo4j detects and aborts one transaction under lock conflicts/deadlocks. The driver may surface a transient error, yet applications still need bounded retries, timeouts, and metrics. When updating multiple nodes together, enforce **consistent lock acquisition order by business key**, keep transactions short, and avoid external I/O inside transactions.

`executeWrite` does not promise a callback runs **only once**. Any external counter or mutable Java state inside the callback breaks replay safety.

### 16.5. Never Confuse Read Timeouts with NotFound

~~~java
// Anti-pattern:
try {
    return findAssignment(orderId);
} catch (Exception ignored) {
    return Optional.empty();
}
~~~

A timeout means **no confirmed read result**, not that the Order/edge is missing. Return an infrastructure error or fall back to an authoritative source per policy—never fabricate a 404.

## 17. Causal Consistency, Bookmarks, and Reading State After Writes

In a Neo4j cluster, writes hit one node while reads may route to another. When **read-your-writes** is required across sessions/transactions, use driver routing, bookmarks, and causal consistency rather than running `executeRead` in an isolated session and assuming every follower already has the commit.

### 17.1. Post-Commit Read Scenario

~~~text
Session A: executeWrite -> commit Order version=8
Session B: executeRead via another node
           may need to wait/ensure reading after a matching bookmark
           to observe version=8 per causal contract
~~~

The driver supports **bookmarks** to carry commit checkpoints across sessions when causal chains are needed. Bookmark managers, session configs, and routing differ across Java Driver versions; consult the current manual and test on your target topology. Never treat bookmarks as a switch that makes MongoDB, Redis, or Cassandra see Neo4j transactions automatically.

### 17.2. Testing Read-After-Write Beyond PING

Verification flow:

1. Call `reassign`, receive `AssignmentResult(version=8)`.
2. Capture bookmarks/causal context per application contract.
3. Open a fresh read session with that causal context and look up the Order by business key.
4. Assert version 8, target Courier, and exactly one `ASSIGNED_TO` edge.
5. Repeat under routing/follower lag and load, not only single-node labs.

If Neo4j is a **projection from MongoDB**, also track whether MongoDB events have reached the graph. Neo4j causal reads **do not** replace outbox delivery or consumer progress across external stores.

### 17.3. Session and Result Lifecycles

In the driver, `Result` may stream lazily. Never write:

~~~java
org.neo4j.driver.Result result;
try (Session session =
         driver.session(SessionConfig.forDatabase("neo4j"))) {
    result = session.run(readCypher, params);
}
return result.list(); // WRONG: session already closed before consuming Result.
~~~

Instead, **consume/map inside the callback or while the Session is open**:

~~~java
try (Session session =
         driver.session(SessionConfig.forDatabase("neo4j"))) {
    return session.executeRead(tx ->
        tx.run(readCypher, params).list(record ->
            record.get("orderId").asString()));
}
~~~

`list` suits **small, bounded** result sets. For millions of edges, use bounded cursor pagination with explicit lifecycles rather than materializing everything in the JVM and slicing afterward.

## 18. Measuring Performance: Query Plans, Hot Nodes, and Edge-Replacement Cost

An Order receiving many concurrent writes becomes a **lock-contention hotspot** when every decision increments `o.version` on that same node. This is an intentional trade-off to serialize per invariant, yet it impacts latency and throughput.

### 18.1. Running PROFILE on the Read Query First

~~~cypher
PROFILE
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
OPTIONAL MATCH (o)-[r:ASSIGNED_TO]->(c:Courier)
RETURN o.version AS version,
       count(r) AS currentAssignments,
       collect(c.courierId) AS couriers;
~~~

Inspect operators such as `NodeIndexSeek` (when backed by proper indexes/constraints), `Expand`/`OptionalExpand`, `Rows`, `DB Hits`, and memory/sorts. Never scan the whole graph for requests providing exact `tenantId` and `orderId`. A compound uniqueness constraint accelerates root lookup, yet **does not** magically make expanding millions of edges free.

**Note:** `PROFILE` **executes the query**. It is safe only on read queries like this example; never run `PROFILE DELETE ...` or `PROFILE CREATE ...` in production thinking it is a dry run. `EXPLAIN` shows the plan without executing mutations, though without runtime row counts.

### 18.2. Hot Orders and Lock Wait Metrics

Concurrent `reassign` calls on one Order contend for write locks. Track:

| Suggested Metric | Signal |
| --- | --- |
| `reassign` p50/p95/p99 latency | Rises due to lock waits, network, or bad query plans |
| `version_conflicts_total` | High rate of requests carrying stale `expectedVersion` |
| `transaction_retries_total` / transient errors | Contention, deadlocks, topology changes |
| `indeterminate_writes_total` | Need for commit reconciliation |
| `assignment_decision_lookup_total` | Retry/idempotency hit rate |
| `duplicate_edges_found_total` | Out-of-protocol writers or broken migrations |
| DB hits, allocated memory, page cache | Query plan and traversal cost |
| Driver pool in-use / acquisition latency | Requests queueing due to pool exhaustion |
| Server lock waits / deadlock indicators | Hot nodes or inconsistent lock ordering |
| Outbox/projection lag | Neo4j relationships lagging behind authoritative source |

These are **illustrative application metric names**, not necessarily built-in official exporter names. Never put `orderId` or `operationId` in metric labels to avoid unbounded cardinality and data leaks; use operation type, tenant tier, or coarse buckets.

### 18.3. Never Optimize Concurrency by Removing Locks

When many requests contend on an Order, dropping the version increment cuts latency at the cost of **breaking I2/I4**. Better improvements:

- Eliminate redundant reassignments by validating state in the service before opening write transactions.
- Queue/coalesce updates by **business order key** with deduplication if SLOs permit.
- Lock only the target Order rather than unrelated nodes, keeping transactions short.
- Avoid unnecessary expansions; use exact relationship types and indexed anchors.
- For Courier quota rules, anchor locks/decisions at one authoritative point instead of inventing asymmetric ad-hoc locks.
- Measure before and after, and **always rerun concurrency tests** so throughput never trades away correctness.

### 18.4. Large Graphs Require Edge-Count Guards

Normally an Order has 0–1 `ASSIGNED_TO` edges; if a corrupted Order has 100,000 such edges, `collect(old)` followed by `FOREACH DELETE` consumes unexpectedly high resources. Catch abnormal counts via integrity metrics rather than letting APIs process unbounded edges silently. Cap/reject mutations and trigger remediation workflows when edge counts exceed reasonable thresholds.

## 19. Comprehensive Test Matrix: Observable Outcomes

When evaluating an edge-mutation implementation, every test specifies: **input fixture, operation and outcome, final graph state, and simulated faults**. Never assert exceptions or HTTP status codes alone.

| # | Test Case | Essential Expectation |
| ---: | --- | --- |
| 1 | Assign unassigned Order | Creates one `ASSIGNED_TO` to valid Courier, version increments by 1 |
| 2 | Assign with missing Order/Courier | Creates no nodes, rolls back version/decision, classifies NotFound |
| 3 | Reassign from rider-1 to rider-2 | Exactly one edge to rider-2 remains, old edge gone, both nodes intact |
| 4 | Unassign linked Order | Deletes only target edge, preserving Order, Courier, and unrelated edges |
| 5 | Unassign a second time | No-op or explicit outcome per contract, never an infrastructure error |
| 6 | Two writers with same `expectedVersion` | Exactly one commits; loser gets conflict; version/edges/ledger match |
| 7 | Competing unassign and reassign | Exactly one outcome accepted per CAS, no lost updates |
| 8 | Different Orders assigned to one Courier | Both succeed if allowed; if Courier quota exists, enforce dedicated quota protocol |
| 9 | Duplicate edges to same Courier | Integrity query detects it; never hide behind `LIMIT 1` |
| 10 | Duplicate edges to two Couriers | Reassign cleans scope per policy, flags remediation / I2 violation |
| 11 | Cross-tenant Courier | Never creates/exposes cross-tenant links; leaks nothing |
| 12 | Missing `version` property | Caught as data-integrity error rather than silently committing broken mutation |
| 13 | Duplicate operation ID + matching payload | Returns stored decision after reconciliation without new edges |
| 14 | Duplicate operation ID + differing payload | Rejects operation ID reuse; existing graph untouched |
| 15 | Exception after DELETE inside same tx | Rolls back, restoring old edge and version |
| 16 | Constraint violation after CREATE edge | Rolls back edge and version; no broken decision persisted |
| 17 | Timeout before request leaves client | Safe to retry knowing no side effect occurred; keep stable operation ID |
| 18 | ACK blocked **after commit** | Never assumes rollback; queries ledger, avoids repeating side effects |
| 19 | Driver managed transaction retry | Callback emits no emails/payments or non-replay-safe Java state mutations |
| 20 | Neo4j leader failover mid-transaction | Classifies transient/ambiguous errors, reconciles, verifies cluster RPO/RTO |
| 21 | Read-after-write across sessions | Bookmarks/causal policy honored without violating stale-read contract |
| 22 | Delete edge alongside other edges | `PLACED`/`COVERS`/history edges and nodes remain intact |
| 23 | 100 clients reassigning one Order concurrently | Never 100 winners on the same version, no duplicate edges, latency within budget |
| 24 | Graph projection lags authoritative MongoDB | Never mistakes missing edge for missing source Order |

### 19.1. Testing Specific Interleavings Rather Than Just Fast Runs

A stress test with 100 threads increases race probability yet **does not prove all interleavings**. For fault-sensitive flows, place deliberate synchronization barriers in the test harness or coordinate transactions to force deterministic orderings:

~~~text
Scenario A:
  T1 locks Order
  T2 attempts to lock Order -> waits
  T1 COMMITs
  T2 reads new version -> conflict + rollback

Scenario B:
  T1 locks Order
  T2 attempts to lock Order -> waits
  T1 ROLLBACKs
  T2 acquires lock, reads old version -> can commit

Scenario C:
  T1 deletes old edge inside transaction
  T1 throws before CREATE/COMMIT
  Post-rollback external read still sees old edge
~~~

To test **uncommitted** visibility properly, never assume another read session will magically see in-flight uncommitted edits; respect transaction isolation semantics. Assert committed/rolled-back state **after the transaction completes**.

### 19.2. Dropped Responses Must Be Timed Precisely

Killing the JVM **before sending the command** does not test ambiguous commits. To test it:

~~~text
T0: Java sends executeWrite(op-123)
T1: Neo4j executes transaction and COMMITs
T2: drop/block response on the wire back to Java
T3: Java times out without AssignmentResult
T4: Java reads ledger by operationId=op-123
T5: ledger reports APPLIED or indeterminate
~~~

If a test catches the exception and automatically mints a **new** operation ID, it can create a second decision and fail to test idempotency. Keep the original ID, read the ledger under proper freshness/timing, and log interleavings.

### 19.3. Tests Must Cover Both Negative and Positive Cases

Testing only "when data exists, the link is created" misses:

- Missing or cross-tenant Orders/Couriers.
- Repeated requests when an edge already exists.
- Pre-existing corrupt duplicate edges.
- Exceptions thrown between DELETE and CREATE.
- Post-commit timeouts or leader failovers.
- Competing requests with the same version.

A solid test suite covers all of these **without mutating data outside fixture bounds**.

## 20. Capstone Scenario: Building AssignmentService and Proving Invariants

Suppose a Java application exposes:

~~~text
POST   /orders/{orderId}/assignment
PATCH  /orders/{orderId}/assignment
DELETE /orders/{orderId}/assignment
GET    /orders/{orderId}/assignment

Headers:
  Idempotency-Key: <stable operation ID>
  If-Match: <expected version>

Body (POST/PATCH):
  { "courierId": "rider-2" }
~~~

Neo4j stores **assignment graphs and assignment decision history**, while MongoDB holds authoritative Orders, Redis caches `OrderView`, and Cassandra stores historical read models. Implement and test:

1. **Design constraints** for Order, Courier, and AssignmentDecision by tenant/key. Identify which invariants constraints protect and which (`outgoing edge count`) they **do not** protect.
2. **Create fixtures**: O-101 assigned to rider-1, O-102 unassigned, two Couriers in the same tenant, one cross-tenant Courier, and one Order missing `version` to test corrupt data.
3. **Write read queries** using `MATCH` root + `OPTIONAL MATCH` edge, separating NodeNotFound from Unassigned. Never turn timeouts into NotFound.
4. **Implement assign/reassign** inside one `session.executeWrite`, locking version on Order, checking expected version, replacing edges, and recording the decision in the same commit.
5. **Implement unassign** using the same locking/versioning protocol. Pick explicit no-op vs. UNASSIGN-decision semantics and test accordingly.
6. **Verify node preservation:** after DELETE relationship, re-read Order, Courier, and unrelated `PLACED`/`COVERS` edges; all must remain intact.
7. **Run a controlled race** between two reassignments with the same version via `CountDownLatch`; assert exactly one winner, version incremented once, and one edge.
8. **Run an unassign–reassign race** with the same version; assert final state matches the winner and the loser persists no decision.
9. **Inject an exception** after deleting the old edge but before commit; prove rollback by reading the graph afterward.
10. **Seed intentional duplicate edges** in a fixture, run the integrity query, and remediate or reject; never hide behind `LIMIT 1`.
11. **Test repeated operation ID** with the same payload after version has advanced and another assignment occurred. Return the earlier decision without altering current state.
12. **Test duplicate operation ID with a different payload** to confirm unique constraints and validation reject it.
13. **Simulate lost ACK after commit**, inspect the decision ledger, and return Indeterminate when proof is insufficient.
14. **Test tenant scoping** on both Order and Courier nodes, verifying read queries never leak cross-tenant info.
15. **Compare performance** of plain `MERGE` vs. guarded transactions on an Order with many writers; never trade correctness for throughput.
16. **PROFILE the read query**, measuring index seeks, relationship expansions, rows, and DB hits; identify hot Orders.
17. **Design reconciliation** between the authoritative MongoDB Order source and the Neo4j graph when consumer events arrive late or redeliver.
18. **Write a test report** recording Neo4j/Driver versions, client counts, datasets, interleavings, winner/conflict counts, retries, p95/p99, and untested failure scenarios.

Passing criteria are never merely "API returned 200 and showed the new Courier." You must prove **I1–I7**, covering uniqueness, tenant scoping, node survival on edge deletion, rollbacks, version conflicts, idempotency, and unknown-commit handling.

### 20.1. Pre-Merge Code Review Checklist

- All mutations use **tenant-scoped business identities** rather than accepting raw client node/relationship IDs.
- Assign, reassign, and unassign all follow the **same version/lock protocol**.
- Old and new edges swap inside **one Neo4j transaction**; never two auto-commit calls.
- Never use `DETACH DELETE` to cancel an assignment.
- `MERGE` uses stable patterns and is never mistaken for a constraint across all outgoing links.
- Never swallow database exceptions into No-op/NotFound.
- `executeWrite` callbacks contain no external side effects; operation IDs remain stable across retries.
- Ledger has unique constraints, payload checks, and ambiguous-commit handling.
- Integration tests assert **final nodes, edges, versions, and ledgers**, not responses alone.
- Failover/commit-ambiguity tests are documented without claiming unmeasured SLAs.

## 21. Key Takeaways and References

**Relationships in Neo4j are data with their own lifecycle.** `CREATE` creates a relationship, `MERGE` matches or creates a pattern, `DELETE r` deletes an edge, and `DETACH DELETE node` deletes the node along with all attached edges. Never delete a node just to "unlink" it, and never rely on `MERGE` alone to claim "every Order has only one Courier."

Under concurrent writers, **reading state then writing is not atomic**. You need a transaction boundary and a serialization/conditional-write point protecting invariants—such as locking Order via version increment and verifying `expectedVersion` **after acquiring the lock**. On conflicts or missing endpoints, throw an exception to roll back both the version bump and all intermediate edits in the transaction.

With the Neo4j Java Driver, use `Driver` for the application lifecycle, `Session` per unit of work, `executeRead`/`executeWrite` for managed transactions, and **consume Results before closing the Session**. Managed callbacks may retry; never send notifications or payments inside callbacks. Persist a decision keyed by `operationId` in the same transaction, because a commit can succeed even if its response never reaches Java.

When writing tests, **verify the final graph**: Order/Courier counts remain unchanged on edge deletion, exactly 0/1 `ASSIGNED_TO` edges exist per contract, versions and ledgers match, and losing requests leave no mutations behind. Concurrency tests and fault injection provide far stronger operational evidence than reading Cypher and guessing there are no races.

Official references to check against your Neo4j and Java Driver versions:

- [Neo4j Java Driver Manual — Transactions](https://neo4j.com/docs/java-manual/current/transactions/).
- [Neo4j Java Driver Manual — Run Cypher queries](https://neo4j.com/docs/java-manual/current/query-simple/).
- [Neo4j Java Driver Manual — Result records and types](https://neo4j.com/docs/java-manual/current/data-types/).
- [Neo4j Java Driver Manual — Query results and summaries](https://neo4j.com/docs/java-manual/current/result-summary/).
- [Neo4j Java Driver Manual — Coordinate parallel transactions and bookmarks](https://neo4j.com/docs/java-manual/current/bookmarks/).
- [Neo4j Cypher Manual — CREATE](https://neo4j.com/docs/cypher-manual/current/clauses/create/).
- [Neo4j Cypher Manual — MERGE](https://neo4j.com/docs/cypher-manual/current/clauses/merge/).
- [Neo4j Cypher Manual — DELETE](https://neo4j.com/docs/cypher-manual/current/clauses/delete/).
- [Neo4j Cypher Manual — OPTIONAL MATCH](https://neo4j.com/docs/cypher-manual/current/clauses/optional-match/).
- [Neo4j Cypher Manual — Constraints](https://neo4j.com/docs/cypher-manual/current/schema/constraints/).
- [Neo4j Cypher Manual — Concurrent data access](https://neo4j.com/docs/operations-manual/current/database-internals/concurrent-data-access/).
- [Neo4j Cypher Manual — Query tuning](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/query-tuning/).

**Conclusion:** Safe relationship changes require designing **which edges are allowed to exist, which operations may delete them, who owns decisions, how concurrent writers serialize, and what Java does when commit status is uncertain**. Testing only happy-path data is never enough; introduce contention, mid-transaction errors, and post-commit timeouts to establish the real boundaries of your application's guarantees.
