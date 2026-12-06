# Keeping Specific Capabilities Explicit, Such as Conditional Writes or Graph Queries

When integrating multiple NoSQL databases into a Java application, it is tempting to build one unified data-access layer. Some operations can share calling conventions like `findById` or `deleteById`, yet **the ability to guarantee business correctness** depends heavily on each database engine: MongoDB supports atomic conditional updates on documents; Redis has atomic key commands; Cassandra offers *lightweight transactions* (LWT) based on conditions; Neo4j expresses paths and relationships via Cypher.

Forcing these capabilities into a generic CRUD interface strips application code of the meaning behind write conditions, consistency levels, or graph query structures. The principle of the **Integration Architecture** chapter is: **abstract business needs and dependency boundaries while keeping explicit the store-specific semantics that the business truly relies on**.

This lesson belongs to the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module: exploring how Java applications choose drivers, read/write MongoDB, Redis, Cassandra, and Neo4j, and evaluate indexes, consistency, transactions, scaling, and error handling. Examples focus on architectural integration decisions rather than replacing detailed driver configuration manuals.

## 1. Why Can a Generic CRUD Interface Lose Information?

Suppose an application defines this contract:

```java
interface GenericRepository<T, ID> {
    T findById(ID id);
    void save(T value);
    void deleteById(ID id);
}
```

This contract may work for simple operations, yet it leaves unclear:

- Is `save` allowed to **overwrite concurrent updates**, or must it reject when `version` changes?
- Does the write require **creating only if the key does not yet exist**? Is the condition checked atomically with the write, or only checked beforehand in Java?
- Does the API need to traverse 2-hop or 3-hop relationship paths in a graph, filtering by edge direction and type, or merely look up a record by ID?
- Does a timeout mean the write definitely did not happen, or is **the write outcome unknown**?
- How stale can data returned from a replica be? Where is consistency level chosen?

Under concurrent execution, the following code leaves a dangerous gap:

```java
Order order = repository.findById("o1001");
if (order.status().equals("PAID")) {
    repository.save(order.withStatus("CONFIRMED"));
}
```

Between `findById` and `save`, another thread may have cancelled or modified the order. Checking a condition in Java **is not equivalent** to an atomic conditional update inside the database. For graphs, loading every node and joining them in Java is likewise not equivalent to an optimized relationship query in Neo4j.

The goal is therefore not to create countless driver-specific methods, but to explicitly name the **capabilities that affect correctness and performance**.

## 2. Designing Boundaries Around Business Capabilities

A suitable architecture can use *ports and adapters* (also known as hexagonal architecture): the use case layer knows what operation it needs; adapters know how to express that operation using a driver and datastore semantics.

```mermaid
flowchart TB
    API[REST / message consumer] --> UC[Application use cases]
    UC --> CW[ConditionalOrderWriter port]
    UC --> GR[FollowRecommendationReader port]
    UC --> ES[EventFeedReader port]
    UC --> CM[ClaimMarkerStore port]
    CW --> M[MongoDB adapter]
    GR --> N[Neo4j adapter]
    ES --> C[Cassandra adapter]
    CM --> R[Redis adapter]
    M --> MDB[(MongoDB)]
    N --> NDB[(Neo4j)]
    C --> CDB[(Cassandra)]
    R --> RDB[(Redis)]
```

Examples of two business ports carrying distinct semantics:

```java
enum WriteDecision {
    APPLIED, NOT_APPLIED
}

interface ConditionalOrderWriter {
    // Transition PAID -> CONFIRMED only if version matches expectation.
    WriteDecision confirmIfVersion(String orderId, long expectedVersion);
}

record SuggestedUser(String userId, long mutualFollowees) {}

interface FollowRecommendationReader {
    // Suggest users two hops away, excluding already followed users.
    List<SuggestedUser> suggestSecondDegree(String userId, int limit);
}
```

`NOT_APPLIED` indicates an unmet condition, **not** a connection failure. A port may need another status or error type to distinguish a missing record from a version conflict; if the adapter cannot distinguish them in a single operation, do not pretend it can. `SuggestedUser` carries the business meaning of a graph query result rather than returning driver `Node` or `Record` types into business code.

| Should be hidden inside the adapter | Should be explicit in the business contract |
| --- | --- |
| Client/session creation, driver parameters, BSON/row/record serialization | Success preconditions of the operation and outcome when unmet |
| MongoDB update syntax, Redis commands, CQL, Cypher | Access pattern: create-if-absent, versioned update, multi-hop relationship query |
| Converting driver payloads to DTOs/domain objects | Data freshness, atomicity requirements, ordering, and result limits |
| Timeout internals, driver retry conditions | How the application handles conflicts, unknown outcomes, and duplicate events |

Never return `MongoCollection`, `CqlSession`, `RedisCommands`, or `org.neo4j.driver.Record` out of adapters if the goal is isolating use cases. Even so, on specialized read paths needing engine-specific statements, letting the adapter own that exact query is a **sound design decision**; swapping entire database categories via one configuration switch is not always a realistic goal.

## 3. Conditional Writes: Checks and Updates Must Share an Atomic Boundary

A **conditional write** means data is created or modified only if a condition at the storage layer holds at execution time. Two common cases:

1. **Create-if-absent:** Create a key or record only if none exists yet. Used to register unique values or certain request-processing markers.
2. **Compare-and-set (CAS):** Write new state only if status or `version` still matches what the application expects. Used to prevent concurrent overwrites.

Enforcing the condition inside a single engine-guaranteed operation is the core difference from pre-checking in application code:

```text
Turn A: read version = 7                  Turn B: read version = 7
Turn A: if version = 7 then write         Turn B: if version = 7 then write

Without store-level condition: both can overwrite each other.
With atomic CAS: only one turn can update from version 7 to 8.
```

A `NOT_APPLIED` outcome can be a **normal business scenario**. Conversely, `TIMEOUT` or connection loss sometimes yields an **unknown outcome**: the request may have been processed without the response reaching Java. These two cases must be separated when designing retries.

### 3.1. MongoDB: Conditional Updates on a Single Document

Suppose an `orders` document is `{ _id: "o1001", status: "PAID", version: 7 }`. MongoDB lets you put conditions directly into the `updateOne` filter:

```javascript
db.orders.updateOne(
  { _id: "o1001", status: "PAID", version: 7 },
  {
    $set: { status: "CONFIRMED" },
    $inc: { version: 1 }
  }
);
```

Both filter and update are executed atomically **within the scope of one document**. If no document matches, `matchedCount` is `0`; that may mean the ID does not exist, the status changed, or the version changed. Decide whether the business needs an extra read to classify the cause or a unified conflict/not-found response.

With **MongoDB Java Sync Driver**, an adapter can implement:

```java
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

final class MongoConditionalOrderWriter implements ConditionalOrderWriter {
    private final MongoCollection<Document> orders;

    MongoConditionalOrderWriter(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    @Override
    public WriteDecision confirmIfVersion(String id, long expectedVersion) {
        UpdateResult result = orders.updateOne(
            and(eq("_id", id), eq("status", "PAID"),
                eq("version", expectedVersion)),
            combine(set("status", "CONFIRMED"), inc("version", 1L))
        );
        return result.getMatchedCount() == 1
            ? WriteDecision.APPLIED
            : WriteDecision.NOT_APPLIED;
    }
}
```

Here, network or driver errors still need proper error handling; the sample code does **not** turn exceptions into `NOT_APPLIED`. When the business needs the updated document back, use `findOneAndUpdate` with a version filter and `ReturnDocument.AFTER`. When updating multiple documents at once, single-document atomicity **does not automatically extend** across the entire operation; evaluate multi-document transactions or alternative coordination models.

### 3.2. Redis: `SET NX` and Key-Based Conditions

Redis provides atomic operations useful for key-level conditions. For instance, a request needs to be marked as received within a time window:

```text
SET request:checkout:idem-123 received NX EX 1800
```

`NX` sets the value only if the key does not exist; `EX 1800` sets a 1,800-second expiration in the same command. Redis replies with success when created or indicates it could not be set if the key already exists. This works well for temporary markers, yet **does not automatically guarantee business-wide exactly-once execution**: keys can expire, be evicted under memory limits, or fail to replicate before a failover. For payments or order creation needing durable deduplication, use constraints and idempotency records in a datastore reliable enough for that business need.

When checking `version` and updating multiple fields inside **the same Redis hash**, you can run a Lua script atomically on a Redis instance:

```lua
-- KEYS[1] = order:o1001
-- ARGV = {expectedVersion, newVersion, newStatus}
local current = redis.call('HGET', KEYS[1], 'version')
if current ~= ARGV[1] then
    return 0
end
redis.call('HSET', KEYS[1],
    'version', ARGV[2], 'status', ARGV[3])
return 1
```

This example requires version values to be stored and passed in the same string format, with the application computing `newVersion` by valid rules. Redis also offers `WATCH`/`MULTI`/`EXEC` for optimistic updates. In Redis Cluster, multi-key scripts and operations must obey hash slot constraints; do not hide those constraints under an undocumented `save()` method.

A key used as a **lock** must also account for ownership, expiration, token-checked release, connection errors, and failover. `SET NX EX` is a useful primitive, not an absolute distributed lock guarantee for every scenario.

### 3.3. Cassandra: LWT for Conditions Requiring Consensus

Cassandra is usually designed around **partition-key** read/write paths and horizontal scale. When a condition such as create-if-absent is required, *lightweight transactions* with `IF NOT EXISTS` can be used:

```sql
CREATE TABLE user_email_claim (
    tenant_id text,
    email text,
    user_id text,
    PRIMARY KEY ((tenant_id, email))
);

INSERT INTO user_email_claim (tenant_id, email, user_id)
VALUES ('t1', 'an@example.test', 'u42')
IF NOT EXISTS;
```

Making `(tenant_id, email)` the partition key scopes the condition onto **the exact contested key**: two registration requests for the same email within the same tenant cannot both claim creation succeeded under that condition. If the user profile is also stored in another table, inserting the profile **is not automatically part of the same atomic operation** as `INSERT ... IF NOT EXISTS`. The business flow must handle cases where email allocation succeeds while profile creation fails, e.g., via intermediate statuses and reconciliation.

An example CAS on an existing row:

```sql
UPDATE user_email_claim
SET user_id = 'u43'
WHERE tenant_id = 't1' AND email = 'an@example.test'
IF user_id = 'u42';
```

**LWT** incurs higher coordination/consensus overhead than regular writes and must be used selectively. Never replace every write with LWT just to feel “safer.” Cassandra also has **consistency levels** for reads/writes and **serial consistency** for conditional writes; adapters must configure them appropriately for topology and business needs, then measure actual latency and contention.

Java example with **Apache Cassandra Java Driver 4.x**, assuming `cqlSession` is initialized and managed:

```java
PreparedStatement statement = cqlSession.prepare(
    "INSERT INTO user_email_claim (tenant_id, email, user_id) " +
    "VALUES (?, ?, ?) IF NOT EXISTS");

ResultSet result = cqlSession.execute(
    statement.bind("t1", "an@example.test", "u42"));
Row row = result.one();
boolean applied = row != null && row.getBoolean("[applied]");

// applied == false: the key is already owned by another record.
```

`[applied]` reflects the conditional outcome of a normally returned statement. Timeouts or connection errors must be handled separately; never assume an LWT failed if no result was received. When building APIs claiming unique names/emails, normalize inputs per business rules and clarify tenant scope so two “visually identical” values do not create two distinct keys.

## 4. Graph Queries: Preserving Edge Semantics, Direction, and Paths

Neo4j stores **nodes**, **relationships**, and **properties**. Its core strength is not merely looking up `User` by ID, but expressing connection structures: who follows whom, across how many hops, which edge types are allowed, which paths to exclude, and how results are ranked.

Suppose a social service wants to recommend users **two hops away** along `FOLLOWS` relationships while excluding directly followed users:

```cypher
MATCH (u:User {id: $userId})-[:FOLLOWS]->(mutual:User)
      -[:FOLLOWS]->(candidate:User)
WHERE candidate <> u
  AND NOT EXISTS {
    MATCH (u)-[:FOLLOWS]->(candidate)
  }
RETURN candidate.id AS userId,
       count(DISTINCT mutual) AS mutualFollowees
ORDER BY mutualFollowees DESC, userId ASC
LIMIT $limit;
```

The query explicitly states:

- **Edge type and direction:** `FOLLOWS` is a directed edge, not an arbitrary join.
- **Path length:** two consecutive edges from the source user to the candidate.
- **Exclusions:** do not recommend the user themselves or directly followed users.
- **Ranking score:** number of distinct intermediate users leading to a candidate.
- **Result limit:** fetch only the requested number of candidates; `limit` must be validated on the Java side to prevent excessive load.

In real systems, create a constraint or index on the entry point:

```cypher
CREATE CONSTRAINT user_id_unique IF NOT EXISTS
FOR (u:User) REQUIRE u.id IS UNIQUE;
```

Constraints enforce unique user IDs and speed up entry-node lookup. Not every graph query is fast simply because an index exists: heavy fan-out at intermediate nodes, long paths, or many duplicate paths can still raise costs significantly. Use `EXPLAIN` (or `PROFILE` carefully during real measurements) and cap depth, edge types, and result counts per use case.

### 4.1. Keep Cypher in the Adapter, Return DTOs to the Use Case

Example with **Neo4j Java Driver**, assuming `driver` is managed outside the adapter:

```java
record SuggestedUser(String userId, long mutualFollowees) {}

final class Neo4jFollowRecommendationReader
        implements FollowRecommendationReader {
    private final org.neo4j.driver.Driver driver;

    Neo4jFollowRecommendationReader(org.neo4j.driver.Driver driver) {
        this.driver = driver;
    }

    @Override
    public List<SuggestedUser> suggestSecondDegree(String userId, int limit) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be 1..100");
        }
        String cypher = """
            MATCH (u:User {id: $userId})-[:FOLLOWS]->(m:User)
                  -[:FOLLOWS]->(v:User)
            WHERE v <> u AND NOT EXISTS {
              MATCH (u)-[:FOLLOWS]->(v)
            }
            RETURN v.id AS userId, count(DISTINCT m) AS mutualFollowees
            ORDER BY mutualFollowees DESC, userId ASC
            LIMIT $limit
            """;
        try (var session = driver.session()) {
            return session.executeRead(tx -> tx.run(
                cypher, java.util.Map.of("userId", userId, "limit", limit)
            ).list(record -> new SuggestedUser(
                record.get("userId").asString(),
                record.get("mutualFollowees").asLong()
            )));
        }
    }
}
```

Use **Cypher parameters** (`$userId`, `$limit`) rather than concatenating user data into strings. The `executeRead` callback runs inside a driver-managed transaction and may be retried by the driver on transient errors; therefore, never place external side effects outside Neo4j inside this callback. The code also consumes results inside the transaction before closing the session, returning driver-independent DTOs.

Never turn that query into `findAllUsers()` followed by Java-side list traversal. That transfers massive data over the network and loses graph optimization. Even if you later change graph databases, the **`suggestSecondDegree` contract retains business meaning**, while the adapter can use a completely different native query.

## 5. Distinguishing Business Contracts from Per-Store Guarantees

A similar-looking Java port does not mean adapters offer the same consistency, latency, or atomicity scope. Integration design must define **what is guaranteed true**, **what may lag**, and **what requires business-level workflows**.

| Capability | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Conditional atomic writes | `updateOne`/`findOneAndUpdate` filters within a single document | Atomic key commands, Lua, or `WATCH` depending on case | LWT with conditions like `IF NOT EXISTS`, `IF column = ...` | Transactions and data conditions expressed in Cypher; account for contention when asserting uniqueness |
| Specialized queries | Aggregations, document indexes | Key lookups and data structures; extra search capabilities depend on deployment | Read paths by partition/clustering key, query-driven table design | Node/relationship traversal, paths, and Cypher patterns |
| Consistency and replicas | Write concern/read concern, replica set/sharding topology | Replication usually async; failover and durability depend on config | Consistency level and serial consistency for LWT | Transactions, cluster routing, bookmarks when causal ordering is required |
| Scaling considerations | Documents, shard keys, indexes, multi-document transactions | Hash slots, hot keys, TTL, memory/persistence | Hot/large partitions, fan-out, and LWT overhead | Fan-out, traversal depth, entry-node indexes |

For instance, `updateIfVersion` can be implemented via MongoDB atomic document updates or Cassandra LWT, yet **you must not claim they are identical** in latency, contention, guarantee scope, or required configuration. Likewise, a “friend-of-a-friend” API can be built on multiple databases, but results and performance can diverge sharply as graphs grow.

### 5.1. Do Not Confuse Three Distinct Outcome Categories

| Situation | Interpretation | Appropriate action |
| --- | --- | --- |
| **Unmet condition** (`matchedCount=0`, LWT `[applied]=false`) | Database processed the command and rejected the write by condition | Return `409 Conflict`, re-read state, or apply business rules per API |
| **Known transient error** (e.g., node unavailable before sending command) | Safe to retry if operation is idempotent and time budget remains | Bounded retry, backoff, monitor repeated errors |
| **Unknown write outcome** (timeout after command may have reached server) | Insufficient info to conclude write succeeded or failed | Read/reconcile by key and idempotency; avoid unsafe repeated side effects |

In practice, drivers cannot always report precisely whether a command reached the server. Therefore, factor **unknown outcomes** into critical operation designs. A conditional update with `version` usually prevents repeated writes from overwriting if the version already changed, yet you must still check whether the **business response** and downstream side effects run once or multiple times.

## 6. Integrating Multiple Datastores: Which One Is Authoritative?

A Java application might store orders in MongoDB, cache status in Redis, ingest high-volume access events in Cassandra, and manage user relationships in Neo4j. That helps when each model serves a clear query set, but introduces a new challenge: **there is no default shared atomic transaction across all four systems**.

Example order confirmation use case:

```mermaid
sequenceDiagram
    participant U as Java service
    participant M as MongoDB (authoritative source)
    participant O as Outbox / Event worker
    participant R as Redis (cache)
    U->>M: confirmIfVersion(orderId, expectedVersion)
    alt condition met
        M-->>U: APPLIED
        U-->>U: Return confirmation per API contract
        O->>M: Read durably written event
        O->>R: Refresh or invalidate cache
    else condition unmet
        M-->>U: NOT_APPLIED
        U-->>U: Return conflict / re-read state
    end
```

This diagram is valid only if events for the worker are **written durably alongside the state change**. Do not assume emitting an event after `confirmIfVersion` succeeds is automatically reliable: Java could crash between the DB write and event publish. One solution is a **transactional outbox**: write state and an outbox entry within a MongoDB-supported transaction (or store a marker/event inside the same document with an extraction process), then have a worker deliver events with retries. If multiple documents must be updated, evaluate transaction scope and cost.

Consumers updating caches, read models, or graphs must tolerate **duplicate deliveries**, since workers may resend after timeouts. Use idempotency keys/event IDs and rules making repeated processing yield the same outcome; if per-entity ordering matters, include `version` or sequence numbers so older events never overwrite newer ones. Never slap an “eventual consistency” label on a design and ignore how divergence is measured and repaired.

### 6.1. Timing and Freshness Contracts Should Be Explicit

Example choices:

- **Order write path:** confirm on MongoDB with version conditions, return conflict if data changed; read-after-write must target a datastore meeting business needs.
- **Redis cache read path:** allowed to return TTL-cached values and experience cache misses; mutations require invalidation or refresh policies.
- **Cassandra event read path:** API knows the partition/time bucket to read; consistency level chosen per observability needs.
- **Neo4j recommendation path:** may tolerate lagging read models if product contracts permit; never use recommendation results for immediate access-control checks.

Never assume read replicas are always up to date or that a single-database transaction extends automatically across Redis/MongoDB/Neo4j/Cassandra. The application layer must express freshness requirements and behavior when systems temporarily drift out of sync.

## 7. Shaping Java APIs by Capability, Not Driver Names

Some ports that prove valuable in practice:

| Business port / method | Desired guarantee | Possible adapter |
| --- | --- | --- |
| `confirmIfVersion(orderId, expectedVersion)` | Transition status only when version matches; separate unmet condition from system error | MongoDB conditional update |
| `claimEmailIfAbsent(tenantId, email, userId)` | No two requests allocate the same canonical email within a tenant | Cassandra LWT or uniqueness constraint at authoritative source |
| `markRequestSeenIfAbsent(idempotencyKey, ttl)` | Mark within TTL window, report if key already present | Redis `SET NX EX` (temporary contract) |
| `suggestSecondDegree(userId, limit)` | Two-hop directed traversal, exclude existing relationships, rank | Neo4j Cypher |
| `activitiesForUserMonth(tenantId, userId, month, limit)` | Bounded read within one partition, ordered chronologically | Cassandra CQL by partition/clustering key |

Avoid naming a port `atomicSave` and letting MongoDB, Redis, and Cassandra arbitrarily implement operations with vastly different guarantees. Document preconditions, postconditions, atomic boundaries, unmet-condition outcomes, error visibility, and performance limits in port docs or contract tests.

When multiple adapters exist, code can be organized by use case:

```text
application/
  ConfirmOrderUseCase.java
  SuggestFollowingUseCase.java
  ports/
    ConditionalOrderWriter.java
    FollowRecommendationReader.java
infrastructure/
  mongo/MongoConditionalOrderWriter.java
  neo4j/Neo4jFollowRecommendationReader.java
  redis/RedisClaimMarkerStore.java
  cassandra/CassandraEventFeedReader.java
```

This is an illustrative layout, not a mandate to deploy four databases for one application. Using fewer technologies usually lowers integration cost; add another datastore only when **access patterns, scale, or operational requirements** justify the complexity.

## 8. Testing the Conditions That Actually Matter

Certain assumptions cannot be verified with mock-only unit tests: how servers execute CAS, concurrent contention, driver retries, Redis Cluster hash-slot rules, or Neo4j query behavior on dense graphs. For adapters, maintain **integration tests** and **contract tests** tied to port preconditions/postconditions.

| Test case | Expected result |
| --- | --- |
| Two MongoDB requests concurrently confirm version `7` | Only one gets `APPLIED`; final status and version remain consistent |
| MongoDB document missing or version mismatch | `NOT_APPLIED` or clearer contract outcome; no overwrite |
| Two Cassandra `INSERT ... IF NOT EXISTS` requests for same canonical email | Only one gets `[applied]=true` under the checked condition |
| Redis marking the same key within TTL window | First succeeds, subsequent calls do not recreate until expiry; test failure/failover separately if critical |
| Neo4j second-degree recommendations | Does not return self, already-followed users, or duplicate candidates; scores reflect distinct intermediates |
| Neo4j high-degree entry node | Correct results and measured latency; index/constraint on entry node, bounded `limit` |
| Timeout before/after write | Use case never turns errors into unmet conditions or triggers uncontrolled duplicate side effects |

Useful observability signals include: `APPLIED/NOT_APPLIED` rates, retry counts, timeouts and unknown outcomes; per-operation query latency; rows/documents scanned vs. returned; hot key/partition growth rates; outbox sync latency; read-model lag; and MongoDB/Cassandra/Neo4j query plans where applicable. Log only business IDs and essential metadata, avoiding passwords, tokens, or sensitive payloads.

## 9. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `findById` then `save` to check conditions | Race conditions, lost updates | Use server-enforced conditional writes |
| Hiding LWT/CAS behind `save()` returning `void` | Caller cannot tell if condition applied | Return `APPLIED/NOT_APPLIED`, keep system exceptions separate |
| Treating `SET NX EX` as permanent exactly-once guarantee | Duplicate business actions after TTL expiry or failover | Scope TTL clearly; use durable idempotency when required |
| Turning a graph into ID–ID join tables traversed in Java | Many network round trips, loses Cypher power, hard to bound depth | Move graph patterns and traversals into Neo4j adapter |
| Returning driver records straight to business layer | Use cases couple to driver and query shapes | Map to business data types at the adapter |
| Treating timeouts as guaranteed write failures | Retries create duplicates or repeated side effects | Model unknown outcomes, idempotency, and reconciliation |
| Syncing four databases as one transaction | Divergent states when one step fails | Define authoritative source, outbox/events, retries, and compensation |
| Ignoring shard keys, partition keys, and fan-out | Read cost grows with data size, slow queries | Model access patterns and bounds early; measure on representative data |

## 10. Applied Exercise

Consider a Java learning platform with these requirements:

1. **Course enrollment:** Each learner may enroll in a course only once; two requests may arrive simultaneously.
2. **Completion confirmation:** Transition lesson status from `IN_PROGRESS` to `COMPLETED` if `version` is unchanged; clients may resend after disconnects.
3. **Connection suggestions:** Recommend learners two `FOLLOWS` hops away who are not yet directly followed.
4. **Activity feed:** Fetch a learner's 20 most recent actions in a given month.
5. **Fast display:** Cache completed lesson counts tolerating a few seconds of staleness.

Design **Java ports**, **datastores, and specific primitives** for each use case. For every write operation, specify the apply condition, non-apply case, unknown-outcome case, and whether idempotency is required. For read queries, specify entry keys, filters, result limits, and freshness requirements.

**Reference hints:** use a unique `(userId, courseId)` key with create-if-absent or unique constraints to prevent duplicate enrollments; use versioned conditional updates in MongoDB for progress; use two-hop Cypher in Neo4j for suggestions; use a Cassandra table by `(userId, eventMonth)` with time-ordered clustering keys for feeds; use Redis for cached summary counts with TTL/invalidation. This is **one illustrative design**: real choices depend on existing operational stacks, consistency scopes, and sync costs. In particular, a Redis TTL marker alone does not guarantee “unique enrollment forever.”

## 11. Takeaways When Designing NoSQL Integrations

Good boundaries between a Java application and databases **hide connection and data-mapping details**, yet **keep write conditions, atomic boundaries, data freshness, and specialized query types explicit**. Conditional writes in MongoDB, Redis, and Cassandra and relationship queries in Neo4j are capabilities that should be surfaced through accurately named and contracted business ports.

Before adding a generic repository layer, ask: *What must the business guarantee, which primitive does the engine use to enforce it, and how will the use case react when the condition fails or the outcome is unknown?* Framing decisions this way lets the architecture swap adapters and verify behavior without blurring the distinct strengths of each NoSQL model.
