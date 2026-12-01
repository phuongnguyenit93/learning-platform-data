# Classifying Retryable Errors vs. Input/Permission Failures

In a **distributed NoSQL** application, a write request can fail for countless reasons: the leader node just transferred authority, a replica lags behind, the network disconnects, a transaction hits a conflict, the system is throttling, an authentication token expired, the input schema is invalid, the user lacks permission, or a business condition no longer holds.

Those errors **must not be handled by the same `retry()` statement**. If a failure is transient on the network, bounded retrying may finish the job. If the submitted data is invalid, repeating the exact request only wastes resources. If a user lacks access to a tenant, retrying automatically does nothing useful and can even create a security incident. Most dangerously, when **the server committed but the response was lost**: the client sees a timeout, retries a non-idempotent mutation, and accidentally writes a second time.

Example of an order API:

~~~text
POST /reservations
  commandId = reserve-8821
  sku = SKU-A
  quantity = 2

Attempt 1:
  Database commits decrementing inventory by 2 units.
  Leader disconnects before returning response.
  Client sees timeout.

Attempt 2:
  Client resends "decrement inventory by 2" as a new command.
  Database commits decrementing another 2 units.

One user intent => inventory decremented by 4.
~~~

The bug in this example is not that NoSQL cannot atomically update a document. The bug is in **the application's retry semantics**. A transaction can be completely accurate and durable, yet the network call still yields an **indeterminate outcome to the client**.

This lesson in the **Distributed Failures and Retries** chapter guides you through classifying errors into retryable errors, errors requiring input/permission/business-condition fixes, and errors requiring **reconciliation before deciding to retry**. We will build per-operation rules, illustrate them across NoSQL APIs, write a well-bounded Java retry policy, and design deliberate fault-injection tests.

> **Scope limit:** HTTP/gRPC codes, exception classes, error labels, and SDK auto-retry behaviors vary by product, version, operation, and configuration. The tables below are **reasoning frameworks**, not unconditional allowlists for retrying. Always check your API contract and vendor retry guidance for your actual deployment.

## 1. Goals of error classification

A good error handler must answer:

1. **Do we know whether the request committed?**
2. **Is the root cause likely to clear on its own without changing input or permissions?**
3. **Can the operation run again without duplicating effects?**
4. **Should we retry an RPC, an entire transaction, or query state instead?**
5. **Does the client still have time and budget to retry?**
6. **What should be reported back to the user or workflow?**

### 1.1. Three main decision classes

| Class | Nature | Default action |
|---|---|---|
| **Retryable (transient/retryable)** | A temporary condition prevented the attempt from finishing; evidence/mechanisms support safe retry | Retry with backoff, jitter, deadline, and budget |
| **Fix input / permissions / preconditions** | Invalid schema, missing permissions, failed precondition, violated business rule | Do not retry raw request; return clear error, fix cause |
| **Ambiguous outcome** | Server may have committed; client only knows ACK/response was lost | Preserve `commandId`, reconcile against authoritative source, do not duplicate side effects |

An error can also be **system-terminal** (e.g., unsupported feature or misconfiguration) even with valid input. In that case, stop, alert operations, and retry only after the underlying condition changes.

### 1.2. Retryability is not merely a property of an error code

Two requests receiving the same `503 Service Unavailable`:

~~~text
GET /catalog/item/42
  -> bounded retry may be safe.

POST /payments/capture without idempotency key
  -> charge may already have occurred; do not retry blindly.
~~~

**Error** and **operation** must be classified together. The return code is only part of the evidence.

### 1.3. Safe to retry does not mean useful to retry

A pure-read `GET` can be re-issued without mutating data, yet if a database lacks quorum for 30 minutes, retrying 1,000 times will not heal it. You still need deadlines, backpressure, circuit breakers, and stopping criteria.

### 1.4. General rule

~~~text
Retry = transient failure or API-marked retryable
    AND operation is safe to repeat
    AND commit outcome is understood/resolved properly
    AND retry budget remains
    AND deadline remains
    AND does not violate rate limits / backpressure
~~~

If even one condition is false, stop automatic retrying.

## 2. Why distributed systems produce hard-to-classify errors

In a multi-replica system, a client may talk through a load balancer, driver, router, coordinator, leader, follower, and transaction manager. A request can be processed even if one hop fails.

~~~mermaid
flowchart LR
    C["Client"] --> LB["Gateway / Load balancer"]
    LB --> DR["Driver / Router"]
    DR --> LE["Leader / Coordinator"]
    LE --> R1["Replica 1"]
    LE --> R2["Replica 2"]
    R1 --> ACK["Commit condition"]
    R2 --> ACK
~~~

### 2.1. Request never reached the server

If reliable evidence shows the failure happened **before the request was sent** (e.g., local argument validation), no server-side effect occurred. However, from a generic `SocketException` alone you cannot automatically assume the request never left the machine.

### 2.2. Request reached the server, response lost

The server may have committed, yet the connection resets before the ACK reaches the client. This is an ambiguous outcome.

### 2.3. Server explicitly rejected

If the API returns a structured response stating a **condition was not met** and the operation did not execute, you have evidence of a business rejection. Retrying the raw request is usually wrong; you may need to read fresh state and make a different business decision.

### 2.4. Node ownership changed

The client sends a command to an old leader; the node returns `NOT_LEADER`, `MOVED`, `STALE_EPOCH`, or product equivalents. You can refresh topology and retry if uncommitted or idempotent; however, losing a response right during leadership handoff must still be treated as a potentially ambiguous outcome.

### 2.5. Transaction conflict

One transaction reads version 7 while another commits version 8. The system may abort to preserve isolation. For a confirmed conflict where **the attempt did not commit**, the application can retry **the entire read–validate–write unit**, not just replay a single old `UPDATE`.

## 3. Two-dimensional classification: cause and commit state

Avoid collapsing everything into a boolean `isRetryable=true/false`. Separate **root cause** from **certainty about the outcome**:

| Cause | Commit outcome known? | Action |
|---|---|---|
| Invalid validation | Known rejected before mutation | Fix input |
| Permission denied | Known rejected per security contract | Authenticate / grant valid permissions |
| Document version mismatch | Known conditional write did not apply | Read fresh state and re-evaluate intent |
| Transaction aborted on conflict | Known that attempt aborted | Retry whole transaction if still sensible |
| Throttling prior to acceptance | Only if API guarantees not executed | Backoff respecting quota/retry hints |
| Overloaded / temporarily unavailable | May be explicitly rejected or unknown | Distinguish rejection from unknown; retry conditionally |
| Connection lost after sending write | Unknown | Query `commandId` / reconcile |
| Timeout during commit | Unknown | Do not assume abort; look up outcome |
| Invalid storage configuration | Known invalid config | Fix deployment/configuration |

### 3.1. Recommended state flow

~~~mermaid
flowchart TD
    E["Receive error / timeout"] --> O{"Commit outcome known?"}
    O -->|"Committed"| RET["Return committed result / dedupe"]
    O -->|"Unknown"| REC["Resolve via stable commandId"]
    O -->|"Known abort/reject"| CAUSE{"Cause?"}
    CAUSE -->|"Validation / permission / business"| STOP["Stop and fix condition"]
    CAUSE -->|"Transient + retryable"| SAFE{"Operation + budget safe?"}
    CAUSE -->|"Permanent system/config"| ALERT["Stop, alert operations"]
    SAFE -->|"Yes"| BACK["Backoff / jitter / scoped retry"]
    SAFE -->|"No"| PENDING["Return clear error or PENDING"]
~~~

### 3.2. `UNKNOWN` is the client's knowledge state

It does not mean the database stores a transaction in an `UNKNOWN` state. The server may have decisively committed; only the client lost proof. Query the **authoritative source** or continue the SDK's commit protocol per documentation.

### 3.3. Outcomes can evolve over time

A retryable `503` may be transient during a 3-second failover, yet if quorum is missing for hours, it becomes an operational incident rather than something to retry forever. Classifying an error as retryable grants **bounded permission to retry**, not a promise of success.

## 4. Errors requiring input fixes

These errors generally do not disappear by resending the exact same payload:

- Malformed JSON/BSON/document syntax or wrong data types.
- Missing required fields, invalid enums, or wrong schema version.
- Invalid ID/partition key per the API.
- Document, request, or transaction size exceeding limits.
- Invalid TTL, timestamp, index expression, or filter.
- Values violating validation, min/max/range, or domain rules.
- Query command unsupported inside the current transaction type.
- Corrupted encoding or serializer producing an incompatible object.

### 4.1. Schema example

~~~json
{
  "tenantId": "tenant-A",
  "quantity": -3,
  "orderId": "O-100"
}
~~~

If `quantity > 0` is required, resending the same payload 5 times stays wrong. The handler should return an informative field/constraint error without sparking a retry storm.

### 4.2. Validation belongs at multiple layers

Client validation trims useless traffic, yet the database/service must still enforce invariants because clients can be bypassed, buggy, or malicious. Never assume that because a request was "validated on the frontend," every mutation is safe.

### 4.3. Some "invalid input" errors require migration, not request edits

When schemas drift across versions, an old request valid under API v1 may be incompatible with v2. That calls for version contracts and migration/backward compatibility; retrying helps nothing.

### 4.4. Error messages must not leak data

Returning `INVALID_FIELD` is helpful; returning full database queries, secrets, internal hashes, or another tenant's account info leaks sensitive data. Classify errors clearly while honoring security boundaries.

## 5. Authentication and authorization errors

**Authentication** verifies who is calling. **Authorization** determines which actions that principal may perform on which resources.

Examples:

~~~text
UNAUTHENTICATED:
    access token missing / expired / invalid.

PERMISSION_DENIED:
    valid principal lacks WRITE Order permission.

TENANT_SCOPE_DENIED:
    principal belongs to tenant-A but tries to read tenant-B.
~~~

### 5.1. Do not keep retrying with the same invalid credentials

If a token is invalid or the user lacks permission, repeating the request verbatim will not succeed. Log in/refresh tokens via valid flows or request proper permissions.

### 5.2. Expired tokens are a controlled exception

A `401` due to an expired token can be handled by **refreshing credentials once**, then retrying **if the request is safe to retry**. If a prior mutation already reached the server with an unknown outcome, refreshing the token does not eliminate the idempotency requirement.

### 5.3. `403` is not a signal to retry until accepted

Never brute-force by swapping accounts, scopes, or `tenantId` until permitted. If an admin later grants new permissions, a subsequent request may succeed once permissions/caches update, but that is a **permission state change**, not auto-retrying the old failure.

### 5.4. Missing permissions in internal systems

A service account missing a collection-read role or KMS decrypt permission needs least-privilege IAM configuration fixed. Retrying thousands of times only creates audit noise and hides the root cause.

### 5.5. When `404` hides authorization

Some APIs return `404` for unauthorized resources to avoid leaking existence. Never infer from `404` that a resource definitely does not exist, and never probe other tenants or IDs.

## 6. Business-condition rejections

Business rejections differ from transient errors:

~~~text
INSUFFICIENT_STOCK
ORDER_ALREADY_CANCELED
USERNAME_ALREADY_EXISTS
SEAT_ALREADY_RESERVED
QUOTA_BUSINESS_LIMIT_REACHED
INVALID_STATE_TRANSITION
~~~

Unless the underlying state changes, automatic retrying is futile or dangerous.

### 6.1. Atomic conditional stock example

~~~text
IF Inventory.available >= requestedQuantity
THEN decrement available.
ELSE reject.
~~~

`INSUFFICIENT_STOCK` is the correct result of an atomically rejected operation. Do not immediately retry 20 times hoping "stock appears"; display out-of-stock, lower quantity, or wait for a restock workflow event.

### 6.2. Business quotas vs. system throttling

| Scenario | Class | Action |
|---|---|---|
| Tenant limited to 100 users by subscription plan | Business limit | Upgrade plan / remove users / wait for policy reset |
| Database returns 429 because requests/s briefly exceeded capacity | Throttling | Shed load, backoff, honor hints |
| Tenant suspended for policy violation | Permission/policy | Do not auto-retry or bypass controls |
| Storage full under hard quota | Capacity/config/plan | Expand or prune data after review |

Calling every error containing the word "quota" retryable can trap programs in infinite loops.

### 6.3. Duplicate requests can mean prior success

If `commandId` already exists with the **same payload**, an idempotent API may return the prior outcome rather than treating it as an error. If `commandId` matches yet the **payload differs**, reject with `IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST` and never apply the new mutation.

### 6.4. Do not auto-retry `ALREADY_EXISTS`

A user trying to claim an existing username must pick another username. However, if a create request timed out and retried with the same create ID, `ALREADY_EXISTS` may mean the first attempt succeeded. Check identity and intent rather than mechanically equating duplicates with either success or retry.

## 7. Transient errors that are often retryable

Common examples:

- Replica/leader undergoing election or failover.
- Stale router topology sending commands to a former owner.
- Transient network errors, DNS, TLS handshakes, or connection-pool recovery **after distinguishing outcome**.
- Brief quorum insufficiency or short service unavailability.
- Throttling accompanied by retry hints.
- Transaction aborts due to write/serialization conflicts.
- Temporary storage busy or coordinator overload.
- API-documented retryable lock contention.
- Replica lagging behind a session token/read requirement, if the client can wait.

### 7.1. Not all network errors are alike

~~~text
Connection refused before request sent:
    likely no mutation reached target, but check proxy/driver contract.

Connection reset while waiting for write response:
    mutation may already be committed.
~~~

Never rely solely on `IOException` to conclude `safeToRetry=true`.

### 7.2. Do not retry indefinitely when quorum is lost

During a prolonged network partition, one side lacks commit authority. Backoff and circuit breakers cut load, yet cannot restore quorum. Clients should return `UNAVAILABLE` or `PENDING` per contract.

### 7.3. Topology refresh may be required before retrying

When leadership shifts from A to B, hammering A 100 times helps nothing. The SDK must refresh routing/leader metadata or follow redirects per product docs.

### 7.4. Retrying does not add capacity to a failing source

If a hot partition is overloaded, synchronized retries from thousands of clients worsen it. Use client-side rate limits, jitter, queues, and backpressure.

## 8. HTTP status table: starting point, not a complete policy

| HTTP status | Typical meaning | Default retry? | Key exceptions |
|---|---|---|---|
| `400 Bad Request` | Invalid request | No | Fix payload/schema |
| `401 Unauthorized` | Unauthenticated | Do not retry same credentials | Refresh valid token once, then reassess operation safety |
| `403 Forbidden` | Insufficient permissions | No | Retry only after valid permissions are granted |
| `404 Not Found` | Not found / hidden | Usually no | Eventual read-after-write may wait per contract |
| `408 Request Timeout` | Request timed out | Depends | Mutation may already have been processed on server |
| `409 Conflict` | Conflict / duplicate / business rule | Do not infer from code alone | OCC conflict may retry whole UoW; duplicate may be terminal |
| `412 Precondition Failed` | ETag/version/predicate mismatch | Do not repeat old write | Read fresh state and re-evaluate |
| `413 Payload Too Large` | Payload exceeds limit | No | Split batches / fix design |
| `422 Unprocessable Content` | Syntactically valid, domain-invalid | No | Fix input/conditions |
| `429 Too Many Requests` | Throttled / rate limited | Conditional | Honor `Retry-After`, deadlines, hard quotas |
| `500 Internal Server Error` | Server error | Possible | Mutation outcome uncertain; may be persistent code bug |
| `502 Bad Gateway` | Gateway received upstream error | Possible | Write outcome may be ambiguous |
| `503 Service Unavailable` | Service unavailable | Possible | Quorum loss may persist; do not retry indefinitely |
| `504 Gateway Timeout` | Gateway timed out waiting upstream | Possible, must handle unknown | Upstream may have committed |

### 8.1. Error codes and response bodies matter together

An API might return:

~~~json
{
  "code": "CONDITIONAL_CHECK_FAILED",
  "retryable": false,
  "requestId": "req-123",
  "details": {
    "field": "expectedVersion"
  }
}
~~~

This is just an illustrative response structure. Server-returned `retryable` is a signal to read within the contract; clients must still enforce idempotency, deadlines, and security checks.

### 8.2. `Retry-After` must be parsed properly

The header can be a number of seconds or an HTTP-date per HTTP standards. Clients must parse both appropriately, clamp to the deadline, and avoid endless loops. If the server asks to wait 30 seconds while only 2 seconds remain on the request deadline, stop or switch to an async workflow rather than sleeping blindly.

### 8.3. `409` is the classic case you cannot hardcode

`409` can mean username taken (do not retry), an OCC conflict (retry after re-reading), or an already-used idempotency key (look up outcome). Classifiers must inspect **application error codes** and **operation intent**.

### 8.4. `404` with eventual reads

Right after writing to the source, a lagging search index may not see the document yet. Some read APIs allow bounded retries while waiting for projection, yet never treat a `404` from search as proof the source write failed.

## 9. gRPC status codes: how to distinguish them

| gRPC status | Interpretation | Suggested policy |
|---|---|---|
| `UNAVAILABLE` | Service or connection temporarily unavailable | May retry if safe |
| `DEADLINE_EXCEEDED` | Client did not receive result within deadline | Mutation outcome may be unknown |
| `ABORTED` | Conflict/transaction abort per contract | Retry whole transaction/higher-level UoW when guided |
| `RESOURCE_EXHAUSTED` | Rate limit / quota / resource limit | Throttle/backoff or adjust quota/capacity |
| `INVALID_ARGUMENT` | Invalid request | Fix input |
| `FAILED_PRECONDITION` | State/system condition unmet | Fix condition; retry only after change |
| `OUT_OF_RANGE` | Value out of range | Fix input |
| `UNAUTHENTICATED` | Missing valid credentials | Log in / refresh per policy |
| `PERMISSION_DENIED` | Insufficient permissions | Do not auto-retry |
| `ALREADY_EXISTS` | Resource already exists | Verify idempotent intent |
| `NOT_FOUND` | Resource missing | Check source/consistency contract |
| `INTERNAL` | Server error | Per contract; never assume mutation did not run |
| `CANCELLED` | Call cancelled | Distinguish local cancel from server side effects |

These are **guidelines**, not an official retry allowlist for every gRPC service. Even `UNAVAILABLE` does not authorize retrying an un-idempotent charge.

### 9.1. `ABORTED` is not `UNAVAILABLE`

`ABORTED` usually reflects a transaction-level conflict; retrying the **entire read–modify–write sequence** may be needed. `UNAVAILABLE` is a service/transport state; retrying the RPC or switching owners after a topology refresh may suffice once the outcome is understood.

### 9.2. `CANCELLED` does not necessarily roll back the server

Cancelling an in-flight client request does not prove the server cancelled the mutation. If the server kept running after the client disconnected, reconcile it as an unknown outcome.

## 10. Specific NoSQL errors: MongoDB

In MongoDB, transaction drivers can attach **error labels** to guide handling:

- `TransientTransactionError`: certain temporary failures that may require retrying **the entire transaction**.
- `UnknownTransactionCommitResult`: `commitTransaction` outcome is undetermined; the SDK provides commit-retry/reconciliation semantics.

Verify labels and driver APIs against your exact version, topology, and current transaction guidance.

### 10.1. Distinguish transaction retry from commit retry

~~~text
Attempt T1:
    BEGIN
    read Order v7
    validate transition
    update Order v8

Case A: transaction aborted before successful commit.
    -> open a new transaction
    -> read current state again
    -> validate again
    -> attempt commit again.

Case B: commit result unknown.
    -> follow SDK commit retry/resolve protocol
    -> do not assume T1 aborted.
~~~

### 10.2. Do not invoke side effects inside the callback

~~~javascript
await session.withTransaction(async () => {
  await orders.updateOne(filter, update, {session});
  await paymentGateway.charge(paymentId); // dangerous
});
~~~

If the driver re-runs the callback due to a conflict, the payment may be charged multiple times. Write an outbox/intent record inside the transaction, then execute external calls idempotently after commit.

### 10.3. Duplicate keys are not automatically retryable

A unique index violation may mean a username is taken, requiring user input changes. Yet on a create operation keyed by a fixed `commandId`, a duplicate can mean an earlier attempt succeeded; look up the record and verify payload/idempotency rather than blindly treating every duplicate as success.

### 10.4. Stale primary/routing

During a replica set election or sharded router topology update, some requests may fail temporarily. Rely on supported driver topology discovery and retry policies instead of pinning an old host and looping requests.

## 11. Specific NoSQL errors: DynamoDB

Errors to distinguish in DynamoDB APIs:

| Scenario | Handling approach |
|---|---|
| `ThrottlingException` or API throughput exceeded | Backoff, jitter, reduce concurrency / raise capacity |
| `ConditionalCheckFailedException` | Condition unmet; usually re-read and re-evaluate, do not replay blindly |
| Transaction cancellation/conflict | Inspect cancellation reasons and SDK retry guidance |
| `ValidationException` | Fix input, expressions, item size/schema |
| `AccessDeniedException` | Fix IAM policy/credentials, never retry blindly |
| Network timeout after mutation | Potentially ambiguous; use stable `commandId`/conditional semantics |

### 11.1. Condition failures are meaningful outcomes

~~~text
Update Inventory
  Condition available >= 3
  Decrement available by 3
~~~

If the condition fails, immediately retrying 100 times will not increase inventory. That is a business rejection. If waiting for restock is desired, model it as a business workflow: event notifications, reservation waitlists, or a fresh request.

### 11.2. Transaction cancellation does not have a single cause

A transaction can cancel due to conflicts, condition failures, size/validation limits, or capacity; never treat every `TransactionCanceled` as retryable. Decide from cancellation reasons, request design, and contract.

### 11.3. The SDK may already be retrying

The AWS SDK has its own retry strategy; if the application layers additional retries without coordination, a single business request can generate dozens or hundreds of attempts. Track **total end-to-end retry budget**.

### 11.4. Capacity issues do not always clear on their own

A hot partition continuously exceeding throughput is not "cured" by endless backoff. Fix partition keys, mitigate hotspots, queue traffic, adjust capacity, or shape rates.

## 12. Specific NoSQL errors: Cosmos DB for NoSQL

In Azure Cosmos DB for NoSQL, inspect status/substatus codes and API-specific SDK guidance:

- `429 Too Many Requests`: throttling, typically includes retry-after; manage RU/s and backoff.
- `412 Precondition Failed`: ETag/optimistic concurrency mismatch; re-read and decide in business logic rather than replaying the stale ETag.
- `400`/validation: fix request, partition key, query, or resource settings.
- `401`/`403`: authentication or authorization failures.
- Specific error signals related to write contention or retries are documented separately; distinguish them from business failures.
- `408`/`503`/network timeouts may require analyzing mutation outcomes and regional failovers.

### 12.1. ETag is a business/technical precondition

~~~text
GET document -> ETag E7.
Another writer updates -> E8.
PUT If-Match E7 -> 412.
~~~

Repeating `PUT If-Match E7` will not resolve the conflict. Read v8, recompute the change, and check whether it remains valid.

### 12.2. Never strip conditions to "make retries succeed"

A dangerous anti-pattern is catching 412 and issuing a `PUT` without `If-Match`. That degrades optimistic concurrency into blind overwrites and can clobber another writer's update.

### 12.3. RU throttling and workload shape

429s can appear when one tenant or hot partition consumes excessive RUs. Retries must respect retry-after, yet if demand persistently exceeds capacity, you need admission control or better partitioning.

## 13. Specific NoSQL errors: Firestore, Cassandra/ScyllaDB, and Redis

### 13.1. Firestore transactions

Some transaction SDKs retry callbacks on conflicts. Conflict/abort errors may require re-running the transaction per docs. However:

- Never blindly retry validation or permission errors.
- Keep external side effects out of callbacks.
- Do not hold transactions open across HTTP calls.
- Check SDK transaction read-before-write rules, scope, and retry limits.

### 13.2. Cassandra/ScyllaDB

Errors such as coordinator unavailable, read timeout, write timeout, overloaded, or stale topology must be classified by **operation semantics** and **consistency level**. In particular, a **write timeout** can happen after a mutation reached some replicas or partially met conditions, so never assume it definitely did not happen.

A CQL mutation like:

~~~sql
UPDATE counters
SET total = total + 1
WHERE tenant_id = 'T1';
~~~

does not have the same retry safety as an idempotent set-to-value write or conditional mutation. Check version-specific semantics for counters, batches, and LWTs; never apply one blanket retry policy to every statement.

### 13.3. Redis

In Redis/Redis Cluster, routing errors like `MOVED`/`ASK` follow route-update/redirect workflows; transient states like `TRYAGAIN` may permit bounded retries per docs. Conversely:

- Wrong type or syntax errors: fix the command or data model.
- `NOAUTH`/ACL denials: fix credentials/permissions.
- `INCRBY` script executed before response loss: retrying the command can increment twice.
- Follower promotion after primary failure can affect durability; retrying will not recover lost writes on its own.

### 13.4. Never match exception names via arbitrary string checks

SDKs expose structured error types and labels; map them into an internal taxonomy inside an adapter. Never use `message.contains("timeout")` because messages can change, be localized, or get wrapped.

## 14. Which layer retries? Driver, repository, service, or workflow

An application typically spans multiple layers:

~~~mermaid
flowchart TD
    HTTP["HTTP caller"] --> API["API handler retry?"]
    API --> SVC["Business service retry?"]
    SVC --> REPO["Repository retry?"]
    REPO --> SDK["NoSQL SDK auto-retry?"]
    SDK --> DB["Database cluster"]
~~~

If each layer retries 3 times:

~~~text
3 (caller)
× 3 (API)
× 3 (service)
× 3 (repository)
× 3 (SDK)
= 243 database attempts in the worst compounded case.
~~~

This number simply illustrates multiplicative nesting when every layer exhausts its loops. Real counts depend on retry scopes and early stops, yet the risk of **retry amplification** is real.

### 14.1. Designate one retry owner per scope

A clean division:

- The SDK handles product-documented transport/topology retries.
- The repository maps error categories and exposes explicit outcomes.
- The service owns **transaction UoW retries** and business validation.
- Workflows own minute/hour-scale retries and reconciliation.
- The HTTP handler enforces an overall deadline and returns accurate statuses.

Not every project must use this exact split, yet you must always know **which layer retries what**.

### 14.2. Deadlines must propagate across layers

If the client waits only 2 seconds while the service retries the repository for 30 seconds and the gateway retries again, writes can continue long after the user left. Propagate deadlines/cancellation contexts properly, while remembering that **client cancellation does not mean server rollback**.

### 14.3. Do not use retries to mask bad design

A query that keeps timing out because it scans 200 million unindexed documents needs access-pattern and index fixes, not bumping `maxAttempts` from 5 to 500.

## 15. Operation safety under retries

| Operation | Example | Retry safety |
|---|---|---|
| **Pure read** | GET Order by ID | Generally side-effect safe; still needs deadlines/consistency |
| **Set to known value** | Set `status=PENDING` if condition valid | Can be idempotent when condition/version matches |
| **Compare-and-set** | Update if `version=7` | Can retry after verifying condition/outcome |
| **Create with stable ID** | PUT record keyed by `commandId` | Can be idempotent if payload collisions are checked |
| **Increment/decrement** | `count += 1` | Unsafe if re-sent as a fresh command |
| **Append event** | INSERT event with random ID | Duplicates if each attempt generates a new ID |
| **Charge payment** | External API | Needs provider idempotency/reconciliation |
| **Transaction callback** | Read–validate–write | May re-execute; keep external side effects out |
| **Bulk batch** | Some items succeed | Handle partial results via per-item outcomes |

### 15.1. Idempotency is a property of intent and outcome

An idempotent operation means re-applying **the same intent** produces the same observable effect as running it once, within the contract.

~~~text
Set status = CONFIRMED
    may be idempotent if repeated on same entity/state.

Increment reservedCount by 1
    not idempotent unless command ID is deduplicated.
~~~

Even `Set status=CONFIRMED` can be wrong if the Order became `CANCELED` after the first request. You need business state transition rules or `expectedVersion`, not just blind value assignment.

### 15.2. Dedup records and mutations must share an atomic boundary

Wrong:

~~~text
INSERT processedCommand(commandId)
then decrement stock
~~~

Crashing between the two leaves the command marked processed without deducting stock. Reversing the order lets stock decrement without recording the command, causing double decrements on retry.

Right direction:

~~~text
Atomically, within supported scope:
    IF commandId not processed AND stock sufficient:
        decrement stock
        record commandId + outcome
        commit
~~~

If the NoSQL engine lacks cross-entity transactions, build a stateful reservation/ledger protocol with idempotent steps and reconciliation; never call two independent writes atomic.

### 15.3. Keys must remain stable across retries

If every attempt generates a new UUID for the same Order, unique keys cannot deduplicate. `commandId`, `orderId`, `reservationId`, and `paymentId` must stay fixed per user intent and follow tenant-scoping rules.

### 15.4. Same key, different payload

~~~text
commandId=C100, reserve 2 -> first attempt.
commandId=C100, reserve 5 -> later attempt.
~~~

This is not a valid retry of the same intent. The authoritative store should reject it instead of returning a random success or applying the new payload. Store a canonical request hash alongside `commandId`.

## 16. Timeouts and lost ACKs: reconciliation flow

Example:

~~~mermaid
sequenceDiagram
    participant CL as Client
    participant DB as NoSQL Leader
    participant RP as Replicas
    CL->>DB: Reserve(C-100, SKU-A, qty=2)
    DB->>RP: Replicate / commit
    RP-->>DB: ACK per protocol
    DB--xCL: Success response lost
    Note over CL: DeadlineExceeded: outcome UNKNOWN
    CL->>DB: Resolve C-100 via authoritative read
    DB-->>CL: Previously committed receipt
~~~

### 16.1. Never use `GET` on an eventual index to prove absence

Indices, search engines, or followers may not yet show `commandId`. If `GET /commands/C-100` uses an eventual read, returning 404 does not prove the command failed to commit. Read from an authoritative source meeting the contract, or stay in pending.

### 16.2. Action by resolution outcome

~~~text
COMMITTED:
    return previous receipt, no additional mutation.

REJECTED:
    return known business rejection.

CONFIRMED_NOT_APPLIED:
    retry same stable intent if API contract permits.

UNKNOWN:
    keep pending; do not invent a fresh mutation.
~~~

Use `CONFIRMED_NOT_APPLIED` only when the **API has strong proof** the intent was never executed; a single empty query result does not automatically qualify.

### 16.3. Retention of idempotency metadata

If a TTL deletes dedup records after 1 hour while clients can retry after 2 days, the same `commandId` can be accepted as brand new. Define **idempotency windows**, business/transaction retention, and stale-command handling explicitly.

### 16.4. Restoring from backup can erase dedup state

If an Order committed at one point and the command registry is restored from an older backup, the system may forget the command was processed. Restore procedures must preserve or reconstruct dedup history so old effects never resurrect.

## 17. Transaction conflicts: when to retry the whole unit of work

A transaction reads Accounts A and B, verifies a 100-unit transfer, and updates both. `T2` may modify A or B while `T1` is running.

~~~text
T1 BEGIN
T1 READ A.balance = 500
T1 READ B.balance = 200

T2 changes A.balance and commits.

T1 WRITE A, B.
Database detects conflict and aborts T1.
~~~

When the database reports that **attempt `T1` explicitly aborted** per the transaction API:

~~~text
RETRY WHOLE UNIT:
    BEGIN new transaction
    READ A and B again
    VALIDATE A has sufficient funds
    WRITE A and B in supported atomic scope
    COMMIT
~~~

### 17.1. Never retry only the failing statement

Keeping stale read values and replaying a standalone `UPDATE B` invalidates the balance check. Transaction retries must recompute the entire business decision from fresh snapshots/state.

### 17.2. Explicit abort vs. unknown commit

If the transaction API confirms an abort, you can retry. If `commit` timed out, it may already have committed; follow SDK-specific retry-commit/resolution semantics before re-running the business transaction.

### 17.3. Business rejection after retry

If attempt 1 aborts on conflict and attempt 2 reads A with only 50 remaining, the right result is `INSUFFICIENT_FUNDS`—do not keep retrying until it somehow passes.

### 17.4. Bounded retries

A hot key can cause continuous conflicts. After a bounded number of attempts or an expired deadline, return a meaningful conflict/unavailable error and fix the hotspot rather than looping forever.

### 17.5. Callbacks must have no external side effects

Never send emails, push notifications, or capture payments directly inside a callback the driver may invoke multiple times. Write an outbox/intent inside the atomic boundary if supported, then execute external effects idempotently.

## 18. Backoff, exponential delay, and jitter

If clients retry immediately, many clients hitting the same outage resend simultaneously, creating a **thundering herd**.

Baseline backoff:

\[
d_k = \min(d_{\max},d_{\text{base}}\cdot 2^{k-1})
\]

where \(k=1,2,\ldots\) is the wait index after failure. Example with `base=100 ms`, `cap=2,000 ms`:

| Retry delay k | Without jitter (ms) | Full jitter candidate range |
|---:|---:|---|
| 1 | 100 | [0, 100] ms |
| 2 | 200 | [0, 200] ms |
| 3 | 400 | [0, 400] ms |
| 4 | 800 | [0, 800] ms |
| 5 | 1,600 | [0, 1,600] ms |
| 6 | 2,000 | [0, 2,000] ms |

**Full jitter** chooses a random duration between 0 and the current cap, spreading retry attempts across clients.

### 18.1. Jitter alone does not eliminate overload

If offered load persistently exceeds capacity, spreading retries reduces synchronization without creating extra resources. You still need throttling, admission control, scaling, or partition fixes.

### 18.2. `Retry-After` takes priority

If the API returns a valid wait hint, honor it within deadline and policy bounds. Do not randomize down to a delay **shorter than the minimum** requested by the server.

### 18.3. Do not sleep past the deadline

~~~text
overallDeadlineRemaining = 500 ms
backoff = 1000 ms

=> stop; do not sleep 1000 ms.
~~~

### 18.4. Scope retry budgets to the end-to-end request

If both the gateway and database client retry, enforce an overall budget. Local `maxAttempts` per layer is insufficient when layers multiply attempts.

### 18.5. Never use one fixed delay across all clients

Thousands of clients all sleeping exactly 1 second and retrying together just creates another spike. Jitter breaks lockstep synchronization.

## 19. Deadlines, max attempts, retry budgets, and circuit breakers

Three helpful bounds:

1. **Max attempts:** maximum executions for a single intent.
2. **End-to-end deadline:** instant beyond which synchronous processing is no longer needed or allowed.
3. **Retry budget:** maximum ratio or rate of retries relative to traffic within a window to prevent amplification.

### 19.1. Ratio-based retry budgets

For example, allow **at most 10 extra retries per 100 first attempts** over a time window. During severe outages, the budget drains and clients fail fast or queue instead of generating thousands of extra requests.

10% is an illustration, not a universal rule.

### 19.2. Circuit breakers

~~~text
CLOSED:
    allow requests, monitor failures.

OPEN:
    reject/queue quickly, avoid hammering unhealthy dependency.

HALF_OPEN:
    allow limited probes, close or reopen based on outcome.
~~~

Circuit breakers do not replace idempotency. If a probe is a mutation, it still requires semantic safety; health/read probes are generally safer.

### 19.3. Bulkheads and concurrency limits

A whale tenant can trigger throttling that starves the entire retry pool. Cap concurrent operations per tenant/partition so one group cannot exhaust connections or threads for everyone else.

### 19.4. Deadline expires while outcome is unknown

Never hold HTTP connections open forever. Return `202 PENDING` or a clearly defined unconfirmed response with a stable `commandId` and status endpoint; the backend continues reconciliation via a durable workflow if required.

### 19.5. Cancellation does not prove rollback

The client cancels a task and gets `CancellationException`; the server may still have committed. For dispatched writes, retain reconciliation metadata whenever the outcome is uncertain.

## 20. Java: error taxonomy separating cause from outcome

An abstract model usable inside a Java 17+ adapter, independent of vendor database exception types:

~~~java
public enum FailureKind {
    TRANSIENT_TRANSPORT,
    TRANSIENT_TOPOLOGY,
    THROTTLED,
    TRANSACTION_ABORTED,
    INPUT_INVALID,
    AUTHENTICATION,
    AUTHORIZATION,
    BUSINESS_REJECTED,
    CONDITIONAL_CONFLICT,
    CONFIGURATION,
    UNKNOWN
}

public enum CommitKnowledge {
    DEFINITELY_NOT_COMMITTED,
    COMMITTED,
    UNKNOWN
}

public record ClassifiedFailure(
    FailureKind kind,
    CommitKnowledge commitKnowledge,
    String safeCode,
    Long retryAfterMillis
) {}

public enum RetryAction {
    RETRY_SAME_SAFE_REQUEST,
    RETRY_WHOLE_TRANSACTION,
    REFRESH_TOPOLOGY_THEN_RETRY,
    RESOLVE_COMMIT_OUTCOME,
    REFRESH_CREDENTIAL_THEN_REEVALUATE,
    STOP_FIX_INPUT_OR_PERMISSION,
    STOP_BUSINESS_REJECTION,
    STOP_ESCALATE
}

public record OperationDescriptor(
    String operationName,
    boolean safeToRepeat,
    boolean hasStableIdempotencyKey,
    boolean insideTransaction
) {}
~~~

### 20.1. Classifying by cause and commit knowledge

~~~java
public final class RetryClassifier {
    public RetryAction classify(
        OperationDescriptor op, ClassifiedFailure failure
    ) {
        if (failure.commitKnowledge() == CommitKnowledge.COMMITTED) {
            return RetryAction.RESOLVE_COMMIT_OUTCOME;
        }
        if (failure.commitKnowledge() == CommitKnowledge.UNKNOWN) {
            return RetryAction.RESOLVE_COMMIT_OUTCOME;
        }

        return switch (failure.kind()) {
            case INPUT_INVALID, AUTHORIZATION ->
                RetryAction.STOP_FIX_INPUT_OR_PERMISSION;

            case AUTHENTICATION ->
                RetryAction.REFRESH_CREDENTIAL_THEN_REEVALUATE;

            case BUSINESS_REJECTED ->
                RetryAction.STOP_BUSINESS_REJECTION;

            case CONDITIONAL_CONFLICT ->
                RetryAction.STOP_BUSINESS_REJECTION;

            case CONFIGURATION, UNKNOWN ->
                RetryAction.STOP_ESCALATE;

            case TRANSACTION_ABORTED ->
                op.insideTransaction()
                    ? RetryAction.RETRY_WHOLE_TRANSACTION
                    : RetryAction.STOP_ESCALATE;

            case TRANSIENT_TOPOLOGY ->
                repeatable(op)
                    ? RetryAction.REFRESH_TOPOLOGY_THEN_RETRY
                    : RetryAction.STOP_ESCALATE;

            case TRANSIENT_TRANSPORT, THROTTLED ->
                repeatable(op)
                    ? RetryAction.RETRY_SAME_SAFE_REQUEST
                    : RetryAction.STOP_ESCALATE;
        };
    }

    private static boolean repeatable(OperationDescriptor op) {
        return op.safeToRepeat() || op.hasStableIdempotencyKey();
    }
}
~~~

**Example limitations:** assign `commitKnowledge=DEFINITELY_NOT_COMMITTED` only when the adapter holds genuine proof/contract guarantees. Likewise, `hasStableIdempotencyKey=true` suffices only when **the server enforces the key atomically with the mutation**. If the client creates an ID that the server never deduplicates, the operation is not safe.

### 20.2. Conditional conflicts carry multiple meanings

The code above stops by default. With optimistic concurrency, a service may switch to `RETRY_WHOLE_TRANSACTION` only after actually **re-reading state, checking invariants, and confirming a retry makes sense**. Never auto-retry every `412`/`409`.

### 20.3. Authentication classification does not auto-replay writes

`REFRESH_CREDENTIAL_THEN_REEVALUATE` means refresh valid credentials and then **re-evaluate retry safety and commit outcome**. It does not mean immediately resending mutations.

### 20.4. Adapters must rely on structured errors

Map MongoDB labels, DynamoDB exception types/reasons, Cosmos status/substatus codes, gRPC statuses, and HTTP application error codes into the taxonomy. Keep diagnostic IDs, while avoiding logging secrets or raw payloads.

## 21. Java: bounded retry runner for operations known safe to retry

This snippet illustrates **scoped retrying** for commands already guaranteed `safeToRepeat`. Do not use it directly for unknown transaction commits or non-idempotent side effects.

~~~java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class BoundedRetry {
    @FunctionalInterface
    public interface Attempt<T> {
        T run() throws Exception;
    }

    @FunctionalInterface
    public interface RetryableError {
        boolean test(Exception error);
    }

    public static <T> T execute(
        Attempt<T> attempt,
        RetryableError isSafeRetry,
        int maxAttempts,
        Duration totalTimeout,
        Duration baseDelay,
        Duration maxDelay
    ) throws Exception {
        if (maxAttempts < 1 || totalTimeout.isNegative()
                || baseDelay.isNegative() || maxDelay.isNegative()) {
            throw new IllegalArgumentException("invalid retry policy");
        }

        long deadline = System.nanoTime() + totalTimeout.toNanos();

        for (int count = 1; ; count++) {
            try {
                return attempt.run();
            } catch (Exception error) {
                if (count >= maxAttempts || !isSafeRetry.test(error)) {
                    throw error;
                }

                long remaining = deadline - System.nanoTime();
                if (remaining <= 0) {
                    throw error;
                }

                int shift = Math.min(count - 1, 30);
                long exponential = saturatingMultiply(
                    baseDelay.toNanos(), 1L << shift
                );
                long cap = Math.min(exponential, maxDelay.toNanos());
                long delay = cap <= 0 ? 0
                    : ThreadLocalRandom.current().nextLong(cap + 1);
                if (delay >= remaining) {
                    throw error;
                }

                long ms = delay / 1_000_000L;
                int ns = (int) (delay % 1_000_000L);
                try {
                    Thread.sleep(ms, ns);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw interrupted;
                }
            }
        }
    }

    private static long saturatingMultiply(long a, long b) {
        if (a > 0 && b > Long.MAX_VALUE / a) {
            return Long.MAX_VALUE;
        }
        return a * b;
    }
}
~~~

This is **sample code** for a synchronous runner; production code needs request-context cancellation, clock/deadline validation, server retry hints, async schedulers, telemetry, system-wide retry budgets, and SDK-specific exception handling. Very large `Duration` values can overflow nanosecond conversion; validate inputs if arbitrary durations are allowed. Never run this as a universal retry policy without a proper classifier.

### 21.1. Bound the first attempt as well

The runner above checks the deadline **after an attempt fails**; it does not interrupt a hung `attempt.run()`. Production code must set per-attempt RPC timeouts and propagate end-to-end deadlines into the SDK so no single attempt exceeds the overall budget.

### 21.2. Full jitter with a cap

`ThreadLocalRandom.nextLong(cap + 1)` must avoid overflow if `cap` could equal `Long.MAX_VALUE`. Normal time configurations keep caps low; production implementations should handle large bounds safely.

### 21.3. Do not log every attempt at ERROR level

Retrying 5 times and succeeding should not fire 4 critical alerts. Emit attempts/latency metrics and log with sampling/correlation IDs; reserve `ERROR` for **final outcomes** or genuine incidents.

### 21.4. Separate local retries from long-running workflows

If waiting 2 hours for quota or cluster recovery is needed, do not sleep on an HTTP thread. Use durable queues/jobs with state, deadlines, idempotency, and dead-letter handling.

## 22. Java: resolving unknown outcomes instead of blind retries

A safer abstraction for mutations:

~~~java
public record ReservationCommand(
    String commandId,
    String tenantId,
    String sku,
    int quantity
) {}

public sealed interface ReservationOutcome
    permits ReservationOutcome.Committed,
            ReservationOutcome.Rejected,
            ReservationOutcome.Pending {

    record Committed(String reservationId)
        implements ReservationOutcome {}
    record Rejected(String reason)
        implements ReservationOutcome {}
    record Pending(String commandId)
        implements ReservationOutcome {}
}

public interface ReservationAuthority {
    ReservationOutcome reserve(ReservationCommand command);
    ReservationOutcome resolveByCommandId(
        String tenantId, String commandId
    );
}
~~~

A service:

~~~java
public final class ReservationService {
    private final ReservationAuthority authority;

    public ReservationService(ReservationAuthority authority) {
        this.authority = authority;
    }

    public ReservationOutcome execute(ReservationCommand command) {
        if (command.quantity() <= 0) {
            return new ReservationOutcome.Rejected("INVALID_QUANTITY");
        }

        ReservationOutcome outcome = authority.reserve(command);
        if (outcome instanceof ReservationOutcome.Pending) {
            return authority.resolveByCommandId(
                command.tenantId(), command.commandId()
            );
        }
        return outcome;
    }
}
~~~

Here `reserve()` can return `Pending` on transport ambiguity or lost cluster quorum. `resolveByCommandId()` may still return `Pending`; the application must persist state and reconcile asynchronously if the HTTP request hits its deadline.

### 22.1. The hard part lives in the implementation

`ReservationAuthority` must guarantee `commandId` and the mutation share an atomic boundary or equivalent protocol, tenant permissions are enforced, authoritative reads truly have adequate consistency, and outcomes are durable under the failure model.

### 22.2. Never mix tenant IDs

Idempotency keys can collide across two tenants. Scope the registry by `(tenantId, commandId)` or controlled global identifiers; never let tenant A's command return tenant B's outcome.

### 22.3. Payload mismatches

If two attempts share a key yet differ in `sku` or `quantity`, the authoritative store must reject or report a mismatch. Never silently return an unrelated receipt.

## 23. Case study: ordering during leader failover

Suppose an ordering system has `Orders`, `Inventory`, and `Outbox`. The client sends `ConfirmOrder(C-9001)` while leadership is changing.

### 23.1. Timeline

~~~text
t0 Client sends C-9001 to leader A.
t1 A writes transaction intent.
t2 A replicates/commits transaction per API contract.
t3 A crashes before client receives ACK.
t4 B becomes leader.
t5 Client receives timeout.
~~~

If `C-9001` already committed at `t2`, the client must get back **the prior result**, rather than issuing a new `ConfirmOrder` command creating `C-9002`.

### 23.2. Classification

| Observation | Error class | Handling |
|---|---|---|
| A actively rejects `NOT_LEADER` before accept | Transient topology | Refresh route, retry safely |
| Commit transaction aborts on write conflict | Known abort | Retry whole transaction |
| `INVALID_ORDER_STATUS` | Business rejection | Do not retry |
| Client times out at commit | Unknown outcome | Resolve `C-9001` |
| Authz tenant denied | Permission | Do not retry / fix valid permissions |

### 23.3. Outbox

Write Order and Outbox inside the same supported transaction when event intent guarantees are needed. Publishers may emit duplicate events after lost broker ACKs; consumers must deduplicate by `eventId`/version.

### 23.4. Never call payment directly inside transaction retries

If a transaction callback retries, external payments could be captured twice. Payment workflows need stable `paymentId`s, gateway idempotency, and reconciliation.

### 23.5. What can be reported immediately?

If the outcome cannot be verified before the deadline:

~~~json
{
  "commandId": "C-9001",
  "status": "PENDING",
  "message": "Your request is being verified; completion is not confirmed yet"
}
~~~

Never return `CONFIRMED` based on a guess, and never report `FAILED` when it may have committed.

## 24. Case study: saving a profile with an expired token

Client sends `PATCH /profile`:

~~~json
{
  "displayName": "An",
  "expectedVersion": 7
}
~~~

Three distinct failures can look identical in UX ("unable to save"):

1. `401`: expired token.
2. `403`: account lacks permission to edit profiles in this tenant.
3. `412`: version 7 is stale because another device updated the profile to v8.

### 24.1. Handling 401

The client can refresh the token per policy, then verify the operation is retry-safe before resending. If the API guarantees the prior request was rejected before mutation, risk is low; if there was a network timeout instead, still handle the unknown outcome.

### 24.2. Handling 403

Do not swap tenants/accounts or keep retrying. Show a permission error and guide proper access requests.

### 24.3. Handling 412

Read profile v8, merge, warn the user, or ask for confirmation. Never strip `If-Match` just to force the write through by overwriting.

### 24.4. Handling timeouts

If the server may have updated to v8, retrying `PATCH` with `expectedVersion=7` can return 412 even though the first request succeeded. Identify `commandId` or compare state/payload per rules rather than telling the user the first save failed.

## 25. Case study: batch data import

A tenant uploads 100,000 records, split into 200 batches. In batch 17, only some items succeed; the API may return a partial failure.

### 25.1. Do not unconditionally retry the whole batch

If each record gets a newly generated ID on retry, already-succeeded items will duplicate. Use stable per-record IDs or per-item idempotency keys.

### 25.2. Per-item results

~~~json
{
  "batchId": "import-42-b17",
  "results": [
    {"itemId": "r1", "status": "COMMITTED"},
    {"itemId": "r2", "status": "THROTTLED"},
    {"itemId": "r3", "status": "INVALID_FIELD"},
    {"itemId": "r4", "status": "UNKNOWN"}
  ]
}
~~~

Actions:

- r1: do not write again.
- r2: retry after backoff if budget remains.
- r3: send to data error report.
- r4: reconcile by `itemId`/`commandId`.

### 25.3. Batch-level ACKs are not enough

Some batch APIs are all-or-nothing; others allow partial success. Never infer from a name like `BatchWrite` that every item commits or rolls back together.

### 25.4. Checkpointing

Persist durable checkpoints for `importId`, per-item outcomes, retries, and final counts. A restarting worker must resume without duplicating already-committed records.

## 26. Distinguishing 429 from contention and business limits

A service returns three kinds of "overload":

~~~text
429 DATABASE_THROTTLED
409 TRANSACTION_WRITE_CONFLICT
409 TENANT_PLAN_LIMIT
~~~

They require different remediations:

| Error | Cause | Policy |
|---|---|---|
| Database throttled | Temporary resource exhaustion | Backoff, rate shaping, capacity |
| Write conflict | Two attempts contended on same state | Retry whole UoW with re-read or reduce contention |
| Plan limit | Tenant policy forbids more | User/admin adjusts plan/usage |

### 26.1. Hot keys are not a shortage of retries

If every transaction mutates the same quota document and conflicts are high, adding attempts wastes work. Consider per-key queues/actors, batching, partitioned quotas, or redesigning invariant ownership.

### 26.2. Per-tenant quotas and fairness

Do not let one tenant trigger a retry storm impacting the whole cluster. Use per-tenant/per-tier rate limits and budgets while preserving authorization and tenant isolation.

### 26.3. Retries can break fairness

The most aggressive retrying client can hog capacity while well-behaved clients starve. Admission control and backpressure should enforce fairness rather than rewarding "whoever retries fastest wins."

## 27. Configuration errors to fix instead of retrying

Examples:

- Wrong partition key chosen, causing requests to target nonexistent keys.
- Table/collection/index not created yet.
- Permanently wrong cluster URI or DNS endpoint.
- Revoked credentials, roles, or KMS keys.
- Misconfigured TLS certificate trust.
- Transactions called against an unsupported topology or API.
- Document size or batch limits repeatedly exceeded.
- Compaction/storage out of disk space needing intervention.
- Incompatible schema migration relative to clients.

### 27.1. Errors that "clear after config fixes" still should not retry forever

Once an admin fixes IAM, requests can succeed. While unfixed, endless retries burn resources. Handlers should stop/escalate, while a workflow may retry **after a recovery signal or configuration change**.

### 27.2. Prolonged `503`s can indicate a platform incident

Initially a 503 may be transient. After repeated failures or SLO breaches, trip the circuit breaker and alert. Never use 503 to justify infinite retries.

### 27.3. Dead-letter queues are not permanent dumping grounds

For unprocessable messages, DLQs isolate and support triage. Assign owners, retention, idempotent replay tooling, and classification workflows—never dump all 4xx errors into a queue and forget them.

## 28. HTTP APIs should return machine-readable error codes

Example:

~~~json
{
  "error": {
    "code": "ORDER_VERSION_CONFLICT",
    "category": "PRECONDITION",
    "message": "The order has changed; please reload",
    "requestId": "req-8831",
    "commandId": "C-9001"
  }
}
~~~

### 28.1. Separate machine codes from user messages

`ORDER_VERSION_CONFLICT` stays stable for client logic; the message can be localized to Vietnamese/English and evolve. Never parse `message.contains("conflict")`.

### 28.2. Retry hints are contracts

You can include `retryAfter`, `retryable`, and `outcomeKnown`, yet never set `retryable=true` on every network error simply because the server hasn't classified it. Applications must still verify semantic safety.

### 28.3. Do not leak authorization details

For resources owned by another tenant, do not return "This order belongs to tenant B" to an unauthorized caller. Still log `requestId` and audit records internally for operations.

### 28.4. Never return SUCCESS when only queuing an intent

If downstream NoSQL loses quorum, an API may accept the command into a durable queue and return `202 PENDING` per contract. That is not `201 RESERVATION_CONFIRMED`.

## 29. Observability for retries

| Metric / trace field | Helps answer |
|---|---|
| Attempts per business request | Is retry amplification rising? |
| Retry success rate | Are retries actually helping? |
| Final failures by category | Input, permission, throttling, or transient? |
| Unknown commit backlog | How many commands need reconciliation? |
| p95/p99 end-to-end latency | How much do retries slow users down? |
| Retry sleep time | Total backoff consuming deadlines |
| Per-operation retry rate | How do GETs and mutations differ? |
| Per-tenant retry rate | Noisy neighbor / quota issues |
| Leader/topology changes | Where are failover retries concentrated? |
| Transaction abort/conflict rate | Hot keys or isolation contention |
| Throttled request rate | Capacity or workload bursts |
| Idempotency dedup hits/mismatches | Repeat retries and improper key reuse |
| Deadline exceeded count | Are SLO budgets being breached? |
| Circuit breaker state | Is the dependency being protected? |
| DLQ/reconciliation lag | Unfinished workflows |

### 29.1. Per-attempt metrics differ from per-business-command metrics

One business request may generate 4 DB attempts. Measuring only RPC success rate can look healthy while p99 and load suffer. Track final outcomes per **`commandId`** as well.

### 29.2. Trace IDs and command IDs

`requestId` may change across retries, whereas `commandId` stays constant for one intent. Trace correlation must preserve parent–child links to investigate lost ACKs and deduplication.

### 29.3. Never log secrets or unnecessary PII

Never put access tokens, payment credentials, customer data, or sensitive payloads into error logs just to classify retries. Use hashed identifiers and sanitized metadata.

### 29.4. Alert on final outcomes, not raw exception counts alone

A transient error rescued by a retry differs vastly from 10% of commands ending `UNKNOWN`. Alert on final error rates, reconciliation backlogs, retry-budget exhaustion, and invariant violations.

## 30. Fault injection and policy testing

Test controllable scenarios:

| Test | Signal | Expectation |
|---|---|---|
| Malformed input | 400/validation | Zero retries; report offending field |
| Expired token | 401 | Bounded valid refresh, re-evaluate safety |
| Permission denied | 403 | No retries / never switch tenants to bypass |
| Business quota exhausted | Domain rejection | No automatic retries |
| Temporary 429 | Retry-After | Backoff without exceeding deadline |
| Known transaction abort | Retryable conflict label | Re-run whole UoW with fresh read |
| Commit response lost | Timeout after server commit | `UNKNOWN` -> resolve `commandId`, no double mutation |
| Leader election | Stale topology | Refresh route and retry safely |
| Prolonged quorum loss | Repeated 503s | Stop per budget, open circuit, return unavailable/pending |
| Partial batch success | Per-item results | Retry only eligible items |
| Dedup key with mismatched payload | Idempotency mismatch | Reject, do not write |
| SDK retry + app retry | Nested retries | Stay within global retry budget |

### 30.1. Test lost ACKs, not just lost requests

Let the request reach the DB, let commit succeed, and drop the response. This catches double-apply bugs that mocking `throw TimeoutException` **before executing the write** will never expose.

### 30.2. Test responses arriving after the deadline

Client stops waiting, yet the server commits a few milliseconds later. The application must reconcile rather than letting background retries duplicate mutations because a 504 was returned.

### 30.3. Test transaction callback retries

Force a write conflict after reading so the SDK runs the callback multiple times. Verify the outbox holds only valid intents and emails/payments are never called directly on each attempt.

### 30.4. Test authorization boundaries

Try calling tenant B with tenant A's token, missing roles, and expired tokens. Verify nothing swaps credentials or routes around owners to bypass permission denials.

### 30.5. Test sustained quota overload

Simulate 429s for several minutes to confirm retry budgets/circuit breakers hold and p99 does not climb unboundedly. If `Retry-After` exceeds the deadline, callers must stop synchronous waiting.

### 30.6. Never fault-inject production casually

Killing leaders, blocking networks, filling disks, or altering permissions on real data requires approvals, guardrails, and recovery plans. Use isolated test environments with test data for destructive tests.

## 31. JUnit: testing the classifier across failure types

Example tests on `RetryClassifier` from Section 20:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class RetryClassifierTest {
    private final RetryClassifier classifier = new RetryClassifier();

    private final OperationDescriptor safeRead =
        new OperationDescriptor("get-order", true, false, false);

    private final OperationDescriptor idempotentWrite =
        new OperationDescriptor("reserve", false, true, false);

    @Test
    void validationFailureDoesNotRetry() {
        var failure = new ClassifiedFailure(
            FailureKind.INPUT_INVALID,
            CommitKnowledge.DEFINITELY_NOT_COMMITTED,
            "INVALID_QTY",
            null
        );
        assertEquals(
            RetryAction.STOP_FIX_INPUT_OR_PERMISSION,
            classifier.classify(safeRead, failure)
        );
    }

    @Test
    void permissionFailureDoesNotRetry() {
        var failure = new ClassifiedFailure(
            FailureKind.AUTHORIZATION,
            CommitKnowledge.DEFINITELY_NOT_COMMITTED,
            "DENIED_TENANT",
            null
        );
        assertEquals(
            RetryAction.STOP_FIX_INPUT_OR_PERMISSION,
            classifier.classify(idempotentWrite, failure)
        );
    }

    @Test
    void throttleCanRetryAnIdempotentWrite() {
        var failure = new ClassifiedFailure(
            FailureKind.THROTTLED,
            CommitKnowledge.DEFINITELY_NOT_COMMITTED,
            "RATE_LIMIT",
            1000L
        );
        assertEquals(
            RetryAction.RETRY_SAME_SAFE_REQUEST,
            classifier.classify(idempotentWrite, failure)
        );
    }

    @Test
    void unknownWriteOutcomeRequiresResolution() {
        var failure = new ClassifiedFailure(
            FailureKind.TRANSIENT_TRANSPORT,
            CommitKnowledge.UNKNOWN,
            "TIMEOUT",
            null
        );
        assertEquals(
            RetryAction.RESOLVE_COMMIT_OUTCOME,
            classifier.classify(idempotentWrite, failure)
        );
    }

    @Test
    void knownTransactionAbortRetriesWholeUnit() {
        var failure = new ClassifiedFailure(
            FailureKind.TRANSACTION_ABORTED,
            CommitKnowledge.DEFINITELY_NOT_COMMITTED,
            "WRITE_CONFLICT",
            null
        );
        var tx = new OperationDescriptor(
            "transfer", false, true, true
        );
        assertEquals(
            RetryAction.RETRY_WHOLE_TRANSACTION,
            classifier.classify(tx, failure)
        );
    }
}
~~~

This is a **unit-test skeleton**, not a replacement for integration tests with real SDKs. The adapter mapping vendor exceptions to `ClassifiedFailure` must be tested separately; if it mislabels `UNKNOWN` as `DEFINITELY_NOT_COMMITTED`, the classifier will make dangerous decisions even though all unit tests pass.

### 31.1. Test dedup under concurrency

Two clients send the same `(tenantId, commandId)` concurrently. Expect the authoritative source to execute the mutation at most once, while the second client gets a matching outcome or a pending status.

### 31.2. Test credential refresh

Force a 401, refresh the token successfully, and then resend **a safe request**. For a mutation with an unknown outcome, the classifier must still resolve before replaying.

### 31.3. Test idempotency TTL

Retry the same `commandId` after the dedup record's TTL expires. Define business expectations explicitly: reject overly old commands, retain history longer, or reconstruct from an authoritative ledger—never silently re-apply the mutation.

## 32. Process for building a NoSQL endpoint retry policy

1. **Write down the business intent.** `ReserveStock`, `CreateOrder`, `SetProfile`, or `GetCatalog` all have distinct semantics.
2. **Identify the source of truth** and transaction/partition scope.
3. **List all side effects.** Database, event outbox, payments, emails, cache invalidations.
4. **Define observable commit states.** Known commit, known reject/abort, or unknown.
5. **Define a stable `commandId`** for repeatable mutations.
6. **Protect deduplication atomically** with the mutation or via a reconcilable workflow.
7. **Map structured vendor errors** into the taxonomy; never parse string messages.
8. **Mark input/auth/business errors** terminal for that request.
9. **Separate transaction aborts** from unknown commits.
10. **Choose retry scope:** single read RPC, whole transaction, route refresh, or durable workflow.
11. **Set deadlines, `maxAttempts`, and retry budgets.**
12. **Apply backoff with jitter**, honoring `Retry-After`.
13. **Control nested retries** across SDK, repository, service, and gateway.
14. **Apply circuit breakers and admission control** for sustained failures.
15. **Return honest outcomes:** committed, rejected, pending, or unavailable.
16. **Add reconciliation** for `UNKNOWN` commands past deadlines.
17. **Track metrics** by `commandId`, operation, tenant, category, and final outcome.
18. **Fault-inject** post-commit timeouts, leader failovers, conflicts, throttling, auth denials, and partial batches.

### 32.1. Sample policy

~~~yaml
operation: reserve-inventory
sourceOfTruth: InventoryAuthority
intentKey: "(tenantId, commandId)"
mutation: "conditional decrement and record command outcome"

retry:
  transient:
    maxAttempts: 4
    baseBackoffMs: 100
    maxBackoffMs: 2000
    jitter: full
  deadline: "end-to-end request budget"
  throttle: "respect service retry hint"
  transactionAbort: "retry whole unit after fresh read"
  unknownCommit: "resolve by commandId; else PENDING"
  inputInvalid: "do not retry"
  permissionDenied: "do not retry"
  businessRejected: "do not retry"

idempotency:
  stableCommandIdRequired: true
  sameKeyDifferentPayload: "reject"
  retentionWindow: "<based on real request retry horizon>"

operational:
  circuitBreaker: "per dependency or partition"
  retryBudget: "<global budget>"
  metrics: "attempts, final outcomes, unknown backlog"
  testEvidence: "<integration fault-injection run>"
~~~

Numeric parameters are illustrative only. Real retry windows and transaction semantics must align with SLOs, SDKs, and data contracts.

## 33. Common misconceptions

### "Timeout means the server didn't write"

False. The server may have committed before the response was lost.

### "On any HTTP 500/503, retry every POST"

No. A POST can trigger non-idempotent side effects or leave an unknown outcome.

### "Never retry any 4xx error"

Too coarse. 401 may require a policy-compliant token refresh; 409 may be a transaction conflict or duplicate command; 429 often permits backoff retries.

### "For 429, just retry faster"

The opposite. Reduce load, apply backoff, read retry hints, and fix hotspots/capacity if sustained.

### "409 Conflict means the database is broken"

No. It can be the expected result of optimistic concurrency or business uniqueness rules.

### "On 412, drop the ETag and write again"

Dangerous: breaks optimistic concurrency and overwrites other writers.

### "Not seeing the record in the search index means the write failed"

No. Search/projections can update asynchronously.

### "Expired token? Keep retrying with the same token"

No. Perform a valid refresh and re-evaluate permissions/semantic safety.

### "403 will clear if we send it enough times"

No. Missing permissions require legitimate access changes, not brute force.

### "Use a fresh UUID on every retry to be safe"

Wrong. That destroys deduplication for the same intent.

### "Putting an idempotency key in the request is enough"

No. The server must enforce the key/payload and mutation inside an atomic boundary or equivalent protocol.

### "Dedup records can use any short TTL"

No. Retries arriving past retention can trigger a second side effect.

### "Since transactions auto-retry, the callback runs only once"

False. Some SDKs re-execute the callback across multiple attempts.

### "Just retry the old UPDATE on a transaction conflict"

No. Re-read and revalidate the entire unit when isolation requires it.

### "Retry count 3 per layer means at most 3 calls"

No. Multiple layers can multiply attempts.

### "Exponential backoff cures all overload"

No. Sustained overload beyond capacity requires rate shaping, scaling, or redesign.

### "Retrying GET reads can never cause trouble"

GETs can impose heavy load, lock/read pressure, or unintended side effects if poorly designed; deadlines and backpressure still apply.

### "Cancelling an HTTP request rolls back the database"

Not by default. The server may keep running and commit.

### "Anything the SDK marks retryable is safe for every business action"

No. The SDK does not necessarily understand external payments, quotas, or command semantics.

### "A high retry success rate means the system is stable"

No. High retry rates can mask tail latency, hot partitions, and retry amplification.

### "Every permission/config error is a user data error"

No. It may be IAM/KMS/server misconfiguration requiring ops intervention; do not show messages blaming the user.

### "With consensus, retrying an increment cannot double-apply"

No. Consensus will happily commit two separate requests if the application sends two different command IDs.

## 34. Practice exercises

### Exercise 1 — Classify into the three groups

Given errors: malformed JSON, leader election, permission denied, transaction aborted, commit timeout, business quota exceeded, 429 throttling, `ALREADY_EXISTS`. Classify into retryable, fix-condition, and unknown-outcome; note cases requiring operation semantics.

### Exercise 2 — Lost ACK after commit

A `DECR Stock by 2` command committed, yet the client timed out. Design a stable `reservationId`, dedup store, and authoritative lookup so it never deducts twice.

### Exercise 3 — 401 and 403

Distinguish an expired token, a valid token missing a role, and a request accessing another tenant. When may you refresh a token, and when must you stop?

### Exercise 4 — Different 409s

One API returns 409 for duplicate username, another for an OCC conflict, and a third for a duplicate `commandId` with a different payload. Write a separate policy for each.

### Exercise 5 — 412 ETag

Client reads Profile ETag v7; another writer updates to v8. Client updates with `If-Match: v7` and gets 412. Design a merge UX or re-read + validate flow; why is dropping `If-Match` unacceptable?

### Exercise 6 — Read-after-write 404

An Order committed on the primary, yet the search index returns 404. Design how to distinguish read-model lag from data loss, bound search retries, and pick a reconciliation source.

### Exercise 7 — 429 throttling

One tenant sends 5,000 writes/s exceeding quota. Propose backoff/jitter, `Retry-After`, admission control, per-tenant budgets, and handling workloads persistently exceeding capacity.

### Exercise 8 — gRPC `DEADLINE_EXCEEDED`

Service `ReserveSeat` receives `DEADLINE_EXCEEDED`. Why must it not be treated as a rollback? Design `GetCommandStatus(commandId)` and a `PENDING` state.

### Exercise 9 — MongoDB labels

Distinguish a transaction abort with a transient label from an unknown commit result. Describe retrying the whole transaction, retrying commit per SDK, and why payments must not be charged in the callback.

### Exercise 10 — DynamoDB conditional failure

A conditional stock decrement returns `ConditionalCheckFailed`. Is this a signal to retry immediately? If stock later increases, how should the business trigger a new request?

### Exercise 11 — Cosmos DB 429 and 412

Compare an RU throttling response with an ETag mismatch. Write two remediation paths and explain why both must not share the same while-loop.

### Exercise 12 — Cassandra write timeout

The coordinator returns a write timeout after sending mutations to some replicas. Analyze the risk of retrying a counter increment and how to design an intent with `commandId`/ledger.

### Exercise 13 — Redis `INCR`

The client calls `INCR` and loses connection after the server processes it. Explain why retrying the same command can increment twice, and propose Lua/atomic state with a dedup key within supported scope.

### Exercise 14 — Multi-layer retries

Caller, API gateway, service, and SDK each retry up to 3 attempts. Compute worst-case amplification under nested loops and propose an owner for the end-to-end budget.

### Exercise 15 — Full jitter

With `base=100 ms`, `cap=1,600 ms`, write the delay ranges for retries 1 through 6. If 250 ms remain on the request deadline, decide whether to sleep 400 ms.

### Exercise 16 — Transfer transaction

A money-transfer transaction hits a confirmed serialization conflict abort. Write pseudocode to retry the whole UoW, re-read balances, re-check conditions, and bound attempts.

### Exercise 17 — Idempotency retention

Command dedup TTL=1 hour, yet mobile clients can retry after 24 hours. Analyze how duplicates occur and select a retention or old-command rejection strategy.

### Exercise 18 — Partial batch

An import batch returns 3 committed, 2 throttled, 1 validation error, and 1 unknown. Design per-item checkpoints, retry decisions, and reconciliation.

### Exercise 19 — Circuit breaker

The database lacks quorum for 10 minutes. Explain why 100 ms–2 s backoff is still insufficient and how circuit breakers plus `PENDING` states protect the service.

### Exercise 20 — Error-mapping adapter

Design a Java adapter converting HTTP/gRPC/vendor exceptions into `FailureKind`, `CommitKnowledge`, and `RetryAction`. List structured fields to retain in tracing without leaking secrets.

### Exercise 21 — Retry callback side effects

The SDK automatically retries a transaction callback three times. If the callback sends email and calls a payment gateway before commit, what can happen? Refactor to outbox/idempotent consumers.

### Exercise 22 — Fault injection

Write a test dropping the response **after** database commit rather than before sending the request. Assert the mutation occurs only once even as the client resolves/retries; capture `commandId`, attempts, and committed status.

### Exercise 23 — Auth + network ambiguity

A client sends a write with a valid token and loses connection. Later the token expires, and a retry gets 401. Distinguish **credential refresh** from **resolving the first write's outcome**, and design a safe ordering.

### Exercise 24 — Reviewing a flawed policy

A document proposes: "retry all 5xx, 409, 429, and timeouts up to 100 times; drop ETag on conflict; refresh token on 403; use a fresh ID per attempt." List the risks to security, data correctness, double writes, overload, and end-to-end deadlines.

---

**Conclusion:** In distributed NoSQL systems, **no simple set of error codes guarantees retrying is right**. You must separate retryable transient failures, failures needing **input/permission/business-precondition fixes**, and **unknown commit outcomes** when responses are lost. Classification must combine **structured errors, operation semantics, transaction scope, idempotency, and deadlines**. For known transaction aborts, retry the whole read–validate–write unit when supported by the API; for validation/permission denials, stop and fix the condition; for post-mutation timeouts, look up `commandId` at an authoritative source instead of duplicating writes. Backoff, jitter, retry budgets, and circuit breakers protect infrastructure, yet **only properly scoped idempotency and reconciliation protect business correctness under retries**.
