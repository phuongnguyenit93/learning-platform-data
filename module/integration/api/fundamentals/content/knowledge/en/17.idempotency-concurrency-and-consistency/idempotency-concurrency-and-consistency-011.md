# Strong Consistency, Eventual Consistency, and Read-After-Write Expectations

> **Chapter:** Idempotency, Concurrency, and Consistency  
> **Module:** `INTEGRATION_API_FUNDAMENTALS`

## Learning Objectives

A retail system calls a shipment-creation API and receives `201 Created` with `shipmentId = shp_8245`. Immediately afterward, it calls `GET /v1/shipments/shp_8245` and gets `200 OK`. However, the shipment-lookup screen calling `GET /v1/shipments?orderId=ord_8245` does not show the record yet. A few seconds later, the search result appears.

This can be **contract-compliant behavior** if the API persisted the shipment to its primary data store guaranteeing direct lookup by ID, while the search listing updates **asynchronously**. Conversely, if documentation promises “every query sees changes immediately after `201`,” this delay is a contract bug even with zero 5xx HTTP statuses.

Another example: an API accepts a certificate-issuance request and returns `202 Accepted`, while the issuance job remains `PENDING`. Clients must not treat `202` as proof the certificate was issued. If the response drops on the network, clients also must not infer “nothing was written” from the timeout alone.

In the `INTEGRATION_API_FUNDAMENTALS` module, APIs are designed as **communication contracts between systems**, from request–response and data through HTTP, errors, versioning, security, reliability, and performance. This topic focuses on **what clients can observe after a write** and avoiding dangerous assumptions when backends involve primary databases, replicas, caches, search indexes, queues, and workers.

After this lesson, you can:

1. Distinguish **strong consistency** (especially *linearizability*), **eventual consistency**, and **read-your-writes** guarantees.
2. Explain why `201 Created`, `200 OK`, and `202 Accepted` **do not by themselves define** full consistency semantics across endpoints.
3. Design `GET` behavior immediately after `POST`, `PUT`, or `PATCH` when write sources and read copies do not update simultaneously.
4. Select techniques like **authoritative reads, consistency tokens, min-version, session routing, status endpoints, and bounded polling**.
5. Assess how **retries, idempotency, ETags, concurrency, caching, pagination, and authorization** impact post-write reads.
6. Separate **business processing lag**, **replication lag**, **indexing lag**, and **observed visibility latency**.
7. Author API contracts and acceptance criteria so integrating systems do not confuse “accepted,” “committed,” “visible,” and “business-completed.”

## 1. Starting from a Request–Response Journey

Suppose a shipping API stores data in a primary database, while the search endpoint reads from a search index updated via events:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Shipping API
    participant DB as Primary DB
    participant Q as Outbox / Event Pipeline
    participant IDX as Search Index
    C->>A: POST /v1/shipments
    A->>DB: Commit shipment shp_8245
    DB-->>A: Commit succeeded, version=7
    A-->>C: 201 Created + Location + shipmentId
    C->>A: GET /v1/shipments/shp_8245
    A->>DB: Read by ID from committed source
    DB-->>A: Shipment version=7
    A-->>C: 200 OK
    C->>A: GET /v1/shipments?orderId=ord_8245
    A->>IDX: Query current index
    IDX-->>A: shp_8245 absent
    A-->>C: 200 OK + items=[]
    Q->>IDX: Apply shipment event version=7
    C->>A: GET /v1/shipments?orderId=ord_8245
    A->>IDX: Query again
    IDX-->>A: shp_8245 present
    A-->>C: 200 OK + items=[shp_8245]
```

This journey has at least three milestones:

| Milestone | Question | Meaning |
| --- | --- | --- |
| **Write committed** | Has the primary DB durably confirmed the new state per chosen rules? | Resource may already exist in the write store. |
| **Direct read sees record** | Is the by-ID read endpoint routed to a fresh-enough source? | Client can observe the change under promised read guarantees. |
| **Projection/search read sees record** | Has the index or read model caught up? | List/search views begin reflecting the record. |

A fourth milestone exists if business processing continues post-commit: **the external carrier actually accepted it, or the certificate was issued**. Never conflate that with persisting a request row in a database.

### 1.1. A Successful HTTP Response Can Represent Multiple Completion Levels

For instance, `POST /v1/shipments` may be defined to **create the shipment resource** immediately, or merely **accept a shipment-creation request** for later processing. Distinguish this in URIs, responses, schemas, and status codes. Never pick 201 or 202 just to “look RESTful” without specifying post-response state.

## 2. Core Consistency Terminology

### 2.1. Strong Consistency and Linearizability

**Linearizability** is a strong consistency guarantee: every read/write operation appears to take effect at an atomic point between its invocation and completion, respecting real-time ordering of **non-overlapping** operations.

For one specific object:
- Writing `status = APPROVED` completes successfully.
- Afterward, a linearizable read of that same object **begins**.
- Absent intervening writes altering status, the read must observe `APPROVED`, never stale `PENDING`.

If another valid write occurs afterward, the read may see the **newer** value. Linearizability does not promise “always reading my exact write” while other clients continue updating.

### 2.2. “Strong Consistency” Is Not the Name of One Single Mechanism

In product docs, “strong consistency” sometimes means **linearizable reads**, sometimes **leader reads**, **read quorums**, or another scoped guarantee. When writing integration contracts, never merely state “strongly consistent” without specifying:
- Applies to **one key, one partition, one table, one transaction, or multiple services**?
- Which read endpoints are covered?
- When region/replica failures happen, does the API **wait, error, or return stale data**?
- At which milestone is a write considered complete?

Reading from “primary” often yields read-after-write in typical architectures, yet **does not automatically prove linearizability** across every implementation — especially under failovers, async replicas, caches, uncommitted transactions, and differing isolation levels.

### 2.3. Eventual Consistency

**Eventual consistency** generally means: if no new updates occur and operational assumptions hold, replicas/views **converge** to a consistent state after some time. It **does not imply a specific upper time bound by default**.

Reading immediately after writing may observe:
- Old values;
- Missing resource in search/indexes;
- Partially updated projections;
- Different replicas returning differing versions.

This **does not mean** eventual consistency permits systems to stay wrong forever: if replicas fail to converge due to data/pipeline bugs, that is an incident to detect and repair. Yet saying “eventually” by itself gives clients no finite wait deadline.

### 2.4. Read-Your-Writes

**Read-your-writes (RYW)** is a **session- or caller-context guarantee**: after a client writes successfully, subsequent reads within the promised scope see that write's outcome **or an appropriately newer version**.

RYW can be achieved atop eventually consistent replicas via routing, version tokens, or waiting for replicas to catch up. Therefore:

- System-wide **eventual consistency** and per-client/session **RYW** do not contradict each other.
- RYW **does not mean** other clients see changes immediately.
- RYW needs explicit **scope rules**: one browser tab, one user, one login session, one token, one tenant, one resource ID, or every endpoint?

### 2.5. Accurate Comparison Table

| Concept | What clients may expect | What is not automatically guaranteed |
| --- | --- | --- |
| **Linearizable read/write** within published scope | Reads starting after a completed write never see an older version absent intervening writes. | Atomic transactions across all services, projections, or search indexes. |
| **Eventual consistency** | Replicas converge once writes stop and pipelines run cleanly. | Maximum delay bound, or immediate visibility of new writes. |
| **Read-your-writes** | The writing client/session sees at least its own edit within contract scope. | Other clients seeing immediately, or all downstreams finished. |
| **Monotonic reads** | Within a read session, client never moves backward to an older version than already observed. | Always reading the global latest version. |
| **Bounded staleness** if offered | Staleness stays within a defined bound enforced/measured by the system. | Linearizability; or any bound merely because an API “is usually fast.” |
| **Snapshot consistency** | Reads against a snapshot see a consistent point-in-time view. | Latest concurrent changes or skipping permission re-checks. |

## 3. Using Timelines to Separate Expectations

Suppose record `shp_501` starts at `status=PENDING`, `version=4`.

```text
Time →
T0    Client A reads version=4, PENDING
T1    Client A sends PATCH status=APPROVED
T2    Primary commits version=5
T3    API returns 200 OK, version=5
T4    Client A GETs by ID
T5    Read replica receives version=5
T6    Search index updates version=5
```

If `GET` at T4 hits a replica still at version 4:
- An **eventual** API may return PENDING per eventual contract.
- An API promising **RYW** to client A without exceptions **must not** return version 4; it must read another source, wait, or fail cleanly.
- A **linearizable** API for this object must not return version 4 when PATCH completed before GET started and no other write intervened.

If GET uses an invalidly configured cache serving version 4 even when the DB is fresh, the **endpoint's read guarantee** is still broken. Naming a strong database behind the scenes won't rescue a flawed read contract.

### 3.1. What Does Seeing a Higher Version Mean?

If client A wrote version 5 and client B immediately wrote version 6, A's next read might see version 6. That **does not violate RYW** if version 6 is a valid successor incorporating edits per resource rules; though if B clobbered A's fields unguarded, that is a **lost-update or domain bug**, unsolvable merely by GET consistency choices.

## 4. Strong Consistency Must Be Defined per **Object and Operation**

One API may offer:
- Strong/linearizable semantics on `GET /shipments/{id}`;
- Eventual semantics on `GET /shipments?status=...`;
- Snapshot consistency for closed exports;
- Async task status at `GET /shipment-requests/{id}`.

Avoid broad claims like “the entire Shipping API is eventual” or “the whole system is strong” unless true across the exact promised scopes.

### 4.1. Consistency Units Matter Greatly

| Unit | Example | Notes |
| --- | --- | --- |
| **Single record/key** | Status of `shipmentId=shp_501`. | A service can guarantee freshest reads for this key. |
| **Single DB transaction** | Writing shipment and outbox event in one transaction. | Does not mean search index already processed the event. |
| **Multiple records in one DB** | Moving stock from warehouse A to B. | Needs suitable isolation/transactions, not just per-row RYW. |
| **Multiple services** | Payment succeeds then certificate issued. | Typically needs workflows/sagas and composite state; no free global atomicity. |
| **Read model/search index** | Searching certificates by learner. | May update asynchronously from authoritative store. |
| **Multi-region** | Write in region A, read in region B. | Lag, failovers, and read routing alter guarantees. |

### 4.2. Linearizability Differs from Serializability

**Serializability** is a transaction isolation property: outcomes match some serial ordering of transactions. **Linearizability** adds honoring real-time order of non-overlapping operations within scope. A DB supporting serializable transactions **does not automatically prove** cross-region read replicas are linearizable.

Never cite “ACID transactions” as a substitute for post-write GET guarantees through caches/indexes.

## 5. Why Do Systems Exhibit Multiple Observable Latencies?

A mutation may traverse:

```mermaid
flowchart LR
    C[Client POST/PATCH] --> A[API Service]
    A --> DB[(Primary Store)]
    DB --> O[Transactional Outbox / CDC]
    O --> Q[Message Broker]
    Q --> P[Projection Worker]
    P --> R[(Read Model / Search Index)]
    DB --> REP[(Read Replica)]
    R --> CACHE[API / CDN Cache]
    REP --> CACHE
    CACHE --> U[Client GET / List]
```

Each arrow introduces **independent latency or failure**:
1. **Request processing:** authenticate, validate, authorize, run business logic.
2. **Commit latency:** persist to authoritative state store.
3. **Replication lag:** read replicas receive new commits.
4. **Event publication lag:** outbox/CDC pushes changes to broker.
5. **Consumer lag:** workers process events and update projections.
6. **Index refresh lag:** search engine makes new documents queryable.
7. **Cache staleness:** cached responses linger or invalidations arrive late.
8. **Client delay:** browser/CDN/client state hasn't refetched or displays stale UI state.

**Post-write reads** depend on **which path** the read traverses. Writing to primary never guarantees a secondary read model has caught up.

### 5.1. Projections Differ from Authoritative Data

A projection may store only search fields: `shipmentId`, `orderId`, `status`, `createdAt`. Until events apply to the projection after primary commit, search stays stale. Build **reconciliation/replay** paths for lost, duplicated, or reordered events rather than simply stretching polling waits.

## 6. What HTTP 200, 201, and 202 Do—and Do Not—Communicate

HTTP status codes reflect **request-handling outcomes under HTTP semantics and endpoint contracts**, not system-wide consistency models.

| Response | Standard meaning | What cannot be inferred from status alone |
| --- | --- | --- |
| **`200 OK`** | Request succeeded per method and contract. | That all replicas, search indexes, and other clients see it. |
| **`201 Created`** | One or more resources created; usually `Location` points to primary resource. | That all lists and search queries reflect it yet. |
| **`202 Accepted`** | Accepted for processing, yet processing incomplete at response time. | That task will surely succeed, or final resource already exists. |
| **`204 No Content`** | Request succeeded with no response body. | That async read models caught up. |
| **`404 Not Found`** on read | Resource absent/undisclosed per endpoint's **read path and policy**. | In eventual systems, cannot always infer a write failed. |
| **`409 Conflict`/`412 Precondition Failed`** | State/semantic conflict or failed precondition. | That every instance is caused by replication lag. |
| **`503 Service Unavailable`/`504 Gateway Timeout`** | Availability/upstream wait error per semantics. | That the write definitely failed to commit. |

### 6.1. `201 Created` Must Align with a Committed Milestone

A `POST /shipments` returning `201` after creating the resource in primary storage can promise `GET /shipments/{id}` will see it. Yet if the system only accepted a **shipment-creation request command**, design a request/operation resource returning `202` until finished rather than calling it a completed shipment.

A `201` does not mean an external carrier accepted the parcel if fulfillment happens later; contracts must separate **resource created** from **fulfillment completed**.

### 6.2. `202 Accepted` Is Not Merely a “Slow 201”

After `202`, the provider may not have started or may still be processing. It may succeed, fail, or cancel per policy. Return an **operation/request ID** and status-lookup location rather than making clients guess based on elapsed time.

## 7. Example Contract: Immediate Writes, Eventual Search

A contract may publish:

| Operation | Success milestone | Post-response expectation |
| --- | --- | --- |
| `POST /v1/shipments` | Shipment committed in primary store. | Returns `201` and `Location`; immediate by-ID read sees it or a newer version, barring errors/valid later mutations. |
| `GET /v1/shipments/{id}` | Direct read from source guaranteeing promised scope. | By-ID read offers **read-after-write** for committed requests within published scope. |
| `GET /v1/shipments?orderId=...` | Queries projection/search index. | **Eventual**; new shipment may not appear immediately despite GET returning 200 and empty items. |
| `POST /v1/shipment-requests` | Intent durably accepted. | `202` and operation ID; final shipment not yet guaranteed created. |
| `GET /v1/shipment-requests/{id}` | Reads job status. | Returns `PENDING`, `RUNNING`, `SUCCEEDED`, or `FAILED` per persisted state. |

These guarantees are **design examples**, not default behavior for every REST API.

### 7.1. Shipment-Creation Request

```http
POST /v1/shipments HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
Content-Type: application/json
Idempotency-Key: shipment-order-8245

{
  "orderId": "ord_8245",
  "serviceLevel": "STANDARD"
}
```

Illustrative response:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/shipments/shp_8245
ETag: "shipment-v7"
Cache-Control: no-store

{
  "shipmentId": "shp_8245",
  "orderId": "ord_8245",
  "status": "CREATED",
  "version": 7,
  "createdAt": "2026-11-27T03:00:00Z"
}
```

Assuming the contract promises **by-ID GET is read-after-write consistent**, the client follows `Location` for details instead of querying an eventual list and mistakenly concluding failure when it returns empty.

### 7.2. Search Query Lagging Behind

```http
GET /v1/shipments?orderId=ord_8245 HTTP/1.1
Authorization: Bearer ACCESS_TOKEN_REDACTED
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [],
  "queryConsistency": "EVENTUAL"
}
```

`queryConsistency` is **example-API custom metadata**, not a mandatory HTTP field. On an eventual search endpoint, an empty list reflects **the projection's current query view**, not proof that primary lacks the shipment.

## 8. “Read-After-Write” Expectations Must Answer Five Questions

Documentation saying “supports read-your-writes” leaves critical gaps. Specify:

1. **Who is covered?** Just the writing client, same user, same login session, same access token, or all readers?
2. **Where is it read?** `GET /{id}`, list endpoints, search, dashboards, exports, or webhooks?
3. **After which milestone?** After `200/201` response, after issued commit token, or after `operation.status=SUCCEEDED`?
4. **Under what conditions?** Same tenant, deployment region, session token, consistency header, TTL, and possible errors?
5. **What if data isn't ready yet?** Bounded wait, route to stronger source, return availability error, or guided retry?

**Never publish a broader promise than the system actually controls.** “RYW on GET by ID” never implies “RYW across the entire search index.”

### 8.1. RYW Does Not Mean Data Never Changes Again

A write at version 7 succeeds. Another valid service then writes version 8. Seeing version 8 instead of 7 is valid if update ordering follows resource contracts. RYW is not an **object lock** or **concurrent-write blocker**.

### 8.2. What If the Client Switches Devices or Tabs?

Guarantees tied to one tab's in-memory session do not transfer across devices. When cross-device continuity is needed, use durable mechanisms like **transferable contractual version tokens**, user-pinned routing, or sufficiently strong read sources.

## 9. Strategies for Achieving Read-Your-Writes

### 9.1. Read from the Authoritative Source

After writing to primary, route `GET /{id}` through a non-stale read path within promised scope. Pros: simple for consumers, no consistency cursors needed. Trade-offs: higher primary/leader load, higher wait/failure odds if leader is unavailable.

**Warning:** “read primary” is not automatically safe during failovers if reads hit a stale old leader or uncommitted transactions under your storage engine. Verify real storage and router properties.

### 9.2. Sticky Routing / Session Affinity

Pin a session's writes and reads to a region or replica coupled consistently to the write. Pros: fewer cross-replica jumps. Cons: sticky sessions alone do not prove the selected replica **has caught up**; failovers and load balancing can break assumptions.

### 9.3. Consistency Tokens or Minimum Version

The server returns a **version/commit watermark** after writing; the client sends it on reads. The server replies only once the read source reaches that mark, or waits/reroutes/errors per contract.

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Write-Version: opaque-write-version-7

{
  "shipmentId": "shp_8245",
  "status": "APPROVED"
}
```

Followed by:

```http
GET /v1/shipments/shp_8245 HTTP/1.1
Authorization: Bearer ACCESS_TOKEN_REDACTED
X-Min-Read-Version: opaque-write-version-7
```

**These are hypothetical API headers**, not HTTP standards. The server must define:
- Does the token apply to one resource, one partition, or the whole system?
- How does the token bind to tenant/subject/route?
- By what rule are versions ordered?
- What is the max wait before failing?
- What if the resource is deleted or permissions change?
- Does the token stay valid across failovers/restores?

### 9.4. Waiting for Replica Watermark Catch-Up

When backends expose commit positions / replication watermarks, read services can wait until a replica has applied **the required change**. Never rely on wall-clock timestamps as freshness proof unless pipelines map them reliably to apply progress.

### 9.5. Operation / Status Endpoints

For async commands, instead of promising final data right away, return an **operation resource**:

```http
HTTP/1.1 202 Accepted
Location: /v1/shipment-requests/srq_8245
Content-Type: application/json

{
  "operationId": "srq_8245",
  "processingStatus": "PENDING"
}
```

Client queries:

```http
GET /v1/shipment-requests/srq_8245 HTTP/1.1
Authorization: Bearer ACCESS_TOKEN_REDACTED
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "srq_8245",
  "processingStatus": "SUCCEEDED",
  "resourceId": "shp_8245"
}
```

What `SUCCEEDED` means depends on the contract: shipment **created in primary**, **accepted by carrier**, or **searchable**? Pin down exact milestones instead of lumping everything under a boolean “done.”

### 9.6. Bounded Server-Side Wait

An API may satisfy consistency preconditions by **waiting** until the version arrives or a deadline expires. If unmet, return a suitable recoverable error. Never silently serve stale data inside a `200` when the client requested a mandatory minimum version and the contract promised compliance.

## 10. Designing Safe, Compatible Version Tokens

A consistency token might encapsulate:

```json
{
  "versionFormat": 1,
  "resourceScope": "shipment",
  "resourceId": "shp_8245",
  "tenantBinding": "tenant-scope",
  "commitPosition": "opaque-source-position",
  "issuedAt": "2026-11-27T03:00:00Z"
}
```

This is an **internal data model**, not a payload for clients to construct. Actual tokens may be opaque and integrity-protected, or a simple resource-scoped version integer if non-sensitive and semantics are straightforward.

### 10.1. Versions Have No Inherent Global Meaning

`version=7` on `shp_A` cannot compare against `version=7` on `shp_B` with independent counters. Commit sequences in region A may be incomparable with region B. Valid tokens must define **scope and ordering relations**.

### 10.2. Tokens Are Not Access Credentials

Even with a MAC or signature on a consistency token, clients must still authenticate and **hold current read permissions on the resource**. Never let callers supply another tenant's token to read unauthorized data, infer write progress, or probe resource existence.

### 10.3. Version Tokens Across Storage Changes

If migrating DBs, partitions, or replication topologies, older tokens may stop mapping cleanly. APIs need:
- Format versioning;
- TTL or validity window;
- Upgrade/translation rules for valid tokens;
- Clear error codes for expired/incompatible tokens;
- Guidance for consumers to restart or look up by resource ID.

**Never make consumers parse internal offsets or replica addresses** from tokens if you want freedom to evolve backends without breaking integrations.

## 11. Handling GET 404 Immediately After POST: Do Not Over-Infer

Suppose:
1. `POST /v1/certificates` returns `201 Created` with `certificateId=cert_123`.
2. Client calls `GET /v1/certificates/cert_123` immediately.
3. GET returns `404 Not Found`.

Several causes exist:
- GET hit an un-updated read replica or index.
- The resource was validly deleted right after creation.
- Caller lacks permission and the API masks existence with 404.
- Wrong ID, URI, or tenant.
- POST failed to actually create the resource despite reporting success; system/contract bug.
- GET hit a prior cached 404 lacking proper invalidation.

Therefore **do not** adopt a blanket rule “404 after POST is always eventual lag, keep retrying.” Only run targeted retries when the **endpoint contract states absence may be transient**, the caller holds permissions, and deadlines/caps are defined.

### 11.1. Protect Privacy Before Disclosing Reasons

Some APIs return identical 404s for **non-existent** and **unauthorized to know existence**. Publishing “all 404s come from index lag” breaks that policy and leaks info. Safely guide clients to rely on **operation status** or validly issued tenant-scoped URIs/tokens rather than probing arbitrary IDs.

### 11.2. 404s Can Be Cached

If a cache/CDN stored a 404 response, a newly created resource may **stay hidden** after primary commits. Configure cache and invalidation rules properly; for personal data, `Cache-Control: private` or `no-store` may fit risk levels. Never mistake cached stale responses for slow replication.

## 12. Polling: Safely Waiting When Data Is Not Visible Yet

When an API publishes eventual visibility or async operations, clients can poll **against the recommended status source**.

### 12.1. Minimum Polling Rules

1. Hold a stable **resource/operation ID** and target the contracted endpoint.
2. Enforce an overall deadline, max attempts, and bounded waits.
3. Apply backoff and jitter so clients do not stampede the API.
4. Respect `Retry-After` when supplied under matching semantics.
5. Stop on terminal `SUCCEEDED` or `FAILED`; never treat any `200` as business success.
6. Handle network errors, `429`, `503`, `401`, `403`, `404` per contract; never retry everything blindly.
7. Never spawn another operation simply because the outcome isn't visible immediately.

### 12.2. JavaScript Example for Operation Polling

```js
const pause = (ms) => new Promise(resolve => setTimeout(resolve, ms));

async function waitForCertificateOperation({
  operationId,
  accessToken,
  timeoutMs = 30_000
}) {
  const started = Date.now();
  let attempt = 0;

  while (Date.now() - started < timeoutMs) {
    const response = await fetch(
      "/v1/certificate-requests/" + encodeURIComponent(operationId),
      {
        method: "GET",
        headers: {
          Authorization: "Bearer " + accessToken,
          Accept: "application/json"
        }
      }
    );

    if (response.status === 401 || response.status === 403) {
      throw new Error("AUTHENTICATION_OR_AUTHORIZATION_FAILED");
    }
    if (response.status === 404) {
      // Example assumes operation endpoint returning 404 means invalid ID
      // or unauthorized; never assume 404 means lag by default.
      throw new Error("OPERATION_NOT_AVAILABLE");
    }
    if (response.ok) {
      const op = await response.json();
      if (op.processingStatus === "SUCCEEDED") return op;
      if (op.processingStatus === "FAILED") {
        throw new Error("BUSINESS_OPERATION_FAILED");
      }
      if (!["PENDING", "RUNNING"].includes(op.processingStatus)) {
        throw new Error("UNKNOWN_OPERATION_STATUS");
      }
    } else if (response.status !== 429 && response.status !== 503) {
      throw new Error("UNEXPECTED_HTTP_STATUS_" + response.status);
    }

    attempt += 1;
    const backoff = Math.min(500 * 2 ** Math.min(attempt, 5), 5_000);
    const jitter = Math.floor(Math.random() * 200);
    const remaining = timeoutMs - (Date.now() - started);
    if (remaining <= 0) break;
    await pause(Math.min(backoff + jitter, remaining));
  }
  throw new Error("OPERATION_STILL_UNKNOWN_AFTER_DEADLINE");
}
```

This is **illustrative code**: it omits per-`fetch` timeouts, cancellation, total retry budgets, `Retry-After`, log correlation IDs, and cross-tab coordination. Production HTTP clients must configure request timeouts/abort signals so a single hanging fetch cannot bypass the deadline.

**Crucial:** hitting the polling deadline leaves an **unknown/unconfirmed** state, **not** business failure. Persist the operation ID and allow continued lookup.

### 12.3. Avoid Uncontracted “Sleep 2 Seconds”

Docs claiming “after POST, sleep 2 seconds and GET will see it” without a hard guarantee are fragile. When lag climbs, clients fail en masse. Use **operation status, min-version, or observable SLOs with proper retry rules**.

## 13. Retries After Timeouts Differ from Retrying an Unseen GET

These are two distinct scenarios:

- **POST confirmed successful, search GET missing it:** a **read visibility** issue; do not re-POST.
- **POST missed response due to network/`504`:** **write outcome unknown**; it may have committed. Use **idempotency keys, operation IDs, or lookup endpoints** before resending the command.

### 13.1. Three Non-Interchangeable Concepts

| Concept | Solves | Does not solve |
| --- | --- | --- |
| **Idempotency** | Resending the same business intent creates no extra side effects beyond contract. | Whether replicas/indexes reflect it on time. |
| **Read-your-writes** | Writing client sees at least its written state/version afterward. | Whether the same POST intent runs twice if idempotency is absent. |
| **Optimistic concurrency** | Prevents silently overwriting or writing atop stale versions. | Making search indexes catch up immediately, or deduplicating duplicate POST intents. |

A dependable integration API usually requires **all three**, each with its own explicitly designed boundary.

### 13.2. Idempotency Keys on Creation

```http
POST /v1/shipment-requests HTTP/1.1
Idempotency-Key: order-8245-shipment-1
Content-Type: application/json

{"orderId":"ord_8245"}
```

If a request times out and the client retries **the same intent**, keep the same key within the provider's published window and scope. The server returns the same operation/status instead of spawning a new request. Persist **resolved dynamic defaults** upon acceptance so retries do not pick different delivery dates or shipping rates.

### 13.3. A 504 Response Is Not Proof of Rollback

A gateway timeout can fire at T3 while the database commits at T4. Clients seeing only 504 do not know the outcome. Never generate a new key to retry “just to be sure”; that risks two shipments or double charges. Use business IDs and authoritative reconciliation.

## 14. Concurrent Updates: Read Consistency Does Not Prevent Lost Updates

Suppose two clients read:

```json
{
  "shipmentId": "shp_501",
  "deliveryNote": "Call upon arrival",
  "version": 7
}
```

Client A edits note to “Leave at reception”; client B edits it to “Leave at back door.” If both `PUT` or `PATCH` without concurrency controls, **last write wins** overwrites the earlier change.

Reading from primary or having linearizable reads **does not by itself define** how two competing writes resolve.

### 14.1. ETag and If-Match

An API can return:

```http
HTTP/1.1 200 OK
ETag: "shp_501-v7"
Content-Type: application/json

{"shipmentId":"shp_501","deliveryNote":"Call upon arrival"}
```

Client uses precondition:

```http
PATCH /v1/shipments/shp_501 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "shp_501-v7"

{"deliveryNote":"Leave at reception"}
```

If the representation changed so the precondition fails, the server returns `412 Precondition Failed`, preventing unintended overwrites. If preconditions are mandatory yet omitted, `428 Precondition Required` fits. `409 Conflict` covers business conflicts not expressible solely as HTTP preconditions.

### 14.2. ETags Must Bind to Representations

ETags apply to the **selected representation** and HTTP precondition evaluation. A loose `"v7"` string is insufficient if different URIs/representations use mismatched versions. Specify where ETags are verified, how versions are derived, when they update, and compatibility across representations.

### 14.3. A Stale Read Can Cause a Client's Precondition to Fail

If a client GETs version 6 from a replica while primary is at 7, and PATCHes with `If-Match: "v6"`, the precondition fails. That is **safe behavior**, never a reason to drop `If-Match`. The client can re-read and reconcile instead of blindly overwriting stale state.

## 15. Monotonic Reads and Switching Across Replicas

**Monotonic reads** is a session guarantee: once a client reads version 7, subsequent reads within the promised scope must not return version 6, even if routed to a different replica.

Example:

```text
T1: GET via replica A → version 7
T2: Load balancer routes GET to replica B → version 6
T3: Client sees state jump backward
```

Even though the client wrote nothing, T3 confuses users. An eventual system can provide monotonic reads by:
- Picking replicas that reached the session watermark;
- Using minimum-version tokens;
- Pinning sessions to sufficiently fresh sources with fallbacks;
- Waiting or rejecting stale responses per contract.

**Never equate monotonic reads with RYW**: RYW binds to values the client **wrote**, whereas monotonic reads binds to versions the client **observed**.

### 15.1. Under Concurrent Updates

Version 8 may replace version 7's content under a “last write wins” policy. Monotonic reads guarantees **versions don't go backward**, not that users prefer every concurrent write's content. Use optimistic concurrency or business merge rules to prevent lost edits.

## 16. Eventual Consistency and Event Pipelines

Many systems populate read models via events. When primary commits, it emits changes for workers to update projections.

### 16.1. Never Emit Events Before Business Commit

If a service publishes an event and then the DB transaction rolls back, the search index gains phantom records. **Transactional outboxes** or log-based CDC ensure business changes and outbound event records commit inside the same transaction boundary.

Yet outboxes **do not by themselves guarantee**:
- Events deliver literally once;
- Consumers never lag;
- Search indexes update instantly;
- The entire system shares one atomic transaction.

### 16.2. Consumers Must Handle Duplicates and Out-of-Order Delivery

Suppose a projection receives:

```json
{
  "eventId": "evt_42",
  "shipmentId": "shp_501",
  "shipmentVersion": 8,
  "status": "APPROVED"
}
```

and later receives an older event:

```json
{
  "eventId": "evt_41",
  "shipmentId": "shp_501",
  "shipmentVersion": 7,
  "status": "PENDING"
}
```

If the worker overwrites the projection by **message arrival order** ignoring version, search regresses from APPROVED to PENDING. A standard rule applies events only with a **newer resource version**, discarding older/duplicate ones within the source's versioning guarantees.

```sql
-- Illustrative SQL: update projection only with newer versions.
UPDATE shipment_read_model
SET status = :incoming_status,
    source_version = :incoming_version
WHERE shipment_id = :shipment_id
  AND source_version < :incoming_version;
```

If the row does not exist yet, use an **atomic version-aware insert/upsert**, not a racing `SELECT` then `INSERT`. Deletions also need **tombstones or versioned deletions** so old events cannot resurrect deleted items.

### 16.3. Event IDs and Resource Versions Differ

- `eventId` identifies the message for deduplication.
- `shipmentVersion` orders changes to one resource when monotonically versioned.
- `traceId` aids observability across hops.
- `operationId` links business workflows.

Do not rely on unsynchronized clocks across multiple producers as a total ordering if the pipeline doesn't promise it. With multiple independent writers, you need merge/causality rules stronger than a simple incrementing integer.

## 17. Eventual Consistency in Collection Queries and Pagination

Suppose a shipment committed yet hasn't entered the search index. The client calls:

```http
GET /v1/shipments?status=CREATED&limit=20 HTTP/1.1
```

and receives 20 rows from current index state. Consequences:
- `totalCount` may exclude the new shipment.
- Filter `status=CREATED` may miss freshly updated items.
- Sorting by `updatedAt` shifts as the index catches up.
- Pagination cursors do not freeze a snapshot; items may appear or vanish across subsequent pages.
- Exports built on live search may misrepresent point-in-time historical state.

### 17.1. Stable Cursors Do Not Fix Index Lag

A cursor over `createdAt DESC, shipmentId DESC` marks position in **what the index currently sees**, yet cannot guarantee an already-committed unindexed row will appear once the client passes that spot. If indexed later **ahead of the cursor**, the ongoing scan skips it.

When **complete point-in-time reconciliation** is required, use snapshots, export jobs, or change feeds/CDC with proper checkpoints. Never treat an eventual collection's cursor as a **complete event-delivery checkpoint**.

### 17.2. Query Counts Need Consistent Semantics

Returning `items.length = 10` and `totalCount = 200` can be valid if counts come from different timing/snapshots, provided the API explains it. Never promise exact totals “as of POST success” when counts come from a lagging index.

## 18. Caches, CDNs, and Read-After-Write

Even a strong read endpoint can serve stale data via:
- Browser caches;
- Reverse proxy / API gateway caches;
- CDNs;
- Application caches;
- Cached 404 responses;
- Cached authorization decisions.

### 18.1. Caching Policies by Consistency Level

| Requirement | Strategy to consider |
| --- | --- |
| Detail GET right after update must show new version | Timely cache invalidation/update, controlled cache bypass, or version-aware reads. |
| Slowly changing catalog data, staleness tolerable | TTL/cache per contract, with `ETag`/revalidation where needed. |
| Tenant-scoped personal data | Cache keys must bind permission scope; use `private`/`no-store` as appropriate. |
| Eventual search index | Publish observed lag and never promise RYW while cache/index lag. |
| Operation status `PENDING` → `SUCCEEDED` | Avoid caching `PENDING` too long; align TTL/revalidation with polling. |

### 18.2. ETags Do Not Turn Stale Caches into Fresh Data

`ETag` and `If-None-Match` support HTTP representation validation. If an origin reads from a lagging replica, it emits the stale representation's ETag. Enforcing min-version requires selecting a fresh-enough source **before** deciding 200 vs. 304 per consistency rules.

### 18.3. Cached Right Data Served to the Wrong User Is Still a Breach

Never use a global cache serving tenant A's data to tenant B just because URL/cursor match. Consistency layers must integrate **current authorization**; fast replies with stale or leaked data **never justify privacy violations**.

## 19. Cross-Region Replication and Trade-Offs

A multi-region API may write in region A and read in region B. Under async replication, right after a successful write, B may lack the new record.

Options:
- Read from the committing region/leader.
- Wait for a quorum or storage read barrier.
- Use min-version tokens, route to fresh-enough replicas, or error if unavailable.
- Accept eventual reads with clear docs when immediate freshness isn't needed.
- Use multi-leader models with rigorous conflict resolution if domain truly demands it.

### 19.1. Quorums Are Not Standalone “Guarantee Formulas”

Some systems define read quorum R, write quorum W, replication factor N. The condition `R + W > N` is often cited to explain **overlap between read and write sets** under specific assumptions. Yet it is **insufficient** to guarantee linearizability in general under concurrent writes, hinted handoff, failovers, sloppy quorums, clock skew, versioning, or faulty replicas.

**Rely solely on the concrete guarantees of your actual storage engine**, never extrapolating from a simplified inequality.

### 19.2. Availability and Latency Are Real Trade-Offs

To avoid stale reads during partitions, a strong-read API must **wait or fail** rather than serve stale replicas. An eventual API stays available in more failure modes, provided clients tolerate staleness. No distributed system offers “always freshest, always available, always fast, zero cost” universally.

For high-stakes finance/certificates, pick strong reads for **authoritative state** and eventual reads for dashboards/search. Design by **business risk**, not one global setting across every endpoint.

## 20. Cross-Service Consistency Is a Separate Problem

Example refund workflow:
1. API persists refund request.
2. Payment provider processes funds.
3. Order service updates order status.
4. Notification service sends alert.

`202 Accepted` only confirms acceptance per contract, **not that all four steps succeeded**. Services may briefly observe different states while the workflow runs.

### 20.1. Use Explicit Workflow States

```json
{
  "operationId": "refund_8245",
  "processingStatus": "RUNNING",
  "steps": [
    {"name": "REQUEST_RECORDED", "status": "SUCCEEDED"},
    {"name": "PAYMENT_REFUND", "status": "RUNNING"},
    {"name": "ORDER_STATUS_UPDATE", "status": "PENDING"},
    {"name": "NOTIFICATION", "status": "PENDING"}
  ]
}
```

This is an **illustrative schema**, not a requirement to expose every internal step. Public APIs can return overall status and sufficient business codes while keeping orchestration internals in protected audits.

### 20.2. Sagas and Compensation

When systems share no atomic transaction, use **sagas/orchestration**, idempotent retries, compensation, and per-step failure rules. Compensation **cannot always restore prior state cleanly**; e.g., sent emails cannot be reliably recalled.

**Eventual consistency is never an excuse to drop business invariants**, especially balances, stock, permissions, or certificate issuance. Enforce invariants at authoritative stores and transaction boundaries.

## 21. Measuring Convergence Latency and Setting Meaningful SLOs

Saying “usually appears within 2 seconds” is a **performance observation**, not a hard guarantee. Distinguish:

- **SLO**: observed latency target, e.g., 99% of events indexed within 5 seconds under normal operation.
- **SLA**: service-level commitment with defined scope, conditions, and remedies.
- **Hard bound**: strict maximum guaranteed by system design, much harder to uphold.
- **No guarantee**: eventual consistency states no upper bound.

### 21.1. Measure Latency from the Right Anchor

`projectionLag = indexedAt - committedAt` is meaningful only if:
- `committedAt` accurately reflects commit time;
- Clocks across services are synced or offsets/sequences are used;
- Event/record correlation is exact;
- You don't measure only completed events while ignoring lost or permanently stuck ones.

If you compute p95 solely on **finished** events, stuck events vanish from samples, painting a healthy pipeline while backlogs climb.

### 21.2. Useful Metrics

| Metric | Purpose |
| --- | --- |
| `write_commit_latency` | Measures request processing and commit duration. |
| `replica_apply_lag` | Read-replica apply delay per DB telemetry. |
| `outbox_pending_count` / `oldest_pending_age` | Detects unpublished events. |
| `consumer_lag` / `projection_apply_latency` | Tracks workers/projections catching up. |
| `search_visibility_latency` | Time from commit until search query sees item. |
| `read_min_version_wait` | Wait time incurred by consistency tokens. |
| `read_consistency_failures` | Cases failing to meet requested read version. |
| `operation_pending_age` | How long async tasks wait or hang. |
| `stale_read_incidents` | Incidents serving stale data against contract. |

Never put `shipmentId`, `requestId`, or `traceId` into **metric labels** per sample due to extreme cardinality. Logs/traces can hold IDs under access controls when needed.

### 21.3. Alert by Impact of Staleness

A 10-second search lag might only slow a dashboard, whereas an authorization projection **cannot rely on stale permission data indefinitely**. Tune alerts and fail-safe paths to business sensitivity.

## 22. Security: Stale Data Must Never Grant Stale Permissions

Eventual consistency affects **authorization** too.

Example:
1. Admin revokes a user's access at T1.
2. Identity service commits the change.
3. A permission replica/cache hasn't received the update yet.
4. API reads stale cache and still lets the user access sensitive data.

This is not mere “acceptable UI lag.” For sensitive actions, decide **when revocations take effect** and enforce via:
- Fresh-enough permission reads;
- Appropriate token TTLs, revalidation, or introspection;
- Cache invalidation / permission versions;
- Failing closed when unable to verify;
- Separating UI-viewing permissions from money movement, deletion, or PII export.

### 22.1. Never Turn `missing tenant` into a Wildcard

If a replica/cache lacks tenant membership info, the API must never assume universal tenant access. “Eventual data” never justifies widening permissions. Reject or return a dependency error when scope cannot be verified.

### 22.2. Data Snapshots Are Not Eternal Permission Snapshots

An export snapshots data at 10:00, and the user loses permissions at 10:05. Downloading at 10:10 must enforce current policy or a specially scoped, short-lived capability mechanism. Never cite “already snapshotted” to bypass authorization on downloads.

### 22.3. Read Replicas Must Never Mix Tenants

Eventual read paths must still filter tenant, owner, permissions, and field-level projections. Even with tenant-scoped pagination cursors and valid signatures, every subsequent read must recheck current permissions.

## 23. Designing Errors and Recovery Signals for Consistency

An API may support min-version reads when replication misses the deadline.

```http
GET /v1/shipments/shp_8245 HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
X-Min-Read-Version: opaque-write-version-7
```

Illustrative response:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 2
Cache-Control: no-store
X-Request-Id: req_8245_consistency

{
  "type": "https://api.example.test/problems/read-version-not-available",
  "title": "Requested read version not available",
  "status": 503,
  "code": "READ_VERSION_NOT_AVAILABLE",
  "detail": "Unable to satisfy the requested consistency level at this time.",
  "requestId": "req_8245_consistency"
}
```

This is one **contract design**, not the single standard HTTP code for replica lag. `Retry-After` may hold seconds or an HTTP-date per HTTP; emit it only when meaningful. If the token is malformed, expired, or belongs to another tenant, use a separate error per taxonomy without leaking other tenants' data.

### 23.1. Four Error Categories to Separate

| Category | Example | Client reaction |
| --- | --- | --- |
| **Invalid request** | Malformed consistency token or mismatched scope. | Fix request / restart per contract; do not blindly retry. |
| **Unauthorized** | Resource belongs to another tenant. | Stop probing with other tokens; handle authz. |
| **Requested read level temporarily unmet** | Replica didn't reach min-version by deadline. | Bounded retry or switch read source per contract. |
| **Business operation failed** | Certificate worker reported `FAILED`. | Handle `failureCode`; do not confuse with replica lag. |

### 23.2. Never Disguise Failures as Successes

An endpoint asked for at least version 7 must never return `200 OK` with version 6 **silently** if the contract promised compliance. False “helpfulness” causes consumers to act on overly stale data.

## 24. Documenting Consistency Contracts in OpenAPI

OpenAPI can declare request/response tokens and endpoints, yet **cannot enforce** consistency guarantees automatically. Write prose descriptions and end-to-end tests.

Abbreviated OpenAPI 3.1 example:

```yaml
openapi: 3.1.0
info:
  title: Shipping API
  version: 1.0.0
paths:
  /v1/shipments/{shipmentId}:
    get:
      summary: Read shipment details
      description: >-
        By default reads from a source satisfying read-after-write within
        resource and tenant contract scope. If client sends
        X-Min-Read-Version, server returns only representations meeting
        that minimum version, or errors if unable to satisfy.
      parameters:
        - name: shipmentId
          in: path
          required: true
          schema:
            type: string
        - name: X-Min-Read-Version
          in: header
          required: false
          schema:
            type: string
          description: Opaque token from a prior write milestone.
      responses:
        "200":
          description: Read succeeded within committed consistency scope
          headers:
            ETag:
              schema:
                type: string
            X-Read-Version:
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                properties:
                  shipmentId:
                    type: string
                  status:
                    type: string
        "401":
          description: Missing valid credentials
        "403":
          description: Insufficient permissions
        "404":
          description: Absent or undisclosed per policy
        "503":
          description: Temporarily unable to meet requested read level
  /v1/shipments:
    get:
      summary: Search shipments
      description: >-
        Listing reads from an asynchronously updated search index;
        read-your-writes is not guaranteed for search results.
      responses:
        "200":
          description: Results page per current index state
```

**Note:** `X-Min-Read-Version` and `X-Read-Version` are **custom illustrative headers**, not HTTP standards. Servers may choose other names or omit token mechanisms. Never claim “strong reads by default” if production reads from an eventually consistent replica.

### 24.1. Document Per Operation

For each endpoint, document:
- **Write acknowledgment boundary**: committed, enqueued, published, or business-completed?
- **Read source/guarantee**: primary/linearizable, session RYW, or eventual?
- **Propagation expectations**: under what SLOs do search/analytics/caches update?
- **Failure semantics**: when consistency isn't met, what statuses and retry rules apply?
- **Scope**: single resource/tenant/region or multi-source?
- **Versioning**: are tokens, ETags, cursors, and consistency guarantees compatible across migrations?

## 25. Integration Scenario: Issuing a Certificate After Course Completion

**Context:** A training platform receives a learner-completion event. The certificate API uses queues/workers and persists operation states; certificate listings query an eventual search index.

### 25.1. Illustrative Flow

1. Client calls `POST /v1/certificate-requests` with `completionAttemptId` and idempotency key.
2. API checks permissions, validates, and writes operation `cerq_123` as `PENDING` in authoritative storage.
3. API returns `202 Accepted` and `Location: /v1/certificate-requests/cerq_123`.
4. Worker runs business logic, queries the course system, creates the certificate, and commits `cert_123`.
5. Operation transitions to `SUCCEEDED` with `certificateId=cert_123`.
6. `GET /v1/certificates/cert_123` is documented to read from primary, allowing observation once the operation succeeds.
7. `GET /v1/certificates?learnerId=...` queries the search index and may omit `cert_123` temporarily.

### 25.2. What Consumers May Conclude

| Observation | Valid conclusion |
| --- | --- |
| Received `202` | Request accepted per contract; **certificate not guaranteed issued yet**. |
| `GET operation` returns `PENDING` | Task not yet confirmed finished. |
| `GET operation` returns `SUCCEEDED` with `certificateId` | Certificate reached the success milestone defined by the operation contract. |
| `GET certificate/{id}` returns 200 from fresh-enough read path | Reads current representation within permissions. |
| `GET certificates?learnerId=...` returns `items=[]` | Search index currently lacks matching entry; **does not prove unissued**. |
| `POST` times out without returning operation ID | Outcome unknown; reconcile by idempotency key / business ID or retry same intent per policy. |
| `GET operation` returns `FAILED` | Business workflow ended in failure per `failureCode`, not mere search lag. |

### 25.3. Status Response Example

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "cerq_123",
  "processingStatus": "SUCCEEDED",
  "resource": {
    "certificateId": "cert_123",
    "href": "/v1/certificates/cert_123"
  },
  "completedAt": "2026-11-27T03:05:00Z"
}
```

In production, reading operations and certificates must enforce tenant and owner permissions. Never let a client guess another organization's operation ID to inspect certificates just because the URL exists.

## 26. Given–When–Then Acceptance Criteria

### AC-01 — Read-After-Write After Commit

```gherkin
Given the API promises read-after-write on by-ID GET after POST 201
And no other writes occur on the resource under test
When the client creates a shipment and GETs via Location immediately
Then GET sees the created shipment or a valid newer representation
And never returns stale data just because a read replica lagged
```

### AC-02 — Eventual Search Not Mistaken for Failed Write

```gherkin
Given POST committed shipment S and returned 201
And the search index has not yet processed S's event
When the client searches by S's orderId
Then search results may temporarily omit S per eventual contract
And the client can still verify S via resource ID / authoritative read path
```

### AC-03 — Never Treat 202 as Final Business Success

```gherkin
Given the certificate API processes asynchronously
When POST returns 202 with operation ID O
Then the client does not treat the certificate as issued
And polls O's status until SUCCEEDED or FAILED
```

### AC-04 — Min-Version Token Prevents Stale Success

```gherkin
Given the client holds min-version token V7 for a shipment
And the read replica currently holds only version V6
When the client GETs the shipment with X-Min-Read-Version V7
Then the API never returns 200 containing V6 against contract
And waits/reroutes read source or errors properly at deadline
```

### AC-05 — Monotonic Reads Across Replica Switches

```gherkin
Given the client already observed version 7 of a shipment
And the session guarantees monotonic reads
When the next request routes to a replica still at version 6
Then the system never returns version 6 to the client
And maintains the session guarantee or reports unavailability
```

### AC-06 — Never Treat Eventual 404/Empty as Proof of Non-Write

```gherkin
Given an eventual search endpoint may not have indexed committed data
And the client holds a confirmed operation ID
When search returns an empty list
Then the client does not recreate the business operation
And consults the authoritative status source to verify outcome
```

### AC-07 — POST Timeout Creates No Duplicate Side Effects

```gherkin
Given the client POSTs a shipment with idempotency key K
And the server persisted the operation yet the HTTP response was lost
When the client retries the same intent with K within the support window
Then the provider binds to the original operation per contract
And creates no second shipment merely due to the retry
```

### AC-08 — Concurrency Conflicts Never Overwrite Silently

```gherkin
Given two clients both read shipment ETag version V7
And client A PATCHes successfully creating version V8
When client B PATCHes with V7's If-Match
Then the server refuses to blindly overwrite V8
And returns 412 or the contractual conflict response
```

### AC-09 — Old Events Never Regress Projections

```gherkin
Given the projection already applied shipmentVersion 8 with status APPROVED
When a worker redelivers event shipmentVersion 7 with status PENDING
Then the projection is not overwritten back to version 7
And duplicates/out-of-order events follow versioning policy
```

### AC-10 — Deleted Resources Are Not Resurrected by Old Events

```gherkin
Given a shipment was deleted/hidden via tombstone version 9
When an older shipment-creation event version 7 redelivers
Then the projection does not resurrect the shipment against policy
And deletion versions are honored during replays
```

### AC-11 — Revoked Permissions Take Effect on Schedule

```gherkin
Given a user's permission to view a certificate is revoked
And policy requires revocation to take effect before the next read
When the API evaluates authorization on an eventual/cached read path
Then stale cached permissions never permit unauthorized access
And no certificate data leaks beyond permitted scope
```

### AC-12 — Cached 404 Does Not Break RYW Commitments

```gherkin
Given the client received 201 for resource R
And GET R promises read-after-write
When a cache held a 404 for R prior to creation
Then the cache never serves that stale 404 after R exists
And invalidation/bypass/version checks enforce consistency
```

### AC-13 — Operation Polling Stops on Terminal States

```gherkin
Given operation O can be PENDING, RUNNING, SUCCEEDED, or FAILED
When the client polls O within a valid deadline
Then the client concludes success only on SUCCEEDED per contract
And reports failureCode on FAILED
And reports polling timeouts as indeterminate, not definitely FAILED
```

### AC-14 — Lagging Filters/Search Never Cross Tenant Boundaries

```gherkin
Given the search index lags across multiple tenants
And the caller only holds tenant A permissions
When the caller GETs certificate listings
Then the API never returns tenant B data regardless of index lag
And queries, totalCount, and pagination enforce current permissions
```

### AC-15 — Measuring Timelines at Accurate Anchors

```gherkin
Given events commit on primary and index asynchronously
When measuring search visibility latency
Then metrics track meaningful commit and index/query-visibility anchors
And backlogs/overdue events trigger alerts, not just completed ones
```

### AC-16 — Unmet Read Consistency Fails Accurately

```gherkin
Given a client GETs with a minimum version the system cannot satisfy
When the server hits its consistency wait timeout
Then the API refuses to fake 200 with stale data
And returns status/errorCode/Retry-After per contract
And logs a request ID for investigation without exposing private data
```

## 27. Practical Exercise: Integrating Orders, Payments, and Shipping

**Context:** A store has these services:
- Order API writes order state to primary DB;
- Payment API processes payments asynchronously;
- Shipping API creates shipments;
- Search API uses an index to list orders and shipments;
- Analytics consumes queue events and updates reports later;
- Staff dashboards typically read from caches or the search index.

### 27.1. Tasks

1. Build a **milestone table** for each operation: request accepted, committed, payment completed, shipment created, search visible, analytics updated.
2. Decide which endpoints require **read-after-write** right after 201/200, which tolerate eventual consistency, and which need **operation status**.
3. Design a successful `POST /v1/orders` flow with `Location`, ETag or write version, followed by by-ID `GET`.
4. Explain why `GET /v1/orders?customerId=...` might miss the new order right after POST commits.
5. Propose a **consistency token** mechanism if dashboards truly require “after I edit, I see my fresh data.”
6. Handle a payment request returning `504`: which IDs and idempotency/reconciliation mechanisms are needed before retrying?
7. Write anti-**lost-update** rules for `PATCH /v1/orders/{id}` using `If-Match`.
8. Design events/outbox and worker handling for duplicates/out-of-order updates to the search index.
9. Decide whether RYW binds to a browser session, user account, or all regions; state latency/availability impacts.
10. Propose an SLO for search visibility and a measurement method that doesn't miss stuck events.
11. Clarify authorization when a user loses permissions between order creation and search indexing.
12. Write at least four testable Given–When–Then criteria: post-write GET, search lag, POST timeout, and concurrent PATCHes.

### 27.2. Design Hints

A well-grounded approach:
- Order API returns `201` **after commit**; by-ID GET uses a RYW-compliant read path.
- Payment API returns `202` when accepted yet awaiting provider confirmation, returning `paymentOperationId` and status endpoint.
- Shipping API accepts idempotency keys for safe retries while reporting carrier status separately.
- Search/Analytics document `EVENTUAL` consistency and lag metrics; dashboards can show “syncing” instead of treating empty lists as failure.
- Order-mutating calls use versions/ETags to prevent lost updates.
- Authorization and tenant scope apply across every read path, including replicas, caches, and search.

### 27.3. A Scenario You Must Explain to Consumers

Suppose a customer's payment confirms at 10:00:00, Order API shows paid at 10:00:01, yet revenue reports don't rise until 10:00:15. If Analytics is published as eventual, that visibility lag falls within target bounds. **Never re-run a payment charge** just because reports haven't updated. If a transaction genuinely didn't record at the authoritative payment system, that is a separate bug requiring reconciliation by payment ID.

## 28. Common Misconceptions

| Misconception | Consequence | Correct understanding |
| --- | --- | --- |
| “201 means every replica updated.” | Clients trust search/lists and misjudge writes. | 201 only says the resource was created per contract; read scopes must be published separately. |
| “202 means business work finished.” | Clients issue certificates/payments while operations are pending. | 202 means accepted for processing; poll operation status. |
| “200 on operation GET means job SUCCEEDED.” | Confuses transport success with business outcome. | Read `processingStatus`. |
| “Eventual = guaranteed within 2 seconds.” | Fixed sleeps fail whenever lag grows. | Time bounds exist only when SLO/SLA/hard bounds are defined. |
| “404 on GET after POST means POST rolled back.” | Retries create duplicate records. | Check read path, permissions, caches, and authoritative state. |
| “Read-your-writes applies to all users.” | Other consumers expect instant visibility. | RYW typically scopes to published sessions/contexts. |
| “RYW equals system-wide linearizability.” | Overpromises across services/search. | RYW is a scoped session guarantee; strong consistency needs separate definition. |
| “Reading primary is strong under any failover.” | Stale reads from old leaders/routing. | Verify concrete storage/routing behavior. |
| “Replica read quorums are always linearizable.” | Ignores concurrency/failover edge cases. | Rely on actual DB guarantees, not just R+W>N. |
| “Using transactional outbox means search sees immediately.” | Ignores queue/consumer/index lag. | Outbox ensures publish durability; projections remain eventual. |
| “Later-arriving events are newer.” | Stale events overwrite newer versions. | Use source-authoritative resource versions/ordering. |
| “Tombstones don't need versions.” | Stale events resurrect deleted items. | Use versioned deletions/compaction policies. |
| “Cursors turn eventual collections into snapshots.” | Misses unindexed rows behind cursor. | Use snapshots/exports or change feeds for full audits. |
| “ETag solves every kind of consistency.” | Doesn't stop index lag or duplicate POSTs. | ETags handle conditional representations; pair with RYW/idempotency. |
| “On POST timeout, safely make a new key to retry.” | Duplicate side effects. | Keep same idempotency key for same intent and reconcile. |
| “RYW always returns the exact content I wrote.” | Overlooks concurrent writes. | May observe newer versions; handle conflicts separately. |
| “Version 7 compares across all resources/regions.” | Min-version tokens applied out of scope. | Define version scope and comparators. |
| “Caches only speed things up, never affect correctness.” | Cached 404s/old values break read guarantees. | Invalidation, versioning, tenant-safe cache keys. |
| “Stale permission caches work fine until synced.” | Revoked permissions still grant unauthorized access. | Sensitive permissions need tight revocation/fail-closed rules. |
| “p95 of completed events captures all lag.” | Ignores infinitely stuck events. | Monitor backlogs, oldest age, and convergence failures. |
| “No trace found means uncommitted.” | Wrong conclusions from dropped/sampled logs. | Check authoritative business stores and operation IDs. |

## 29. Checklist Before Publishing a Consistency Contract

- [ ] Stated the **successful write milestone** for every POST/PUT/PATCH: accepted, committed, or business-completed.
- [ ] Used `200`, `201`, and `202` accurately and **never inferred consistency guarantees from status codes alone**.
- [ ] Every read endpoint states its **consistency scope**: resource, list, search, region, tenant, session.
- [ ] Terms strong/linearizable/read-your-writes/eventual are defined concretely.
- [ ] Where RYW is promised, mechanisms satisfy post-write reads and handle lagging replicas cleanly.
- [ ] Rules exist for **monotonic reads** if clients switch replicas/regions mid-session.
- [ ] Distinguished fresher data from concurrent updates vs. stale replica reads.
- [ ] Version/consistency tokens define comparison scope, expiry, integrity, and authorization.
- [ ] Min-version reads never return `200` with data older than promised.
- [ ] Operation-status endpoints exist for `202` with clear terminal state meanings.
- [ ] Clients are guided never to treat empty eventual search/lists as failed writes.
- [ ] Clients apply deadlines, backoff, jitter, `Retry-After`, and indeterminate-timeout handling when polling.
- [ ] POST retries use idempotency keys/reconciliation; timeouts never imply rollback.
- [ ] Optimistic concurrency/versions/ETags guard contended writes.
- [ ] Outboxes/CDC and consumers check duplicates, out-of-order delivery, tombstones, and replays per source rules.
- [ ] List, filter, count, search, cursor, and export endpoints document freshness and completeness.
- [ ] Point-in-time audit reports use snapshots/exports instead of assuming live cursors are complete.
- [ ] Caches/CDNs enforce TTLs, invalidation, ETags, and tenant scoping matching the consistency contract.
- [ ] Permission/tenant authorization is never relaxed due to eventual data or stale policy caches.
- [ ] Cross-region/failover policies define behavior when strong reads cannot be met.
- [ ] Metrics track commit-to-visible latency, replica/index lag, backlogs, and oldest pending age without dropping stalled events.
- [ ] Alerts detect non-converging pipelines instead of waiting forever under “eventual.”
- [ ] OpenAPI and docs explain custom headers/fields clearly without claiming they are standards.
- [ ] Error contracts distinguish invalid tokens, missing permissions, transient lag, concurrency conflicts, and business failures.
- [ ] Given–When–Then tests cover immediate post-write GET, index lag, retries, concurrent writes, caching, permissions, failovers, and event reordering.
- [ ] Changes to read paths, caching, default consistency, token formats, or SLOs are managed as integration contract changes.

**Takeaway:** **Strong consistency** describes how reads and writes observe promised execution ordering; **eventual consistency** accepts temporary replica divergence before convergence; **read-your-writes** focuses on what a writer is guaranteed to observe in subsequent reads. A successful write response **never automatically ensures search indexes, caches, reports, and other systems updated**. Dependable API contracts publish **completion milestones, read scopes, recovery paths when writes aren't visible yet, retry bounds, and access controls**, keeping integrated systems both data-accurate and resilient against concurrency and network faults.
