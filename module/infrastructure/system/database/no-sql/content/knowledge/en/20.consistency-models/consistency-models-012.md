# Read/Write Configuration and Assumptions Required When Describing Guarantees

## 1. Introduction: Same Database, Two Configurations Yielding Two Different Outcomes

An ordering application stores order status in a NoSQL database. After creating an order, the API returns:

```http
HTTP/1.1 201 Created

{"orderId":"O1001","status":"PENDING"}
```

The user immediately opens the detail screen, yet sometimes the screen returns **404** or shows an older version. The following timeline can happen:

```text
10:00:00.000  Client writes Order O1001 to node A
10:00:00.025  Node A acknowledges write operation
10:00:00.030  API returns 201
10:00:00.040  Client reads from replica B
10:00:00.045  Replica B has not received O1001 yet -> 404
10:00:00.120  Replica B finishes syncing -> read sees O1001
```

One team says: “The database is eventually consistent, so that's normal.” Another team says: “We used write quorum, so every read must see it.” Both statements are **missing conditions**.

To evaluate accurately, you must know:

- Which **acknowledgment level** did the write request?
- Did the write occur on a **leader/primary**, a single replica, or multiple replicas?
- Did the read request hit the **source**, a replica, a cache, or a search index?
- Which **read concern / consistency level** did the read use?
- Was there a **session token**, revision, or read-your-writes constraint?
- Is replication synchronous or asynchronous, and how long can lag grow?
- Under failover or network partition, which guarantees still hold?
- Does the promise cover **one key**, one document, one transaction, or multiple services?

This lesson explains how to **configure reads/writes and state assumptions** when describing consistency in NoSQL. The focus is not picking a label like “strong” or “eventual,” but writing a **verifiable contract** between the application and the storage layer.

## 2. Separating Three Questions Often Collapsed Into One

Any read/write design involves at least three independent questions:

| Question | Meaning | Example |
| --- | --- | --- |
| **Consistency** | Which versions can a read observe, and in what order? | After a completed write, can a read still see an older value? |
| **Durability** | Which failure classes does an acknowledged record survive? | Does losing a process, node, or whole AZ lose the write? |
| **Availability** | When nodes or networks fail, does the system keep answering requests? | Does a surviving replica still accept writes during disconnect? |

A write can be **durably persisted** on the primary while secondary reads remain **stale**. A value can be **readable immediately in RAM** without power-loss durability. A system can protect strong write ordering by **rejecting** operations when quorum is missing.

**Never treat “write succeeded,” “majority,” “strong read,” or “replicated” as synonyms.**

### 2.1. ACID Consistency vs. Distributed Consistency

In ACID, **C** typically refers to transactions preserving valid data constraints and invariants. In distributed systems, a **consistency model** specifies permitted read/write observation histories: linearizability, sequential consistency, causal consistency, eventual consistency, and session guarantees.

These two uses of the word are related yet not equivalent. A replica may serve reads under an eventual consistency contract while data on every node still obeys schema constraints. Conversely, a linearizable read does not prevent an application from miscalculating money or breaking cross-record invariants.

## 3. Guarantee Levels You Need to Know

### 3.1. Strong Consistency Is Not a Single Definition

“Strong consistency” in product docs may refer to an optional fresher read mode, or to a formal model like **linearizability** in a specific scope. When describing an architecture, name **the exact model** promised by the product and state its scope.

**Linearizability** requires every operation to appear to take effect at a single logical point between its invocation and response, while respecting the real-time order of non-overlapping operations.

For example, if write `x=2` **completed** before a new read began, a linearizable read on the same object must not return `x=1`, assuming no subsequent valid write set `x` back to 1.

### 3.2. Sequential Consistency

Operations yield outcomes equivalent to some sequential order preserving each actor's program order, without necessarily enforcing full cross-actor real-time order as linearizability does.

### 3.3. Causal Consistency

**Causally related** changes are observed by clients in compatible order. For example, B posts a comment only after reading post A; a reader under causal guarantees should not see the dependent comment while missing its prerequisite post within the guaranteed scope.

Independent concurrent changes need not share a single global order.

### 3.4. Eventual Consistency

When new updates stop and required synchronization/recovery conditions hold, replicas eventually converge under the system's rules.

This **does not** tell you:

- Maximum milliseconds of stale reads.
- Events can never be lost even if pipelines halt permanently.
- Clients will immediately read back their own writes.
- Every successful request after a network partition fits a linearizable order.
- Every table or service shares the same latency.

To promise bounded delay, you need a real **bounded staleness guarantee** or an explicit **measured SLO**; never infer hard bounds from the word “eventual.”

### 3.5. Session Guarantees

Guarantees scoped to a session/client:

- **Read-your-writes:** after a client writes, its subsequent reads observe that write or a newer version per contract.
- **Monotonic reads:** once a newer version is observed, the client never regresses to an older version within the session.
- **Monotonic writes:** a client's writes apply in committed order.
- **Writes-follow-reads:** writes following a read respect required dependencies.

These guarantees may require session tokens, sticky routing, minimum versions, or matching read/write configurations. **Using a session object alone does not create every guarantee** if the database does not support it or configuration misses prerequisites.

## 4. Which Layers Do Reads and Writes Actually Traverse?

An architecture typically has multiple read paths:

```mermaid
flowchart TD
    C["Client"] --> API["API"]
    API --> CACHE[("Cache")]
    API --> ROUTER["Database router / driver"]
    ROUTER --> LEADER[("Primary / leader")]
    ROUTER --> R1[("Replica B")]
    ROUTER --> R2[("Replica C")]
    LEADER --> REPL["Replication"]
    REPL --> R1
    REPL --> R2
    LEADER --> PIPE["Change stream / Outbox"]
    PIPE --> SEARCH[("Search index")]
    PIPE --> VIEW[("Read model / Analytics")]
    API --> SEARCH
    API --> VIEW
```

Separate at least four layers:

1. **Authoritative write source**: decides versions and accepts mutations.
2. **Replicas**: copies that may or may not have caught up.
3. **Derived stores**: search, materialized views, vector indexes, analytics; each has its own consistency contract.
4. **Caches / CDNs**: can serve stale entries even when the source database is strongly consistent.

A “read-your-writes” requirement fails if after a successful write the API reads a stale cached query result that was not invalidated—even when the source database's read concern is configured strictly.

### 4.1. Distinct Milestones in Time

```text
t0: client sends write
t1: primary receives write
t2: primary applies write in memory/log per engine
t3: some replicas acknowledge receipt or persistence
t4: client receives write ACK
t5: replica B catches up
t6: search index receives event
t7: search refreshes and returns new document
t8: query cache is invalidated
```

What the client knows at `t4` depends on **write policy**. Never assume `t4=t5=t7=t8`, and never assume every product hits these milestones in this exact sequence.

## 5. What Does Write Configuration Tell You?

A distributed store may expose parameters such as:

- **Write concern / consistency level**: how many or which replicas must acknowledge.
- **Journaling / WAL / sync policy**: how mutations persist per engine semantics.
- **Timeout**: maximum wait for ACKs.
- **Transaction mode**: single-item vs. multi-item atomic commit.
- **Conditional write**: apply only if version/state still matches.
- **Idempotency token**: deduplicate retried operations.

They answer **different questions**.

### 5.1. ACK Does Not Equal All Replicas Synced

With three replicas, a write policy requiring one replica ACK can return success before the other two hold the new value. A majority write policy requires more replicas to acknowledge, yet how ACK relates to **disk sync** and failure models still requires reading product docs.

### 5.2. ACK Can Arrive Before Main Data Files Flush

A storage engine may write to a WAL/journal and memory buffer first, flushing data pages or SSTables later. A write ACKed before main data files flush can still be durable if the log commitment satisfies the policy.

Never treat “no new SSTable yet” as proof a write failed. Conversely, never assume “has a WAL” survives every failure mode.

### 5.3. Timeout Is a Client-Side Observation

```text
Client: sends write O1001
Database: commits per policy
Network: drops ACK packet
Client: times out
```

The client cannot conclude the write definitely failed. Retrying with a fresh ID can create duplicate orders. Use **idempotency keys**, conditional creates, or operation-status lookups.

**A timeout is not a rollback.**

## 6. What Does Read Configuration Tell You?

A read configuration may select:

- **Primary/leader vs. secondary/replica**.
- **Read concern / consistency level**.
- **Strongly consistent read** vs. eventually consistent read, where selectable.
- **Snapshot/session tokens** or minimum versions.
- **Cache policy** and read-through/write-through behavior.
- **Time budgets**, retries, and fallbacks when nodes fail to respond.
- **Result scope**: single key, multiple keys, transaction, index, or aggregate.

### 6.1. Picking Primary Alone Is Insufficient for All Guarantees

In a primary–secondary architecture, reading the primary avoids staleness from secondary replication lag. Yet you must still consider:

- Primary can change on failover.
- Exact read concern and whether data is majority-committed.
- Rollback risks under failures per topology/version.
- Whether caches/APIs sit in front.
- Whether multi-document queries need a consistent snapshot.

A **primary read** does not automatically equal “every read is linearizable under every fault.”

### 6.2. Reading Many Records Differs from Reading One Record

`GET /orders/O1001` may have a strong per-item read contract. A report reading 10,000 orders across partitions/shards **is not necessarily a global point-in-time snapshot**.

When reports need cross-record consistency, use snapshot/transactional reads or watermarks—not just strong reads per individual operation.

### 6.3. Clients Must Not Quietly Weaken Critical Read Contracts

If an API promises that after POST succeeds, GET sees the order, code must not silently hit eventual secondaries or stale caches just for speed. Likewise, if a UI accepts a few seconds of lag, state that clearly rather than blending both requirements into one ambiguous default.

## 7. Quorum Formulas: Understand the Math Without Over-Inferring

A simple replicated store model uses:

- **N**: number of replicas storing a key.
- **W**: replicas required to ACK a write.
- **R**: replicas required to respond to a read.

The standard intuition:

\[
R+W>N
\]

If replica sets are genuinely drawn from the same stable membership, every read quorum and write quorum **shares at least one overlapping replica**.

Example `N=3, W=2, R=2`:

```text
Replicas: A, B, C
Write quorum might be A+B
Read quorum might be B+C

Intersection: B
```

Intersection helps reads discover ACKed writes in properly designed protocols.

**Yet the formula alone proves neither linearizability nor serializability.**

### 7.1. Hidden Assumptions Behind `R + W > N`

Verify at least:

1. Reads and writes use **the same replica set** for the key under evaluation.
2. Quorums draw from **valid membership**, with no substitutions breaking overlap.
3. Responding replicas hold valid data/versions per protocol.
4. Reads reconcile differing versions/timestamps properly.
5. Concurrent read/write execution and ACK order obey matching semantics.
6. Whether **sloppy quorums**, hinted handoff, repair, or lagging replicas apply.
7. Reads are not served from external caches or read models outside the quorum.
8. No other valid write overwrote the value afterward.
9. The protocol handles partitions, failovers, and clocks/versions per contract.

Hence a claim like **“Cassandra QUORUM + QUORUM = linearizable for every operation”** is overly broad. Separate ordinary consistency levels from **Lightweight Transactions (LWT)** and per-operation constraints.

### 7.2. Illustrative Quorum Table

| N | W | R | R+W>N? | Interpretation in a Simple Quorum Intersection Model |
| --- | --- | --- | --- | --- |
| 3 | 1 | 1 | No | Sets need not intersect |
| 3 | 2 | 1 | No (equals 3) | Reading one replica can miss both ACKed replicas unless read routing coordinates |
| 3 | 2 | 2 | Yes | Quorum sets must intersect |
| 3 | 3 | 1 | Yes | Any read in the set intersects a write that reached all replicas |
| 5 | 3 | 3 | Yes | Any two subsets of 3 out of 5 intersect |
| 5 | 2 | 2 | No | No guaranteed intersection |

This table reflects **set-intersection logic only**. Real product consistency depends on protocols, read repair, version ordering, routing, and fault handling—never infer it from the inequality alone.

### 7.3. Quorums and Durability Are Also Separate

Even when two replicas ACK a write, still ask:

- Did ACK mean in-memory receipt or synced to log?
- Are the two replicas in independent failure domains?
- What happens if both lose the same volume/region?
- Are backups/PITR in place against accidental deletion?

**Quorums do not replace journaling, placement, and backups.**

## 8. Common Observable Histories

### 8.1. Read After Write on the Same Primary

```text
Write x=2 to primary
ACK
Read x from primary with appropriate concern
```

This path can offer stronger visibility than secondary reads, **if** it matches the product contract and no external stale cache intervenes.

### 8.2. Read After Write Directed to a Lagging Secondary

```text
Write x=2 to primary -> ACK
Read x from secondary still at x=1
```

This is a classic **stale read** under asynchronous replication or read policies allowing lagging replicas.

### 8.3. Monotonic Reads Broken by Replica Switching

```text
Client reads replica A -> sees x=2
Next request load-balances to replica B -> sees x=1
```

Even when the first GET saw the newer version, the second can regress unless the session enforces a minimum version.

### 8.4. Reading After Failover

```text
Write on old primary -> ACK under weak policy
Primary fails
Replica lacking the write is elected primary
Read -> old value
```

This risk depends on write concern, election/replication rules, and topology. Never guess without knowing the exact cluster setup.

### 8.5. Reading Through a Cache

```text
Database x=2
Cache x=1
GET API reads cache -> x=1
```

Raising database read concern does not fix a stale cache. The API read path needs invalidation/versioning or cache bypass when fresh reads are required.

## 9. MongoDB: Write Concern, Read Concern, and Read Preference

MongoDB separates three sets of controls:

1. **Write concern:** conditions for acknowledging writes.
2. **Read concern:** guarantees on which data a read may observe.
3. **Read preference:** which nodes are eligible to serve reads.

Sessions, transactions, retryable writes, and topology also interact with these settings.

### 9.1. Write Concern

Example write command in `mongosh`:

```javascript
db.runCommand({
  insert: "orders",
  documents: [
    { orderId: "O1001", status: "PENDING", version: 1 }
  ],
  writeConcern: {
    w: "majority",
    j: true,
    wtimeout: 5000
  }
});
```

Conceptual meaning:

- `w: "majority"`: requires acknowledgment per replica set majority rules.
- `j: true`: requests journaling acknowledgment per supported semantics.
- `wtimeout: 5000`: wait limit for satisfying write concern; timing out **does not mean** the operation rolled back.

Defaults, interactions between `majority` and journaling, and option applicability depend on MongoDB version and deployment. In operations, inspect the effective write concern on drivers/commands rather than assuming a cluster-wide default.

### 9.2. Read Concern

Levels exposed by MongoDB depending on operation/topology:

- `local`: may read data on the serving node before it is majority-committed.
- `majority`: reads data meeting MongoDB's majority-committed semantics.
- `linearizable`: aims for linearizable reads in supported cases, requiring specific node/operation rules and matching write concerns.
- `snapshot`: supports consistent snapshot reads within supported transaction/API scopes.

**Read concern `majority` is not automatically `linearizable`.** It specifies commit visibility per contract, not full real-time ordering across operations.

### 9.3. Read Preference

Read preferences include `primary`, `secondary`, `secondaryPreferred`, and driver variants. Reading secondaries introduces lag; `secondaryPreferred` can also switch paths dynamically on topology changes, making freshness hard to predict without version tracking.

Example in `mongosh`, reading primary with majority read concern:

```javascript
db.getMongo().setReadPref("primary");

db.orders.find(
  { orderId: "O1001" }
).readConcern("majority");
```

This illustrates **selecting read preference and read concern**; confirm exact syntax in your client/version docs. In the Java driver, read concern and read preference can be set on `MongoClient`, database, collection, session, or operation where supported; check override precedence.

### 9.4. Conditional Linearizable Reads

When business logic requires linearizability for a document, verify:

- Does the read operation type support `linearizable`?
- Is it targeting the primary as required?
- Do related writes use an appropriate write concern (typically majority per MongoDB docs)?
- Is a reasonable timeout configured if quorum is lost?
- Do caches, secondaries, or derived stores bypass this read path?

Never run one `majority` read and label the entire **API end-to-end linearizable**.

### 9.5. Causal Consistency in Sessions

MongoDB provides causally consistent sessions when prerequisites and matching read/write concerns are satisfied. For read-your-writes or dependent reads, examine **sessions**, **operationTime/clusterTime**, and required concern levels rather than randomly toggling read preferences.

Conceptual example:

```text
Session S:
  write Order O1001 with majority acknowledgment
  read Order O1001 with majority concern / causal session
```

Guarantees hold only within **the session scope and documented conditions**. Another API dropping session context or reading a search index does not inherit this causal relationship.

### 9.6. MongoDB Transactions and Write Concerns

Transactions can span multiple documents, yet still require specifying:

- Read concern inside the transaction.
- Write concern at commit.
- Transaction limits and write conflicts.
- Handling unknown commit outcomes / timeouts.
- The documented isolation level—never casually label it serializable.

If two transactions read two documents and update disjoint documents under a cross-document invariant, evaluate write-skew risk under the actual isolation model.

## 10. Cassandra: Per-Operation Consistency Levels

Cassandra lets you configure **consistency level (CL)** per read/write operation. Common levels:

| CL | Idea | Limitations |
| --- | --- | --- |
| `ONE` | One eligible replica responds | Low quorum; reads/writes can be stale per protocol |
| `TWO`, `THREE` | Fixed number of replicas | Fails if RF is too low |
| `QUORUM` | Quorum across the replication set | Does not create serializable transactions |
| `LOCAL_QUORUM` | Quorum within the local datacenter | Does not force remote DCs/regions to catch up immediately |
| `ALL` | All responsible replicas confirm | Low availability if any replica stops responding |
| `LOCAL_ONE` | One local replica | Prioritizes latency; reads can be stale |
| `SERIAL`, `LOCAL_SERIAL` | Serial/consensus level for scoped LWTs | Does not replace CL for ordinary reads/writes |

### 10.1. Example With Replication Factor 3

```text
RF = 3
Replicas: A, B, C

Write CL=ONE:
  One replica ACK may suffice.
  Other replicas may lag behind.

Write CL=QUORUM:
  Requires quorum per protocol.

Read CL=ONE:
  May read a replica lacking the latest value.

Read CL=QUORUM:
  Queries and reconciles multiple replicas per read protocol.
```

With `W=2, R=2, N=3`, quorums overlap conceptually, yet you still must analyze **concurrent writes, timestamp conflict resolution, failed replicas, repairs, hints, topology, and API semantics**.

Never advertise “Cassandra QUORUM is linearizable for all CRUD” from the intersection math alone.

### 10.2. Java Driver 4: Setting CL on Statements

Example consistency level configuration:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

SimpleStatement statement = SimpleStatement.builder(
        "SELECT value FROM settings_by_key WHERE tenant_id = ? AND key = ?")
    .addPositionalValues("T01", "homepage")
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .build();
```

Assumes the table primary key matches the query predicate. Setting `LOCAL_QUORUM` on a read statement does not force earlier writes to have used `LOCAL_QUORUM`, nor does it cover external caches.

For updates, configure CL on write statements or execution profiles explicitly as required by the workload.

### 10.3. LWT When Compare-and-Set Is Required

Example:

```sql
UPDATE orders_by_id
SET status = 'CONFIRMED', version = 8
WHERE tenant_id = 'T01' AND order_id = 'O1001'
IF version = 7;
```

Always check **`[applied]`** to know if the condition succeeded. LWT uses its own consensus protocol; in the driver, check both serial consistency and regular consistency within supported scope and versions.

**A regular timestamp-based UPDATE is not CAS.** Write quorums describe ACKs and replication—they do not prevent an app from computing `newValue` off a stale read without a guard.

### 10.4. Hints, Repairs, and Tombstones

In Cassandra, understanding CL also requires accounting for:

- Replicas temporarily unreachable or lagging.
- Hinted handoff and repairs resolving drift under specific rules and limits.
- TTLs/deletes generating tombstones.
- Tombstone retention and repairs controlling data-resurrection risk.
- Read/write CLs never replacing scheduled repairs.

A well-formed guarantee statement must name **RF, CL, datacenter, topology, failure scenario, repair health, and operation type**; writing “QUORUM” alone is insufficient.

## 11. DynamoDB: Eventual vs. Strongly Consistent Reads

DynamoDB provides distinct consistency capabilities depending on the access path.

### 11.1. Base Tables and Local Secondary Indexes

For `GetItem`, `Query`, or `Scan` on a **base table** within supported API scope, you can request a strongly consistent read via `ConsistentRead = true`. **Local Secondary Indexes (LSIs)** also support strong reads within scope.

By default, many DynamoDB reads use **eventually consistent reads**, so never assume an immediate default `GetItem` after `PutItem` is guaranteed to return the latest state.

### 11.2. Global Secondary Indexes Do Not Support Strongly Consistent Reads

**GSIs** update asynchronously and support only eventually consistent reads; `ConsistentRead=true` is invalid/unsupported for GSI queries.

When an API needs authoritative confirmation of just-written state, read the base item directly rather than relying on a GSI.

### 11.3. Java AWS SDK v2

Example strongly consistent `GetItem` on a base table:

```java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.GetItemResponse;

public GetItemResponse getOrderStrong(
        DynamoDbClient client,
        String orderId) {

    GetItemRequest request = GetItemRequest.builder()
        .tableName("Orders")
        .key(Map.of(
            "PK", AttributeValue.builder()
                .s("ORDER#" + orderId).build()
        ))
        .consistentRead(true)
        .build();

    return client.getItem(request);
}
```

This assumes the table uses only partition key **PK**. If a sort key exists, supply the full primary key. `consistentRead(true)` affects only the supported table/LSI read—it **does not** make GSIs or caches strongly consistent.

### 11.4. Query/Scan and Snapshots

Individual strongly consistent DynamoDB reads per API contract do not turn a multi-page `Scan`/`Query` on a changing table into **one global point-in-time snapshot**. If reports need point-in-time consistency, evaluate transactions, snapshots/exports, or custom watermarks per service capabilities.

### 11.5. Conditional Writes and Transactions

A conditional `PutItem` or `UpdateItem` with `ConditionExpression` protects an item invariant without depending on an earlier GSI read:

```text
UPDATE stock item
  SET available = available - :qty
  CONDITION available >= :qty
```

When updating multiple items, evaluate `TransactWriteItems` and its service limits. Strong reads **never replace** conditional writes: between a strong `GetItem` and an unguarded `PutItem`, another actor can still modify the item.

### 11.6. Global Tables and Multiple Regions

With Global Tables / multi-region setups, never infer global strong consistency from `ConsistentRead=true` or the word “global.” Multi-region modes, replication/conflict handling, and consistency options vary by global table type, regions, and service version.

Specify clearly:

- Which Global Tables mode/type is configured.
- Data placement and supported regions.
- Where writes execute and where ACKs return.
- Same-region vs. cross-region reads.
- Conflict resolution and failover contracts.
- Replication lag and behavior when a region loses connectivity.

Never assume every Global Table is cross-region linearizable, nor assume every multi-region deployment has only one eventual mode when the service offers multiple options.

## 12. Redis: Single-Command Atomicity, Replication, and Persistence

Redis executes many data commands atomically on the key-owning server. That does not create a system-wide read-after-write guarantee if:

- Reads can hit lagging replicas.
- The primary changes after failover.
- Persistence policy loses recently ACKed writes on power loss.
- The app reads through another cache layer.

### 12.1. Write Commands and Replica ACKs

Redis replication streams mutations from primary to replicas per product semantics. `WAIT` blocks for a specified number of replicas to acknowledge receipt of prior writes from that connection under specific conditions, yet **never interpret `WAIT` as guaranteed durable fsync on every replica or immunity to write loss across failover**.

RDB/AOF persistence and fsync policies are separate from replica acknowledgments. Some versions offer separate AOF-wait options; verify exact version and command contracts.

### 12.2. Reading and Writing on Primary

After a successful `SET`, a subsequent `GET` on the same healthy primary observes the written value per command execution semantics. Yet a `GET` on a lagging replica or after failover carries different risks.

Never write **“Redis is always linearizable and durable”**—it depends on topology, failover, and persistence.

### 12.3. Atomicity Does Not Replace Application Condition Checks

```text
GET stock = 5
Java computes stock - 4 = 1
SET stock = 1
```

Two clients can both compute 1 and overwrite each other. Use `DECRBY` or conditional Lua/`WATCH` at the source per business rules; **replication acknowledgment** does not fix naive read–modify–write races.

## 13. Search Indexes, Caches, and Materialized Views Need Separate Contracts

A write reaching majority at the source does not mean search immediately returns the new record.

### 13.1. Near-Real-Time Search

```text
Source DB write -> committed
Outbox/CDC -> search indexer
Search engine -> ACK indexing
Refresh -> document becomes searchable
```

There can be two independent delays:

1. Source → search indexer.
2. Search indexing ACK → search visibility after refresh.

Never advertise **strong read-after-write on a search endpoint** just because the source uses strong reads.

### 13.2. Stale Caches

If an API reads cached list results from Redis, the cache can hold stale entries even after the database updates. Solutions depend on the use case:

- Ordered cache invalidation/write-through with error handling.
- Storing versions on cache entries.
- Bypassing caches when fresh reads are required.
- Conditional responses or session tokens / minimum revisions.
- Accepting staleness within a measured TTL/SLO.

**A 30-second TTL does not guarantee data is at most 30 seconds stale**, because caches can populate from lagging replicas, CDNs use `stale-while-revalidate`, or invalidations fail.

### 13.3. Materialized Views

A dashboard projection updates via async events. When an invariant requires exact current financial values, never use the dashboard projection as an arbiter. Analytical read paths may lag, provided watermarks and SLOs are published.

## 14. Application-Level Read-Your-Writes and Monotonic Reads

Suppose a user saves a setting and reopens the screen:

```text
PATCH /settings -> 200 OK, version=42
GET /settings -> version=41
```

The application breaks the **read-your-writes** UX expectation, even though eventual DB reads are permitted by the database itself.

### 14.1. Attaching Versions to APIs

Design pattern:

```http
HTTP/1.1 200 OK
ETag: "settings-v42"

{"version":42,"theme":"dark"}
```

The client then requests a minimum version:

```http
GET /settings
X-Min-Version: 42
```

The server must:

- Read from the authoritative source,
- Or wait for a replica to reach version 42 within a deadline,
- Or return an explicit unmeetable status—never returning version 41 disguised as fresh,
- And never let clients probe another tenant's data via forged tokens.

This is an **API design pattern**, not an automatic standard header across NoSQL drivers.

### 14.2. Monotonic Reads

Once a client saw version 42 on one read, subsequent responses within the guarantee scope should not regress to 41. Use session tokens / minimum revisions and routing as supported by the engine.

If the client switches devices or loses its session token, specify whether the guarantee carries over. **Scope** is a mandatory part of the contract.

### 14.3. Causal Consistency

A dependency:

```text
A: creates post P100
B: reads P100 and posts comment C200
C: reads comment C200
```

If C is guaranteed causal reads, the system must preserve causal dependencies within its contract. Seeing a new event on a message broker alone does not guarantee every other projection has already applied the parent event.

## 15. Bounded Staleness vs. SLOs: Hard Guarantees vs. Observed Targets

Some stores offer explicit bounded staleness models capped by **time** or **version count** under specified conditions. That differs from an operational metric:

> In 99.9% of normal requests, replication lag is under 2 seconds.

That statement is a **statistical SLO**, not proof every read is always under 2 seconds stale. During an outage, a read can be far older or fail.

### 15.1. Different Lag Definitions

```text
commitTime
replicaApplyTime
searchIndexTime
searchVisibilityTime
cacheInvalidateTime
clientObservationTime
```

You can measure:

\[
L_{\text{replica}} =
t_{\text{replica-applied}} - t_{\text{commit}}
\]

\[
L_{\text{search-visible}} =
t_{\text{search-visible}} - t_{\text{commit}}
\]

However, timestamps across hosts require synchronized clocks, traces, or reliable watermarks. Visibility lag for one document may differ from system-wide backlog lag.

### 15.2. Do Not Measure Only What Already Converged

If dashboards measure lag only over processed events, **indefinitely stuck events** drop out of the stats and make a broken pipeline look healthy.

Also track:

- Events pending past deadline.
- Age of oldest pending event.
- Missing or mismatched versions.
- p95/p99 lag on critical read paths.
- Breakdowns by region, tenant, and read model.

## 16. Snapshot Consistency and Multi-Object Queries

A reporting API:

```text
GET /reports/total-balance
```

reading different accounts at different instants can catch a transfer mid-flight:

```text
Account A: -100 already written
Account B: +100 not yet visible
```

Each read alone may be “valid” at its own instant, yet summing multiple reads **does not represent one consistent snapshot**.

### 16.1. Options

- Engine-supported transaction / snapshot reads.
- Reporting at a converged watermark/offset.
- Writing immutable ledger entries and aggregating only finalized entries.
- Reading from a read model with its own snapshot contract.
- Documenting that the dashboard reflects approximate/eventual numbers if the business allows it.

Never use “every read is strong” as a substitute for defining a **multi-record snapshot**.

### 16.2. Strong Reads Do Not Replace Conditional Writes

Two actors both run strongly consistent `GetItem` and see stock=5:

```text
A strong read -> 5
B strong read -> 5
A PutItem available=1
B PutItem available=1
```

Lost updates still happen if both PUTs are unconditional. Reading the newest state **does not lock the future**. Use conditional updates, transactions, or atomic operations.

## 17. Transaction Isolation and Anomalies to State Explicitly

Common anomalies:

| Anomaly | Description | Mechanism to Check |
| --- | --- | --- |
| Dirty read | Reading uncommitted data that may roll back | Read concern / isolation |
| Non-repeatable read | Two reads of the same record inside one transaction see different values | Snapshot / repeatable-read semantics |
| Phantom | Re-running a predicate query in a transaction gains/loses rows | Isolation and predicate handling |
| Lost update | Overwriting updates based on stale state | Atomic operations, CAS, transactions |
| Write skew | Two transactions update different records yet break a shared invariant | Serializability / aggregate coordination |
| Stale replica read | Reading an older version from a replica | Read CL/concern, routing |
| Stale materialized view | Projection lacks source changes yet | Event lag, watermarks, verification |

You cannot declare transactions safe merely from `BEGIN ... COMMIT`. Know **the actual isolation level, read/write sets, and engine limits**.

### 17.1. Write Skew Example

Rule requiring at least one doctor on call:

```text
Doctor A onCall=true
Doctor B onCall=true

Transaction A reads A,B -> both on call
Transaction B reads A,B -> both on call

A sets A.onCall=false
B sets B.onCall=false
Both commit
=> nobody left on call
```

Neither transaction touched the other's document, so direct write-conflict checks can miss it. You need isolation or coordination covering **cross-document invariants**.

## 18. Retries, Idempotency, and Unknown Outcomes

An order-creation API:

```text
Client POST /orders requestId=R100
Server writes successfully
ACK is lost
Client retries requestId=R100
```

If the retry performs a fresh insert with a new ID, it creates **two orders**.

### 18.1. Setting an Idempotency Key

```http
POST /orders
Idempotency-Key: ORDER-T01-R100
Content-Type: application/json

{"sku":"P100","quantity":1}
```

The server must bind the key to tenant/operation/payload and store results consistently with order creation. Storing keys only in a volatile cache without durability/coordination can fall short for critical workflows.

### 18.2. CAS Conflict vs. Timeout

- **Explicit CAS/condition failure:** precondition no longer holds; re-read/recompute or return conflict.
- **Network timeout after request:** may already have committed; use idempotency / outcome lookup.
- **Throttling:** retry with backoff and deadline per SDK guidance.
- **Stale read:** consider minimum version or higher read concern.
- **Transaction aborted:** retry the whole transaction safely without mixing old and new state.

Never blindly retry a non-idempotent money or stock adjustment.

## 19. Failover, Network Partitions, and Guarantee Scope

Every guarantee needs a **failure model**.

| Failure Mode | Questions |
| --- | --- |
| Client disconnect | Could the write have committed while the ACK got lost? |
| Database process crash | Which operations survive via logs / transaction recovery? |
| Single replica stops | Are CL/concerns still met? Do reads reroute? |
| Primary failover | Which ACKed writes can roll back under policy? |
| Network partition | Does the system reject or continue accepting writes on each side? |
| AZ outage | Are replicas placed across independent AZs? |
| Region outage | What cross-region guarantees, lag, and conflict resolution apply? |
| Restore from old backup | Are updates/deletes after the backup replayed? |
| Cache/index failure | Does the RYW path bypass or fail closed? |

A failover test of **one process** does not prove safety when **an entire region goes down**. A majority write inside one datacenter does not prove that data has reached every other datacenter.

### 19.1. “Strong” Can Lower Availability During Partitions

To protect strict write ordering during disconnects, one side must stop accepting writes or fresh reads until coordination recovers. That is an explicit trade-off to document—not an unexpected bug.

### 19.2. Client-Side Fallback Can Weaken Guarantees

Example:

```text
Strong primary times out
API silently falls back to eventual secondary
API still returns 200 labeled "latest data"
```

This **alters the read contract**. If graceful degradation is desired, label stale/limited responses explicitly—or fail when the use case demands strong reads.

## 20. How to Write a Complete Consistency Contract

Insufficient statement:

> The system uses MongoDB majority, so data is always consistent.

Better template:

> For **CreateOrder** on collection `Orders` in replica set X, clients write with write concern Y. After receiving ACK, **GetOrder** calls in the same tenant route along path Z with read concern R and session policy S; they observe at least the ACKed revision under failure conditions F. Search and dashboards are asynchronous projections with separate lag SLOs. When failover or quorum fails, the API returns an error or pending state per contract, never substituting stale data labeled as latest.

### 20.1. Configuration Checklist Table

| Item | Must Document |
| --- | --- |
| **Product/version** | Engine, version, managed vs. self-hosted |
| **Data scope** | Key, document, partition, transaction, collection, region |
| **Source of truth** | Which table/collection/item owns authoritative state |
| **Write operation** | API, transaction, conditional expression |
| **Write policy** | Write concern / CL, journal/sync, and timeout |
| **Read operation** | `GetItem`/Query/Find/Search/API endpoint |
| **Read policy** | Read concern / CL, preference, session/min-version |
| **Read routing** | Primary/secondary/cache/index/region |
| **Guarantee name** | Linearizable, causal, session, eventual… with scope |
| **Concurrent behavior** | Conflict resolution, CAS, isolation, LWW |
| **Failure model** | Node, network, AZ/region, timeouts, failovers |
| **Staleness** | Hard bound vs. observed SLO—never mix the two |
| **Recovery** | Retries, idempotency, repair, reconciliation, restores |
| **Exceptions** | Caches, search, analytics, and excluded paths |
| **Evidence** | Official contract + runtime config + integration tests |

### 20.2. Separating “Guarantee” from “Expectation”

- **Product-documented guarantee:** cite exact version, mode, and preconditions.
- **Team SLO target:** e.g., 99.9% within 2 seconds; requires monitoring and error budgets.
- **Design assumptions:** stable topology, proper client session handling, no un-invalidated caches.
- **Staging measurements:** prove only the tested failure modes and workloads—not universal mathematical proof.

Never treat a one-off benchmark as proof for all future production traffic.

## 21. Two API Contract Examples With Different Consistency Levels

### 21.1. CreateOrder / GetOrder: Requires Read-Your-Writes

Contract:

```text
POST /orders
  -> returns success only after conditional write/transaction
     at authoritative source ACKs under required write policy
  -> response includes orderId and revision

GET /orders/{id}
  -> uses a read path capable of meeting minimum revision
  -> if unmeetable, never returns stale data as "latest"
```

Assumptions:

- Client passes valid `orderId` and revision/token.
- Reads do not hit search indexes or stale caches.
- Session/minimum revision propagates where needed.
- Timeouts enter unknown/pending with idempotency.
- Failure modes are explicitly bounded.

### 21.2. SearchOrders: Accepts Eventual Consistency

```text
POST /orders -> source commits
GET /orders/search?q=...
  -> reads asynchronous search index
  -> may omit newly created order briefly during lag
```

Contract:

- Search is never the sole authority for a just-created order's status.
- Detail APIs read the authoritative source.
- Operations publishes visibility SLOs, watermarks, and alerts.
- When the index lags or fails, never treat “not in search” as a final business verdict.

Two APIs in the same application can **soundly use two different consistency models**.

## 22. Session Tokens and Authorization

If clients send minimum revisions via headers, the server must:

- Bind tokens to the exact tenant, user, resource, and query scope.
- Prevent token tampering if it influences routing or access.
- Never treat a client-supplied token as proof a write committed.
- Never replace authorization with session tokens.
- Cap how long a request waits for a replica to reach the requested version.
- Define behavior when tokens expire, go missing, or carry invalid versions.

Consistency asks **which version was read**; authorization asks **whether the caller is allowed to read it**. Even a linearizable read leaks data if access control fails.

### 22.1. Revocation Needs an Authoritative Path

If user permissions are revoked while search/ACL caches lag behind, APIs must not rely on eventual projections when serving sensitive documents. Use authoritative permission checks, revocation versions, or fail-closed gates.

## 23. Changes That Can Quietly Weaken Consistency

### 23.1. Changing Read Preference Under Load

Switching `primary` to `secondaryPreferred` offloads the primary, yet can break read-your-writes unless paired with proper causal/session policies.

### 23.2. Adding a Cache

Putting a cache in front of an API requires explicit invalidation, TTL, and session rules; caches never inherit source consistency automatically.

### 23.3. Adding a GSI or Search Index

Moving a query from a base table to a GSI can shift it from supported strong reads to eventual reads. That is a **behavioral change**, not just index tuning.

### 23.4. Going Multi-Region

Single-region read/write guarantees do not automatically scale into global linearizability. Verify Global Tables settings, replica policies, and conflict resolution.

### 23.5. Adding Retries and Load Balancers

Retrying after timeouts can duplicate side effects, and load balancing across replicas can break monotonic reads. Inspect both request paths and version state.

## 24. Designing Consistency Tests Instead of Latency-Only Benchmarks

A benchmark reporting “GET took 5 ms” proves nothing about freshness.

### 24.1. Read-After-Write Test

```text
1. Write key K with new revision V.
2. Wait for ACK per write policy.
3. Immediately read K through the published API endpoint.
4. Log returned revision and actual read policy/routing.
5. Repeat under load, across replicas, and during failovers.
```

If the contract requires read-your-writes, assert **`revision >= V`** within scope—rather than checking a single field value that could collide with an older state.

### 24.2. Monotonic Reads Test

```text
Client reads revision 8
Client switches to another node
Client reads again
```

If monotonic reads are promised in scope, returning revision 7 is a violation even with HTTP 200.

### 24.3. Concurrent Writers Test

Two actors both read version 7 and submit conditional updates:

```text
A: expectedVersion=7
B: expectedVersion=7
```

Expected outcome within atomic CAS scope on one item: both must never succeed on version 7.

### 24.4. Quorum / Failover Test

In an isolated environment:

- Stop a replica.
- Simulate relevant network partitions.
- Observe write/read timeouts.
- Fail over after writes ACKed under various policies.
- Inspect revisions on the new authority.
- Separate **unknown** requests from **explicitly rejected** ones.

Never run chaos in production without an approved plan and blast-radius controls.

### 24.5. Search / Cache Lag Test

After the source commits revision V:

- Measure how long until search returns V.
- Measure how long until cached lists/details reflect V.
- Track stale hits, missing documents, and read repairs.
- Never omit timed-out items that failed to converge from statistics.

## 25. Monitoring Read/Write Guarantees in Production

| Metric | Purpose |
| --- | --- |
| `write_ack_latency_p95/p99` | Cost of satisfying write policy |
| `write_concern_timeout_count` | Writes failing sufficient ACKs before deadline |
| `read_consistency_timeout_count` | Reads unable to meet required consistency |
| `replication_lag` | Lagging replica health |
| `minimum_revision_violation` | Reads returning older versions than session required |
| `read_your_writes_failure_count` | API contract compliance checks |
| `conditional_write_conflict_count` | Contended writes caught cleanly |
| `transaction_abort_count` | Conflicts or transaction limit aborts |
| `unknown_commit_outcome_count` | Client timeouts with uncertain commit state |
| `idempotency_duplicate_count` | Duplicate requests caught |
| `cache_stale_hit_count` | Stale cache responses |
| `search_visibility_lag` | End-to-end source → search delay |
| `oldest_pending_projection_age` | Longest-stuck derived data |
| `failover_recovery_time` | Node/region state-transition duration |
| `reconciliation_mismatch_count` | Long-lived drift between source and projections |

Monitor by **operation type, tenant, region, and read path**. A low cluster-average replica lag can hide one stuck partition or derived store lagging for hours.

## 26. Consistency Configuration Decision Process

### Step 1 — List Operations

Examples:

```text
CreateOrder
ConfirmPayment
ReserveStock
GetOrder
SearchOrders
ListRecommendations
ReportRevenue
```

### Step 2 — Write Observation Expectations

For each operation, ask:

- Must reads immediately after writes see the new data?
- Does the same session require monotonic reads?
- Is a multi-record snapshot needed?
- How long may reads stay stale?
- When guarantees cannot be met, return an error or stale data?
- Can multiple writers operate across multiple regions?

### Step 3 — Identify the Authoritative Source

Specify collections/tables/items and atomicity boundaries. Caches and search rarely act as decision authorities.

### Step 4 — Choose Write Configuration

Document explicitly:

```text
Write concern / CL:
Journal / sync:
Transaction boundary:
Conditional write:
Timeout:
Idempotency:
```

### Step 5 — Choose Read Configuration

```text
Read concern / CL:
Read preference:
Session / minimum version:
Cache policy:
Index or base table:
Region:
Timeout and fallback:
```

### Step 6 — Specify the Failure Model

Process crashes, node outages, AZ/region failures, partitions, and failovers: when does the system keep serving and when does it reject requests?

### Step 7 — Verify Exact Version Documentation

Never infer contracts from generic NoSQL overviews. Check your exact product, version, topology, and mode; inspect which options the driver actually sends.

### Step 8 — Test Real Execution Histories

Run two-actor contention, read-after-write, monotonic reads, snapshots, timeouts, failovers, and replay/repair tests across protected scenarios.

### Step 9 — Instrument Observability

Emit metrics for ACKs, conflicts, lag, unknown outcomes, stale reads, and read-model convergence. Separate **engine guarantees** from **application pipeline SLOs**.

### Step 10 — Write Exact, Scoped Contracts

Attach every claim to:

```text
Product + Version + Topology
Operation + Key/Transaction Scope
Write Policy + Read Policy
Routing + Session Context
Failure Model + Exceptions
Evidence + Monitoring
```

## 27. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| “NoSQL is always eventual.” | Each system and operation has its own model and configuration |
| “Strong consistency is a single global switch.” | Always specify scope, read path, and formal definition |
| “Write ACK means every replica has the data.” | Depends on write concern / consistency level |
| “Replica ACK means fsynced to disk.” | Replication ACK and local durability have distinct semantics |
| “R+W>N proves linearizability.” | Protocol, membership, version handling, and assumptions still matter |
| “QUORUM creates multi-key transactions.” | Quorum acknowledgments differ from isolation/transactions |
| “Majority reads are always linearizable.” | Distinguish `majority` vs. `linearizable` read concerns per product |
| “Reading the primary is strong in all cases.” | Evaluate read concern, failover, and caches |
| “DynamoDB `ConsistentRead=true` works on GSIs.” | GSIs support eventual reads only |
| “Strong `GetItem` before `PutItem` prevents races.” | Another actor can intervene between read and write; use conditions |
| “Redis `WAIT` guarantees durable writes on all replicas.” | `WAIT` is not an automatic disk-persistence guarantee |
| “Transactions eliminate write skew.” | Actual isolation level determines that |
| “Eventual means at most 1 second.” | No bound exists unless formally guaranteed/measured |
| “30-second cache TTL means at most 30 seconds stale.” | Cache refills from lagging sources and CDN layers can add staleness |
| “A timeout proves the write never committed.” | The ACK may have been lost after commit |
| “Not in search means not in source.” | Search has ingestion and refresh lag |
| “Backups/replication mean linearizable.” | Durability and backups are separate from consistency |
| “Staging tests prove all failure modes.” | Tests prove only the tested scenarios and configurations |

## 28. Practice Exercises

### Exercise 1 — Writing a Clear Contract

A team writes: “Orders uses strong consistency.”

**Question:** Which details must be added?

**Hint:** Product/version, operation, key/transaction scope, write policy, read policy/routing, session handling, failure model, timeouts, caches/indexes, and verification evidence.

### Exercise 2 — Read-After-Write

A writes `x=5` to primary and receives ACK. B reads a replica without `x=5` and receives `4`.

**Question:** Which guarantee fails if the API promised immediate read-your-writes for A? How can it be fixed?

**Hint:** Use an authoritative read path / matching read level, session/minimum version, wait for replica, or return unavailable—never serve stale data while promising latest.

### Exercise 3 — Quorums

`RF/N=3, W=2, R=2`.

**Question:** Why do read and write sets overlap? Is that enough to conclude every operation is linearizable?

**Hint:** Any two subsets of 2 out of 3 overlap; you still must examine protocol, concurrent operations, version ordering, topology, and read repair.

### Exercise 4 — Majority Write, Stale Cache

MongoDB writes with majority successfully; the API GET hits a cache holding revision 8 while the source is at revision 9.

**Question:** Does tuning MongoDB write concern fix the GET?

**Hint:** No. Cache invalidation/versioning or cache bypass on freshness-critical paths is needed.

### Exercise 5 — DynamoDB GSI

`PutItem` succeeds on the base table, and an immediate GSI `Query` misses the item.

**Question:** Can we conclude `PutItem` failed? Does `ConsistentRead=true` on the GSI fix it?

**Hint:** No. GSIs update eventually and do not support strong reads; use base-table strong `GetItem` per API if verification is needed.

### Exercise 6 — Cassandra `LOCAL_QUORUM`

Write in Datacenter A with `LOCAL_QUORUM`, then immediately read in Datacenter B.

**Question:** Can we assume B already sees the write?

**Hint:** No. `LOCAL_QUORUM` scopes to the local DC; inspect cross-DC replication and B's read policy.

### Exercise 7 — Strong Read Before Write

A and B both run strongly consistent reads seeing `stock=5`, then each sends an unconditional `PutItem` setting `stock=1`.

**Question:** Have lost updates been prevented?

**Hint:** No. Strong reads do not lock the gap before writes; use conditional atomic decrements or transactions.

### Exercise 8 — Timeouts

A client sends `CreateOrder`, the database commits, and the ACK is lost.

**Question:** What is the risk of retrying an insert with a brand-new ID?

**Hint:** Creating duplicate orders; use idempotency keys / conditional inserts and outcome lookups.

### Exercise 9 — Monotonic Reads

A client reads version 10 on Replica A, then reads version 9 on Replica B.

**Question:** Which guarantee is violated if promised within the same session?

**Hint:** Monotonic reads. Use minimum revisions, session routing, or equivalent mechanisms.

### Exercise 10 — Search and Refresh

The indexing API ACKs, yet search does not return the document yet.

**Question:** Was the data definitely dropped?

**Hint:** No. Check refresh/visibility intervals and pipeline lag; indexing ACK and search visibility are distinct milestones.

### Exercise 11 — Multi-Record Transactions

Two doctors both read “two doctors on call” and each updates their own record to off-call.

**Question:** Why is write-conflict detection on the same document insufficient?

**Hint:** Write skew across a multi-record invariant; appropriate isolation or shared coordination points are required.

### Exercise 12 — Bounded Staleness

Operations measures p99 replication lag = 1.5 seconds.

**Question:** Can you advertise “every read is at most 1.5 seconds stale”?

**Hint:** No. p99 is a percentile statistic, not a hard bound; inspect the 1% tail and failure modes.

### Exercise 13 — Failover

A write ACKs under a weak policy on the primary; the primary crashes before replicas receive the update.

**Question:** What can happen after failover?

**Hint:** Clients may read old values or the write rolls back depending on product/policy; specify durability scope and leader election rules.

### Exercise 14 — Separating Durability and Consistency

An in-memory store immediately returns new writes yet loses data on host power loss.

**Question:** Does reading back the new value prove durability?

**Hint:** No. Read visibility and crash persistence are separate dimensions.

### Exercise 15 — Configuring Two Endpoints

Design:

```text
POST /orders
GET /orders/{id}
GET /orders/search
```

**Question:** Which endpoint needs read-your-writes? Which can accept eventual consistency per business rules? What must be documented?

**Hint:** `GetOrder` right after `CreateOrder` usually needs to see the newly created order; `SearchOrders` can carry its own index-lag SLO. Document write ACKs, read paths, sessions/versions, failure modes, and stale behavior.

## 29. Summary Checklist When Describing a Guarantee

Before writing “the system is strongly consistent” or “the system is eventually consistent,” answer:

1. **Which operation?** `GetItem`, Query, transaction, search, or dashboard?
2. **Which scope?** Single key/document, partition, collection, transaction, region, or multiple services?
3. **Under what conditions are writes acknowledged?** Replica count, journal, timeout?
4. **Under what conditions do reads run?** Read concern/CL, primary/secondary, index/cache?
5. **Do clients carry sessions or minimum revisions?**
6. **Are there concurrent writers and conditional writes?**
7. **Is lag a hard bound or an observed statistical SLO?**
8. **Does the read path hit derived projections?**
9. **How do network partitions, node crashes, and failovers affect it?**
10. **Are client timeouts and retries idempotent?**
11. **Where is the evidence in docs, runtime configs, and tests?**
12. **What are the explicit exceptions or untested cases?**

If a critical answer is missing, **narrow the claim** rather than assuming the database grants the guarantee automatically.

## 30. Conclusion

**Read configuration and write configuration are two halves of one consistency contract, yet they do not automatically mean the same thing.** Write concern / consistency level defines write acknowledgment conditions, whereas read concern / read preference / sessions and routing govern which versions may be observed. Durability, availability, transaction isolation, and business invariants are separate axes that must be evaluated explicitly.

Quorum formulas clarify replica set overlap, yet never suffice alone to claim linearizability. MongoDB has write/read concerns, read preferences, and causal sessions with specific prerequisites; Cassandra uses consistency levels and LWTs for conditional writes; DynamoDB separates strong base-table/LSI reads from eventual GSIs; Redis pairs atomic commands with replication and persistence carrying distinct guarantees. Caches, search indexes, and multi-region setups make precise scoping even more critical for any claim of “write once, read immediately.”

**A trustworthy guarantee states product and version, operation and scope, write policy, read policy, routing, sessions, concurrency behavior, failure model, exceptions, and verification evidence.** Once those assumptions become an explicit contract, systems can balance latency, availability, and correctness without relying on vague consistency buzzwords.
