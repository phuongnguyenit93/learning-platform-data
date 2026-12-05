# CAS, Expiry Time, and Mutation Tokens in Couchbase

> **Chapter:** Couchbase Foundations  
> **Module:** `SPRING_DATA_COUCHBASE` — building the Couchbase data access layer with document mapping, repositories, `CouchbaseTemplate`, and SQL++; understanding metadata to design TTL, optimistic locking, query consistency, transactions, and reactive flows.

## 1. Lesson Objectives

After this lesson, you will be able to:

1. Explain **CAS (Compare-And-Swap)**, **expiry/TTL**, and **mutation tokens** as three types of metadata serving distinct problems.
2. Use CAS to prevent *lost update* bugs when multiple requests read and then concurrently modify the same document.
3. Set, extend, preserve, or clear expiration times aligned with data lifecycles; avoid confusing TTL with an `expiresAt` field in JSON.
4. Understand that a mutation token identifies a mutation's position in a partition's mutation stream and use **MutationState** for SQL++ queries that must observe prior writes.
5. Compare scan consistency modes: `not_bounded`, `request_plus`, and `at_plus`/`consistentWith`.
6. Connect these mechanisms to `@Id`, `@Version`, repositories, `CouchbaseTemplate`, and reactive APIs in Spring Data Couchbase.
7. Design retries, idempotency, monitoring, and error handling based on the real boundaries of each mechanism.

## 2. Three Mechanisms Answering Three Different Questions

A Couchbase document has a **document ID**, a body (such as JSON), and system-managed metadata. CAS, expiry, and mutation tokens all relate to documents/mutations, yet serve completely different functions.

| Mechanism | Answers the Question | Primary Scope | When to Use |
|---|---|---|---|
| **CAS** | "Is this document still the exact version I read?" | Conditional update check on a single document | Optimistic concurrency, overwrite detection |
| **Expiry / TTL** | "Until when is this document considered alive?" | Lifecycle of a single document, subject to bucket/collection settings | Login sessions, caches, temporary data |
| **Mutation token** | "Where does this mutation sit in the partition's mutation stream?" | Mutation result, vBucket sequence progress | Freshness constraints when reading via GSI/SQL++ |

Common misconceptions:

- **Document ID** is the logical key for KV reads/writes, not CAS.
- **`@Version`** in Spring Data Couchbase typically maps to CAS, not a `schemaVersion` inside JSON.
- **`createdAt`/`updatedAt`** written by the application are business data, not expiry metadata.
- **Mutation token** does not confirm that a multi-document transaction committed, nor is it an idempotency key.
- **Durability level** controls write acknowledgment/persistence/replication guarantees, which is a separate concern from CAS and scan consistency.

### Document Example

~~~text
Keyspace: commerce.sales.sessions
Document ID: session::token-123

JSON body:
{
  "userId": "customer::87",
  "device": "mobile",
  "createdAt": "2026-11-25T02:00:00Z"
}

Illustrative metadata:
  CAS            = server-issued version token
  Expiry         = expiration timestamp if set
  Mutation token = vBucket/sequence info returned by a supported mutation
~~~

Do not copy CAS or mutation tokens into JSON expecting Couchbase to keep them synchronized automatically. Document bodies and metadata have separate APIs, storage, and update rules.

## 3. CAS: Controlling Concurrent Updates

### 3.1. The Lost Update Problem

Suppose two concurrent requests process an order:

~~~text
T0: order::1001 status = NEW, CAS = V1
T1: Request A reads status=NEW, CAS=V1
T2: Request B reads status=NEW, CAS=V1
T3: A changes status=PAID, write succeeds → CAS=V2
T4: B changes status=CANCELLED based on V1
~~~

If B overwrites without verifying version, A's change is lost. With **optimistic locking**, B sends condition `CAS=V1` with its `replace` call; when the server sees the current CAS is no longer `V1`, the operation is rejected.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Couchbase Data Service
    A->>DB: GET order::1001
    DB-->>A: NEW, CAS V1
    B->>DB: GET order::1001
    DB-->>B: NEW, CAS V1
    A->>DB: REPLACE PAID if CAS=V1
    DB-->>A: Success, CAS V2
    B->>DB: REPLACE CANCELLED if CAS=V1
    DB-->>B: CAS mismatch / conflict
~~~

Key point: CAS is an **opaque token**, not a business sequence number. Never compute `cas + 1`, never infer update timestamps from CAS, and never use CAS to establish a global order across documents.

### 3.2. When Does CAS Change?

Whenever a document undergoes a successful mutation, Couchbase issues a new CAS; ordinary read operations do not generate a new mutation version. CAS verifies *the exact version read* on **one document in its keyspace**.

Do not assume two documents with identical CAS values are at "the same version," or that CAS on document A protects document B. In certain cases like metadata/expiry operations, check specific API/server behavior for how CAS changes; the safe rule is to **read CAS from the latest API result and handle conflicts**.

### 3.3. Java SDK: Conditional Update

~~~java
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.MutationResult;

// orders points to the commerce.sales.orders collection.
String orderId = "order::1001";
GetResult current = orders.get(orderId);

JsonObject changed = current.contentAsObject()
        .put("status", "PAID");

MutationResult result = orders.replace(
        orderId,
        changed,
        replaceOptions().cas(current.cas())
);

System.out.println("New CAS: " + result.cas());
~~~

In production code, catch the exact CAS mismatch exception thrown by your SDK and translate it into business behavior (such as HTTP 409, re-reading, and verifying state). **Never retry infinitely with a stale body** or silently drop the CAS check just to force the write through.

### 3.4. CAS vs. `insert` and `upsert`

| Operation | Best Suited When | Risks to Manage |
|---|---|---|
| `insert(id, body)` | Create only; detect duplicate IDs | Duplicates from retries or repeated client submissions |
| `upsert(id, body)` | Create or replace entire body unconditionally | May overwrite newer changes |
| `replace(id, body)` | Update an existing document | Does not detect lost updates if CAS is omitted |
| `replace(id, body, cas=...)` | Update conditional on previously read version | Must handle CAS mismatch per business rules |
| Conditional sub-document mutation | Modify only a specific JSON path | May still need CAS if read-modify logic depends on prior state |

Sub-document operations reduce network payload size and limit which paths are touched, but **do not automatically replace CAS** for business rules that validate multiple fields from a prior read.

### 3.5. CAS Does Not Replace Transactions

CAS applies to **a single document**. If a workflow must atomically create an order and update inventory across two documents, individual CAS checks on each side do not provide all-or-nothing atomicity. When multi-document atomicity is required, evaluate **Couchbase Transactions** per your version/API along with workflow idempotency.

## 4. Spring Data Couchbase: `@Version` and Optimistic Locking

Spring Data Couchbase maps the document ID via `@Id` and supports optimistic locking via `@Version` according to the framework version's behavior.

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("sales")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    @Version
    private Long version;

    private String status;
    private String tenantId;
    private Long total;

    // Constructors/getters/setters omitted.
}
~~~

Repository:

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
~~~

Example logic flow:

~~~java
OrderDocument order = orderRepository.findById("order::1001")
        .orElseThrow();

// Validate allowed state transition before saving.
if (!"NEW".equals(order.getStatus())) {
    throw new IllegalStateException("Order is no longer in NEW status");
}

order.setStatus("PAID");
orderRepository.save(order); // May throw an optimistic-locking conflict.
~~~

This illustration assumes corresponding getters/setters on the entity. When `@Version` is mapped properly, the framework uses CAS to block updates if the document changed since it was read. **Exact exception types, new-entity rules, and `save` behavior** depend on your Spring Data Couchbase version; verify against the API you are running.

Do not confuse:

- `@Version Long version`: used for optimistic locking/CAS.
- `schemaVersion: 2` in JSON: used for document format migrations.
- `updatedAt` in JSON: an application-managed timestamp.
- **Mutation token**: mutation stream position used for query consistency, not a `@Version` field.

In an order service, CAS should be paired with business rule validation and a conflict-handling strategy—not just adding the annotation and ignoring exceptions.

## 5. TTL and Expiry: Document Lifecycles

**TTL (Time To Live)** is the duration after which a document is considered expired; **expiry** is the system metadata used to determine expiration time. Couchbase can set expiry per document and provides related policies at the bucket/collection level depending on version, bucket type, and configuration.

Examples:

| Document Type | Desired Lifecycle | Guideline |
|---|---|---|
| `sessions` | Time-bounded login sessions | Short TTL, with refresh mechanism if needed |
| `verification_codes` | Verification codes invalid after a few minutes | Short TTL + "already used" check |
| `shopping_carts` | Temporary carts expiring after inactivity | Renew TTL according to policy |
| `orders` | Orders retained per business retention rules | Do not apply short TTLs arbitrarily |
| `audit_events` | Retained for audit/compliance periods | Dedicated retention policy and independent backups |

**TTL is not a millisecond-accurate scheduler.** Once expired, a document is no longer served as live data; physical cleanup, index updates, and stats adjustments can happen asynchronously later. Never rely on expiry alone to trigger an action that must execute at an exact wall-clock time.

### 5.1. Expiry Is Metadata, Not a JSON Field

Document:

~~~json
{
  "userId": "customer::87",
  "createdAt": "2026-11-25T02:00:00Z",
  "expiresAt": "2026-11-25T02:30:00Z"
}
~~~

Storing `expiresAt` in JSON without configuring expiry metadata **does not cause Couchbase** to expire the document at that timestamp. Conversely, a document with an active TTL does not necessarily have an `expiresAt` field in JSON.

A JSON `expiresAt` field can be helpful for displaying countdowns, querying, or auditing, but the application must keep it synchronized with the actual expiry policy if needed.

### 5.2. Java SDK: Writing a Document with TTL

~~~java
import static com.couchbase.client.java.kv.UpsertOptions.upsertOptions;
import com.couchbase.client.java.json.JsonObject;
import java.time.Duration;

// sessions is a Collection corresponding to commerce.identity.sessions.
JsonObject session = JsonObject.create()
        .put("userId", "customer::87")
        .put("device", "mobile");

sessions.upsert(
        "session::abc123",
        session,
        upsertOptions().expiry(Duration.ofMinutes(30))
);
~~~

`expiry(Duration)` expresses a relative lifetime. The SDK/server converts and applies it according to version semantics, limits, and active policies. If you need to specify an **exact point in time**, use the corresponding SDK overload (typically `Instant` or another supported expiry representation), rather than assuming any timestamp arithmetic is valid.

### 5.3. Extending Sessions and Preserving Expiry

For login sessions, distinguish two policies:

- **Absolute timeout:** a session cannot be used past a fixed deadline; normal updates must not extend it.
- **Sliding timeout:** each valid user activity can extend TTL by an interval.

To extend TTL, the SDK provides APIs like `touch` or `getAndTouch`; to keep existing expiry when updating content, some APIs/versions support `preserveExpiry`.

Example updating JSON while preserving the existing expiry:

~~~java
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

var current = sessions.get("session::abc123");
var next = current.contentAsObject()
        .put("device", "tablet");

sessions.replace(
        "session::abc123",
        next,
        replaceOptions()
                .cas(current.cas())
                .preserveExpiry(true)
);
~~~

This illustrates a modern Java SDK option; `preserveExpiry` support depends on SDK/server version. It matters because many mutations **overwrite or clear existing expiry** unless told to preserve or re-apply TTL.

With sliding timeouts, throttle `touch`/`getAndTouch` frequency to avoid generating unnecessary write load. Do not touch automatically on every single request under high traffic or strict consistency requirements.

### 5.4. Configuration Levels and Precedence

Expiry can be influenced by:

1. The expiry value passed on the write operation.
2. The bucket's expiration/maxTTL policy.
3. The collection's expiration/maxTTL policy where supported.
4. The preserve-expiry option on document updates.
5. Bucket-type and feature-specific constraints.

**There is no single simplistic precedence rule across all versions.** Inspect bucket/collection settings in your deployment environment, verify SDK documentation, and test three scenarios: creation, update, and renewal.

In particular, values such as expiry `0`, `maxTTL`, "no expiry set," or "preserve existing expiry" can carry subtle API-specific semantics. Never assume a default setting guarantees infinite retention.

## 6. How Expiry Interacts with KV, CAS, and SQL++

### 6.1. When a Document Expires

Passing TTL marks the document as non-existent for normal operations. A `get(id)` call returns not-found even if physical compaction has not finished yet.

Notes:

- Never use **TTL** as the sole mechanism to send emails, emit events, or process timed refunds. Use a confirmed scheduler/queue/event workflow.
- Expired documents affect GSIs and SQL++ results as index updates/cleanup progress; do not treat query indexes as an exact expiry clock.
- Legal and compliance retention typically require backup policies, audits, and explicit deletion workflows—not bucket TTL alone.

### 6.2. TTL and Optimistic Locking

Suppose two requests read a session concurrently. One extends TTL while the other updates the body. If business logic requires preserving a consistent snapshot, check CAS and your SDK version's mutation/expiry rules to handle concurrency.

Behaviors you should never assume:

- `replace` always preserves original expiry automatically.
- `touch` has zero concurrency implications.
- A successful CAS write proves the session will live forever.
- An expired document is automatically revived by reusing the old ID.

**Design a testable invariant**, such as: "Every active session extends up to 30 minutes from valid activity, never exceeding absolute expiry." This invariant may require storing extra JSON fields and explicit transaction/API logic rather than relying purely on TTL.

### 6.3. TTL in Spring Data

Spring Data Couchbase provides entity/config expiry mapping options depending on version (such as document expiry attributes and APIs to customize expiry). When using TTL with repositories or `CouchbaseTemplate`, verify:

- Does TTL apply on **insert** only, or on **update** as well?
- Does `save` reset the expiration timer?
- Is there an option to preserve expiry?
- Do different collections (sessions vs. orders) enforce consistent policies?
- Is expiration tested against real server time in tests?

Do not copy an annotation example from another version and assume its expiry-preservation behavior matches the raw Java SDK.

## 7. What Is a Mutation Token?

When Couchbase successfully writes a document via KV, the mutation enters the **vBucket's** mutation stream. Supporting server/protocol versions can return a **mutation token** in the write result.

Conceptually, a mutation token identifies a mutation's position in a partition's stream and comprises:

- **Partition/vBucket ID:** the partition where the mutation occurred.
- **Partition UUID/epoch:** identifies the partition's history/generation.
- **Sequence number:** the mutation's sequential position in that stream.

**A token is not CAS.** Tokens track ordering in a partition mutation stream; CAS checks the version of a single document. Nor is a token a timestamp, document key, or simple cluster-wide global sequence across all documents.

~~~mermaid
flowchart LR
    W["KV mutation"]
    D["Data Service / active vBucket"]
    R["MutationResult"]
    C["CAS: optimistic locking"]
    T["Mutation token: position in mutation stream"]
    MS["MutationState"]
    Q["SQL++ Query with consistentWith"]
    W --> D
    D --> R
    R --> C
    R --> T
    T --> MS
    MS --> Q
~~~

### 7.1. Why Are Mutation Tokens Useful?

Right after a KV mutation succeeds, the new document is accepted by the Data Service, yet **GSIs in the Index Service** may not have updated yet. If the application immediately executes a SQL++ query filtering on `status`, default settings may miss the new document.

Mutation tokens allow the Query Service to know the exact mutation watermark indexes must catch up to before returning results, in APIs supporting **`at_plus` / `consistentWith`**. This provides **read-your-own-writes for queries against known mutations**, with a different scope than transactions.

### 7.2. What Tokens Do Not Tell You

A token does not guarantee:

- Every other document in the cluster has the same freshness.
- A multi-document business workflow is atomic.
- A later operation completed just because you saved an earlier operation's token.
- The write achieved desired durability (durability is configured separately).
- Retrying a non-idempotent mutation is safe.
- Applications can use sequence numbers as business IDs or global sort keys.

A token is meaningful only within its partition and history. Always pass tokens/`MutationState` via SDK APIs instead of manually serializing strings or comparing internal fields.

## 8. SQL++ and Index Lag: Three Consistency Options

SQL++ queries can use GSIs updated asynchronously by the Index Service from Data Service mutations. Immediately after a write succeeds, the index can trail slightly behind.

Consider:

~~~text
T0: KV insert order::1001 status=PAID → succeeds
T1: application runs SQL++ WHERE status="PAID"
T2: index is still processing mutation T0
T3: index catches up to mutation T0
~~~

At T1, the scan consistency setting decides whether the query waits until T3.

| Mode | General Behavior | When Appropriate | Trade-Off |
|---|---|---|---|
| **`not_bounded`** | Does not wait for indexes to catch up to a specific mutation point | Listing pages tolerating minor update lag | May miss writes that just finished |
| **`request_plus`** | Waits for indexes to catch up to mutations present when the query began per server semantics | Needs results current up to query start time | Can increase latency/timeouts when indexes lag |
| **`at_plus` / `consistentWith`** | Waits for indexes to reach at least the supplied mutation tokens | Read-your-own-writes after mutations returning tokens | Requires collecting and passing a valid `MutationState` |

**Stronger scan consistency is not a cluster-wide transactional snapshot.** Scan consistency controls GSI freshness for SQL++ and does not replace transaction isolation or write durability.

### 8.1. Using `request_plus` When No Token Is Available

Java SDK illustration:

~~~java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;
import com.couchbase.client.java.query.QueryScanConsistency;

cluster.query(
        "SELECT META(o).id AS id, o.status " +
        "FROM `commerce`.`sales`.`orders` AS o " +
        "WHERE o.tenantId = '42' AND o.status = 'PAID'",
        queryOptions()
                .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
);
~~~

This is straightforward, but it may wait for mutations **created outside the current request**. In write-heavy systems, latency can climb. Apply it selectively on query paths that truly require observing recent updates rather than enabling it globally by habit.

### 8.2. Using Mutation Tokens/`MutationState` When Write Results Are Available

~~~java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.MutationResult;
import com.couchbase.client.java.query.MutationState;
import com.couchbase.client.java.query.QueryResult;

String id = "order::1001";
MutationResult written = orders.upsert(
        id,
        JsonObject.create()
                .put("tenantId", "42")
                .put("status", "PAID")
                .put("total", 1490000)
);

QueryResult result = cluster.query(
        "SELECT META(o).id AS id, o.status " +
        "FROM `commerce`.`sales`.`orders` AS o " +
        "WHERE o.tenantId = $tenantId AND o.status = $status",
        queryOptions()
                .parameters(JsonObject.create()
                        .put("tenantId", "42")
                        .put("status", "PAID"))
                .consistentWith(MutationState.from(written))
);

System.out.println(result.rowsAsObject());
~~~

This snippet illustrates Java SDK 3.x APIs; use the exact packages and methods matching your project's dependencies. `MutationState.from(written)` passes SDK-provided mutation metadata so the query waits for the relevant index partition. When valid tokens are unavailable or unsupported by an API, choose an alternative strategy rather than fabricating tokens. Never apply two conflicting consistency settings to the same query configuration.

### 8.3. Lookup by ID Avoids Waiting on Indexes

If you already know the document ID, a direct KV read is usually preferable:

~~~java
var doc = orders.get("order::1001");
~~~

`get` does not require a GSI, so it avoids index lag unlike SQL++ filtering by `status`. You still must account for replicas/failover, durability, and network errors. When searching across multiple fields, GSIs and scan consistency remain unavoidable considerations.

## 9. Combining Multiple Mutation Results

Within one workflow, an application may write several documents before running a SQL++ query. If the query must see **all changes from that workflow**, you can aggregate mutation state from multiple `MutationResult` instances per your SDK API and pass it to `consistentWith`.

Concept:

~~~text
write A → mutation token A (vBucket X)
write B → mutation token B (vBucket Y)
MutationState = {token A, token B}
SQL++ consistentWith(MutationState)
→ waits until indexes reach at least the relevant watermarks
~~~

Do not assume mutations A and B committed atomically just because the query waits for both tokens. If A succeeds and B fails, `MutationState` does not roll back A.

When code only calls `repository.save(entity)` returning an entity rather than a `MutationResult`, the application **must never fabricate a `MutationState`**. Options include:

- Using an appropriate SDK/template API when you genuinely need the `MutationResult`.
- Using `request_plus` for queries that must observe prior mutations as of query start.
- Reading via KV by ID if you only need to verify the specific written document.
- Using transactions for multi-document atomicity where supported by SDK/server.

## 10. How Mutation Tokens Relate to TTL and CAS

All three pieces of metadata can participate in a single workflow:

~~~mermaid
sequenceDiagram
    participant A as Application
    participant D as Data Service
    participant I as Index Service
    participant Q as Query Service
    A->>D: GET session::abc
    D-->>A: JSON + CAS V1
    A->>D: REPLACE if CAS=V1, preserve expiry
    D-->>A: MutationResult, CAS V2, mutation token T
    D-->>I: Mutation stream updates
    A->>Q: SQL++ consistentWith(T)
    Q->>I: Wait for index to reach mutation T
    I-->>Q: Index ready at requested point
    Q-->>A: Query results
~~~

In this example:

- **CAS V1:** proves the body has not changed since the prior read; on mismatch, the mutation fails and produces no successful token to forward.
- **Expiry:** preserved or updated per mutation options; CAS does not automatically preserve TTL.
- **Mutation token T:** waits for GSI catch-up when a subsequent query needs read-after-write.
- **Transaction:** is not created merely by combining these three properties.

These mechanisms complement one another. Each solves one slice of ensuring accurate data, bounded lifetime, and expected query visibility.

## 11. Real-World Scenario: Sliding Sessions and Concurrent Updates

Suppose a session has a 30-minute TTL from last activity (*sliding expiration*). Two requests arrive concurrently: A updates the login device; B extends the session expiry.

Design questions to answer:

1. Could Request A accidentally reset the session's TTL?
2. Does Request B need CAS if renewal depends on "session is still valid and not revoked"?
3. If A read an older CAS and B already updated metadata/body, what should A do on conflict?
4. If the session expired between read and write, is returning "not found" appropriate?
5. Is a JSON `lastSeenAt` field enough to replace expiry metadata?

One approach:

- Explicitly define **absolute expiration** and **sliding expiration** rules.
- If body updates must not extend TTL, use preserve-expiry or pass a controlled expiry calculation.
- If renewal checks revocation state, combine business checks with CAS/transactions as designed.
- On CAS conflict, re-read and validate business rules; do not retry infinitely.
- Log masked/sanitized document IDs, timestamps, and error types rather than raw login tokens.

Never infer from TTL alone that a session is synchronously invalidated across every cache or replica read. Authentication must check expiration and status aligned with the application architecture.

## 12. Real-World Scenario: Saving an Order and Querying the List Immediately

A user completes payment. The API saves `status=PAID` via KV and immediately loads the "Paid Orders" page.

### Common Pitfall

~~~text
A: repository.save(order) → completes via KV
B: repository.findByTenantIdAndStatus("42", "PAID")
C: SQL++ uses a GSI that hasn't caught up with A → newly paid order is missing
~~~

This is typically **index lag**, not necessarily a save failure.

### Three Design Options

| Approach | Pros | Cons |
|---|---|---|
| Return order from save result or read KV by ID | Fast; avoids GSI on the confirmation path | Only works when ID/document is already known |
| Query with `request_plus` | Caller does not need mutation tokens | May wait for unrelated concurrent mutations |
| Query with `consistentWith(MutationState)` | Waits specifically for workflow mutations | Caller needs `MutationResult`/tokens and supporting API |

Each flow has its own SLA. For a reporting screen tolerating a few seconds of delay, `not_bounded` may suffice. For immediate post-payment confirmation, respond directly by ID or choose explicit scan consistency.

**Do not try to fix this by enabling CAS.** CAS only prevents lost updates; it does not force immediate GSI updates.

## 13. TTL, CAS, and Retries in Reactive Systems

`ReactiveCouchbaseRepository` and reactive templates return `Mono`/`Flux`, yet server semantics remain unchanged:

- Documents still follow Couchbase rules for ID, CAS, and expiry.
- A KV mutation can succeed on the server before the reactive subscriber receives the response.
- Retrying a publisher with side effects can **re-execute the mutation**.
- Reactive SQL++ queries still experience index lag.
- Backpressure and concurrency limits manage throughput; they do not replace CAS, idempotency, durability, or transactions.

Reactive repository example:

~~~java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Mono;

public interface ReactiveOrderRepository
        extends ReactiveCouchbaseRepository<OrderDocument, String> {
}
~~~

~~~java
Mono<OrderDocument> loaded =
        reactiveOrderRepository.findById("order::1001");
~~~

When designing `retryWhen` for write flows:

1. Distinguish **CAS conflicts** (actual data changes) from **network timeouts**.
2. On CAS conflict, re-read and re-check business rules; apply bounded retries only if allowed.
3. On ambiguous timeouts, verify document state using the ID/idempotency key before repeating mutations.
4. For SQL++ requiring read-your-own-writes, propagate consistency metadata through the pipeline if supported; never "just sleep 100 ms" as a substitute for proper logic.
5. Set deadlines and concurrency limits to avoid piling load onto Data/Index Services during slowdowns.

Reactive programming **adds zero consistency guarantees** merely by using an asynchronous pipeline.

## 14. Comparing CAS, Mutation Tokens, Durability, and Transactions

| Requirement | Mechanism to Consider | Why |
|---|---|---|
| Prevent concurrent overwrites on one order | CAS, `@Version` | Verifies document version |
| Expire a session after 30 minutes | TTL/expiry | Manages document lifecycle |
| Ensure SQL++ sees a just-written order | `MutationState`/`consistentWith` or `request_plus` | Waits for GSI freshness |
| Minimize lost mutations on Data node failure | Synchronous durability + adequate replicas | Constrains write acknowledgment |
| Atomically modify two documents together | Couchbase Transactions when preconditions hold | Multi-document atomicity |
| Prevent duplicate orders on creation retries | Deterministic ID/idempotency key, `insert` + duplicate handling | Protects business operation |
| Recover from mass accidental deletes | Backup/restore | Independent recovery copy |
| Prevent data loss from schema drift | Schema version, validation, and migrations | Data contract enforcement |

Many requirements need a **combination** of mechanisms. For example, checkout may use idempotent IDs, CAS on state transitions, RPO-aligned durability, and transactions across multiple documents—while mutation tokens specifically handle a GSI read needing targeted freshness.

## 15. Common Issues and How to Diagnose Them

| Symptom | What to Check | Resolution |
|---|---|---|
| `CasMismatchException` / optimistic locking conflict | Did another request edit the document? Is CAS from the latest read? | Re-read, validate rules, return conflict or conditionally retry |
| `get(id)` returns not-found after some time | Expiry, explicit deletion, or wrong keyspace | Check TTL, bucket/collection, ID, and audits |
| Sessions live longer than intended | Did `upsert`/`replace` reset expiry? Is `touch` running on every request? | Define absolute/sliding policy, test preserve-expiry |
| SQL++ misses new documents | GSI lag, scan consistency, and index definition | Use KV, `request_plus`, or `consistentWith` |
| `request_plus` queries suddenly slow down | Index backlog, high write rate, Index Service load | Measure index lag and query latency; avoid heavy consistency where unneeded |
| Cannot obtain mutation token from API | Operation path does not return result/token; API/version limits | Choose a supporting SDK API or `request_plus`; never fabricate tokens |
| Reactive retry causes duplicate writes | Side-effecting publisher resubscribed without idempotency | Use deterministic IDs; verify state after ambiguous results |
| CAS changed while `updatedAt` stayed the same | App forgot to update its audit field | Fix application audit/transaction logic; never treat CAS as a timestamp |
| Replica read differs from active | Replica lag | Choose read path matching consistency requirements |
| CAS used, yet multi-document update is non-atomic | CAS protects only one document at a time | Use transactions or an appropriate compensating workflow |

**Investigation order:** verify keyspace/ID → determine KV vs. SQL++ → check CAS conflicts or expiry → inspect index lag/scan consistency → evaluate durability, retries, network, and cluster health.

## 16. Monitoring and Testing

### 16.1. Recommended Metrics

- **CAS conflict rate:** optimistic locking failures per endpoint/collection.
- **KV mutation latency/errors:** `insert`/`replace`/`remove` latency, timeouts, and ambiguous outcomes.
- **Expiry-related not-found:** distinguish TTL expirations from wrong IDs/permissions using appropriate logs/audits.
- **Query p95/p99 latency:** especially when `request_plus` or `consistentWith` is enabled.
- **Index lag/backlog:** explains queries waiting on GSI catch-up.
- **Reactive retry count/concurrency:** spots retry storms or re-invoked side effects.

Never log raw login session tokens, credentials, sensitive payloads, or secret metadata for debugging. Technical mutation tokens should likewise be logged only when genuinely needed for diagnostics and under proper logging policies.

### 16.2. High-Value Minimum Tests

| Test Case | Condition | Expected Result |
|---|---|---|
| **CAS conflict** | Two requests read the same CAS and attempt two updates | Conditional write fails once CAS has changed |
| **Insert duplicate** | Create twice with the same ID | Second attempt does not silently create another document |
| **TTL expiry** | Write a short-TTL session, wait past expiry in test env | KV no longer treats the document as existing |
| **Preserve expiry** | Write document with TTL, update body | Remaining lifetime is preserved with the right API/option |
| **Touch/sliding TTL** | Renew session before expiry | New expiration timestamp reflects policy |
| **SQL++ index lag** | KV write followed by field query | Evaluate default vs. stronger scan consistency |
| **MutationState** | KV write returning `MutationResult`, query `consistentWith` | Query satisfies the provided mutation watermark |
| **Ambiguous retry** | Simulate lost response after write | No duplicate business records created |

Time-sensitive tests should use generous margins and separate logical TTL expiration from physical compaction timing. Never expect millisecond-exact execution timing on shared CI runners.

## 17. Practice Exercises

### Exercise A — CAS and Lost Updates

Two services read `order::1001` with `NEW` status and CAS `V1`. Service A updates it to `PAID` and succeeds; Service B tries to write `CANCELLED` with CAS `V1`.

1. What result does B receive?
2. If B reads the latest CAS and tries writing `CANCELLED` again, why must it still check business rules?
3. Which bug does `@Version` prevent, and which bug does it not prevent?

**Hint:** CAS detects stale reads, but does not decide whether business rules allow cancelling a paid order.

### Exercise B — Is a JSON Field a TTL?

Write JSON:

~~~json
{"expiresAt":"2026-12-01T00:00:00Z","status":"ACTIVE"}
~~~

without setting expiry metadata. Will Couchbase automatically delete the document on that date? Write a Java SDK `upsert` with `expiry(Duration.ofMinutes(30))` to set a real TTL, and explain the difference between a JSON timestamp and expiry metadata.

### Exercise C — Preserve Expiry

A session has a 30-minute TTL; after 10 minutes, the `device` field is updated. Business rules require the session **to still expire at the original deadline**. Identify the API/option to check, how to test remaining lifetime, and the risk of using a plain default `upsert`.

### Exercise D — SQL++ Read After Write

An API writes an order via KV and immediately queries the `PAID` order list. Compare `not_bounded`, `request_plus`, and `consistentWith(MutationState)` across:
- GSI freshness.
- Whether a mutation token is required.
- Potential latency impact.
- When SQL++ should be replaced by `get(id)`.

### Exercise E — Distinguishing Tokens

A developer wants to use CAS as a modification timestamp and a mutation token as an idempotency key. Point out these two design flaws and propose better-suited metadata or application fields.

### Exercise F — Spring Data Reactive

You have `Mono<OrderDocument> save(...)` with `retryWhen(...)` on all errors. Explain why this can cause unwanted side effects after an ambiguous timeout, and propose how to classify CAS conflicts, duplicates, and network errors.

## 18. Implementation Checklist

- [ ] Clearly separate document ID, JSON fields, CAS, expiry metadata, and mutation tokens.
- [ ] Use CAS/`@Version` for updates based on prior reads; handle conflicts per business rules.
- [ ] Never use CAS as a timestamp, global counter, or schema version.
- [ ] Define TTL/retention per collection and business requirement; check related bucket/collection settings.
- [ ] Distinguish absolute expiry from sliding expiry; know when preserve-expiry or `touch` is needed.
- [ ] Never use a JSON `expiresAt` field as a substitute for TTL unless explicitly handled by the app.
- [ ] Verify TTL behavior across inserts, updates, migrations, and restores.
- [ ] Use KV by document ID where appropriate; SQL++ by fields needs explicit indexes and scan consistency.
- [ ] Choose `not_bounded`, `request_plus`, or `consistentWith` per SLA rather than enabling stronger modes blindly.
- [ ] Only build `MutationState` from SDK-supported mutation results/tokens; never fabricate tokens.
- [ ] Distinguish durability, transactions, and idempotency from CAS/scan consistency.
- [ ] Reactive retries must account for side effects, deadlines, error classification, and concurrency limits.
- [ ] Monitor CAS conflicts, KV timeouts, expirations, query latency, and index lag.
- [ ] Verify SDK/Spring Data/Couchbase Server versions before relying on specific annotations or API options.

## 19. Conclusion

**CAS** protects a single document from updates based on stale reads. **TTL/expiry** manages document lifecycles. **Mutation tokens** identify a mutation's position in a partition stream and let SQL++ queries wait for GSIs to reach specific watermarks via `MutationState` where supported. None of these three replaces the others, nor do they automatically provide durability, transactions, or idempotency.

When building a **Spring Data Couchbase** data access layer, use `@Id`/`@Version` and repositories for document mapping and optimistic locking, choose `CouchbaseTemplate` or the SDK when finer control over metadata/query options is required, and apply the exact same principles to reactive APIs. Properly combining CAS, expiry, and mutation tokens with indexes, retries, and monitoring keeps your system free from overwrites, cleanly manages data lifecycles, and delivers the consistency guarantees your business requires.
