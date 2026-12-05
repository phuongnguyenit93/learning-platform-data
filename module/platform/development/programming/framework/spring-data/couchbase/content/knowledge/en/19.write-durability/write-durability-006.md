# Timeouts and Ambiguous Write Outcomes in Couchbase

> **Chapter:** Write Durability  
> **Module:** `SPRING_DATA_COUCHBASE` — building the Couchbase access layer with document mapping, repositories, `CouchbaseTemplate`, and SQL++; coordinating buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs to ensure performance, consistency, and operability.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **timeouts at the HTTP gateway, service, Java SDK, and Couchbase Server**; understand that a timeout at one layer does not mean the mutation was canceled at another.
2. Explain the **pre-dispatch → dispatch → response** lifecycle and why a committed mutation can still cause the client to receive a timeout.
3. Classify **`AmbiguousTimeoutException`**, **`UnambiguousTimeoutException`**, **`DurabilityAmbiguousException`**, and other durability errors for safe handling.
4. Understand the relationship between `kvTimeout`, `kvDurableTimeout`, per-mutation timeouts, and HTTP/reactive deadlines.
5. Handle unclear outcomes using **stable document IDs, idempotency keys, readback reconciliation, conditional retries, and reconciliation**.
6. Know why **`insert`, `replace`, `upsert`, `remove`, and counters** have different retry characteristics; never confuse "the SDK retries" with "business-level exactly-once."
7. Design HTTP responses that do not falsely claim an order was created or definitely not created.
8. Integrate Spring Data repositories, `CouchbaseTemplate`, the Java SDK, and Reactor without overlooking timeout/durability semantics.
9. Measure real errors and latency, drill failover/network jitter on test clusters, and follow a pre-production checklist.

## 2. Opening Scenario: Order Saved, Yet the API Returns a Timeout

An ordering system receives:

~~~http
POST /orders
Idempotency-Key: checkout-abc
Content-Type: application/json

{"tenantId":"42","items":[{"sku":"A1","quantity":1}],"total":1490000}
~~~

The application calls Couchbase KV:

~~~java
orders.insert(
    "tenant::42::checkout::checkout-abc",
    orderJson,
    insertOptions().durability(DurabilityLevel.MAJORITY)
);
~~~

Suppose the server satisfied majority and committed the mutation, yet **the response was lost on the network**. The SDK or HTTP caller may return a timeout, even though the document already exists.

If the client concludes "timeout = not written," generates a new ID, and retries:

~~~text
Attempt 1: insert(order::random-A) -> server commits, response lost
Attempt 2: insert(order::random-B) -> success
Result: two documents for the same checkout
~~~

Strong durability does not solve this bug. It only changes **the conditions under which a write is acknowledged**; it does not guarantee the client **always receives** the success notification.

Guiding principle throughout this lesson:

> **Not receiving an acknowledgment does not mean the mutation definitely did not happen. When the outcome is unclear, preserve request identity and reconcile before triggering subsequent side effects.**

## 3. Three Stages of a Request in the Java SDK

The Java SDK accepts a request and executes main stages:

~~~mermaid
flowchart LR
    A["Pre-dispatch<br/>Build request, fetch config, locate socket"]
    B["Dispatch<br/>Send request over network"]
    C["Server work<br/>KV + replication/persistence if any"]
    D["Response<br/>SDK receives and classifies"]
    E["Application<br/>Success/error"]
    A --> B --> C --> D --> E
~~~

### 3.1. Pre-dispatch

For instance, the SDK does not yet have a cluster map, cannot find an endpoint, or cannot send the request. If the SDK **knows with certainty there was no server side effect**, the timeout can be classified as **unambiguous**.

However, do not infer solely from one network log line that a packet never reached the server. This classification belongs to the SDK's contract and internal visibility.

### 3.2. Dispatched, but response lost

The server may:

- Not have processed the mutation yet.
- Be waiting on synchronous durability conditions.
- Have already committed, yet the response has not arrived.
- Have returned an error, yet the response was lost.

When evidence cannot distinguish these, the SDK may report **ambiguous**. The moment the client stops waiting **does not automatically cancel** a dispatched mutation.

### 3.3. Deterministic response received

If the SDK receives `DocumentExistsException` for `insert`, the current operation did not create a new document with that ID; yet that **does not prove the existing document belongs to the same request**. If a CAS mismatch occurs, another writer changed the version or conditions changed; re-read business state.

### 3.4. Why "timeout is a symptom"

A timeout only reports that a time limit expired. Causes may include:

- Network RTT/jitter, DNS/TLS/connectivity.
- Data node CPU/disk overload.
- Replicas not yet acknowledging majority or persisting.
- Rebalance/failover shifting routing.
- Too many in-flight requests, queueing, or retry storms.
- SDK timeouts misconfigured relative to SLOs.
- A key currently having a pending SyncWrite.

Increasing timeouts without root-cause analysis may merely **push wait time** onto callers or leave more requests hanging simultaneously.

## 4. Multiple Timeout Layers Are Not Synonymous

Trace a checkout request flowing through:

~~~mermaid
flowchart LR
    C["Mobile/Web client"]
    G["API gateway"]
    S["Spring service"]
    SDK["Couchbase Java SDK"]
    CB["Data Service<br/>SyncWrite protocol"]
    C --> G --> S --> SDK --> CB
~~~

| Layer | Example limit | What can happen upon expiration? |
|---|---|---|
| **Client** | Mobile waits 5 s | User sees error, may tap again |
| **Gateway/load balancer** | Upstream timeout | Gateway returns 504; service/server may still be processing |
| **Spring MVC/WebFlux** | Request timeout, Reactor `Mono.timeout` | Caller stops waiting; does not prove DB rolled back |
| **Regular Java SDK KV** | `kvTimeout` | SDK stops waiting per deadline for operations without extra sync durability |
| **Durable Java SDK KV** | `kvDurableTimeout` or per-operation timeout | SDK stops waiting for durable write per applicable deadline |
| **Couchbase Server** | SyncWrite durability timeout | Server waits for durability conditions within protocol bounds |
| **SQL++ Query Service** | `queryTimeout` | Query timeout, not directly a KV durable mutation timeout |

For example: gateway timeout **2 seconds** and SDK durable write deadline **10 seconds**. The gateway may return 504 at second 2 while the service/SDK/server are still processing the mutation. You cannot guarantee synchronous cancellation down all layers just because the caller disconnected.

### 4.1. A timeout is a deadline, not "time guaranteed for server to finish writing"

`timeout(Duration.ofSeconds(5))` sets a limit for the SDK call; it is not an order telling the server "write to disk in at most 5 seconds and immediately roll back every system if unfinished."

### 4.2. Short deadlines can increase unclear outcomes

When the server can still complete the mutation yet the client's wait time expires, **ambiguous outcomes** increase. Measure empirically instead of picking an overly tight timeout just to make a latency graph look good.

### 4.3. Long deadlines do not automatically increase safety

Holding a request for 60 seconds does not turn `DurabilityLevel.NONE` into `PERSIST_TO_MAJORITY`. Durability is determined by **effective durability level + cluster conditions**, not how long you waited.

## 5. Default Timeout Values in the Current Java SDK

According to the referenced **Couchbase Java SDK Client Settings** page:

| Operation group | SDK setting name | Documented default value |
|---|---|---|
| **Regular KV** | `kvTimeout` | **2.5 seconds** |
| **KV with enhanced durability** | `kvDurableTimeout` | **10 seconds** |
| **SQL++ query** | `queryTimeout` | **75 seconds** |
| **Server-side SyncWrite duration** | Protocol limit | SDK docs note **do not set `kvDurableTimeout` above 65 seconds** |

These values are **defaults in current Java SDK documentation**, not every project's configuration. Spring Boot, SDK version, connection string, system properties, and per-operation overrides can change effective values.

Specifically, documentation notes `kvDurableTimeout` **is not part of the stable API** and may change or be removed in the future. Do not build internal frameworks hard-coupled to a setting without pinning versions.

### 5.1. Setting SDK-wide timeouts when truly needed

~~~java
import java.time.Duration;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.ClusterOptions;

Cluster cluster = Cluster.connect(
    connectionString,
    ClusterOptions.clusterOptions(username, password)
        .environment(env -> env.timeoutConfig(timeout -> timeout
            .kvTimeout(Duration.ofMillis(2500))
            .kvDurableTimeout(Duration.ofSeconds(10))
        ))
);
~~~

This illustrates the Java SDK API; production code must manage `Cluster` lifecycle, TLS/secrets, and version-appropriate settings. Never create a new cluster per HTTP request.

### 5.2. Setting per-operation timeouts

~~~java
import java.time.Duration;
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;

orders.insert(
    orderId,
    orderBody,
    insertOptions()
        .durability(DurabilityLevel.MAJORITY)
        .timeout(Duration.ofSeconds(6))
);
~~~

Per-operation timeouts are useful when an endpoint has a specific SLA. However, measure the probability of finishing within 6 seconds under load and degraded clusters; never treat 6 seconds as a guarantee against ambiguous timeouts.

### 5.3. Query timeout does not fix KV durability timeouts

If `findById` or `insert` uses KV, `queryTimeout` is not the relevant setting. If `findByStatus` lists via SQL++ and the Index Service, analyze SQL++ timeouts/index lag/scan consistency **separately** rather than tuning `kvDurableTimeout` to fix queries.

## 6. SyncWrite Lifecycle and When Data Becomes Visible

Couchbase Server uses synchronous durability so that a mutation is committed once majority/persistence requirements are met.

~~~mermaid
sequenceDiagram
    participant W as Writer A
    participant Active as Active vBucket
    participant Replica as Replica vBucket
    participant Reader as Reader B
    W->>Active: replace(key, newValue, MAJORITY)
    Active->>Replica: Prepare/replicate pending mutation
    Reader->>Active: get(key) while pending
    Active-->>Reader: Previous committed value
    Note over Active,Replica: Wait for durability conditions
    Replica-->>Active: Conditions satisfied
    Active->>Active: Commit
    Active-->>W: Success
    Reader->>Active: get(key) after commit
    Active-->>Reader: New value
~~~

While a mutation remains pending, reads may see the **previous committed value**. Another mutation on the same key may receive `SYNC_WRITE_IN_PROGRESS`. When the server aborts a durable write, pending changes are reverted per protocol.

### 6.1. Server-side SyncWrite timeout

When the server cannot meet requirements before its deadline, it can abort the pending write and report an **ambiguous result**. That is the client-facing semantics: you cannot determine the final state with certainty in every scenario, especially during failover, rebalance, or dropped responses.

Do not equate:

- "The server aborted a pending mutation after an internal timeout."
- "The application received a timeout and knows for sure the mutation does not exist."

Those two statements connect only when the application **has evidence of the outcome/response of that exact operation**, not by inferring from a client clock.

### 6.2. Active node fails while pending

If the active node fails, the request may lose its response; a replica is promoted and pending mutation state is handled per protocol/recovery. The caller-side outcome must be treated as **uncertain** unless verified.

### 6.3. Rebalance can also make outcomes ambiguous

In rare situations, an active vBucket moves nodes right while a durable write is executing, causing the SDK to receive an ambiguous error. You do not necessarily disable all mutations during rebalance, yet you must **test retries/idempotency** in an authorized environment.

## 7. What Do "Unambiguous" and "Ambiguous" Mean?

The two terms describe **the level of certainty about an operation's effect**, not the severity of an exception.

| Classification | What does the SDK know? | What can be concluded? |
|---|---|---|
| **Unambiguous timeout** | The SDK has grounds to confirm the operation did not succeed/create side effects | Can plan a retry depending on operation type, deadline, and business rules |
| **Ambiguous timeout** | The SDK does not know whether the operation completed on the server | Must not assume "not written" or "already written" |
| **Durability ambiguous** | Synchronous durability outcome cannot be clearly confirmed to the caller | Requires state reconciliation; avoid non-idempotent retries |
| **Success** | The SDK received a success response | Can proceed per the **effective durability contract** |
| **Explicit failure** | Server/SDK returned a classified error, e.g., duplicate/CAS | Handle the specific cause; do not lump into ambiguous |

Note: `DurabilityAmbiguousException` is a distinct Java SDK core exception type; **do not assume it extends `AmbiguousTimeoutException`** or is caught by every `catch (TimeoutException)`. Classify explicitly when writing code.

### 7.1. Case of "request sent, no response received"

~~~mermaid
sequenceDiagram
    participant Client as SDK
    participant Active as Active
    participant Rep as Replica
    Client->>Active: INSERT id + MAJORITY
    Active->>Rep: Prepare/replicate
    Rep-->>Active: Conditions satisfied
    Active->>Active: Commit
    Active--xClient: Response lost
    Note over Client: Deadline expires
    Client-->>Client: AmbiguousTimeoutException or corresponding error
~~~

The key point is that **server-side success and client-observed success are not a single event**.

### 7.2. Unambiguous does not mean unlimited retries either

If the SDK determines the operation produced no side effect, retrying the same request can be reasonable. Still:

- Does the API still have deadline budget?
- Is the operation still valid under the latest business state?
- Could the client already have sent **another request** with the same idempotency key?
- Is the system overloaded, where extra retries hurt availability?

No "unambiguous" status automatically guarantees an entire workflow outside Couchbase is safe.

## 8. Key Exceptions to Distinguish in the Java SDK

Java SDK Core IO includes exception types such as:

~~~java
import com.couchbase.client.core.error.AmbiguousTimeoutException;
import com.couchbase.client.core.error.UnambiguousTimeoutException;
import com.couchbase.client.core.error.DurabilityAmbiguousException;
import com.couchbase.client.core.error.DurabilityImpossibleException;
import com.couchbase.client.core.error.DurabilityLevelNotAvailableException;
import com.couchbase.client.core.error.DurableWriteInProgressException;
import com.couchbase.client.core.error.DocumentExistsException;
import com.couchbase.client.core.error.CasMismatchException;
~~~

| Exception/error group | Core meaning | Handling approach |
|---|---|---|
| `AmbiguousTimeoutException` | Timed out and uncertain whether mutation had side effects | Reconcile by ID; do not generate a new ID |
| `UnambiguousTimeoutException` | SDK is certain the timed-out operation did not succeed | Conditional retry within budget; check for overload |
| `DurabilityAmbiguousException` | Durable write outcome could not be determined | Reconcile, verify business state and durability requirements |
| `DurabilityImpossibleException` | Durability condition currently cannot be met (e.g., replicas) | Check topology; do not auto-downgrade level |
| `DurabilityLevelNotAvailableException` | Level unavailable on server/bucket | Fix configuration/support; do not retry infinitely |
| `DurableWriteInProgressException` | Key currently has a pending SyncWrite | Backoff, cap retries, check hot keys |
| `DocumentExistsException` | `insert` encountered an existing ID | Read/compare payload of the prior request |
| `CasMismatchException` | `replace` with stale CAS | Re-read and re-evaluate state transition |
| `RequestCanceledException` | SDK canceled request due to retry strategy/IO/backpressure/shutdown... | Inspect error context; do not equate with zero side effects |

Exact names and taxonomy should be verified against your Java SDK version. **Any timeout is a signal to find the root cause**, not a reason to raise every deadline blindly.

### 8.1. Timeouts differ from missing-replica errors

`DurabilityImpossibleException` can reflect a bucket whose replica count does not support Sync Writes, or replica state unable to satisfy the condition. Raising timeout from 10 seconds to 60 seconds does not create extra Data replicas.

### 8.2. Pending write on the same key

`SYNC_WRITE_IN_PROGRESS` does not prove the previous mutation will succeed; it only indicates the key has a pending change. Retries should be bounded with backoff; if multiple writers collide on a hot key, revisit data design and concurrency control.

### 8.3. ErrorContext and retry reasons

The Java SDK attaches `ErrorContext` to many exceptions to help investigate retry reasons, endpoints, timing, and request state. When logging:

- Capture exception class, operation, latency, and correlation ID.
- Inspect retry reasons/attempts when provided by the SDK.
- Redact document contents, credentials, and session/payment tokens.
- Correlate timestamps with failover/rebalance and Data node health.

Do not assume every SDK retry corresponds to a committed mutation. The SDK has lifecycle-aware retry strategies and protocol-level idempotence.

## 9. SDK Idempotence vs. Business Idempotency

**SDK idempotence:** an operation deemed safe to re-send under the SDK's model when no response arrives. The Java SDK has a list of operations it considers idempotent by default: `get`, `lookupIn`, `exists`, replica reads, ping, etc. It is **very conservative with mutations** because side effects could be applied twice or overwrite newer data.

**Business idempotency:** the same checkout command, even if the HTTP request is sent multiple times, **does not create multiple orders or charge multiple times**.

Two different layers:

| Question | Answered by SDK? | Answered by business application? |
|---|---|---|
| Should the request be retried pre-dispatch? | Has SDK context | Does not need socket awareness |
| Did the mutation request reach the server? | May know or must report ambiguous | Must handle if uncertain |
| Was the same checkout ID already processed? | Unaware of business workflow | **Must verify** |
| Is a duplicate ID the same payload or a different request? | SDK only knows the key exists | **Must compare fingerprint/tenant** |
| May the payment gateway be charged again? | No | **Must use gateway idempotency** |

Do not replace the default `RetryStrategy` with "retry all writes" without proving side effects are safe. The SDK's `BestEffortRetryStrategy` already handles safely retryable cases by default; the application adds **business-invariant-driven retries**, never blindly re-running non-idempotent mutations.

### 9.1. Retrying adds load to a failing system

If replicas/disks are overloaded, 1,000 simultaneous timeouts each retrying 5 times can worsen congestion. You need:

- Exponential backoff with jitter.
- A retry budget within the overall deadline.
- Concurrency limits.
- Circuit breakers where appropriate.
- A reconciliation queue for unclear outcomes instead of spamming the server.

## 10. Never Treat Every Mutation as Idempotent

| Operation | If re-sent after an ambiguous outcome | What must be protected |
|---|---|---|
| `insert(id, body)` | Second attempt may report duplicate if first committed | Fixed ID and fingerprint; duplicate is not necessarily an error if same request |
| `upsert(id, body)` | May rewrite body and overwrite someone else's changes | CAS/ownership, version, business rule checks |
| `replace(id, body, CAS)` | Old CAS may conflict if first attempt committed | Re-read, recompute state; do not drop CAS |
| `remove(id)` | Second attempt may return not-found | Verify business completion; retain audit if needed |
| `increment/decrement` | May increment/decrement twice | Command ID/dedupe, transaction, or alternative design |
| `mutateIn` | Depends on subdoc op: replacing a field differs from counter/array append | Evaluate each subdoc operation |
| Transaction callback | May be re-run by SDK | No non-idempotent external side effects inside callback |

### 10.1. "Upsert the same JSON" is not always safe

If request A upserts a body and request B edits some fields, a late retry of A can overwrite B's changes. Repeatability of a JSON value is not enough to declare a workflow idempotent under concurrent writers.

### 10.2. "Insert duplicate key" requires reconciliation

If `orderId` already exists and matches the previous checkout's tenant/fingerprint, returning the existing result is a **business-level idempotent choice**. If the payload differs, you must reject or return conflict; never reuse someone else's record.

### 10.3. Counters are dangerous on timeout

Suppose `increment("inventoryReserved")` succeeded yet the response was lost; a retry can increment again. Do not treat a standalone counter mutation as exactly-once. For inventory/finance, use command deduplication or appropriate transactional invariants.

## 11. Designing Document IDs and Idempotency Keys

A simple pattern:

~~~text
Input:
  tenantId = 42
  checkoutId = checkout-abc
  canonicalRequestFingerprint = SHA-256(canonical payload)

Document key:
  tenant::42::checkout::checkout-abc
~~~

Important fields:

~~~json
{
  "tenantId": "42",
  "checkoutId": "checkout-abc",
  "requestFingerprint": "sha256-of-canonical-request",
  "status": "NEW",
  "total": 1490000
}
~~~

Rules:

1. The same tenant and checkout must yield **the same document ID** across all retries.
2. A key must never be reused for a different payload; if fingerprints differ, return **conflict**.
3. Do not embed sensitive PII/tokens directly in document keys or logs.
4. Keep idempotency records long enough relative to client retry windows.
5. If TTL is used on idempotency records, do not let records expire before a late retry could replay the side effect.
6. Never generate a new timestamp/random ID on each retry of the same business action.

### 11.1. Canonical fingerprints must be stable

If a JSON request has different field ordering with identical meaning, hashing raw strings can differ. Normalize or store the key comparison fields so an unstable fingerprint never treats a valid retry as a mismatch.

### 11.2. Stable IDs do not replace transactions

An order record and a payment record may need consistent updates. Idempotency prevents duplicate business commands, while transactions/sagas/outboxes handle **atomicity or multi-system coordination** depending on scope.

## 12. Workflow for Handling Unclear Write Outcomes

### 12.1. State machine of a business command

~~~mermaid
flowchart TD
    A["Receive POST + Idempotency-Key"]
    B["Generate fixed document ID + fingerprint"]
    C["INSERT with required durability"]
    D{"Outcome"}
    S["Success: confirm saved state"]
    X["Duplicate: read/compare fingerprint"]
    U["Ambiguous: route to verification flow"]
    H{"KV read finds matching record?"}
    Y["Yes: complete business command per reconciliation rules"]
    N["No/unclear: bounded retry or NEEDS_RECONCILIATION"]
    F["Different payload: conflict"]
    A --> B --> C --> D
    D -->|"Success"| S
    D -->|"Duplicate"| X
    D -->|"Ambiguous"| U
    X --> H
    U --> H
    H -->|"Match"| Y
    H -->|"Not found/unknown"| N
    H -->|"Mismatch"| F
~~~

**Attention:** KV readback verifies **observable data state**; it does not automatically prove the earlier mutation reached a specific durability level if the server used fallback or you do not know the effective policy. Do not infer from `get` finding a record that the old response "actually succeeded at `PERSIST_TO_MAJORITY`."

### 12.2. Why a single `get(id)` returning not-found is not enough

While a durable write is pending, another client may see the **old value** or not see the new document yet. If a read arrives before commit/abort, an initial not-found does not guarantee the mutation will **not** commit afterward.

Therefore:

- Keep the ID fixed so retries never create a **second document**.
- If state is still unclear, apply a bounded wait/backoff policy.
- When total deadline expires, mark for reconciliation.
- Do not trigger new external side effects based on an immediate "not found."
- Use an **independent, pre-designed durable workflow record/queue** if long-lived tracking is needed.

### 12.3. Duplicate is not proof of the same request

If `insert` throws `DocumentExistsException`, read the existing copy and compare fingerprint, tenant, checkoutId, and status. Only return idempotent success when **business attributes match**, not merely because string IDs match.

## 13. Reconciling Business State Instead of Just "Reading the Document"

An order may pass through states:

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> STORED: Valid record exists
    REQUESTED --> NEEDS_RECONCILIATION: Ambiguous exceeds budget
    NEEDS_RECONCILIATION --> STORED: Verified created
    NEEDS_RECONCILIATION --> FAILED: Unverified and processing window expired
    STORED --> PAID: Gateway confirmed and valid state transition
    STORED --> CANCELLED: Business cancellation
~~~

Never move an unclear request directly to `FAILED` solely because of an HTTP timeout. `FAILED` should mean **there is evidence/a procedure concluding** that the business command cannot or need not complete.

In payment systems, an existing record does not prove the gateway charged; reconcile with the payment provider using the idempotency key and reliable receipt/reference.

### 13.1. Where does a reconciliation job get its data?

- Request ID/idempotency key.
- Tenant and fingerprint.
- Operation name, document ID, expected business state.
- Timestamp, attempt count, observed errors.
- External source details (gateway transaction ID if any).
- Final procedure to record processed/rejected.

A scheduled job cannot "heal" every failure if the initial command was never stored reliably anywhere. Design command/inbox/outbox persistence appropriate for your RPO.

## 14. Java SDK: Specifying Durability and Timeout Explicitly

Java SDK 3.x example:

~~~java
import java.time.Duration;
import com.couchbase.client.core.msg.kv.DurabilityLevel;
import com.couchbase.client.java.json.JsonObject;
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;

String id = "tenant::42::checkout::checkout-abc";

JsonObject orderBody = JsonObject.create()
    .put("tenantId", "42")
    .put("checkoutId", "checkout-abc")
    .put("requestFingerprint", requestFingerprint)
    .put("status", "NEW")
    .put("total", 1490000);

var result = orders.insert(
    id,
    orderBody,
    insertOptions()
        .durability(DurabilityLevel.MAJORITY)
        .timeout(Duration.ofSeconds(6))
);
~~~

In the example:

- `orders` is a configured `com.couchbase.client.java.Collection`.
- `requestFingerprint` is computed once from the canonical business request.
- `insert` rejects an existing ID.
- `MAJORITY` is the **acknowledgment requirement**, not a timeout.
- `timeout(6s)` is the per-operation SDK deadline chosen per SLO; it does not guarantee completion within 6 seconds.

Do not recreate `Cluster.connect(...)` per request. Spring applications should reuse connection lifecycles and configure TLS/secret management properly for the environment.

## 15. Java SDK: An Exception Classification Pattern

Below is a **classification core** example, not a complete production service:

~~~java
import com.couchbase.client.core.error.AmbiguousTimeoutException;
import com.couchbase.client.core.error.UnambiguousTimeoutException;
import com.couchbase.client.core.error.DurabilityAmbiguousException;
import com.couchbase.client.core.error.DurabilityImpossibleException;
import com.couchbase.client.core.error.DocumentExistsException;

enum WriteDecision {
    SUCCESS,
    CHECK_EXISTING,
    RECONCILE,
    RETRY_WITH_BUDGET,
    FAIL_ENVIRONMENT
}

// Interpret the outcome of a create-only call.
WriteDecision attemptInsert(
        com.couchbase.client.java.Collection collection,
        String id,
        com.couchbase.client.java.json.JsonObject body) {
    try {
        collection.insert(
            id, body,
            com.couchbase.client.java.kv.InsertOptions.insertOptions()
                .durability(
                    com.couchbase.client.core.msg.kv.DurabilityLevel.MAJORITY
                )
                .timeout(java.time.Duration.ofSeconds(6))
        );
        return WriteDecision.SUCCESS;
    } catch (DocumentExistsException e) {
        // Cannot return success yet: must read and compare fingerprint.
        return WriteDecision.CHECK_EXISTING;
    } catch (DurabilityAmbiguousException | AmbiguousTimeoutException e) {
        // Must not conclude unwritten or written.
        return WriteDecision.RECONCILE;
    } catch (UnambiguousTimeoutException e) {
        // Retry only when budget remains and business rules still allow.
        return WriteDecision.RETRY_WITH_BUDGET;
    } catch (DurabilityImpossibleException e) {
        // Do not auto-downgrade level; escalate for topology investigation.
        return WriteDecision.FAIL_ENVIRONMENT;
    }
}
~~~

**Example scope:** does not handle all `CouchbaseException` types, return HTTP responses, implement reconciliation, or cover all SDK exceptions. Production code must also classify bucket/permission errors, `DurabilityLevelNotAvailableException`, `RequestCanceledException`, and version-specific cases.

### 15.1. Do not catch everything into a retry

Wrong:

~~~java
try {
    orders.insert(id, body, insertOptions().durability(DurabilityLevel.MAJORITY));
} catch (RuntimeException ex) {
    orders.insert(generateAnotherRandomId(), body); // DANGEROUS
}
~~~

That can create duplicates if the first mutation committed. It can also trigger a retry storm when the cluster lacks replicas.

### 15.2. `UnambiguousTimeout` does not exempt business rule checks

When the current operation is determined by the SDK to have produced no side effect, retrying with the same **ID and payload** can be reasonable, yet the caller may have sent another command or business state may have changed. Business-layer protection is still necessary.

## 16. CAS and Replace After a Timeout

Suppose `order.status = NEW` with CAS V1. The API wants to transition to `PAID`:

~~~java
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;
import com.couchbase.client.core.msg.kv.DurabilityLevel;
import java.time.Duration;

var old = orders.get(orderId);
var oldBody = old.contentAsObject();

if (!"NEW".equals(oldBody.getString("status"))) {
    throw new IllegalStateException("Order is no longer NEW");
}

var next = oldBody.put("status", "PAID");

orders.replace(
    orderId, next,
    replaceOptions()
        .cas(old.cas())
        .durability(DurabilityLevel.MAJORITY_AND_PERSIST_TO_ACTIVE)
        .timeout(Duration.ofSeconds(8))
);
~~~

If the response is lost:

- The mutation may have committed: CAS may have changed; retrying with CAS V1 may be rejected.
- The mutation may not have committed: CAS may still be V1 or a pending mutation may exist.
- Another writer may have changed state to `CANCELLED` or another status.

**Strategy:** re-read, check state/payload/business rules before deciding to retry; never drop CAS to force an update. If state is already `PAID` due to the same business command, you can evaluate idempotent success after reconciling the transaction reference.

### 16.1. Retrying with a new CAS and old body is also dangerous

After a CAS mismatch, fetching the new CAS and sending the old body without reading/merging newer data can wipe out another request's changes. CAS is only effective when **re-reading the current copy and recomputing the mutation**.

### 16.2. TTL is not the answer to timeouts

A mutation with expiry/TTL is still subject to ambiguity when its response is lost. Setting a 30-minute TTL says nothing about SyncWrite success or order durability; expiration governs **lifecycle**, not replication/persistence acknowledgment.

## 17. Spring Data Couchbase: Entity Defaults Do Not Solve Ambiguity

In Spring Data Couchbase, an entity can declare default durability:

~~~java
import com.couchbase.client.core.msg.kv.DurabilityLevel;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document(durabilityLevel = DurabilityLevel.MAJORITY)
@Scope("sales")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    @Version
    private Long version;

    private String tenantId;
    private String checkoutId;
    private String requestFingerprint;
    private String status;
    private Long total;

    // Constructors/getters/setters omitted.
}
~~~

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
~~~

~~~java
OrderDocument stored = orderRepository.save(order);
~~~

Understand that:

- `@Document(durabilityLevel = ...)` is **default durability metadata** for mutations through Spring Data mapping when supported by the version.
- `@Version` uses **CAS/optimistic locking**, not durability or timeouts.
- `save` returns the entity upon completion per current contract; an exception when `save` times out **does not prove the mutation rolled back**.
- A code path calling SDK `Collection.insert(id, JsonObject)` **does not automatically read Spring annotations**.
- Exception names may be translated by Spring Data; verify exception translation in your project's version.

### 17.1. Choose create-only over save when business logic requires it

`save` is a CRUD abstraction; when creating orders by idempotency key, you may prefer `insertById` to **report duplicates instead of overwriting**:

~~~java
OrderDocument created = template
        .insertById(OrderDocument.class)
        .withDurability(DurabilityLevel.MAJORITY)
        .one(order);
~~~

This makes operation semantics explicit. Duplicate/idempotency checks and timeout handling are still needed; `insertById` does not solve reconciliation on its own.

### 17.2. Overriding levels does not eliminate timeout risk

~~~java
OrderDocument result = template
        .upsertById(OrderDocument.class)
        .withDurability(DurabilityLevel.PERSIST_TO_MAJORITY)
        .one(order);
~~~

`withDurability` specifies the requirement for the mutation; it does not promise every response returns before the HTTP deadline, prevent concurrent unintended updates, or bypass bucket minimums.

### 17.3. Repositories and SDK have different exception shapes

The SDK may throw `DurabilityAmbiguousException` or `AmbiguousTimeoutException`. Depending on Spring Data version, repositories/templates may wrap or translate certain errors into `DataAccessException` or another class.

Do not write a catch for one SDK exception class at the repository layer **and assume all ambiguous cases are handled**. Integration tests must verify the actual exception/cause chain under fault injection.

## 18. Reactive and Cancellation: Caller Stopping Wait Is Not Rollback

The Reactive Couchbase SDK and Spring Data Couchbase use `Mono`/`Flux` publishers. Adding a timeout operator:

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;

Mono<?> write = orders.reactive()
        .insert(
            orderId,
            orderBody,
            insertOptions().durability(DurabilityLevel.MAJORITY)
        )
        .timeout(Duration.ofSeconds(4));
~~~

`Mono.timeout(...)` sets a limit **in the Reactor pipeline**. On timeout, Reactor can cancel the subscription, yet **there is no guarantee an already-dispatched mutation is rolled back at the Data Service**. If the server commits before or after the caller stops waiting, the business command may still succeed.

### 18.1. Two deadlines must be designed together

~~~text
HTTP/gateway timeout:  5 seconds
Reactor timeout:       4 seconds
SDK durable timeout:   6 seconds
Server SyncWrite:      per supported protocol/timeouts

This is an illustrative configuration ONLY, NOT a default recommendation.
~~~

If Reactor times out before the SDK without a reconciliation mechanism, the caller may receive an error while the SDK/server continues or just completed the side effect.

Do not pick numbers just to "shrink monotonically from outside to inside"; analyze **when to return an uncertain status, who holds the operation ID, and who owns reconciliation**.

### 18.2. `retryWhen` can re-send mutations

Wrong:

~~~java
Mono<?> unsafe = Mono.defer(() ->
        orders.reactive().insert(
            java.util.UUID.randomUUID().toString(),
            orderBody,
            insertOptions().durability(DurabilityLevel.MAJORITY)
        )
    )
        .retryWhen(reactor.util.retry.Retry.max(3));
~~~

Because `Mono.defer` re-runs the lambda on each new subscription, each retry in the example can generate a different document ID, creating duplicate orders. Worse, retrying every exception can re-execute a mutation in an ambiguous state.

Safer approach:

~~~java
String stableOrderId = "tenant::42::checkout::checkout-abc";

Mono<?> controlled = orders.reactive()
        .insert(
            stableOrderId,
            orderBody,
            insertOptions().durability(DurabilityLevel.MAJORITY)
        )
        .retryWhen(
            reactor.util.retry.Retry.backoff(
                    2, Duration.ofMillis(100)
                )
                .filter(error ->
                    error instanceof
                    com.couchbase.client.core.error.UnambiguousTimeoutException
                )
        );
~~~

This snippet only illustrates retrying **an error group confirmed by the SDK to produce no side effects**; production also needs coordination with total deadlines, duplicate handling, tracing, and business state. Do not use `retryWhen` for ambiguous mutations without a verify/reconcile design.

### 18.3. Spring WebFlux must also preserve the idempotency key

Whether a controller returns `Mono<ServerResponse>` or Spring MVC returns a synchronous response, HTTP clients can re-send requests on timeout. An idempotency key must be handled at the **service/business layer**, not merely inside a single subscription.

## 19. Designing HTTP Responses When Database Outcomes Are Unclear

When handling `POST /orders`, there is more than just success and failure:

| Actual state | Should we return "order created"? | Contract suggestion |
|---|---|---|
| Mutation returns clear success, level met | Yes | `201 Created` with order ID |
| Duplicate document matching idempotent request | May return prior result | `200/201` per published API contract |
| Same idempotency key yet different fingerprint | No | `409 Conflict` |
| Unambiguous mutation failure, zero effect | No | Appropriate error; retryable with same key |
| Ambiguous mutation | **Assert neither created nor uncreated** | Return error/"unconfirmed outcome" with operation ID and lookup guidance |
| Command durably stored **in an independent inbox/queue system** | Can confirm **request received**, not yet Couchbase order saved | `202 Accepted` with status endpoint, if factually true |

**Warning:** never return `202 Accepted` solely because Couchbase timed out if **no reliable store actually holds the command for follow-up processing**. If a process crash would lose the command, calling it "durably accepted" is false.

### 19.1. Illustrative response when unconfirmed

~~~json
{
  "code": "ORDER_WRITE_UNCONFIRMED",
  "requestId": "checkout-abc",
  "message": "Unable to verify order save result.",
  "nextAction": "Look up by requestId or retry with the same Idempotency-Key."
}
~~~

The HTTP status can be `503 Service Unavailable`, `504 Gateway Timeout`, or a code matching gateway/API policy. The core point is not one fixed status code, but that **the contract does not definitively declare the mutation failed or succeeded**.

### 19.2. Status query endpoints need verifiable truth

~~~http
GET /operations/checkout-abc
~~~

This endpoint can return business command status **if the application has a reliable record/status store to query**. If it merely reads an `orderId` after a timeout, it must account for pending writes and stale queries to avoid jumping to premature conclusions.

### 19.3. Propagating idempotency keys across layers

Gateway, service, SDK adapter, reconciliation worker, and payment gateway should correlate on the same business operation ID when appropriate. You do not need to expose sensitive IDs everywhere; hash/redact them in logs.

## 20. End-to-End Timeout Budgets Instead of Raising a Single Number

An endpoint has multiple steps:

~~~text
POST /orders
  1. Parse + authorize
  2. Validate cart, price, inventory
  3. KV insert order with MAJORITY
  4. External side effect or outbox
  5. Serialize response
~~~

Total time includes network RTT, queueing, business CPU, DB I/O, transaction contention, and response. If the DB durable write defaults to 10 seconds yet the target HTTP p99 SLO is 800 ms, **that mismatch requires an architectural decision**, not blindly changing timeouts.

### 20.1. Example budget table

| Component | Design assumption | What to check |
|---|---:|---|
| Auth/validation | 40 ms | Actual p99, not average |
| Read business state | 80 ms | KV vs. SQL++ differ |
| Durable mutation | 450 ms | p95/p99 by load and level |
| Response/network | 60 ms | Gateway/zone |
| Headroom | 170 ms | GC, jitter, contention |
| **Illustrative total** | **800 ms** | Must not be treated as a proven SLO |

Numbers are examples only. End-to-end p99 cannot be computed accurately by summing each step's p99 because distributions and correlations differ; measure real HTTP requests.

### 20.2. When durable write p99 exceeds SLO

First:

1. Identify whether one or many vBuckets/hot keys are affected.
2. Check replica health, rebalance/failover, and quorum.
3. Check disk/network latency, especially for persistence levels.
4. Measure SDK retries and caller retries; avoid load amplification.
5. Evaluate cluster scaling/capacity or workflow redesign if truly needed.
6. Change durability only after the business owner evaluates the RPO change.

Raising timeouts can reduce some failures from overly short deadlines, yet **does not eliminate bottlenecks**—and can lengthen user wait times.

## 21. GSI and SQL++: Timeouts Differ, and "Written Yet Not Visible" Differs Too

After a KV `insert` completes a durable write, `findById(id)` queries the Data Service by ID. A derived repository query by `status` typically uses SQL++ and GSI, which update **asynchronously**.

~~~text
T0: insert orderId with MAJORITY -> success
T1: SQL++ WHERE status="NEW" -> row not visible yet
T2: GSI catches up with mutation
T3: SQL++ query sees row
~~~

This can be **index freshness**, not a durability error or timeout.

| Need | Mechanism |
|---|---|
| OrderId known, need reconciliation after timeout | KV get by ID, then inspect fingerprint/state |
| List tolerates delayed updates | SQL++ `not_bounded` |
| Need GSI to catch up to mutations before request | `request_plus` |
| Need read-your-own-write for a specific token | `consistentWith(MutationState)` when a valid token exists |

Never use default SQL++ as the sole verification step for an ambiguous KV insert: stale indexes cause false negatives. Conversely, `request_plus` can increase query latency yet **cannot fix an ambiguous durable mutation whose commit status is unknown**.

## 22. Transaction and Outbox Guarantees Do Not Replace Timeouts

A workflow may update `orders` and `inventory` inside Couchbase Transactions. Transactions have their own retry, timeout, and commit semantics; callbacks may be re-executed by the SDK on conflicts.

- A transaction timeout may also require state verification; never assume all mutations rolled back solely from an HTTP timeout.
- Mutations outside the transaction do not automatically share the transaction's atomicity.
- Never call non-idempotent payment gateways/emails/Kafka directly inside a transaction callback.
- A KV write's durability option **does not configure the durability of an entire transaction** outside actual transaction APIs/settings.

### 22.1. Transactions handle multi-document atomicity; idempotency handles command retries

| Goal | Mechanism |
|---|---|
| Multiple-document KV mutations commit/roll back together | Couchbase Transactions per supported contract |
| One HTTP business command does not create two orders | Idempotency key + dedupe + reconciliation |
| Never charge payment gateway twice | Gateway idempotency and workflow orchestration |
| Outbound events not lost/duplicated uncontrollably | Outbox/inbox, retries, and idempotent consumers |
| One mutation acknowledged by enough replicas/persistence | `DurabilityLevel` and topology |
| Recover from site loss or accidental deletion | Backup/DR and retention policies |

No single mechanism solves every row here. Proper timeout design must consider **the entire path of side effects**.

## 23. An Application Runbook for Handling Ambiguous Mutations

This is an application-layer runbook, not a production failover guide.

### Step 1 — Record identity and context

Log: `requestId`, idempotency key hash, keyspace, operation, document ID hash, requested durability, timeout budget, SDK exception, timestamp.

### Step 2 — Classify the error

Is it `DocumentExists`, CAS mismatch, `DurabilityImpossible`, `UnambiguousTimeout`, or ambiguous? Never collapse everything into `IOException` and retry.

### Step 3 — Verify by KV ID

Read the record if reachable; compare tenant, checkout ID, and fingerprint. If a matching copy exists, determine which business workflow milestone was reached. If not found, record **unverified**, not guaranteed non-existent.

### Step 4 — Bound retries and side effects

Retry with the same business ID/document ID per policy. Never call the payment gateway a second time or emit new events while state is unclear. Apply backoff/jitter and total deadlines.

### Step 5 — Record for reconciliation

If budget is exceeded, route the command to a **designed reliable tracking system**, or flag for intervention if no safe state store exists. Reconciliation needs an owner, SLA, and alerts.

### Step 6 — Escalate to the right team

If many errors stem from missing replicas, active failover, rebalance, or disk/network issues, send aggregated evidence to DBA/SRE; never disable TLS or lower durability levels on your own.

### Step 7 — Close incidents with reconciliation

Do not merely restore success rates; resolve remaining ambiguous requests, duplicate orders, duplicate charges, and undecided records.

## 24. Observability: Metrics That Actually Diagnose Timeout Causes

### 24.1. Service/Java SDK side

- KV mutation p50/p95/p99 broken down by `insert/replace/upsert/remove`.
- `requestedDurability` and keyspace, per endpoint.
- Error rates split by `ambiguousTimeout`, `unambiguousTimeout`, `durabilityAmbiguous`, `durabilityImpossible`, CAS mismatch, duplicate.
- Retry attempts/reasons, elapsed time, request queueing, timeout configuration.
- Count of `NEEDS_RECONCILIATION` workflows, time awaiting reconciliation, final outcomes.
- HTTP API p95/p99, gateway timeouts, and caller retries.
- Business duplicates and repeated payment side effects.

### 24.2. Cluster side

- Data Service active/replica vBucket health, under-replication.
- CPU, disk latency/IOPS, memory, network saturation.
- Failover, rebalance, and cluster map churn.
- Pending SyncWrites, timeouts/aborts, and service health where telemetry is available per version.
- Bucket minimum durability / fallback configuration change events.
- Backup success, RPO/RTO in recovery exercises.

### 24.3. Safe log template

~~~text
time=2026-11-25T03:10:00Z
service=order-api
operation=KV_INSERT
bucket=commerce scope=sales collection=orders
correlationId=checkout-abc
docKeyHash=redacted
durabilityRequested=MAJORITY
sdkTimeoutMs=6000
outcome=AMBIGUOUS
exceptionClass=AmbiguousTimeoutException
attempt=1
durationMs=...
retryReasons=redacted-summary
reconciliationStatus=OPEN
~~~

These fields are an **illustrative format**, not a claim that the SDK emits every metric automatically. Never log payment JSON, secrets, tokens, or raw document IDs containing PII.

## 25. Triage: Configuration Timeout or Infrastructure Timeout?

| Symptom | Check in application | Escalate to DBA/SRE when |
|---|---|---|
| Many `UnambiguousTimeout` right before dispatch | Bootstrap, DNS, TLS, SDK routing, connection management | Network policies or cluster endpoints unreachable |
| Only `MAJORITY` times out, `NONE` has few errors | Level/replica/bucket policy, p99 | Replicas lack quorum, Data nodes failing over |
| Persist levels slow, memory majority fine | Compare latency by level, timeouts | Disk I/O bottleneck and storage capacity |
| Timeouts coincide with rebalance | Timestamps, retry reasons, ambiguous counts | Data movement, vBucket owner churn |
| High CAS conflicts on one key | Business concurrency and retry loops | Hot keys or Data saturation beyond design |
| Gateway returns 504 before SDK timeout | Per-layer deadlines, caller cancellation | Fix timeout budgets/workflows, not just cluster |
| Reactor `Mono.timeout` appears | Operator placement, side-effecting publishers, cancellation | Escalate to infra only if real SDK latency is high |
| Duplicates after timeout | ID generation, idempotency, HTTP retries | Usually requires application fix first |
| `findById` sees record, SQL++ misses it | Scan consistency and GSI lag | Index Service overloaded, index offline |
| SDK reports `DurabilityImpossible` | Bucket type, replica count, and level | Fix topology/policy; do not retry infinitely |

Multiple causes may occur simultaneously; use correlation IDs/timestamps to connect events rather than guessing from one isolated exception.

## 26. Case Study A — HTTP Timeout Shorter Than Durable Write

**Scenario:** the gateway has a 2-second upstream timeout, and the app SDK durable timeout is 10 seconds. `POST /checkout` receives 504 after 2 seconds. A few seconds later, the server may commit the order.

**Wrong fix:** mobile generates a new checkoutId and retries.

**Right fix:** mobile preserves the idempotency key. Backend/API contracts distinguish "unconfirmed" from "definitely failed," with a reliable read/reconciliation path. If acknowledging receipt for deferred processing, use a pre-designed durable inbox/queue.

**Lesson:** HTTP timeouts do not roll back database mutations, and correctness must be designed across layers.

## 27. Case Study B — Replica Lost, `MAJORITY` Cannot Complete

**Scenario:** a bucket has one Data replica. For the relevant vBucket, majority requires active and replica. The replica loses connectivity, while active still serves `get(id)`.

**Symptom:** mutations requiring `MAJORITY` may time out or report durability unavailable/impossible, while certain reads continue normally.

**Action plan:**

1. Check effective level, replica count, and topology.
2. Do not enable fallback or auto-lower durability to "stop errors" without RPO change sign-off.
3. Cap caller retries to avoid creating load storms.
4. Verify whether ambiguous mutations committed per business workflow.
5. Have DBA/SRE restore redundancy/rebalance per runbook.

**Lesson:** timeouts can be an intentional consequence of the contract "do not report success without majority."

## 28. Case Study C — CAS Conflict After a Timeout

**Scenario:** an order is `NEW` with CAS V1. Request A calls `replace(CAS V1)` to move to `PAID`. A's response is lost. A retries with the same CAS V1 and receives a CAS mismatch.

**Mistake:** concluding "A failed," dropping CAS, and calling `upsert` `PAID` or overwriting the current state.

**Correct:** re-read the document; if status is `PAID` and the transaction reference matches A, you can conclude the business command reached the expected state after verification. If it is currently `CANCELLED` or belongs to another request, follow the state machine and do not overwrite. Also reconcile with the gateway before calling payment again.

**Lesson:** a CAS mismatch after a timeout can itself indicate the version changed, though it does not tell you **who** changed it without reading and inspecting.

## 29. Case Study D — Reactive Retry Multiplies Mutations

**Scenario:** a pipeline increments a units-sold counter:

~~~java
Mono<?> sold = counters.reactive()
    .binary()
    .increment("sold::sku-A1")
    .retryWhen(reactor.util.retry.Retry.max(5));
~~~

This snippet is an anti-pattern example only; exact counter APIs depend on SDK overloads and should not be copied to production unverified. If the first increment happened yet the response was lost, resubscribing can increment again.

**Redesign:** use a command ID + dedupe record/table or appropriate transaction/invariant, bound retries, and reconcile. In ordering flows, replace standalone counters with inventory updates protected by CAS/transactions if business rules forbid overselling.

**Lesson:** reactive retries do not guarantee exactly-once; non-idempotent mutations need workflow protection.

## 30. Fault Testing in Authorized Environments

Never hard-failover production just to verify a lesson. Build a test/staging cluster or network fault-simulation environment with clear **permissions and runbooks**.

| Test case | Condition | Required verification |
|---|---|---|
| **SDK pre-dispatch timeout** | Isolate endpoint before request can be sent | Unambiguous error when SDK has evidence; bounded retry |
| **Response drop after commit** | Controlled test proxy/fault mock | Ambiguous outcome creates zero duplicates |
| **Server SyncWrite pending** | Intentionally slow or isolated replica | Reads see old value; concurrent key updates may hit in-progress |
| **1 replica lost** | Test cluster with one replica | Majority writes do not degrade into weaker success contrary to policy |
| **2 replicas, one slow** | 3-Data-node test cluster | Observe actual quorum/latency behavior |
| **Rebalance during writes** | Execute per test runbook | Measure ambiguous outcomes, recovery, and idempotency |
| **Gateway 504 before SDK** | Gateway timeout shorter than SDK | Caller retries with same idempotency key; does not create two orders |
| **Reactor `Mono.timeout`** | Subscriber cancels early | Cancellation is not treated as rollback |
| **CAS after timeout** | Dropped response on replace | Readback/recompute state; do not force upsert |
| **SQL++ lag** | KV write then GSI query | Do not treat SQL++ not-found as write failure |
| **Backup/restore** | Restore to isolated environment | RPO/RTO measured independently from durability |

### 30.1. Most important assertions

Tests must verify at the **business level**:

- The same `Idempotency-Key` never creates two orders.
- No double charges occur.
- Never report order created unless backend evidence matches the contract.
- Every ambiguous outcome has a reconciliation flow and final resolution.
- Durability levels are not lowered during replica failures without approval.
- Metrics distinguish client, network, SDK, and cluster failures.

### 30.2. Do not test durability by sleeping then querying SQL++

`Thread.sleep(500)` followed by `SELECT ...` does not prove a mutation persisted on a majority. It may only measure GSI freshness or query plan behavior. Durability testing must rely on operation contracts/levels, bucket types/topologies, and fault scenarios.

## 31. Self-Study Exercises

### Exercise A — Three request stages

Explain pre-dispatch, dispatch, and response. When can the SDK determine an unambiguous timeout? Why can a post-dispatch timeout be ambiguous?

### Exercise B — Three deadline layers

HTTP gateway timeout 2 seconds, Reactor timeout 3 seconds, SDK `kvDurableTimeout` 10 seconds. Which conclusions **cannot** be drawn solely because mobile received HTTP 504? Propose an alternative API contract.

### Exercise C — Default timeouts

State `kvTimeout` and `kvDurableTimeout` values per referenced Java SDK documentation. Why do docs warn against setting `kvDurableTimeout` above 65 seconds? Why shouldn't you blindly bump everything to 60 seconds?

### Exercise D — Exception classification

Distinguish `AmbiguousTimeoutException`, `UnambiguousTimeoutException`, `DurabilityAmbiguousException`, `DurabilityImpossibleException`, and `DocumentExistsException`. Which errors require reconciliation rather than blind retry?

### Exercise E — Idempotent insert

Design a document key from tenantId and checkoutId. If a retry reports duplicate, what details must be reconciled before returning the existing result?

### Exercise F — CAS and lost updates

A `replace` with CAS V1 times out, then a retry reports mismatch. Can you conclude the first attempt committed? Outline the steps to re-read and check business state.

### Exercise G — Upsert and counters

Why is `upsert` with the same body not always safe under multiple writers? Why must `increment` not auto-retry after an ambiguous timeout?

### Exercise H — Reactor

Explain why `Mono.timeout` and `retryWhen` do not automatically guarantee rollback/exactly-once. Write pseudo-code generating a stable ID prior to subscription and retrying only the unambiguous group.

### Exercise I — SQL++ and GSI

KV `get(id)` sees the order, yet derived query `findByStatus` does not. Is this a timeout, durability failure, or index lag? How do you pick the right verification approach?

### Exercise J — Runbook

Write a 7-step runbook when `POST /orders` experiences 2% ambiguous outcomes during rebalance. Which metrics, owners, and reconciliation workflows are needed?

### Exercise K — HTTP design

When can you return `201`, `409`, and `202`? Why can you not use `202 Accepted` to mask a Couchbase timeout if the command has not been durably stored elsewhere?

### Exercise L — Fault injection

Design a staging test for "server commits but response is dropped." Prove that one checkout creates only one order and state is reconciled after the SDK/client deadline expires.

## 32. Pre-Production Checklist

- [ ] Document durability levels and mutation types on every critical endpoint.
- [ ] Distinguish timeouts at gateway, service/Reactor, SDK, and server.
- [ ] Verify effective `kvTimeout`/`kvDurableTimeout` per SDK/version; never guess.
- [ ] Do not raise every timeout to mask disk/replica/network saturation.
- [ ] Classify `AmbiguousTimeout`, `UnambiguousTimeout`, and `DurabilityAmbiguous` separately.
- [ ] Confirm Spring Data exception translation/cause chains in integration tests.
- [ ] Use stable IDs and fingerprints for every business command.
- [ ] On `insert` duplicate, read/compare fingerprints before returning success.
- [ ] On `replace` CAS mismatch, read and re-evaluate business rules.
- [ ] Never blindly retry counters/upserts/non-idempotent transaction side effects.
- [ ] Never use `Mono.timeout` as a Couchbase rollback command.
- [ ] Bound retries/backoff, concurrency, overall deadlines, and circuit breakers as needed.
- [ ] For ambiguous outcomes, maintain a reconciliation owner, SLA, and reliable data source.
- [ ] Never return `202 Accepted` without a reliable inbox/queue to continue processing.
- [ ] Never auto-lower `DurabilityLevel` during replica shortages without RPO review.
- [ ] Never use default SQL++ queries as proof that a KV mutation does not exist.
- [ ] Maintain dashboards for p95/p99, retry reasons, timeout rates, ambiguous counts, and business duplicates.
- [ ] Run failure drills for dropped responses, rebalance, replica failures, and HTTP timeouts.
- [ ] Never log PII/credentials/payment tokens during investigations.
- [ ] Maintain backup/DR and reconciliation procedures beyond replica scope.

## 33. Summary

**A timeout does not mean a write operation failed.** A Couchbase KV mutation may have already committed while the response never reached the client. The Java SDK distinguishes `UnambiguousTimeoutException` (grounds to believe the operation caused no side effects) from `AmbiguousTimeoutException` (uncertain whether it completed); durable writes also have `DurabilityAmbiguousException` and dedicated replication/persistence errors.

In **Spring Data Couchbase**, `repository.save`, `CouchbaseTemplate.withDurability(...)`, Java SDK mutation options, and reactive publishers are all subject to this physical reality. `@Version`/CAS prevents overwrites and `DurabilityLevel` sets acknowledgment conditions, yet **no mechanism guarantees the client always receives the response**. Reactor cancellation, HTTP 504, or a SQL++ query not seeing a document are not proof of rollback either.

Proper design requires **stable document IDs/idempotency keys, fingerprints, exception classification, bounded retries, pending-state-aware KV readbacks, reconciliation, and honest API contracts**. Measure p99, monitor replicas/disk/network, and drill failures. When an outcome is unclear, the accurate state is **"unconfirmed,"** never arbitrarily choosing "succeeded" or "never happened."

## Official References

1. [Couchbase Java SDK — Handling Errors](https://docs.couchbase.com/java-sdk/current/howtos/error-handling.html): request lifecycle, ambiguous/unambiguous timeouts, SDK retry/idempotence, error context, and Reactor.
2. [Couchbase Java SDK — Client Settings](https://docs.couchbase.com/java-sdk/current/ref/client-settings.html): timeout settings, `kvTimeout`, `kvDurableTimeout`, and SyncWrite limits.
3. [Couchbase Java SDK — Error Messages](https://docs.couchbase.com/java-sdk/current/ref/error-codes.html): timeout/cancellation categories and KV errors.
4. [Couchbase Server — Durability](https://docs.couchbase.com/server/current/learn/data/durability.html): SyncWrite pending/commit/abort, timeouts, ambiguous results, failover/rebalance, and guarantee scope.
5. [Couchbase Java SDK — KV Data Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): mutation options, timeouts, and durability.
6. [Spring Data Couchbase — Template and Direct Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): `@Document` defaults and fluent `withDurability(...)`.
7. [Couchbase JVM Core IO — Exception Javadoc](https://docs.couchbase.com/sdk-api/couchbase-core-io/com/couchbase/client/core/error/package-summary.html): specific exception classes.

Code snippets and timeout figures must be cross-checked against your actual **Spring Data, Java SDK, Couchbase Server/Capella versions, and bucket configuration** before deployment. This lesson illustrates engineering reasoning; it does not replace load testing, recovery drills, and organizational RPO sign-off.
