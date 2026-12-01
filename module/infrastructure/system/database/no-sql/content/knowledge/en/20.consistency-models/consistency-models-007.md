# Read-Your-Writes, Monotonic Reads, and Session Guarantees

## 1. The Real-World Problem: Saved Successfully, Yet Reloading Shows Old Data

An application backed by NoSQL often keeps multiple replicas for fault tolerance and read scaling. A record may be written to a primary node and replicated to other replicas in the same or different regions. Replicas do not necessarily receive changes at the exact same instant.

Suppose a user changes their display name:

~~~text
09:00:00.000  User edits name from "An" to "An Nguyen".
09:00:00.020  API updates data, returns "Saved successfully".
09:00:00.050  Profile page reloads from replica B.
09:00:00.070  Replica B still returns "An".
09:00:00.120  Replica B finally receives the update.
~~~

Under **eventual consistency**, this can happen if the read request is routed to a lagging replica. Yet from the user's perspective, it is a jarring experience: **they saved successfully, yet cannot see their own change**.

Another problem happens when consecutive reads hit different replicas:

~~~text
Read 1 on replica A: profile.version = 12
Read 2 on replica B: profile.version = 10
~~~

The user saw a newer version and then saw an older version. Even with no writes happening, the session's observed history **went backward in time**.

Two common requirements to prevent these anomalies are:

- **Read-your-writes (RYW):** after a successful write, the same session must observe the effect of that write.
- **Monotonic reads (MR):** once a session has read a newer state, subsequent reads must never revert to an older state in the relevant consistency order.

These are examples of **session guarantees**, designed to make each individual user's experience coherent without necessarily forcing every client across the entire system to see the global latest state instantaneously.

### Lesson Objectives

After this lesson, you will be able to:

1. Accurately describe read-your-writes, monotonic reads, monotonic writes, and writes-follow-reads.
2. Distinguish session consistency from eventual, causal, linearizable, and transactional consistency.
3. Analyze write/read timelines across replicas and pinpoint guarantee violations.
4. Understand how sticky routing, session tokens, watermarks, and causal metadata help preserve session state.
5. Design appropriate read/write paths in MongoDB, Azure Cosmos DB, DynamoDB, Cassandra, and Redis.
6. Avoid confusing data versions with wall-clock timestamps or idempotency keys.
7. Handle caches, failovers, multiple regions, multiple devices, pagination, and token expiration.
8. Write tests and monitoring metrics for session consistency in Java/NoSQL applications.

---

## 2. Recap: What Does Eventual Consistency Allow?

A system with a primary and replicas:

~~~mermaid
flowchart LR
    U["User"] --> API["API"]
    API --> P["Primary / Leader"]
    P --> A["Replica A"]
    P --> B["Replica B"]
    P --> C["Replica C"]
    API --> A
    API --> B
    API --> C
~~~

With asynchronous replication, once the primary accepts an update, some replicas still hold earlier state.

~~~text
Primary:   version 15
Replica A: version 15
Replica B: version 13
Replica C: version 14
~~~

A client reading from B may see 13; a client reading from A sees 15. Once replicas receive the required updates and no new writes arrive, the system converges to an equivalent state under its conflict resolution rules.

**Eventual consistency does not mean data is always wrong or arbitrary.** It simply does not provide immediate cross-operation guarantees while replicas lag.

### 2.1. Different Kinds of Problems

| Symptom | Example | Relevant Guarantee |
|---|---|---|
| Wrote successfully, then read back stale data | Changed name to B, refreshed and saw A | Read-your-writes |
| Saw newer state, then saw older state | Read v12, then read v10 | Monotonic reads |
| Two writes in one session applied out of order | Wrote A then B, yet system applied B before A | Monotonic writes |
| New write fails to reflect just-read data | Read an edit then posted a reply lacking proper causal link | Writes-follow-reads |
| Two clients edit concurrently, one overwrites the other | Both increment counter via read-modify-write | Atomicity/CAS/transactions, not just RYW |
| ACKed write vanishes after failover | Weak-durability primary rolled back | Durability/commit policy, not just session |
| Feed shows record, search does not yet | Search index lags source | Read model sync and session barriers |

Session guarantees focus on **the observation sequence of one logical session**. They do not replace concurrency controls or business data invariants.

### 2.2. What Is a “Session”?

In this lesson, a **session** is a logical sequence of operations by a client/user whose ordering and dependencies the system tracks.

A session may map to:

- A session object in a database driver.
- A sequence of HTTP requests carrying a session token.
- A device or browser tab.
- One user across multiple devices, **if the system actively shares context between them**.
- A backend workflow executing sequential reads and writes.

Never assume “same user account” automatically means every tab, phone, and microservice shares session guarantees. Session scope must be explicitly defined in the architecture.

---

## 3. Exact Definition of Read-Your-Writes (RYW)

**Read-your-writes** guarantees that after a session performs a write considered complete under the contract, subsequent reads in that same session must reflect that write or a valid later state; they must never be served an older state missing that write.

Example:

~~~text
Initial state: profile.name = "An"  (version 5)

Session S:
  W(name = "An Nguyen")          -> success, version 6
  R(profile)                     -> must have version >= 6
~~~

If the read returns version 5, RYW is violated.

### 3.1. Violation Sequence

~~~mermaid
sequenceDiagram
    participant S as Session S
    participant P as Primary
    participant R as Lagging Replica

    S->>P: W(name=B)
    P-->>S: ACK version 6
    S->>R: R(profile)
    R-->>S: name=A, version 5
    Note over S,R: Read-your-writes violation
    P-->>R: Replicate version 6
~~~

### 3.2. RYW Does Not Mean Every Client Sees It Immediately

Suppose:

~~~text
Session S1: W(profile=v6), then R(profile) -> v6
Session S2: R(profile) -> v5 briefly
~~~

If the contract only promises RYW for S1 and eventual visibility for S2, this scenario does not violate the contract.

**RYW is a per-session guarantee**, not global strong consistency by default.

### 3.3. RYW Does Not Mean Reading Back the Exact Bytes Written

Suppose session S writes version 6. Afterward another client validly writes version 7. S reads version 7. That can be completely valid because version 7 is a newer state incorporating/following that update chain.

Distinguish:

- **The written state or a newer state in recognized order:** can be valid.
- **An older state missing the session's own completed write:** invalid under RYW.

In systems with conflict resolution, version 7 might even overwrite some fields from version 6. Thus RYW does not mean a session's field values stay unchanged forever despite other valid writes. The guarantee must be understood in terms of version/order and update semantics.

### 3.4. A Write With Unknown Outcome

If a client hits a timeout instead of an ACK, you cannot assume the write committed. RYW applies to writes confirmed complete under the contract; requests with an **UNKNOWN** outcome must be reconciled or retried idempotently.

Never “fake” RYW by echoing back user input while the DB has not confirmed source persistence and claiming the write is durable.

---

## 4. Exact Definition of Monotonic Reads (MR)

**Monotonic reads** guarantees that once a session has observed a state/version, subsequent reads must never return an **older** state in the relevant consistency order.

Example:

~~~text
Session S:
  R(order) from replica A -> version 12
  R(order) from replica B -> version 10   X
~~~

The second read regressed from 12 down to 10: a monotonic reads violation.

### 4.1. Timeline

~~~mermaid
sequenceDiagram
    participant S as Session S
    participant A as Replica A
    participant B as Replica B

    S->>A: Read order
    A-->>S: version 12
    S->>B: Read order
    B-->>S: version 10
    Note over S,B: Monotonic reads violated
~~~

### 4.2. “Monotonic” Does Not Mean Numeric Values Always Increase

Suppose an app displays a balance:

~~~text
balance = 1.000.000, version 20
balance =   900.000, version 21
~~~

Version 21 is **newer** than version 20 even though the balance decreased. Monotonic reads concerns **observed state order**, not business fields increasing numerically.

Similarly, if an Order transitions from `PAID` to `REFUNDED`, the session must see the newer `REFUNDED` state even though “order status” has no numeric ordering.

### 4.3. Monotonic Reads Does Not Require the Global Latest Copy

~~~text
Latest committed version on primary: 15
Version session previously saw:       12
Serving replica:                      13
~~~

Reading version 13 satisfies MR because it does not go backward from 12, even though it is not 15 yet.

This differs from a strong guarantee like linearizable reads, which enforces real-time precedence per the model's definition.

### 4.4. Multiple Records and Incomparable Versions

In distributed systems with concurrent writes, not all versions form a single global linear sequence. Two concurrent states may have no simple “which is newer” ordering.

For one object with a reliable version sequence, `version >= seenVersion` works well. Across multiple partitions/keys or concurrent writers, you need metadata like **causal history, vector clocks, or DBMS-managed tokens**; comparing timestamps or version numbers across separate objects is usually insufficient.

### 4.5. Monotonic Reads and Deletes

If a session observed a tombstone / deleted record at version 12, a later read from a lagging replica must not “resurrect” the document at version 10.

Deletion state must therefore participate in version/causal ordering. Physical TTL expiry or cache eviction alone does not guarantee MR.

---

## 5. The Other Two Guarantees: Monotonic Writes and Writes-Follow-Reads

The classic session guarantees suite comprises four properties:

| Guarantee | Abbreviation | Meaning |
|---|---|---|
| Read-your-writes | RYW | A session reads its own completed writes |
| Monotonic reads | MR | A session never reverts to state older than already read |
| Monotonic writes | MW | Writes from the same session apply in session order |
| Writes-follow-reads | WFR | A session's subsequent write is ordered after writes it previously observed via reads |

The first two focus on **reads**; the latter two preserve **causal ordering of writes**.

### 5.1. Monotonic Writes (MW)

Suppose a user edits the same profile twice:

~~~text
Session S:
  W1: displayName = "An N."
  W2: displayName = "An Nguyen"
~~~

If a replica applies W2 before W1, the final state reverts to the older name.

MW requires S's writes to process in logical order: **W1 before W2**, never inverting the session's own write order.

MW does not mean a session can fire arbitrary concurrent writes and expect the system to guess intent. Without clear ordering between concurrent requests, the application must sequence or synchronize them explicitly.

### 5.2. Writes-Follow-Reads (WFR)

Suppose a user reads post version 9 and writes a comment about it:

~~~text
S:
  R(post) -> version 9
  W(comment = "I agree with the change above")
~~~

WFR requires the comment write to be ordered **causally after** the post state that was read. A replica must not apply the comment without its required causal dependencies and treat that history as completely independent.

This matters for:

- Comments/replies referencing just-read content.
- Workflows triggered after reading approval status.
- Dependent updates across multiple documents.
- Actions taken based on a just-read config or permission.
- Multi-step collaborative systems across replicas.

### 5.3. RYW vs. WFR

- **RYW:** I write A, then I read A; I must see what I just wrote.
- **WFR:** I read A written by someone else, then I write B; B must be ordered after the dependencies observed from A.

A system with good RYW that neglects WFR can still produce cross-object causal anomalies.

### 5.4. Why Consider All Four?

A typical session executes a sequence:

~~~text
Read profile
Update profile
Read profile
Read post
Write comment
Read comment
~~~

Fixing a single read-after-write step is insufficient if writes in the same session reorder or if new writes ignore data just read.

**Together, the four session guarantees keep a single session coherent in a distributed system**, yet they do not automatically guarantee linearizability/serializability across all clients, keys, and transactions. System-wide causal consistency also depends on how causal relationships propagate across sessions.

---

## 6. Relationship With Causal Consistency

**Causal consistency** ensures causally related operations are observed in an order compatible with their cause-and-effect relationship. Independent/concurrent operations need not share a single global order.

The *happens-before* relation can include:

1. Sequential operations within one session.
2. A write observed by a read.
3. A new operation occurring after that read.
4. Transitive closure of these links.

Example:

~~~text
A: publishes post P
B: reads post P
B: writes comment C about P
C: reads comment C
~~~

If the system tracks full causality, C should not see comment C in a state where P has not yet been acknowledged under the system's causal rules.

### 6.1. Causal Does Not Mean All Operations Share a Total Order

Two independent users write two comments simultaneously. There need not be a single global order between them if they have no dependency. Causal consistency protects **real dependencies**, without forcing every concurrent write into one instantaneously shared sequence across all nodes.

### 6.2. Session Guarantees Are a Per-Session View

One session can require RYW/MR/MW/WFR while other sessions still see data at different times. To support cross-client causal consistency, the system must carry **causal context** from one session to dependent operations and preserve it across session hops, processes, or service boundaries.

### 6.3. Does Not Imply Transaction Isolation

Causal consistency does not automatically solve:

- Two clients decrementing the last unit of stock concurrently.
- Lost updates in read–modify–write on one document.
- Write skew between two records.
- Uniqueness constraints.
- All-or-nothing multi-document transactions.
- Linearizable compare-and-set requirements.

Those problems require **atomic conditional writes, CAS, transactions, and business invariants**.

---

## 7. Comparing Consistency Models in One Table

| Model / Guarantee | Example Requirement | Not Necessarily Provided |
|---|---|---|
| Eventual consistency | Replicas eventually converge if updates stop | Immediate RYW/MR without extra mechanisms |
| Read-your-writes | After saving, the same session never reads pre-write state | Immediate visibility to other clients |
| Monotonic reads | A session that saw v12 never reads v10 later | Always reading the global latest copy |
| Monotonic writes | A session's second write cannot apply before its first | Multi-record transactions |
| Writes-follow-reads | New writes respect data already read by the session | Global order for concurrent writes |
| Causal consistency | Causal dependencies hold when observed | Real-time total order across all operations |
| Linearizability | Operations appear to take effect at a point between invocation and response | Multi-key transaction atomicity if DB is only per-key linearizable |
| Serializability | Transactions match some serial schedule | Real-time order unless strict serializability is requested |
| Single-key strong read | Reads latest value per service contract | Cross-key/cross-region causal consistency by default |

The rows do not form **a single linear strong-to-weak ladder**; different models constrain different relationships. In particular, distinguish **object/transaction scope** for serializability and linearizability.

### 7.1. Three Questions to Vet Any Solution

When someone says “this system supports session consistency,” ask:

1. **Scope:** one key, partition, collection, region, or multiple services?
2. **Preconditions:** does it require a session SDK/token, specific read/write concerns, or the same client instance?
3. **Failure handling:** if a replica has not caught up, does the request wait, forward, retry, or fail?

Without answering those three questions, you cannot evaluate the guarantee in a real architecture.

---

## 8. Session Context: How Does the System Track What Has Been Read and Written?

A system must know **which versions a session has observed or produced** so it never serves older data.

Conceptual model:

~~~json
{
  "sessionId": "s-42",
  "minimumVisibleVersions": {
    "profile:user-42": 12,
    "order:order-9001": 7
  },
  "lastWriteSequence": 1842
}
~~~

This is an **illustration of logical metadata**, not a universal token schema usable across every DBMS.

In real systems, context may be represented via:

- Commit sequence numbers or log sequence numbers (LSNs).
- Logical clocks / hybrid logical clocks.
- Vector clocks or vector timestamps.
- Per-partition version tokens.
- Cluster time / operation time.
- Opaque session tokens generated by the database or SDK.
- Scoped replication stream cursors or watermarks.

### 8.1. Read Barriers

A session saw version 12 of record X. When a request reaches replica B, B only has version 10.

To preserve MR, the system has three valid options:

1. **Wait** for B to catch up to at least 12.
2. **Route** the request to another replica that meets the watermark.
3. **Fail with a timeout/unavailability error** so the client can retry or handle the fault.

Returning version 10 violates MR.

### 8.2. Write Barriers

A session reads version 12 of one key, then writes another record depending on it. The system may need to attach **causal context** to the write and ensure the target node has the relevant dependencies applied.

A `minVersion=12` only makes sense when you know **which object/version stream** it belongs to. Never compare version 12 of the Profile table with version 12 of the Orders table as if they shared one global sequence.

### 8.3. Metadata May Be a Vector, Not a Single Number

If a session spans two partitions:

~~~text
Partition P: observed version 31
Partition Q: observed version 14
~~~

A single scalar watermark only works if the DBMS maintains a compatible global sequence. Otherwise, a causal vector or opaque multi-partition token is needed.

### 8.4. Wall-Clock Timestamps Are Not Automatically Causal Versions

Nodes can have clock skew. Putting `Date.now()` or `System.currentTimeMillis()` in a header and telling replicas “read >= this timestamp” does not build a reliable consistency protocol unless timestamps tie directly to engine commit order.

Even with timestamp-based last-write-wins, wall-clock values and causal order need not align. Always use DBMS-defined metadata rather than inventing a wall-clock session token.

---

## 9. Implementation Strategies for Session Guarantees

### 9.1. Read and Write on the Same Primary or Leader

A pragmatic approach for a session:

~~~text
WRITE -> primary A
READ  -> primary A
~~~

If the primary retains committed writes and the read path exposes updated state, RYW is much easier to satisfy than reading from asynchronous replicas.

Pros: simple routing.

Trade-offs:

- Extra read load on the primary.
- Higher latency for distant clients.
- Does not protect against uncommitted writes rolling back on failover.
- Does not create a causal session across multiple partitions/services.
- Requires understanding actual DBMS read/write consistency levels.

### 9.2. Sticky Sessions / Replica Affinity

Routing a session's requests to the same replica avoids new-then-old reads as long as that replica advances monotonically.

However:

- If writes hit primary A while sticky reads hit lagging replica B, RYW can still fail.
- If replica B is replaced, the session might hit older replica C without a watermark.
- A replica may resync/roll back after a failure.
- Load-balancer sticky cookies know nothing about causal dependencies.

**Sticky routing is an operational optimization, not full proof of session consistency.**

### 9.3. Session Tokens

Write/read responses can return a token representing the observed watermark. Clients pass it on the next request:

~~~text
POST /profiles/me
  -> ACK, Session-Consistency: opaque-token-T12

GET /profiles/me
  Session-Consistency: opaque-token-T12
  -> Wait/route to replica >= T12
~~~

This is an **application-designed API illustration**, not a standard header across all DBMSs.

Benefits:

- Sessions can roam across multiple API servers.
- Load balancers are not forced to pin to one host.
- Causal boundaries can span requests when tokens propagate cleanly.

Risks:

- Tokens get dropped across redirects, new tabs, or calls to other microservices.
- Tokens may only be valid within one partition/region or TTL.
- Clients must not forge tokens to escalate privileges.
- Tokens may embed sensitive metadata.
- Lagging replicas can cause long waits or timeouts.

### 9.4. Strong Reads for Sensitive Requests

Some engines allow strongly consistent reads on base tables/keys. An API can use that route right after a write instead of querying an eventual index/replica.

This is often simpler than custom causal tokens when the requirement is just “read back one item right after saving.” Yet it does not solve multi-key, cross-region, or search-index lag.

### 9.5. Client-Side Overlay / Optimistic UI

After the API ACKs, the frontend can temporarily display the newly submitted local state while replicas catch up.

This is a **UX technique**, not a database consistency guarantee. If the source write did not commit or rolled back, the UI can display phantom state.

For critical data, distinguish:

- `PENDING` — operation not yet confirmed.
- `SAVED` — source confirmed per contract.
- `SYNCING` — read model/replica still catching up.
- `FAILED` or `UNKNOWN` — requires error handling/reconciliation.

### 9.6. Hybrid Mechanisms

A system may combine strategies:

- Use session tokens to prefer the nearest replica.
- Wait briefly if below the watermark.
- If too slow, fall back to the primary or return a clear error.
- Use temporary UI/cache overlays to avoid visual regressions.
- Use strong reads only for checkout/allocation, and eventual reads for feeds.

Select the mix according to **latency, correctness, and cost SLOs**.

---

## 10. Java: Modeling Application-Layer Session Watermarks

For an API managing session versions explicitly, we might model:

~~~java
public record SessionWatermark(
    String scope,
    long minimumVersion
) {}

public record VersionedProfile(
    String userId,
    String displayName,
    long version
) {}
~~~

A conceptual interface:

~~~java
public interface VersionedProfileStore {
    VersionedProfile update(
        String userId,
        String newName,
        String requestId
    );

    VersionedProfile readAtLeast(
        String userId,
        long minimumVersion
    );
}
~~~

`readAtLeast` here is a **hypothetical API**, not a built-in method in NoSQL Java drivers.

### 10.1. Carrying the Watermark

~~~java
VersionedProfile saved = store.update(
    "user-42",
    "An Nguyen",
    "update-profile-9001"
);

// Once version 12 is known, this session must not
// read back version 11 or 10 within the guaranteed scope.
long minVersion = saved.version();

VersionedProfile visible = store.readAtLeast(
    "user-42",
    minVersion
);
~~~

A valid implementation must wait, route, or fail when the target reader lacks the version. It must never read version 10 and spoof `visible.version = 12` in the response without matching content.

### 10.2. Advancing the Watermark After Every Read

If the session reads version 15 on a later request, the watermark must advance:

~~~java
long nextMinimum = Math.max(minVersion, visible.version());
~~~

`Math.max` is valid only when versions form a monotonic order **within a single scope** without incomparable concurrent branches. Never combine versions of independent keys this way.

### 10.3. Behavior When Replicas Cannot Keep Up

Pseudocode:

~~~java
ReadResult readWithSession(
    ResourceKey key,
    ConsistencyContext context,
    Duration timeout
) {
    // 1. Identify scope and minimum required version.
    // 2. Select an eligible replica, or wait for replication.
    // 3. If state meeting the watermark is read -> return data.
    // 4. On timeout -> controlled fallback
    //    or report cannot_satisfy_consistency.
    // 5. Never return older state stamped with a newer token.
    throw new UnsupportedOperationException("Illustrative API");
}
~~~

Avoid rolling custom session consistency if your DBMS/SDK already provides trusted session tokens and causal sessions; prefer the native product contract.

---

## 11. MongoDB: Causally Consistent Sessions

MongoDB supports driver sessions; a session configured as **causally consistent** provides session guarantees when MongoDB's documented conditions are met.

### 11.1. Key Conditions

To obtain full causal guarantees as documented by MongoDB, you typically need:

- A **client session** with `causallyConsistent = true`.
- Reads in the session using **read concern `majority`**.
- Writes in the session using **write concern `majority`**.
- Operations in the session executed **sequentially in logical order**, without sharing one session across uncontrolled concurrent operations.
- Infrastructure, driver, and server supporting the feature and semantics.

Omitting appropriate read/write concerns while merely creating a variable named `session` is not enough to claim full causal guarantees.

### 11.2. Java MongoDB Driver

~~~java
import com.mongodb.ClientSessionOptions;
import com.mongodb.ReadConcern;
import com.mongodb.WriteConcern;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;

public final class ProfileExample {

    public void updateThenRead(MongoClient mongoClient) {
        MongoDatabase database = mongoClient.getDatabase("app");

        MongoCollection<Document> profiles = database
            .getCollection("profiles")
            .withReadConcern(ReadConcern.MAJORITY)
            .withWriteConcern(WriteConcern.MAJORITY);

        ClientSessionOptions options = ClientSessionOptions
            .builder()
            .causallyConsistent(true)
            .build();

        try (ClientSession session = mongoClient.startSession(options)) {
            profiles.updateOne(
                session,
                Filters.eq("_id", "user-42"),
                Updates.set("displayName", "An Nguyen")
            );

            Document profile = profiles
                .find(session, Filters.eq("_id", "user-42"))
                .first();

            System.out.println(profile);
        }
    }
}
~~~

This snippet illustrates **sharing a session with appropriate concern levels**. Production code must handle timeouts, write failures, missing records, retryable writes, and session lifecycles.

This is not a multi-document transaction. A causal session preserves observation ordering under MongoDB's contract, yet **does not turn two independent updates into one atomic transaction**.

### 11.3. Operations Must Be Sequential

Conceptual mistake:

~~~text
Same ClientSession
  Task A: update profile
  Task B: read profile concurrently
```

Without a real sequential ordering between read and write, you cannot expect the session to guess which request should see which. MongoDB sessions also have thread-safety/concurrency limits; follow driver guidelines.

Better:

~~~text
Await update acknowledgement
    ->
Read in session with updated causal context
~~~

### 11.4. Causal Sessions and Read Preference

When reading from an eligible replica, causal metadata can cause the server to wait until required data is present rather than returning a stale snapshot, depending on DBMS mechanics. Yet choosing `secondary` does not mean secondaries always respond instantly.

Monitor latency and timeouts during replica lag; never turn a session guarantee into a claim that “reading from secondaries is always faster.”

### 11.5. Sessions and Transactions Are Not the Same

| Causal Session | Multi-Document Transaction |
|---|---|
| Tracks ordering / causality across operations | Groups operations into an atomic commit/abort unit |
| Can span many sequential reads/writes | Has specific transaction scope and limits |
| Does not make multi-document writes atomic | Provides atomicity per MongoDB's contract |
| Does not prevent all lost updates | May still need CAS / unique constraints depending on invariants |
| Provides RYW/MR/MW/WFR when conditions hold | Solves a different class of consistency problems |

---

## 12. Azure Cosmos DB: Session Consistency and Session Tokens

Azure Cosmos DB is a classic example offering **Session consistency** as a first-class service consistency level.

Under this model, a single client session receives guarantees including:

- Read-your-writes.
- Monotonic reads.
- Monotonic writes.
- Writes-follow-reads.

Meanwhile, other clients/sessions observe changes with bounded/eventual lag per contract rather than everyone seeing one session's writes instantaneously.

### 12.1. Session Tokens

The SDK manages a **session token** reflecting the progress the client has observed. Subsequent requests pass that token to request the matching consistency point.

Conceptual example:

~~~text
Client A:
  Write profile -> receive token T12
  Read profile with T12 -> read version >= required state

Client B:
  No token from A
  Read profile -> may temporarily observe older state
~~~

This is a conceptual model, not exact header or SDK syntax.

### 12.2. Opening the App on Another Device

A user saves their profile on their phone and immediately opens their laptop. Two separate devices do not share a session token by default.

To provide cross-device RYW, the system can:

- Pass consistency context via a controlled backend/auth path.
- Use a stronger read path if supported by the service and required by contract.
- Wait for relevant replicas to catch up.
- Query an authoritative API when immediate visibility is required.

Never share or copy tokens arbitrarily across users/tenants. Tokens serve consistency, **not authorization**.

### 12.3. Partition Scope

Session tokens and read watermarks are scoped by the service's partitioning/replication mechanics. Never assume a single integer token compares across all collections, containers, or partitions.

For cross-partition queries, understand how the SDK handles consistency context and its limitations. If an application passes tokens manually, respect the official format and scope—never parse version numbers out of opaque tokens.

### 12.4. Client SDK and Lifecycle

SDKs manage tokens automatically when reusing a long-lived client instance. If you recreate clients per HTTP request or route requests across servers that do not share session context, verify whether the desired session guarantee actually holds.

Practical point: **proper client reuse and token management** can be a correctness requirement, not just connection pooling optimization.

### 12.5. When Replicas Cannot Meet the Token

A read requiring a session watermark not yet present on a replica must not silently return stale data and report success if RYW/MR is promised. Depending on SDK/service, the read path may wait, retry, reroute, or fail. Measure latency and handle this error in the API.

---

## 13. DynamoDB: Base-Table Strong Reads vs. Eventual GSI Reads

DynamoDB lets you request **strongly consistent reads** for supported reads on base tables and local secondary indexes within documented scope. Global Secondary Indexes (GSIs) use **eventually consistent reads**.

### 13.1. A Real-World Problem

~~~text
T0: PutItem succeeds on Orders base table.
T1: API queries GSI status=CREATED.
T2: GSI has not received the update yet, returns empty list.
T3: GSI catches up, item appears.
~~~

If a client just created an Order and wants to view it immediately, reading from a GSI can break application-level RYW expectations.

### 13.2. Reading Directly from the Base Table

AWS SDK for JavaScript v3 example:

~~~javascript
import { GetCommand } from "@aws-sdk/lib-dynamodb";

const result = await documentClient.send(new GetCommand({
  TableName: "Orders",
  Key: { orderId: "order-9001" },
  ConsistentRead: true
}));

console.log(result.Item);
~~~

`ConsistentRead: true` provides strong-read semantics on supported DynamoDB paths, assuming the write completed successfully, the read runs in the appropriate region/scope, and no other valid write modified the state.

When you already have `orderId`, a strongly consistent `GetItem` is usually far better than querying an eventual GSI just to confirm a newly created record.

### 13.3. You Cannot Apply `ConsistentRead: true` to a GSI

GSI reads do not support base-table strong consistency. Trying to request strong reads on a GSI will not fix GSI replication lag.

Alternative strategies:

- After create, return the Order directly from the confirmed write result.
- Read-after-write by base-table key with strong reads.
- Use a read model while waiting for the corresponding version.
- Design UX indicating indexing is updating if business rules allow.
- Model primary-key access patterns for flows requiring strong consistency.

### 13.4. Global Tables and Multi-Region

When data replicates across regions, global table modes carry their own semantics. A strong read in Region A does not automatically provide all guarantees expected by a request in Region B if cross-region replication is asynchronous under that configuration.

Analyze cross-region read-after-write under **the specific multi-region mode**. Never extrapolate single-region strong reads into global linearizability across all regions.

### 13.5. Strong Reads Do Not Give a Universal Application Session Token

DynamoDB offers per-API read consistency options, yet does not provide a built-in “universal causal token spanning GSIs, caches, search, and all regions” in place of application design.

If a workflow spans multiple read models, define explicit version/consistency barriers or re-verify at the source.

---

## 14. Cassandra: Quorum Overlap Is Not a Complete Causal Session

Cassandra typically serves reads/writes through a coordinator with a **consistency level (CL)** such as `ONE`, `LOCAL_QUORUM`, `QUORUM`, or `ALL`.

### 14.1. Reading from a Single Replica

Suppose RF=3:

~~~text
Replica A: version 8
Replica B: version 7
Replica C: version 6
~~~

A write of version 8 is acknowledged by one replica, and a subsequent CL `ONE` read hits B and sees version 7. If the app contract requires RYW, this is a risk to address.

### 14.2. Quorum Reads and Writes

Under suitable assumptions with \(RF=3\), choosing \(W=2\) and \(R=2\) ensures intersecting replica sets:

\[
R+W>RF.
\]

This lowers stale-read risk when paired with appropriate read/repair and conflict resolution. Yet you must not claim from the formula alone that **full RYW/MR/MW/WFR holds across every partition, datacenter, and failure scenario**.

### 14.3. Practical Limits

- Cassandra uses timestamps/versions and specific conflict resolution rules.
- `LOCAL_QUORUM` applies within the configured local datacenter, not all DCs.
- Reads/writes in other datacenters may observe replication lag.
- A write that fails or times out may still apply on some replicas.
- Multi-partition operations are not serializable transactions.
- Querying materialized views or secondary read models adds lag.
- Multiple requests from one client must actually be sequenced to achieve MW/WFR.

### 14.4. Application-Layer Session Guarantees

To achieve RYW/MR across regions or read models, you can:

1. Capture version/causal context upon write success.
2. Propagate that context across the session.
3. Require read paths to serve only states meeting the known watermark.
4. Wait or switch read routes when a replica lags behind.
5. Bound timeouts to avoid infinite retry loops.
6. Reconcile unknown outcomes after write timeouts.

That requires explicit application design—it does not come free just from setting `QUORUM` on every query.

---

## 15. Redis: Fast Primary Reads, Potentially Stale Replicas

Redis typically uses a primary accepting writes and replicas following asynchronously depending on topology/configuration.

### 15.1. An RYW Violation Example

~~~text
Client:
  SET profile:42 "An Nguyen" -> ACK on primary
  GET profile:42 -> load balancer picks lagging replica
  Result: "An"
~~~

If every session read hits the primary holding the update and no failover loses the write, RYW is easier to meet. Yet replica lag introduces violations if reads route across replicas carelessly.

### 15.2. `WAIT` Does Not Equal System-Wide Causal Consistency

Redis's `WAIT` command waits for a specified number of replicas to acknowledge receipt of prior writes per command semantics. However:

- Waiting for replicas to receive bytes does not force fsync on replicas.
- It does not sync external services like MongoDB, search, or other caches.
- It does not automatically give every client reading any replica RYW.
- It does not eliminate failover/rollback risks under topology and persistence rules.

### 15.3. Persistence Differs from Session Guarantees

AOF/RDB aids crash recovery without preventing reads from a lagging replica. Conversely, reading the newest value in primary RAM does not prove durability across power loss.

**Visibility and durability must be evaluated separately.**

### 15.4. When Redis Is Used Only as a Cache

An app may keep the source of truth in a durable DB while Redis serves cached reads. After a write:

- Invalidate relevant cache entries.
- Update or version cache entries per protocol.
- Prevent stale cache entries from overwriting newer values.
- For critical RYW, read the source or require the cache entry to meet the seen version.

Asynchronous cache invalidation can cause API-level RYW violations even when the source database handles RYW well.

---

## 16. Session Guarantees Across API Gateways, Caches, and Microservices

A large application spans multiple layers:

~~~mermaid
flowchart LR
    User["User"] --> Gateway["API Gateway"]
    Gateway --> Profile["Profile Service"]
    Gateway --> Feed["Feed Service"]
    Profile --> Source["Source Document DB"]
    Profile --> Cache["Redis cache"]
    Source --> Stream["CDC / Outbox"]
    Stream --> Search["Search index"]
    Feed --> Search
~~~

Suppose a user changes their name:

1. Profile Service writes successfully to the source DB.
2. Response returns “Saved.”
3. Feed Service reads an un-updated read model / search index.
4. Feed still shows the old name.

**The source DB's session guarantees do not automatically travel through CDC, caches, and search.**

### 16.1. Product-Level RYW Requires Tracking Actual Read Sources

Map which APIs can return data from:

- Primary.
- Secondary.
- Cache.
- Search/index.
- Data warehouse.
- Materialized view.
- CDN or application memory.

One screen with five widgets may read from five sources with five different lag profiles. “Same user session” does not automatically keep all five sources aligned.

### 16.2. Versions in Events and Read Models

One design pattern:

~~~json
{
  "userId": "user-42",
  "profileVersion": 18,
  "displayName": "An Nguyen"
}
~~~

If the CDC update carries `profileVersion=18`, the search index can store that version. A read route for a session with watermark 18 knows an index hit at version 16 is too stale.

Yet multi-field read models need compatible version/causal semantics: never use one arbitrary integer to summarize unrelated cross-table dependencies.

### 16.3. Read Fallback When Views Lag Behind

Example:

~~~text
GET /me
  desiredProfileVersion = 18

Read cache:
  cacheVersion = 16 -> insufficient

Read authoritative DB:
  version = 18 -> return result
~~~

This preserves RYW at the cost of extra load on the source. Budget fallback rates and retries carefully so peak traffic does not stampede back to the primary and overload it.

### 16.4. Securing Session Consistency Tokens

When using session-token headers:

- Authenticate user/tenant before applying the token.
- Never treat the token as authorization.
- Never use User A's token to read User B's data.
- Prevent cross-scope replay.
- Sign or encrypt application-managed tokens if needed.
- Avoid logging tokens containing sensitive metadata.
- Enforce size, lifetime, and schema-version bounds.
- Prevent clients from inflating `minimumVersion` to an unreachable number to trigger denial-of-service waiting.

Prefer opaque tokens defined by your DBMS/SDK whenever supported.

---

## 17. How Long Does a Session Last and How Does It End?

### 17.1. One HTTP Request Is Not the Whole User Session

If every request opens a fresh DB client/session and discards it, session context disappears between turns:

~~~text
Request 1: write -> DB session A (closed)
Request 2: read  -> DB session B (unaware of what A saw)
~~~

This drops product-level RYW/MR depending on DBMS/SDK and read routing.

### 17.2. Multiple Browser Tabs

Two tabs may share a login cookie without sharing causal watermarks. Tab 1 saw version 18 while Tab 2 reads version 16.

If monotonic reads is required **across the whole user in one browser**, share context appropriately across tabs or use a strong read path. If each tab is treated as an independent session, temporary differences may be acceptable if documented.

### 17.3. Switching Devices

A user edits their profile on mobile and opens their laptop. Cross-device RYW requires forwarding context or using a read path reflecting server-recorded visibility.

A token stored locally on a phone does not magically appear on a laptop.

### 17.4. Sessions Lost on Service Restarts

If session watermarks live only in an API instance's RAM, rolling deployments or failovers route the next request to another server lacking the watermark. You need:

- Tokens carried with requests.
- A shared session store with suitable durability/consistency.
- Strong read routes when necessary.
- Or an explicit contract scoping session guarantees to that lifecycle.

### 17.5. Token Expiration

Session tokens can expire or become invalid after topology/schema/partition changes depending on the service. Define explicit fallback behavior: refresh context cleanly, fall back to a strong source, or return a retryable error; **never silently serve older data while still claiming MR**.

---

## 18. Monotonic Reads in Practice: Caches, Paging, and Deletions

### 18.1. Cache Returning an Older Version

~~~text
10:00:00  DB returns version 20
10:00:01  Next request hits Redis cache at version 18
~~~

If both belong to an MR session, the second read must reject the stale cache entry or fetch at least version 20.

### 18.2. Pagination Is Not Automatically Stabilized by MR

A paginated feed:

~~~text
Page 1: 20 latest events
Page 2: next 20 events
~~~

Monotonic reads prevents jumping back to an older replica, **yet does not create an immutable snapshot** across both pages.

If new items arrive between requests or sort keys shift, offset pagination can duplicate or skip rows. Stable pagination needs snapshot reads, consistent cursors, or domain watermarks beyond MR.

### 18.3. Deletes and Tombstones

A session saw a record deleted at version 22. Later a stale replica returns version 20: that is “resurrection” violating MR.

Maintain delete markers/tombstones and versions. Early physical deletion or lost delete metadata makes custom layers unable to distinguish “never existed” from “already deleted.”

### 18.4. Aggregated Data

If a dashboard shows today's revenue from a materialized view, seeing total version 40 and then version 37 violates MR per contract. Yet never infer MR from revenue going up or down: total revenue can validly drop after a refund.

**Version/causal order**, not numeric value direction, is the true basis.

---

## 19. Read-Your-Writes Does Not Prevent Lost Updates

Suppose inventory has `available=1`.

Two clients:

~~~text
Client A: reads 1
Client B: reads 1
Client A: sets available=0, creates reservation A
Client B: sets available=0, creates reservation B
~~~

Each client reads back its own write (satisfying RYW), yet the system created **two reservations for one unit**.

The bug is **non-atomic check-then-act**. You need:

- Conditional updates: decrement only if sufficient.
- CAS/versions to detect concurrent changes.
- Transactions protecting both counter and reservation records.
- Proper invariant and retry design.

### 19.1. MongoDB Conditional Update Example

~~~javascript
const result = db.inventory.updateOne(
  {
    _id: "sku-42",
    available: { $gte: 1 }
  },
  {
    $inc: { available: -1, held: 1 }
  }
);

if (result.modifiedCount !== 1) {
  // Insufficient stock or resource does not exist.
}
~~~

The predicate and update on one document execute atomically under MongoDB semantics. Yet if a separate reservation document must also be created, a transaction or recovery protocol is still required.

### 19.2. RYW Does Not Prevent Write Skew

Two staff members read a system-wide constraint and update two different records; even though each sees their own write, the constraint can break without proper transaction isolation.

**Session consistency solves one class of observation anomalies, not all data invariants.**

---

## 20. Durability and Failover: Having Seen It Does Not Mean It Survived

A scenario:

~~~text
T0: Primary A receives write version 12.
T1: A ACKs without strong commit/durability policy.
T2: Session reads from A -> sees version 12.
T3: A crashes; replica B becomes leader with version 11.
~~~

If write 12 was not part of committed durable history and rolled back, the system cannot simply “wait for B to reach version 12” because version 12 may never exist in the new history.

### 20.1. Guarantees Must Be Paired Properly

For RYW/MR to hold reliably across failovers, you need:

1. Writes ACKed under appropriate **durability/replication commitments**.
2. Session context tracking completed writes/reads.
3. Failover protocols preserving committed writes per contract.
4. Post-failover read paths still honoring session watermarks/causal context.
5. Error reporting or reconciliation if watermarks cannot be met, rather than serving invalid state.

### 20.2. Unknown Write Outcomes

A client can time out after a write either committed or did not. Retrying with a new ID risks duplicates; reading a stale replica risks wrongly concluding it never happened.

Use **idempotency keys / conditional writes** and read the source at sufficient consistency to verify the outcome.

### 20.3. Session Tokens Are Not Durability Certificates

A token saying “this session saw version X” does not make version X survive node or region loss. Durability must come from the DBMS and independent ACK guarantees.

---

## 21. Multi-Region: Users Moving Between Regions

Suppose a platform has Region A in Asia and Region B in Europe. A user writes in A, then a read routes to B.

~~~text
Region A: version 30
Region B: version 28
Session watermark: version 30
~~~

To preserve RYW, B must not serve version 28 to the session that wrote 30. Options:

- Route the session back to A.
- Wait for B to catch up to the required mark.
- Use a service/read mode offering stronger cross-region consistency per contract.
- Return an error or retry signal if unfulfillable.

### 21.1. Latency and Availability

During a cross-region network partition:

- Reading B immediately risks stale data.
- Waiting for B to catch up hangs until timeout.
- Routing back to A may be unreachable.
- Rejecting reads temporarily preserves MR/RYW at the cost of availability.

This is a deliberate architectural trade-off, not a bug a single config line can erase.

### 21.2. Multi-Region Write Contention

If both A and B accept concurrent writes to the same key, conflict resolution may produce states without a simple scalar version order. Session consistency must then align with the service's multi-master semantics and conflict-resolution policy.

Never treat physical wall clocks in Regions A and B as a causal total order without an underlying protocol.

### 21.3. Token Scope

A session token may only be valid per partition or within one service scope. Across region switches, SDKs or applications must follow official documentation rather than assuming every region honors every token in every mode.

---

## 22. API Contract: When to Return `SAVED` vs. `PENDING`?

A profile-update API might look like:

~~~http
PATCH /me/profile
Content-Type: application/json
Idempotency-Key: profile-update-9001

{
  "displayName": "An Nguyen"
}
~~~

Illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Session-Consistency: opaque-scope-version

{
  "userId": "user-42",
  "displayName": "An Nguyen",
  "sourceVersion": 18,
  "status": "SAVED"
}
~~~

The header name `Session-Consistency` is an **illustrative application header**, not a universal standard header across databases.

### 22.1. Three Distinct States

- **Accepted / PENDING:** request accepted, commit not yet confirmed.
- **SAVED:** source confirmed under write/durability contract.
- **VISIBLE:** the read path used by the session now meets the desired watermark.

Many products merge `SAVED` and `VISIBLE` when reading from a strong source. With asynchronous read models, surfacing clearer states improves UX.

### 22.2. GET Carrying Consistency Context

~~~http
GET /me/profile
Session-Consistency: opaque-scope-version
~~~

If a replica only has version 16 while the token requires 18, the backend can wait, internally redirect to the source, or return an error per contract. It should not return version 16 and claim success under an RYW/MR promise.

### 22.3. Separating `Idempotency-Key` and Session Tokens

These metadata headers serve distinct roles:

| Metadata | Purpose |
|---|---|
| `Idempotency-Key` | Identifies identical write intent across retries |
| `Session-Consistency` | Tracks observed/written watermark to block read regressions |
| `ETag` / version | Conditional updates, detecting concurrent changes |
| Correlation/trace ID | Distributed request tracing |

Never use a session token as a uniqueness key, and never use a single-resource ETag as a system-wide causal context without protocol support.

---

## 23. Testing Read-Your-Writes and Monotonic Reads

Measuring average latency alone misses session anomalies. Record **operation histories** with request/session IDs and returned versions.

### 23.1. Testing RYW

1. Create a fresh key and session S.
2. S writes value/version v1.
3. Only once the write is confirmed successful, S reads the same key via the production API path.
4. Assert the read does not return pre-v1 state in valid order.
5. Repeat across load balancers, replicas, and caches.
6. Test across reconnects or API-instance switches if session scope covers them.

Pseudocode:

~~~java
String sessionId = "session-42";

WriteResult write = api.updateProfile(
    sessionId, "user-42", "An Nguyen"
);

if (write.success()) {
    Profile read = api.getProfile(sessionId, "user-42");

    assertTrue(
        read.version() >= write.committedVersion()
    );
}
~~~

This is conceptual code. Numeric comparison is valid only when `version` within that scope is reliably ordered and the read API carries that contract.

### 23.2. Testing MR

1. S reads a key and records the observed version.
2. Repeat requests across replicas/caches.
3. Assert each read returns state no older than already seen.
4. Advance the session watermark.
5. Test with a lagging or replaced replica.

Pseudocode:

~~~java
long observed = -1;

for (int i = 0; i < 100; i++) {
    VersionedProfile profile = api.readProfile(sessionId);
    assertTrue(profile.version() >= observed);
    observed = profile.version();
}
~~~

In systems with concurrent versions or non-linear order, check **causal dominance** instead of integer `>=`.

### 23.3. Testing MW

A session sequentially sends:

~~~text
W1(value=A)
await ACK
W2(value=B)
await ACK
```

Verify across relevant read paths/replicas that the older value never overwrites the newer value when both belong to the same session.

### 23.4. Testing WFR

A session reads document P version 9, then creates document Q depending on version 9. Ensure causal context travels with Q's write and reading Q never yields a history violating dependency P under the contract.

A test checking only final values can miss ordering bugs; log event histories and dependencies.

### 23.5. Testing Under Failover

In an authorized test environment:

- Write version X with ACK.
- Switch reads from primary to secondary.
- Trigger a controlled failover.
- Continue the session with prior context.
- Check for read regressions or lost committed writes.
- Log ACK/durability policies and replication offsets.

Never inject faults into production without formal approval, synthetic test data, and tested rollback plans.

### 23.6. Multi-Region Testing

Write in Region A, then read in Region B with the same session context. While B lags, verify the backend:

- Waits, routes, or falls back properly.
- Never returns state older than the token.
- Enforces bounded timeouts.
- Does not mistake replication lag for non-existence.

---

## 24. Which Metrics Should Be Monitored?

| Group | Metric | Meaning |
|---|---|---|
| RYW | Reads returning pre-ACK versions | Post-save UX violations |
| MR | Sessions observing backward versions | Routing/cache/session bugs |
| Token | Missing or invalid token rate | Session context dropped |
| Replica | Replication lag p95/p99 | Ability to meet watermarks |
| Wait | Read-barrier wait duration | Latency cost of session consistency |
| Fallback | Share of reads routed to primary | Extra primary load and overload risk |
| Timeout | Reads failing min-version deadline | SLO / availability trade-off |
| Cache | Cache entries staler than token | Broken or slow cache invalidation |
| Read model | Index lag and version gap | Projection sync health |
| Failover | Requests with unknown write outcome | Retry/reconciliation load |
| Multi-region | Cross-region propagation lag | Cross-region user experience |
| UX | “Saved yet still saw old data” reports | Connecting engineering to user impact |

### 24.1. Never Log Sensitive Data Just to Inspect Versions

Log anonymized session identifiers, resource scopes, appropriately scrubbed version/token metadata, and trace IDs. Avoid logging full user profiles, payment payloads, or raw session tokens containing sensitive data.

### 24.2. Sampling Does Not Replace Invariant Checks

Aggregate metrics spot trends yet can miss rare bugs. Critical APIs may need explicit assertions or causally tagged sampling to debug read-after-write anomalies.

### 24.3. Set a Latency Budget

If RYW requires waiting for a replica, define:

~~~text
maxWaitForConsistency = product-defined budget
fallbackToPrimary = yes/no
onTimeout = retryable error / fallback / pending
```

Never let requests hang indefinitely. Yet never silently break the guarantee by returning stale data either.

---

## 25. Decision Process When Designing a Screen

A checklist for choosing consistency levels:

1. **Does a write immediately precede a read?** If yes, is RYW critical?
2. **Does the screen switch across data sources/replicas?** If yes, evaluate MR.
3. **Do writes depend on data just read?** If yes, WFR / causal context matters.
4. **Does one session send multiple sequential writes?** If yes, preserve MW and request order.
5. **Are multiple devices or regions involved?** How must session context travel?
6. **Is there an asynchronous read model?** Do you need source fallback or watermark waits?
7. **Are there transactions or invariants?** Use dedicated CAS/transactions; session guarantees alone are insufficient.
8. **If failover occurs, must ACKed writes survive?** Evaluate durability separately.
9. **When readers lag, what should happen?** Wait, reroute, time out, or show pending UI?
10. **Can violations and extra latency be measured?** Instrument metrics and tests.

### 25.1. Reference Selection Table

| Scenario | Primary Need | Design Direction |
|---|---|---|
| User just edited profile | RYW | Strong source read or causal session/token |
| User scrolls feed across replicas | MR, pagination | Session watermark + cursor/snapshot if needed |
| User edits the same note twice | MW | Sequence writes and version checks |
| Commenting after reading a post | WFR / causal | Propagate causal context or protocol-ordered writes |
| Two people claiming the last ticket | Invariant/concurrency | Atomic conditional update / transaction |
| Searching right after publishing | Product-level RYW | Wait for search watermark or fall back to source |
| Eventual dashboard | Staleness acceptable | Read model / cache with freshness SLO |
| Order status right after payment | Strong correctness + durability | Source read, transaction, idempotency |
| Switching regions after write | Cross-region RYW | Reroute, wait for replica, or strong contract |
| Recovering after failover | Durability + session continuity | Commit policy, tokens, reconciliation |

**Never force the strongest mechanism on every request if the product does not need it**, because latency, availability, and cost rise without delivering value.

---

## 26. Exercise 1: Spotting RYW and MR Violations

A system currently holds:

~~~text
Primary:   version 15
Replica A: version 14
Replica B: version 12
```

Session S:

~~~text
1. Write(version 15) -> ACK per policy.
2. Read from Replica A -> version 14.
3. Read from Primary   -> version 15.
4. Read from Replica B -> version 12.
```

Answer:

1. Does Step 2 violate RYW? Why?
2. Does Step 3 satisfy RYW?
3. Does Step 4 violate MR?
4. If Replicas A and B have not caught up, what options does the API have besides returning stale data?
5. If Step 1's ACK lacked durability and version 15 rolled back during failover, can a session token alone rescue the data?

**Hint:** After the session wrote 15 and received ACK, reading 14 fails RYW. Having seen 15 and then reading 12 violates MR. A session token only records what was seen; it does not make an un-durable write durable.

## 27. Exercise 2: Distinguishing the Four Session Guarantees

Match each history to the appropriate guarantee:

**History A**

~~~text
S: W(profile=v7) -> ACK
S: R(profile) -> v6
```

**History B**

~~~text
S: R(order) -> v10
S: R(order) -> v8
```

**History C**

~~~text
S: W(note="Draft")
S: W(note="Final")
Replica applies "Final" first and "Draft" afterward
```

**History D**

~~~text
S: R(post P version 9)
S: W(comment C referencing version 9 content)
A replica exposes C without satisfying dependency P9
```

Reference answers:

- A: read-your-writes.
- B: monotonic reads.
- C: monotonic writes.
- D: writes-follow-reads / causal dependency.

Explain why strong RYW alone does not solve cases C or D.

## 28. Exercise 3: Designing an API After Profile Edits

Requirements:

- Multiple Java API instances behind a load balancer.
- MongoDB replica set as the source.
- Profile reads may hit secondaries.
- Users want to refresh immediately and always see their saved name.
- Users' requests may hit different API instances.

Propose:

1. How should MongoDB sessions be configured?
2. Which read concern and write concern apply?
3. If DB sessions do not span HTTP requests, how should context pass or which read path should be chosen?
4. When a secondary lags, how should wait/route/timeout work?
5. Why can a cache still break RYW even with valid MongoDB sessions?
6. If a user updates their profile twice rapidly, how is write order preserved?
7. If a write times out, may the API return `SAVED` immediately?

**Hint:** Causal sessions with matching majority concerns are one option. If session context cannot span HTTP requests, consider primary/strong reads or DBMS-supported token handling. Caches must be evaluated separately.

## 29. Exercise 4: DynamoDB GSIs and “Created” Confirmations

An API writes an Order:

~~~text
PutItem(Order) -> ACK
GET /orders?status=CREATED -> Query GSI -> []
```

Answer:

1. Why might the GSI not contain the Order yet?
2. Does `ConsistentRead: true` work on a GSI?
3. If `orderId` is known, which read path is better for RYW?
4. If a list must display newly created Orders immediately, what watermark/overlay/fallback strategies can be used?
5. How do you distinguish “not indexed yet” from “Order does not exist”?
6. Why can a cache introduce extra staleness?

## 30. Exercise 5: Causal Comments

A social network executes:

~~~text
User A: W(post P version 7)
User B: R(P version 7)
User B: W(comment C)
User C: R(comment C)
```

Draw a causal diagram and identify:

- Which operations stand in a happens-before relation?
- What does WFR require of the comment write?
- If post and comment live in different partitions, is a single per-partition scalar version enough?
- If User C switches regions, how do you preserve causal dependencies?
- If two users post independent comments simultaneously, must there be one global total order?

**Hint:** `A writes P → B reads P → B writes C` builds the dependency chain. Two independent comments can be concurrent. Causal metadata must represent dependency scope rather than just client timestamps.

## 31. Exercise 6: Designing a Test Harness and Report

A system routes reads randomly across three replicas. Build a test harness:

~~~text
Test RYW:
  write key with stable ID and version
  wait for ACK
  read through production routing
  assert returned state is not older

Test MR:
  read repeatedly in one session
  update observed watermark
  assert subsequent reads do not go backwards

Test failover:
  retain session context
  fail over in staging/test environment
  repeat reads and inspect unknown outcomes
```

Collect:

- DBMS and version.
- Write/read concerns or consistency levels.
- Topology and replica routing.
- Session token usage.
- Total read requests and anomaly counts.
- Replica lag, session wait latency, fallback rate.
- Timeouts caused by inability to meet the token.
- Failure scenarios and test reliability notes.

Distinguish **failing to satisfy a watermark cleanly with an error** from **returning stale data while reporting success**. In many architectures, returning a temporary error preserves the guarantee far better than silently serving stale data.

---

## 32. Common Misconceptions

| Misconception | Accurate Explanation |
|---|---|
| “Eventual consistency means reads always return old data.” | Replicas may already be caught up; eventual just does not guarantee immediate fresh reads. |
| “RYW means every user sees my write immediately.” | RYW is a per-session guarantee, not automatically global. |
| “RYW means the field I wrote can never be overwritten.” | Other valid writes can modify it; interpret in version/order terms. |
| “MR means numeric values keep increasing.” | MR tracks observed version/state order. |
| “MR means always reading the global latest copy.” | MR only requires not going backward from what the session already saw. |
| “Sticky sessions are always enough for RYW.” | Sticky replicas may still lag behind writes or be replaced. |
| “Hitting the primary once means all read models caught up.” | Caches, GSIs, and search update on separate pipelines. |
| “A login session cookie is a causal session token.” | Authentication and causal metadata are separate mechanisms. |
| “Client timestamps serve as system-wide causal versions.” | Clock skew and concurrent writes make wall clocks unreliable as commit order. |
| “One integer version works across all partitions.” | Requires scoped ordering, vectors, or opaque tokens. |
| “Enabling a causal session makes operations a transaction.” | Causal ordering does not create atomic multi-document transactions. |
| “Quorums automatically provide all four session guarantees.” | Depends on protocol, scope, timestamps, topology, and read paths. |
| “MongoDB sessions give full causal guarantees with any concern.” | Requires causal consistency, majority concerns, and sequential operation ordering. |
| “Strong reads on DynamoDB GSIs solve it.” | GSIs do not support strongly consistent reads like base tables. |
| “Redis WAIT provides global RYW and fsync.” | `WAIT` has specific replication semantics, not causal or persistence guarantees. |
| “Cosmos session tokens on machine A automatically exist on machine B.” | Context must be propagated/managed per scope and SDK. |
| “Once ACKed, a write can never roll back.” | Depends on durability/commit policy and failure model. |
| “A timeout means the write definitely did not execute.” | The server may have committed while the response was lost. |
| “RYW prevents overselling and lost updates.” | Conditional writes/transactions are needed for invariants. |
| “Monotonic reads turns pagination into a snapshot.” | Pagination/snapshot consistency is a separate problem. |
| “Once a record is deleted, versions no longer matter.” | Tombstones/versions prevent old copies from resurrecting. |
| “Clients can safely modify any token.” | Validate scope, integrity, auth, and resource limits. |
| “When replicas lag, just serve stale data quickly.” | Doing so breaks promised session guarantees. |
| “Session guarantees are free.” | Waiting, rerouting, strong reads, and metadata add latency and cost. |

## 33. Conclusion

**Read-your-writes** and **monotonic reads** address two critical experiences in distributed NoSQL systems:

- **Read-your-writes:** after a session writes successfully, it never reads back a state missing that write.
- **Monotonic reads:** once a session observes a newer state, subsequent reads never go backward to an older state.

Two companion guarantees are typically considered alongside them:

- **Monotonic writes:** a session's writes apply in order.
- **Writes-follow-reads:** new writes respect data previously observed via reads in the session.

Together, these properties give applications coherent user experiences while still leveraging replicas, caches, and replication modes that are not globally linearizable. Implementing them cleanly requires:

1. **Defining session scope explicitly** — per request, client instance, tab, device, or across devices.
2. **Carrying causal context/watermarks** across requests and replicas when required.
3. **Serving reads only from sources meeting the session watermark**, or waiting, routing, falling back, or failing cleanly when unavailable.
4. **Understanding each DBMS contract** — MongoDB causal sessions, Cosmos DB session consistency, DynamoDB base-table strong reads vs. eventual GSIs, Cassandra consistency levels, and Redis replication.
5. **Never confusing visibility with durability**, nor session guarantees with transactions/CAS.
6. **Inspecting the entire data path** — API gateways, caches, search indexes, CDC, failovers, and multiple regions.
7. **Testing operation histories and measuring anomalies**, rather than checking only final state or average latency.

**A NoSQL system can tolerate lag between different clients while still ensuring individual users never watch their own session travel backward in time.**
