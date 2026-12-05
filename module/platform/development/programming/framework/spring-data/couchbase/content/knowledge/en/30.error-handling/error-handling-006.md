# Distinguishing Retryable Errors from Errors Requiring Input or Configuration Changes

## 1. Problem: An Error Does Not Automatically Mean Retry

In the **SPRING_DATA_COUCHBASE** module, the Couchbase access layer is built with Spring Data document mapping, repositories, `CouchbaseTemplate`, SQL++ queries, bucket/scope/collection design, indexes, TTL, CAS, transactions, and reactive APIs.

A failing operation may stem from a transient network blip, or from an invalid JSON path, missing document key, stale CAS, missing index, or insufficient RBAC. Slapping `retry(3)` onto every case typically amplifies load, delays responses, and for mutations **risks writing data twice**.

Representative cases:

- `get` with temporarily unavailable endpoint: may recover and is read-only.
- `DocumentNotFoundException`: may be a domain 404, not a transient incident.
- `PathMismatchException`: the server cannot turn a JSON string into an object merely by waiting.
- `CasMismatchException`: must **re-read data and re-evaluate business rules**, not resend the stale payload.
- `AmbiguousTimeoutException` after `increment`/`arrayAppend`: the server may have committed; blind retries double-apply effects.
- `IndexNotFoundException`: an index mid-creation may justify bounded waiting, whereas a misspelled index name requires fixing the deployment.
- `AuthenticationFailureException`: password/RBAC/TLS must be fixed, not looped over.

**Principle:** Retry decisions depend on **cause, request lifecycle stage, idempotency, business state, and deadlines**. "Transient error" does not automatically equal "safe to repeat this operation".

### Learning objectives

After this lesson, you will be able to:

1. Distinguish transient errors, input/schema errors, configuration/operational errors, CAS conflicts, and unknown write outcomes.
2. Understand SDK `RetryStrategy`/`RetryReason` and why stacking unbounded retries is harmful.
3. Distinguish `AmbiguousTimeoutException`, `UnambiguousTimeoutException`, and `RequestCanceledException`.
4. Assess idempotency for KV reads, SQL++ SELECT, `upsert`, `insert`, `increment`, `arrayAppend`, and transactions.
5. Design policies with max attempts, end-to-end deadlines, backoff, jitter, circuit breakers, and observability.
6. Handle CAS/`@Version` and Sub-document errors properly in Spring Data.
7. Write blocking and reactive Java with exception filtering and failure-mode tests.
8. Decide when to fix RBAC, indexes, buckets/scopes/collections, converters, or durability/topology instead of retrying.

## 2. Running Sample Document

Suppose bucket `shop`, scope `sales`, collection `orders` holds key `order::1001`:

```json
{
  "_class": "order-document",
  "schema_version": 2,
  "state": "READY",
  "stock_reserved": true,
  "shipping": {
    "tracking_code": null
  },
  "stats": {
    "status_changes": 4
  },
  "last_operation_id": "",
  "history": [
    {"event_id": "evt::1001::ready", "state": "READY"}
  ]
}
```

Three use cases:

- `loadOrder(id)` reads by key with no server side effects.
- `markShipped(id, trackingCode, operationId)` reads status/CAS and updates state, tracking, counter, and history in a single `mutateIn`.
- `findOrdersByState("READY")` uses a SQL++ query and GSI.

The exact same network timeout carries different consequences: repeating a GET is usually safe; resending a mutation with increment/append can increment the counter or append an event twice; SQL++ SELECT requires checking Query Service/indexes and `readonly`.

## 3. Five Recovery Action Categories

| Group | When used | Example |
| --- | --- | --- |
| **RETRY_SAFE** | Cause can recover; repeating is safe; deadline remains | KV GET hits brief endpoint loss. |
| **RELOAD_AND_REVALIDATE** | Snapshot used for decision became stale | CAS mismatch on state transition. |
| **RECONCILE_BEFORE_RETRY** | Uncertain whether mutation committed | Ambiguous write timeout, durability ambiguity. |
| **CORRECT_INPUT_OR_DATA** | Invalid path/value/JSON schema/query | PathMismatch, Query parsing, encoding failure. |
| **CORRECT_CONFIGURATION** | Wrong bucket/scope/index/RBAC/topology/durability | Missing index, auth failure, unreachable replicas. |

Add **STOP_AND_ESCALATE** when evidence is insufficient for safe retries. Never force every exception into a "retryable" branch.

```mermaid
flowchart TD
    A["Operation failed"] --> B{"Could write outcome be ambiguous?"}
    B -->|"Yes"| C["Reconcile by operation ID"]
    B -->|"No"| D{"Input/schema/config invalid?"}
    D -->|"Yes"| E["Fix root cause; never retry same payload"]
    D -->|"No"| F{"CAS/business conflict?"}
    F -->|"Yes"| G["Reload + re-check domain rules"]
    F -->|"No"| H{"Transient, safe, and within budget?"}
    H -->|"Yes"| I["Bounded retry + backoff/jitter"]
    H -->|"No"| J["Stop and return classified error"]
```

### 3.1. Transient differs from retryable

**Transient** describes whether a fault may clear in the future (node recovers, circuit closes, queue drains). **Retryable** further demands that repeating the request will not corrupt data, deadline remains, load will not spiral, and domain invariants remain valid.

A permanent error can still be *recoverable after remediation*: fix the index, credentials, or JSON schema and re-run. That is **changing preconditions**, not blindly retrying the same operation immediately.

## 4. The Couchbase SDK Already Retries at the Transport Layer

Java SDK 3.x **Handling Errors** documentation describes `BestEffortRetryStrategy` as the default: the SDK retries errors deemed safe by `RetryReason` until success or timeout. When the application receives an exception:

- The SDK may already have performed multiple attempts/dispatches.
- A terminal exception does not mean only one attempt reached the server.
- Extra retries at the service layer multiply traffic.
- The SDK does not know your domain's transactions, ledgers, or operation IDs, so the application must still govern side effects.

### 4.1. Three request stages

1. **Pre-dispatch:** client is locating an endpoint/socket.
2. **Dispatch:** request has been sent and awaits response; for writes, outcomes become ambiguous if the response is lost.
3. **Response arrived:** server returned success or a specific error code.

Before dispatch, the SDK can safely retry even some non-idempotent requests if it knows the request was never sent. Once dispatched, **idempotency** is critical. Never assume every socket error was pre-dispatch solely from exception message text.

### 4.2. SDK retries differ from application retries

| Layer | What it knows | Decision |
| --- | --- | --- |
| SDK RetryStrategy | Dispatch stage, default request idempotence, RetryReason | Protocol/transport retries when eligible. |
| Persistence adapter | Operation kind, CAS, query readonly, JSON paths, deadline | Bounded retries and error translation. |
| Domain service | Order state, operation ID, permissions, ledger | Whether command can re-run or must reconcile. |
| SRE/Operations | Nodes/replicas/indexes/RBAC and cluster config | Fix topology/config and protect SLAs. |

Add application retries only for explicit use cases; avoid `for(;;)` loops over all `CouchbaseException`s.

## 5. Idempotency: Protect Data Before Repeating

An operation is **idempotent** when repeating the same intent causes no additional effect beyond one execution, under appropriate concurrency assumptions.

| API | Assessment | Notes |
| --- | --- | --- |
| `Collection.get`, `exists`, `lookupIn` | Read-only; SDK treats as idempotent | Two reads may see two versions if another writer updates. |
| `getAnyReplica`/`getAllReplicas` | Read-only | Watch for stale replica data. |
| `cluster.query("SELECT ...", readonly(true))` | Server enforces no mutations; SDK retries more safely | Enable only on truly read-only queries. |
| `upsert(id, sameBody)` | May be idempotent per **domain contract** | Other writers, CAS, expiry/auditing can make repeats unsafe. |
| `insert(id, body)` | Repeat may report exists | Does not prove your earlier command created the key. |
| `replace` / `remove` | Can clobber another writer's edits | Pair with CAS and idempotency when appropriate. |
| `MutateInSpec.increment` | Non-idempotent | Running twice increments twice. |
| `MutateInSpec.arrayAppend` | Non-idempotent | Running twice appends twice. |
| `arrayAddUnique` | Deduplicates a primitive per supported semantics | Does not make sibling specs exactly-once. |
| SQL++ `UPDATE`/`INSERT`/`DELETE` | Not idempotent by default | SDK does not parse SQL++ to infer read/write. |

### 5.1. Why isn't `upsert` always safe?

Even if two `upsert` calls send identical JSON, another writer could write in between; retrying overwrites them. CAS changes, TTL resets, timestamps/audits shift, or external events fire twice. Allow retries only when the contract guarantees single-writer keys, deterministic payloads, and no external side effects.

## 6. Ambiguous Timeouts: Unknown Outcome

`AmbiguousTimeoutException` arises when the client **cannot tell** whether the server applied the mutation—typically when the request was dispatched and the response got lost.

```java
orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.increment("stats.status_changes", 1),
        MutateInSpec.arrayAppend("history", List.of(event))
    )
);
```

If the server committed and the response was lost, retrying increments the counter twice and duplicates history entries. Multi-spec `mutateIn` being atomic **within one attempt** does not make the command exactly-once across retries.

**Workflow:** generate an operation ID before the mutation → persist a marker in the same atomic write → on ambiguous timeout, read back marker/state → distinguish `ALREADY_APPLIED`, `NOT_APPLIED`, `INCONCLUSIVE` → retry only with proof/idempotency design → otherwise reconcile rather than declaring definite failure.

A `last_operation_id` marker holding only the latest ID can be overwritten; ledgers keyed by stable operation IDs or transactions/outboxes are needed for stronger guarantees.

## 7. Unambiguous Timeouts and Request Cancellation

`UnambiguousTimeoutException` means the SDK determined the request could not have caused side effects in context. That **permits** considering retries, yet still demands bounded budgets, valid inputs/configs, and absence of prior external effects.

| Type | What is known | Handling |
| --- | --- | --- |
| `AmbiguousTimeoutException` on write | May have committed | Reconcile before retrying. |
| `UnambiguousTimeoutException` | SDK determined no side effect occurred | Retry possible if policy, deadline, and business permit. |
| Base `TimeoutException`/wrapper | Inspect subtype/cause | Never retry by default. |
| `RequestCanceledException` | SDK stopped due to RetryStrategy, backpressure, shutdown, or lifecycle | Find root cause; do not retry blindly. |

A timeout is a **symptom**. Missing Query nodes, wrong TLS configs, or full-scan queries will not be cured by waiting in more retry loops.

### 7.1. When the SDK cancels, do not force a retry

`RequestCanceledException` fires when `RetryStrategy` refuses further retries, queues overflow, or the SDK is shutting down. Writing `catch(RequestCanceledException) { mutateAgain(); }` bypasses overload protection and risks double execution on dispatched writes.

## 8. `RetryReason`: Technical Signal, Not Business Rule

Selected `RetryReason` values from SDK documentation:

| RetryReason | Hint | What to verify |
| --- | --- | --- |
| `NODE_NOT_AVAILABLE` | No node available at dispatch | Topology, failover. |
| `SERVICE_NOT_AVAILABLE` | Service not yet ready | Query/KV node readiness. |
| `ENDPOINT_NOT_AVAILABLE` | No usable endpoint | Network, connections/TLS. |
| `ENDPOINT_CIRCUIT_OPEN` | Circuit breaker open | Underlying failures and load. |
| `ENDPOINT_NOT_WRITABLE` | Endpoint socket not writable | Network/overload. |
| `KV_ERROR_MAP_INDICATED` | KV error map advises retry | Server response and backoff. |
| `QUERY_PREPARED_STATEMENT_FAILURE` | Prepared plan needs refresh | Index/schema changes. |
| `QUERY_INDEX_NOT_FOUND` | Index missing | Index building or wrong DDL? |
| `ANALYTICS_TEMPORARY_FAILURE` | Analytics service transient error | Availability/queues. |

**Note:** SDK documentation marks `RetryReason` as **volatile** across versions; `ErrorContext` may also carry document IDs, SQL statements, and endpoints. Never log raw contexts or depend on message strings.

### 8.1. `QUERY_INDEX_NOT_FOUND` never fixes a misspelled index name

If an index is actively deploying, a bounded wait/readiness gate may make sense. If the index name/DDL/RBAC is wrong, infinite retries simply prolong the outage. Diagnose via deployment status and index metadata rather than exception names alone.

## 9. `BestEffortRetryStrategy` and Customization

SDK 3 defaults to `BestEffortRetryStrategy`; docs advise keeping the default for most workloads and customizing only for clear needs. Example illustrating fail-fast on open circuits:

```java
import java.util.concurrent.CompletableFuture;
import com.couchbase.client.core.retry.BestEffortRetryStrategy;
import com.couchbase.client.core.retry.RetryAction;
import com.couchbase.client.core.retry.RetryReason;
import com.couchbase.client.core.msg.Request;
import com.couchbase.client.core.msg.Response;

final class CircuitAwareRetryStrategy
        extends BestEffortRetryStrategy {

    @Override
    public CompletableFuture<RetryAction> shouldRetry(
            Request<? extends Response> request,
            RetryReason reason) {

        if (reason == RetryReason.ENDPOINT_CIRCUIT_OPEN) {
            return CompletableFuture.completedFuture(
                RetryAction.noRetry());
        }
        return super.shouldRetry(request, reason);
    }
}
```

This illustrates **technical intent**; check APIs/Javadocs for your SDK version and do not enforce fail-fast everywhere without checking availability SLAs. SDK 3's `FailFastRetryStrategy` may be marked `@Internal`; do not treat it as a stable application API.

**Never block inside `shouldRetry`**: no SQL queries, HTTP calls, file I/O, or `Thread.sleep` on hot paths. When customizing, configure via `ClusterEnvironment.builder().retryStrategy(...)` or per-request options, reusing the strategy instance.

## 10. Core KV Error Matrix

| Exception | Retry same call directly? | Handling direction |
| --- | --- | --- |
| `DocumentNotFoundException` | Not by default | Check key, TTL, routing, domain 404/optional. |
| `DocumentExistsException` | No | Conflict/idempotency check; no blind overwrites. |
| `CasMismatchException` | Not with stale CAS | Reload + revalidate, bounded attempts. |
| `TemporaryFailureException` | Conditionally, reads preferred | Backoff, check load. |
| `ServiceNotAvailableException` | Only if service is recovering | SRE/cluster readiness; no infinite waits. |
| `AmbiguousTimeoutException` | Not on non-idempotent writes | Reconciliation. |
| `UnambiguousTimeoutException` | Conditionally | Bounded retry/deadline. |
| `RequestCanceledException` | Not by default | SDK policy, shutdown, backpressure. |
| `AuthenticationFailureException` | No | Fix credentials, certs, RBAC. |
| `BucketNotFoundException` / `CollectionNotFoundException` | Not when misrouted | Fix config/IaC. |
| `EncodingFailureException` / `DecodingFailureException` | No | Fix mapping/serializer/values. |
| `ValueTooLargeException` | No | Change data model / split document. |
| `DurabilityImpossibleException` | Never auto-downgrade | Check topology, replicas, SLA. |

Actual classes/causes vary by SDK/server versions and Spring translation. This matrix is a **starting decision aid**, not a license to catch a generic exception and retry.

### 10.1. `NotFound` is sometimes normal

Repository `findById` returning `Optional.empty()` may be a valid domain state. When records appear asynchronously via eventual consistency, **domain-level polling with its own deadline** may be appropriate—distinct from generic network retries.

## 11. CAS Conflicts Must Reload and Re-Check Rules

Example of two clients updating the same order:

```text
A reads order READY, CAS = C1
B changes state to CANCELLED, CAS = C2
A sends SHIPPED with CAS = C1
Server rejects A due to CAS mismatch
```

If A fetches the new CAS without **re-reading state**, it risks shipping a cancelled order. Proper flow:

1. `lookupIn` reads `state`, `last_operation_id`, and CAS **in one snapshot**.
2. If the operation ID was already applied, verify the final state.
3. Validate `state=READY`, actor, and tracking.
4. Build `MutateInSpec` with `MutateInOptions.cas(snapshot.cas())`.
5. On `CasMismatchException`: reload, re-evaluate, within a max attempt cap.
6. If state is no longer `READY`: return a business conflict.
7. On ambiguous timeout: transition to **reconciliation**, never treat as a CAS retry.

CAS guards the **entire document**, not just `state`. Another writer updating `stats.views` also advances CAS, triggering conflicts even when `state` did not change.

### 11.1. Single-attempt example with Java SDK

```java
import java.util.List;
import com.couchbase.client.java.kv.LookupInResult;
import com.couchbase.client.java.kv.LookupInSpec;
import com.couchbase.client.java.kv.MutateInSpec;
import com.couchbase.client.java.kv.MutateInOptions;

LookupInResult snapshot = orders.lookupIn(
    orderId,
    List.of(
        LookupInSpec.get("state"),
        LookupInSpec.get("last_operation_id")
    )
);

String state = snapshot.contentAs(0, String.class);
if (!"READY".equals(state)) {
    throw new IllegalStateException(
        "Order state does not allow shipping");
}

orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.replace("state", "SHIPPED"),
        MutateInSpec.upsert(
            "last_operation_id", operationId)
    ),
    MutateInOptions.mutateInOptions()
        .cas(snapshot.cas())
);
```

This snippet illustrates **one attempt**; production needs domain validation, marker checks, tracking/history, timeouts, and a bounded retry loop. Never retry with the **same stale CAS** after a mismatch.

### 11.2. Spring `@Version`

Spring Data Couchbase maps `@Version` to CAS. If a repository reads an entity with an older CAS and the raw SDK mutates the document, `repository.save(staleEntity)` throws an optimistic locking failure. Reload the entity, re-evaluate business rules, and save with the fresh version—never increment CAS manually or overwrite with stale raw JSON.

## 12. Multi-Spec Atomicity and Timeouts: Two Independent Concepts

A Sub-document `mutateIn` can update multiple paths **atomically on one document**:

```java
orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.replace("state", "SHIPPED"),
        MutateInSpec.increment("stats.status_changes", 1),
        MutateInSpec.arrayAppend(
            "history", List.of(event)),
        MutateInSpec.upsert(
            "last_operation_id", operationId)
    ),
    MutateInOptions.mutateInOptions()
        .cas(expectedCas)
);
```

If one spec is rejected by the server for a path/type error, **there is no partial commit**. Yet if the response is lost after the server potentially committed, the application still does not know whether the whole mutation occurred.

**Do not conflate:**

- Atomicity = never committing half the spec list within **one request**.
- CAS = rejecting writes based on a stale snapshot.
- Durability = waiting for required replication/persistence.
- Idempotency = repeating a **business command** without duplicate side effects.
- Transactions = coordinating commit/rollback across multiple document keys under invariants.

A timeout never proves an atomic rollback happened.

## 13. Sub-Document Path Errors: Fix Paths/Schemas Instead of Retrying

| Error | Example | Action |
| --- | --- | --- |
| `PathNotFoundException` | `replace("shipping.carrier",...)` yet field is absent | Check schema/required vs. optional/`@Field`. |
| `PathExistsException` | `insert("profile.email",...)` already exists, even if null | Check conflict/command ID. |
| `PathMismatchException` | `arrayAppend("profile",...)` while profile is an object | Fix JSON type/operation. |
| `PathInvalidException` | `arrayInsert("tags",...)` missing trailing array index | Fix path syntax. |
| `DocumentNotJsonException` | Subdoc on a binary document | Change storage model or API. |
| `PathTooDeepException` | JSON nesting too deep | Redesign nesting/paths. |

`createPath()` applies only to certain specs and creates missing parent objects where valid; it does **not** turn an existing string into a JSON object. A typo like `proifle.email` paired with `createPath()` can succeed while writing a **schema-breaking** field.

### 13.1. `lookupIn` and `mutateIn` differ on failure

- Across multiple lookup specs, a missing path in one spec does not break other specs; all read the same document version.
- Across multiple mutate specs, one failing spec aborts the entire mutation.
- The typical Sub-document limit is **16 specs/request**; splitting into two mutate requests breaks cross-request atomicity.

The SDK may throw an aggregate mutation error such as `MultiMutationException`; inspect spec failure statuses/error contexts per your SDK version. Never parse exception messages to blindly enable `createPath()`.

## 14. Spring Data Mapping and Validation: Retries Never Fix Bad Data

Repository/Template read entities via `MappingCouchbaseConverter`, `CouchbaseCustomConversions`, `@Field`, and `_class`/`@TypeAlias` type hints. Raw SDK calls target raw JSON paths directly and can write mismatched representations:

```java
// Java property: shipping.trackingCode,
// storage field uses @Field("tracking_code").
MutateInSpec.upsert(
    "shipping.trackingCode", "VN1234"); // Wrong JSON path
```

The SDK creates an unintended `trackingCode` JSON field while the repository reads `tracking_code`. Retrying that operation only recreates or overwrites the wrong field.

Similarly:

- Converter expects ISO strings for `Instant`, yet SDK writes epoch numbers.
- `Money` expects `{amount_minor, currency}`, yet SDK writes a string.
- A new enum value is unrecognized by the reading converter.
- `_class` was stripped or aliased inconsistently.
- A required field is `MISSING`/`NULL` or a parent has the wrong JSON type.

`EncodingFailureException`/`DecodingFailureException` and Spring mapping errors **require fixing converters/data/schemas**, not re-sending identical bytes. Build V1/V2 migrations with CAS, raw JSON tests, repository readbacks, and rollback plans.

### 14.1. Bean Validation and auditing

Raw SDK `mutateIn` does not run Spring auditing, callbacks, or Bean Validation. If a service updates `state` yet omits `modified_at_ms`/`modified_by`, audit records drift. Retrying does not populate missing fields; encapsulate mutations in adapters that include all required fields atomically.

## 15. SQL++ Errors: Index, Planning, Syntax, and Service Failures

Query error groups have distinct root causes:

| Group | Example | Policy |
| --- | --- | --- |
| `ParsingFailureException` | Invalid SQL++ syntax | Fix statement. |
| `PlanningFailureException` | Invalid query plan | Inspect DDL/indexes/`EXPLAIN`. |
| `IndexNotFoundException` | Hinted/needed index absent | Determine if building or misspelled. |
| `PreparedStatementFailureException` | Stale prepared plan | SDK may refresh/retry appropriately. |
| `ServiceNotAvailableException` | No Query node / node unavailable | Topology/readiness; no infinite waits. |
| Read-only timeout | Query/Index overloaded, slow scan | Budget, backoff; inspect plan/traces. |

### 15.1. Truly read-only SELECT

```java
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryResult;

String sql = """
    SELECT META(o).id AS orderId, o.state
    FROM `shop`.`sales`.`orders` AS o
    WHERE o.state = $state
    """;

QueryResult result = cluster.query(
    sql,
    QueryOptions.queryOptions()
        .parameters(
            JsonObject.create().put("state", "READY"))
        .readonly(true)
);
```

`readonly(true)` enforces server-side read-only semantics and lets the SDK retry more confidently. The SDK does not parse arbitrary SQL++ strings to detect `SELECT`; never set `readonly(true)` on `UPDATE/INSERT/DELETE/MERGE` to "force safety".

### 15.2. Query mutations must not share SELECT policies

SQL++ `UPDATE` can modify many documents; on timeout, outcomes can be ambiguous. Bounded retries apply only with proper operation IDs, transactions, or idempotency contracts—never apply generic `retryWhen` across all queries.

### 15.3. Index readiness vs. in-request retries

When deploying indexes, gate traffic with a **readiness check** and deadline instead of letting every HTTP request retry queries hundreds of times. If index names or DDL are wrong, only configuration fixes help.

### 15.4. Newly mutated rows invisible to SQL++

GSIs update asynchronously. SQL++ SELECT missing a fresh KV write can be **query scan consistency**, not a failing database requiring retries. When read-after-write is required, use `REQUEST_PLUS` or mutation-state consistency while budgeting for latency.

## 16. Bucket, Scope, Collection, and Connection Configuration

Errors to fix rather than blindly retry:

- `BucketNotFoundException`.
- `CollectionNotFoundException`.
- `ScopeNotFoundException` on relevant management APIs.
- `ServiceNotAvailableException` when the deployment lacks the target service.
- Wrong host/DNS, port, TLS truststore/certs, or seed nodes.
- Spring Data repository targeting a different collection than raw SDK `Collection`.

**Verify:** exact bucket/scope/collection names, staging/prod environment parity, key prefixes/tenant routing, connection configs, server versions, and RBAC.

If an infrastructure controller is intentionally provisioning a collection, bounded readiness waiting is reasonable. **Business requests must never auto-create collections** to paper over routing mistakes; keyspace lifecycle belongs to IaC/deployments.

## 17. Authentication, Authorization, and TLS

`AuthenticationFailureException` or permission denials usually point to wrong passwords/secrets, missing RBAC, invalid certificates, or connecting to the wrong cluster. Never retry endlessly with identical credentials, and never log connection strings containing secrets.

During secret rotation, remediation is **refreshing identities/configs** and verifying—not hammering requests with stale credentials. Alert on auth spikes; never switch to an admin account as a quick fix.

Permission errors must **never** be masked as "document not found" in persistence layers and trigger fake creation.

## 18. Durability: Never Silently Downgrade

Couchbase supports `DurabilityLevel.MAJORITY`, `MAJORITY_AND_PERSIST_TO_ACTIVE`, and `PERSIST_TO_MAJORITY`. Errors:

| Error | Meaning | Handling |
| --- | --- | --- |
| `DurabilityLevelNotAvailableException` | Level/feature unsupported by server or bucket | Fix compatibility/config. |
| `DurabilityImpossibleException` | Replicas/topology cannot satisfy level | SRE inspects nodes, vBuckets, replica counts, disk/buckets. |
| `DurabilityAmbiguousException` | Durable write outcome uncertain | Reconcile before retrying. |
| `DurableWriteInProgressException` | Pending SyncWrite on same key | Bounded backoff; inspect contention/cluster health. |

Never do this:

```java
// Wrong: downgrading durability in catch, silently breaking SLAs.
try {
    orders.mutateIn(id, specs,
        MutateInOptions.mutateInOptions()
            .durability(DurabilityLevel.MAJORITY));
} catch (DurabilityImpossibleException ex) {
    orders.mutateIn(id, specs);
}
```

Order/payment writes must honor committed durability policies. Retrying with `NONE` weakens data guarantees and risks duplicates if the initial request had an ambiguous outcome. Ephemeral buckets cannot offer disk-persistence semantics like disk-backed buckets; extra retries will not make unsupported levels supported.

## 19. Load Errors, Size Limits, and Data Modeling

- `TemporaryFailureException` from busy KV: apply read backoff and reduce concurrency.
- `ValueTooLargeException`: shrink payloads or split documents.
- Overly deep JSON paths: redesign the data model.
- Unindexed full-collection queries: fix indexes/query plans.
- Hot-key CAS conflicts: split counters, batch, or shard keys.
- Queues/backpressure/open circuits: shed load and protect the server.

Retries consume sockets, CPU, network, and disk. When overload is the cause, a **retry storm** worsens the outage. Use rate limiting, bulkheads, and circuit breakers, and address capacity or traffic volume first.

## 20. Retry Budgets and Deadlines

A production policy needs:

- **Max attempts**, never unbounded.
- **End-to-end deadline**, encompassing all attempts and backoffs.
- **Per-attempt timeout** capped to remaining budget.
- **Exponential backoff + jitter** to prevent thundering herds.
- **Circuit breakers/bulkheads** during overload.
- **Cancellation propagation** and resource cleanup.
- **Idempotency/reconciliation** for writes.
- **Metrics** broken down by operation, error category, attempt, and outcome.

```text
Total budget: 2,000 ms
Attempt 1: 400 ms
Backoff 1: 100 ms
Attempt 2: 400 ms
Backoff 2: 250 ms
Attempt 3: capped by remaining budget
```

Never set a 2-second timeout **per** attempt and let a request drag out to 6–8 seconds. Nor are timeouts a cure for full-scan queries or hot keys—fix the underlying schema or plan.

## 21. Enums for Recovery Actions and Operation Kinds

```java
public enum RecoveryAction {
    RETRY_READ_WITH_BUDGET,
    RELOAD_AND_REVALIDATE,
    RECONCILE_BEFORE_RETRY,
    CORRECT_INPUT_OR_SCHEMA,
    CORRECT_CONFIGURATION,
    STOP_AND_ESCALATE
}

public enum OperationKind {
    KV_READ_ONLY,
    SQLPP_READ_ONLY,
    CONDITIONAL_MUTATION,
    NON_IDEMPOTENT_MUTATION,
    SQLPP_MUTATION
}
```

A single boolean `isRetryable` cannot capture CAS reloads, ambiguous reconciliation, schema migrations, and config fixes. The exact same exception class demands different actions depending on operation kind.

## 22. Conservative Type-Based Java Classifier

Example targeting Java SDK 3.x; refine mappings against your resolved dependencies and integration tests:

```java
import com.couchbase.client.core.error.*;
import org.springframework.dao.DataAccessException;

public final class CouchbaseRecoveryPolicy {

    private CouchbaseRecoveryPolicy() {}

    public static RecoveryAction decide(
            Throwable failure,
            OperationKind kind) {

        Throwable current = failure;

        // Walk causes wrapped by Spring / CompletableFuture / SDK.
        for (int depth = 0;
             current != null && depth < 12;
             depth++, current = current.getCause()) {

            if (current instanceof AmbiguousTimeoutException
                    || current instanceof DurabilityAmbiguousException) {
                return RecoveryAction.RECONCILE_BEFORE_RETRY;
            }

            if (current instanceof CasMismatchException) {
                return RecoveryAction.RELOAD_AND_REVALIDATE;
            }

            if (current instanceof UnambiguousTimeoutException
                    || current instanceof TemporaryFailureException) {
                return readOnly(kind)
                    ? RecoveryAction.RETRY_READ_WITH_BUDGET
                    : RecoveryAction.STOP_AND_ESCALATE;
            }

            if (current instanceof AuthenticationFailureException
                    || current instanceof BucketNotFoundException
                    || current instanceof CollectionNotFoundException
                    || current instanceof DurabilityImpossibleException
                    || current instanceof
                        DurabilityLevelNotAvailableException) {
                return RecoveryAction.CORRECT_CONFIGURATION;
            }

            if (current instanceof DocumentNotFoundException
                    || current instanceof DocumentExistsException
                    || current instanceof InvalidArgumentException
                    || current instanceof ParsingFailureException
                    || current instanceof EncodingFailureException
                    || current instanceof DecodingFailureException
                    || current instanceof PathNotFoundException
                    || current instanceof PathMismatchException
                    || current instanceof PathInvalidException) {
                return RecoveryAction.CORRECT_INPUT_OR_SCHEMA;
            }

            if (current instanceof RequestCanceledException) {
                return RecoveryAction.STOP_AND_ESCALATE;
            }
        }

        // Spring translator may wrap SDK causes or map types.
        // Conservative fallback when evidence is insufficient.
        if (failure instanceof DataAccessException) {
            return RecoveryAction.STOP_AND_ESCALATE;
        }
        return RecoveryAction.STOP_AND_ESCALATE;
    }

    private static boolean readOnly(OperationKind kind) {
        return kind == OperationKind.KV_READ_ONLY
            || kind == OperationKind.SQLPP_READ_ONLY;
    }
}
```

### 22.1. Intentional limitations of this classifier

- `UnambiguousTimeout` on writes **can** be retried if policy proves no side effect occurred and the workflow is safe; the sample chooses the conservative default.
- `TemporaryFailure` on writes does not resend by default when outcome is uncertain.
- `DocumentNotFound` may be an optional domain read rather than "data corruption".
- `PathExists`/`MultiMutationException`, `IndexNotFound`, `ServiceNotAvailable`, and Query exceptions need context-specific mapping.
- Cause chains can involve multiple wrappers; production guards against cycles/depth.
- Never inspect `exception.getMessage()`/`toString()` for classification or logging because `ErrorContext` may contain document IDs, SQL statements, and endpoints.
- Spring's `TransientDataAccessException` is only a recoverability hint; **it does not guarantee write idempotency**.

### 22.2. Do not abuse a `CouchbaseException` catch-all

```java
// Do NOT use:
catch (CouchbaseException ex) {
    return retrySameMutation();
}
```

A catch-all belongs only to error translation/cause preservation, never to resending arbitrary operations. The SDK runs default retries; the service layer needs operation kind and outcome semantics.

## 23. Blocking Java GET Retry with Overall Deadline

Example for **read-only get only**—never copy onto `mutateIn`:

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.LockSupport;

import com.couchbase.client.core.error.TemporaryFailureException;
import com.couchbase.client.core.error.UnambiguousTimeoutException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetOptions;
import com.couchbase.client.java.kv.GetResult;

public final class BoundedKvReader {

    private final Collection collection;

    public BoundedKvReader(Collection collection) {
        this.collection = collection;
    }

    public GetResult get(String id) {
        final int maxAttempts = 3;
        final long deadline = System.nanoTime()
            + TimeUnit.SECONDS.toNanos(2);

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0) {
                throw new IllegalStateException(
                    "Read deadline exhausted");
            }

            try {
                return collection.get(
                    id,
                    GetOptions.getOptions()
                        .timeout(Duration.ofNanos(remaining))
                );
            } catch (TemporaryFailureException
                    | UnambiguousTimeoutException transientError) {

                long left = deadline - System.nanoTime();
                if (attempt == maxAttempts || left <= 0) {
                    throw transientError;
                }

                long delay = Math.min(
                    TimeUnit.MILLISECONDS.toNanos(40L * attempt),
                    left);
                LockSupport.parkNanos(delay);

                if (Thread.currentThread().isInterrupted()) {
                    Thread.currentThread().interrupt();
                    throw transientError;
                }
            }
        }
        throw new IllegalStateException("Unreachable");
    }
}
```

**Limitations:** this snippet illustrates max attempts, deadlines, and error filtering; backoff omits jitter here. Because the SDK already retries internally, measure request amplification before layering application retries on top. On deadline exhaustion, the sample throws `IllegalStateException`; production should preserve/align causes and domain deadline errors. `parkNanos` blocks the thread—**never invoke it on a WebFlux event loop**.

## 24. Reactive GET: `Retry.backoff` with Filter and Jitter

Reactor provides `reactor.util.retry.Retry` for genuinely safe retryable operations. GET example:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

import com.couchbase.client.core.error.TemporaryFailureException;
import com.couchbase.client.core.error.UnambiguousTimeoutException;
import com.couchbase.client.java.kv.GetResult;

Mono<GetResult> read = Mono.defer(() ->
    orders.reactive().get(orderId)
).retryWhen(
    Retry.backoff(2, Duration.ofMillis(100))
        .maxBackoff(Duration.ofMillis(500))
        .jitter(0.5)
        .filter(error ->
            error instanceof TemporaryFailureException
            || error instanceof UnambiguousTimeoutException)
        .onRetryExhaustedThrow(
            (spec, signal) -> signal.failure())
).timeout(Duration.ofSeconds(2));
```

- `Retry.backoff(2,...)` permits **2 retries** after the initial call, i.e., **3 attempts total**.
- `filter` prevents retrying input/schema/auth/bad-index-name errors.
- `jitter(0.5)` prevents synchronized retries across instances.
- `timeout(2s)` caps the entire reactive pipeline. Cancellation does not prove a **write** did not happen, though GET here is read-only.
- `Mono.defer` builds a fresh publisher per subscription/attempt; never place external side effects inside retried sources.
- Do not confuse `reactor.util.retry.Retry` with legacy retry helpers under `com.couchbase.client.core.retry.reactor` (marked deprecated in SDK docs).

### 24.1. `onErrorResume` is not `doOnError`

`doOnError` merely observes for safe metrics/logging; `onErrorResume` alters control flow and emits a fallback. Never write `onErrorResume(e -> Mono.empty())` across all `DataAccessException`s, which masks auth, query, and data-corruption failures as "no data".

### 24.2. Never slap retries onto write publishers

```java
// Anti-pattern: NEVER attach unconditional retries to mutations.
orders.reactive()
    .mutateIn(orderId, specs)
    .retryWhen(Retry.backoff(
        10, Duration.ofMillis(100)));
```

If a mutation includes `increment`/`arrayAppend`, retrying after an ambiguous timeout replays the mutation and doubles side effects. Apply operation-specific recovery policies rather than copying GET configs.

## 25. Reactive CAS Retries Must **Reload** on Every Attempt

Each CAS mismatch must re-run `lookupIn`, domain validation, and then the mutation:

```java
import java.time.Duration;
import java.util.List;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.java.kv.LookupInSpec;
import com.couchbase.client.java.kv.MutateInSpec;
import com.couchbase.client.java.kv.MutateInOptions;

Mono<?> shipAttempt = Mono.defer(() ->
    orders.reactive()
        .lookupIn(orderId, List.of(
            LookupInSpec.get("state"),
            LookupInSpec.get("last_operation_id")
        ))
        .flatMap(snapshot -> {
            String state =
                snapshot.contentAs(0, String.class);
            String lastId =
                snapshot.contentAs(1, String.class);

            if (operationId.equals(lastId)) {
                // Production: verify final state before returning.
                return Mono.empty();
            }

            if (!"READY".equals(state)) {
                return Mono.error(
                    new IllegalStateException(
                        "Invalid order transition"));
            }

            return orders.reactive().mutateIn(
                orderId,
                List.of(
                    MutateInSpec.replace(
                        "state", "SHIPPED"),
                    MutateInSpec.upsert(
                        "last_operation_id", operationId)
                ),
                MutateInOptions.mutateInOptions()
                    .cas(snapshot.cas())
            );
        })
);

Mono<?> withCasRetry = shipAttempt.retryWhen(
    Retry.backoff(2, Duration.ofMillis(50))
        .filter(error ->
            error instanceof CasMismatchException)
);
```

Explanation:

- `Mono.defer` ensures every retry performs a fresh **lookup**.
- Only explicit CAS mismatches retry; other errors propagate to the service.
- Never retry `mutateIn` alone with the old CAS.
- Never use `Mono.empty()` as proof "already processed" without verifying status/tracking/events against the operation ID.
- If the response is lost after the write, **an ambiguous outcome does not belong in the CAS retry branch**; reconcile instead.

### 25.1. Never place external side effects inside re-executable stages

If `flatMap` calls a payment gateway, sends email, or publishes non-idempotent messages, a CAS retry repeats those external side effects. Use outboxes, transactions, or idempotency at the right boundaries.

## 26. Async `CompletableFuture`: Wrapper Exceptions Are Not Root Causes

Couchbase SDK `orders.async().get(...)` returns a `CompletableFuture`. `CompletionException` on `join` or `ExecutionException` on `get` wraps the underlying error.

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<?> request =
    orders.async().get(orderId);

request.whenComplete((value, failure) -> {
    if (failure == null) {
        return;
    }

    RecoveryAction action =
        CouchbaseRecoveryPolicy.decide(
            failure, OperationKind.KV_READ_ONLY);

    // Log/metric only action + operation enum + duration;
    // never dump raw failure, ErrorContext, or document IDs.
    recoveryMetrics.record("LOAD_ORDER", action);
});
```

`recoveryMetrics` is an illustrative application collaborator, not a Couchbase API. To measure latency, capture `System.nanoTime()` before invoking async and compute elapsed time inside the callback—never measure just the future creation time as I/O latency.

### 26.1. Async and reactive do not make operations idempotent

`CompletableFuture` or `Mono` only changes how completion/errors are observed. CAS, durability, ambiguous timeouts, and side effects keep the exact same semantics as the blocking SDK.

## 27. Multi-Document Transactions Have Dedicated Retry and Failure Policies

When orders and inventory must update together, one `mutateIn` is insufficient because it is atomic over **one document** only. Couchbase distributed transactions have dedicated SDK callbacks, commit/rollback semantics, and automatic attempt retries.

### 27.1. Never place non-idempotent external side effects inside transaction lambdas

If a transaction callback calls `sendEmail()`, `chargeCard()`, or non-idempotent HTTP APIs, a transaction retry repeats those external actions. Use an outbox or external operation IDs.

### 27.2. Never nest KV retry loops inside transaction frameworks

Do not wrap a transaction callback in an ordinary GET/CAS retry loop without understanding the SDK transaction lifecycle. The transaction manager handles its own retries and commit outcomes; handle timeouts and unknown commits per your version's transaction docs.

### 27.3. Keep assurance levels distinct

- CAS: optimistic concurrency on a single document.
- Multi-spec `mutateIn`: atomic path mutations inside one document.
- Durability: replication/persistence guarantees.
- Transactions: multi-key coordination.
- Idempotency: preventing duplicate effects when the same business command retries.

No single mechanism automatically replaces the others.

## 28. Operation IDs and Reconciliation for Mutations

Generate `operationId` before sending the request (never generate a new ID on retries of the same logical command). Store the marker **in the same mutation** as the business updates:

```java
orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.replace(
            "state", "SHIPPED"),
        MutateInSpec.increment(
            "stats.status_changes", 1),
        MutateInSpec.arrayAppend(
            "history", List.of(event)),
        MutateInSpec.upsert(
            "last_operation_id", operationId)
    ),
    MutateInOptions.mutateInOptions()
        .cas(expectedCas)
);
```

After `AmbiguousTimeoutException`, use `lookupIn` to read `last_operation_id`, `state`, and related signals:

| Readback | Possible conclusion | Action |
| --- | --- | --- |
| Marker matches, state matches, contract guarantees atomic event/counter write | Already applied | Do not resend. |
| Marker differs yet another writer updated afterward | Not enough proof it was skipped | Deep reconcile via events/ledger. |
| Document missing | Could be TTL/deletion/routing | Investigate; never blindly recreate. |
| SQL++ query has not seen state yet | Possible GSI lag | Prefer KV readback or matching scan consistency. |
| Cannot distinguish | `INCONCLUSIVE` | Route to reconciliation; prevent double effects. |

A `last_operation_id` field can be overwritten. For durable long-term exactly-once behavior, maintain an idempotency ledger keyed by operation ID or use transactions/outboxes per requirements. Never treat SDK request IDs as business operation IDs.

## 29. Changing Inputs, Data, and Configuration by Error Type

There are at least four distinct forms of "fix and retry":

1. **Input validation:** fix fields, paths, values, lengths, or allowed state transitions.
2. **Data remediation:** migrate V1/V2 schemas, repair types, reindex, verify CAS.
3. **Infrastructure/config:** IAM/RBAC, buckets/scopes/collections, TLS, Query nodes, replicas, durability.
4. **Deployment readiness:** wait for indexes to come online, services to bootstrap, or seed configs to apply.

**Never mutate database schemas or policies silently inside catch blocks** just to make requests pass. Catching `PathNotFound` and enabling `createPath` turns typos into bogus fields; catching `DurabilityImpossible` and dropping `MAJORITY` breaks SLAs.

### 29.1. Retrying after real remediation differs from retrying the raw request

Once an index is properly deployed, retrying `SELECT` makes sense. Before the index exists, infinite retries accomplish nothing. Likewise, after secret rotation finishes, reconnecting with fresh credentials recovers service—unlike spamming old passwords.

## 30. Practical Decision Table for Common Scenarios

| Symptom | Cause to verify | Safe to repeat? | Action |
| --- | --- | --- | --- |
| GET times out during node failover | Endpoint/cluster health | Possible if read-only and budget remains | SDK retry + bounded policy. |
| GET key not found | Key/TTL/domain | Not by default | Return Optional/404; check routing. |
| Insert duplicate | Key already exists | Not immediately | Conflict/idempotency check. |
| Stale CAS | Concurrent writer | Not with stale snapshot | Reload + revalidate. |
| Wrong Subdoc path | Schema/typo/JSON type | No | Fix path/migration. |
| Mutation ambiguous timeout | Server may have committed | Not directly | Operation ID/readback. |
| Read-only SELECT timeout | Query service/load/index | Conditionally | Budget + query plan, scan consistency. |
| Query parsing failure | SQL++ syntax | No | Fix statement. |
| Index currently building | Index not online yet | Wait via deployment | Readiness gate/deadline. |
| Wrong index name | Bad DDL/hint | No | Fix query/index. |
| Authentication failure | Credentials/RBAC/certs | No | Rotate/fix permissions. |
| Missing collection | Config/IaC/routing | No | Fix keyspace. |
| Durability impossible | Replicas/topology | Never silently downgrade | SRE remediation. |
| Temporary failure/server busy | Capacity/transient | Conditionally | Backoff, jitter, bulkhead. |
| Value too large | Data model | No | Split/restructure. |
| Hot-key CAS conflicts | Concurrent writes | Conditionally, high contention | Redesign modeling/batching/sharding. |
| Reactor subscription cancelled | Caller cancelled request | Do not assume write rolled back | Inspect operation/outcome. |

## 31. Observability: Tell Whether Retries Help or Harm

You do not need to log document bodies, document IDs, or SQL++ parameters. A safe diagnostic event:

```json
{
  "event": "couchbase.operation.failed",
  "operation": "SHIP_ORDER",
  "db_service": "kv",
  "logical_collection": "orders",
  "failure_category": "CAS_CONFLICT",
  "recovery_action": "RELOAD_AND_REVALIDATE",
  "outcome": "KNOWN_REJECTED",
  "attempt": 2,
  "duration_ms": 39
}
```

Metrics to track:

- `db_operation_errors_total{operation,category}`.
- `db_operation_retries_total{operation,action}`.
- `db_operation_duration_seconds{operation}`.
- `db_operation_outcome_unknown_total{operation}`.
- `cas_conflicts_total{operation}`.
- `reconciliation_pending{operation}`.

Avoid high-cardinality metric labels like emails, document IDs, trace IDs, or raw exception messages. `CouchbaseException.context()` may be null and contain `documentId`, SQL statements, or endpoints; never serialize raw contexts to general logs.

### 31.1. Signs of a retry storm

- Request/attempt rates climb while successful throughput stalls or drops.
- p95/p99 latency, queue depth, and backpressure surge.
- `RequestCanceledException` and SDK retry counts spike.
- Circuit breakers repeatedly trip open.
- KV/Query nodes saturate and connection churn spikes.

Remediate with rate limits/bulkheads, circuit breakers, concurrency caps, and root-cause fixes—never raise max retries hoping more attempts will help.

## 32. Domain-Driven HTTP/API Error Mapping

| Scenario | Suggested HTTP | Caution |
| --- | --- | --- |
| Resource absent, caller allowed to know | `404` | Prevent enumeration if existence is sensitive. |
| State/CAS conflict | `409` | Do not leak document body/version details. |
| Invalid input | `400`/`422` | Return public rules only; never echo secrets. |
| Service temporarily unavailable | `503` | Include retry hints only when appropriate. |
| Mutation outcome unknown | `202`/`503` or workflow status | Never claim rollback without verification. |
| DB auth/config failure | `500`/`503` by service | Never leak credentials/hosts/bucket internals. |

Spring `@RestControllerAdvice`/WebFlux handlers must never return `ex.getMessage()` or raw `ErrorContext`. Use stable error codes, trusted correlation IDs, and public messages.

## 33. Integration Testing: Build Isolated Fixtures

Use a dedicated test bucket/scope/collection; never inject deliberate failures into production:

```java
import com.couchbase.client.java.json.JsonArray;
import com.couchbase.client.java.json.JsonObject;

String testId = "order::retry::test-006";

JsonObject fixture = JsonObject.create()
    .put("_class", "order-document")
    .put("schema_version", 2)
    .put("state", "READY")
    .put("last_operation_id", "")
    .put("stats", JsonObject.create()
        .put("status_changes", 4))
    .put("history", JsonArray.create());

orders.insert(testId, fixture);
```

Allocate unique IDs and clean up after every test to avoid cross-test interference. Grant test accounts minimal needed privileges; run fault injection only on authorized test clusters.

### 33.1. Test missing document

GET a non-existent key: expect `DocumentNotFoundException`; repositories return `Optional.empty()`. Classifier must not blindly retry over the network. Test eventual-creation polling separately if business workflows require it.

### 33.2. Test stale CAS

A reads READY/CAS, B transitions to CANCELLED, A sends SHIPPED with A's CAS. Expect conflict. Retry handler reloads and **refuses** to ship because state is now cancelled.

### 33.3. Test `PathMismatch`

Use a fixture where `stats` is a string and send `increment("stats.status_changes", 1)`. Expect path/type failure without retries. Verify raw JSON remains untouched.

### 33.4. Test multi-spec atomic failure

Send `replace("state", "SHIPPED")` followed by `insert("state", "DUPLICATE")` in one `mutateIn`. The call fails; read back and confirm state stays `READY`. Asserting only the exception without readback does not prove atomicity.

### 33.5. Test ambiguous commit

Simulate the server **having committed** while the response is lost, using fault injection or a contract-compliant test double. Verify the handler does not increment the counter or append the event twice, reads the operation marker, and reconciles cleanly.

### 33.6. Test index/config errors

In a test environment, run a query with a bad index hint or missing index; ensure no infinite retries. Contrast by deploying the index, waiting for readiness, and verifying the query passes. Never create/drop indexes in production to test.

### 33.7. Test durability failures

On a test cluster, request an unachievable durability level or incompatible bucket type; assert the adapter never silently downgrades. Never break production replicas to test.

## 34. Testing Reactor Retries with Virtual Time

Use `reactor-test` so tests do not wait on real wall-clock backoff timers:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;

AtomicInteger attempts = new AtomicInteger();
RuntimeException transientFailure =
    new RuntimeException("synthetic transient");

Mono<String> source = Mono.defer(() ->
    attempts.incrementAndGet() <= 2
        ? Mono.error(transientFailure)
        : Mono.just("ok")
);

StepVerifier.withVirtualTime(() ->
    source.retryWhen(
        Retry.backoff(2, Duration.ofSeconds(1))
            .jitter(0)
            .filter(error -> error == transientFailure)
    )
)
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(4))
    .expectNext("ok")
    .verifyComplete();

assert attempts.get() == 3;
```

This tests **Reactor's retry mechanics** with a synthetic exception, not the Couchbase error classifier itself. Add tests with SDK-compatible exceptions/doubles proving `PathMismatch`/auth/config errors do not retry, plus tests proving ambiguous mutations **do not resend**.

### 34.1. Never fabricate SDK exceptions via guessed constructors

Several `CouchbaseException` constructors require an `ErrorContext` or cause. In tests, use mocks, test doubles, or valid integration fixtures instead of calling `new AmbiguousTimeoutException()` when Javadocs provide no zero-arg constructor.

## 35. Comprehensive Test Checklist

| Category | Input/test | Expected behavior |
| --- | --- | --- |
| SDK retry | Endpoint briefly missing pre-dispatch | SDK bounded retry; app does not multiply infinitely. |
| Read-only | GET unambiguous timeout | Filtered, budgeted retry. |
| Read-only | GET missing | Return 404/Optional, no retry. |
| KV write | Duplicate INSERT | Domain conflict/idempotency check. |
| CAS | Stale snapshot | Reload + revalidate, bounded. |
| CAS | Continuous hot-key conflicts | Stop at budget, alert / redesign data model. |
| Write | Ambiguous increment | Reconcile, no double count. |
| Write | Ambiguous append | Reconcile, no duplicate event. |
| Subdoc | PathNotFound/PathMismatch | Fix path/schema, no retry. |
| Subdoc | Multi-spec error | No partial commit. |
| Converter | Wrong JSON representation | Fix mapping/data. |
| SQL++ | Readonly SELECT | Appropriate conditional retry, deadline. |
| SQL++ | UPDATE with `readonly(true)` | Server rejects mutation; do not force retry. |
| SQL++ | Syntax failure | Fix statement. |
| SQL++ | Wrong index name | Fix DDL/config. |
| SQL++ | Index building | Deployment readiness with deadline. |
| SQL++ | GSI lag | Choose appropriate scan consistency. |
| Security | Bad credentials/RBAC | Fix config; never log secrets. |
| Infra | Service node briefly unavailable | Backoff + circuit breaker. |
| Infra | Wrong collection name | Fix routing/IaC. |
| Durability | Level impossible | Fix topology; never downgrade. |
| Durability | Outcome ambiguous | Reconciliation. |
| Async | `CompletionException` wrapper | Unwrap by type. |
| Reactive | `Retry.filter` | Retry only transient reads. |
| Reactive | Cancellation | Never assume write rolled back. |
| Transaction | Callback retry | No duplicate external side effects. |
| Observability | `ErrorContext` with PII | Log allowlisted fields; no raw context. |
| Load | Concurrent retry storm | Circuit breaker and bounded attempts. |

## 36. Operational Runbook

When error rates rise, follow this sequence:

1. **Which operation?** KV GET, SQL++ SELECT, `mutateIn`, repository `save`, or transaction?
2. **Any side effects yet?** Read, confirmed-rejected write, or ambiguous?
3. **Exception category?** CAS, path, auth, config, timeout, durability, or query?
4. **Did the SDK already retry?** Check sanitized logs/metrics and distributed traces.
5. **Recent deploy changes?** JSON `@Field`, converters, SQL++ index DDL, RBAC, connections, replicas?
6. **Cluster health?** Query/KV availability, disk, circuits, queues, failover?
7. **Is retrying safe?** Idempotency, operation ID, deadlines, concurrency limits?
8. **Pick action:** bounded retry, CAS reload, reconcile, fix data/config, or rollback.
9. **Prevent retry storms** when nodes are overloaded.
10. **Regression test:** add a test case matching the observed failure category.

### 36.1. Example requiring a code fix

```text
14:00 deploy order-service v3
14:02 PATH_ERROR spikes sharply
14:03 KV latency normal, Query healthy
14:05 confirmed JSON field shipping.status was renamed
```

Do not retry; fix mapping/path/migration and roll back if needed.

### 36.2. Example where retries help

```text
15:00 endpoint lost during ~300 ms failover
15:00 read-only GET retried by SDK within timeout budget
15:01 node recovers, success rate returns to normal
```

SDK/bounded backoff works well here; never extrapolate the same policy to payments or stock deductions.

## 37. Hands-On Exercises

### Exercise 1 — Error taxonomy

Build a decision table covering `DocumentNotFound`, `PathMismatch`, `CasMismatch`, `AmbiguousTimeout`, `TemporaryFailure`, `AuthenticationFailure`, and `IndexNotFound`. Every row must specify an action and retry conditions.

### Exercise 2 — SDK `RetryStrategy`

Using your current SDK test version, inspect default `BestEffortRetryStrategy` and `RetryReason`. Explain why stacking `retryWhen(Retry.indefinitely())` on top is harmful.

### Exercise 3 — Bounded GET

Implement `get` with max attempts/deadline; test transient network errors and NotFound. Measure total I/O duration rather than publisher construction time.

### Exercise 4 — CAS loop

A reads READY, B changes to CANCELLED, A hits CAS mismatch. Write a retry that reloads and rejects shipping rather than reusing a fresh CAS on the stale decision.

### Exercise 5 — Ambiguous mutation

Simulate the server committing an increment and event append before losing the response. Write operation-ID reconciliation preventing double execution.

### Exercise 6 — Multi-spec path error

Given a fixture where `stats` is a string, send a mutation combining increment and status update. Verify the failure, confirm no partial commit, and confirm the classifier does not retry.

### Exercise 7 — SQL++ `readonly`

Execute a parameterized SELECT with `readonly(true)`. Compare with UPDATE and explain why UPDATE cannot share SELECT's retry policy.

### Exercise 8 — Index readiness

In staging, observe an index not yet online immediately after creation and build a readiness gate. Test a misspelled index name to prove waiting never fixes bad DDL.

### Exercise 9 — RBAC/collection config

Create a least-privilege test user and misconfigure scope/collection. Ensure the classifier recommends configuration remediation without infinite retries or secret leaks.

### Exercise 10 — Durability

Request an unachievable durability level on a test topology; verify the app never silently downgrades to `NONE` and emits proper alerts.

### Exercise 11 — Reactor virtual time

Verify `Retry.backoff` retries twice on a synthetic transient error and never retries non-transient errors. Never attach this pattern to non-idempotent mutations.

### Exercise 12 — Async wrappers

Wrap an SDK failure in `CompletionException` and verify the classifier walks causes by type without parsing PII-bearing messages.

### Exercise 13 — Transactions

Write a transaction updating order/inventory while routing external notifications to an outbox; explain why side effects inside a retried callback can duplicate.

### Exercise 14 — Retry storm

Simulate 100 concurrent reads to an unavailable endpoint; add circuit breakers, jitter, and bulkheads, and measure request amplification before/after.

### Exercise 15 — Full order state machine

Design `markShipped` with operation ID, CAS, validation, atomic status/history/counter updates, and explicit branches for success, CAS conflict, ambiguous timeout, and schema errors.

### Exercise 16 — Runbooks

Write playbooks for post-deploy `PATH_ERROR`, migration `INDEX_NOT_FOUND`, failover `TEMPORARY_FAILURE`, and post-order `DURABILITY_AMBIGUOUS`; define owners and exit criteria.

## 38. Self-Check Questions

1. Are transient errors and retryable operations synonymous?
2. Why does the pre-dispatch stage differ from dispatch regarding side effects?
3. What does SDK `BestEffortRetryStrategy` do?
4. Why do stacked retry layers cause retry storms?
5. Which KV requests are read-only/idempotent?
6. Does the SDK parse SQL++ automatically to detect SELECT?
7. What does `readonly(true)` achieve for a query?
8. Why doesn't `AmbiguousTimeoutException` prove a write rolled back?
9. Why does `UnambiguousTimeoutException` still require a budget?
10. Is `RequestCanceledException` an invitation to retry immediately?
11. How does `ENDPOINT_NOT_AVAILABLE` differ from `CollectionNotFound`?
12. When is `IndexNotFound` a transient state?
13. When does a missing index require fixing DDL?
14. Does `ParsingFailure` heal itself on retries?
15. Does `DocumentExists` prove the exact same earlier command succeeded?
16. Can `DocumentNotFound` be a normal domain state?
17. When is polling for a document's appearance valid business logic?
18. What must be re-read after a CAS mismatch?
19. Why shouldn't you fetch a new CAS and blindly apply an old decision?
20. Does CAS bind to one field or the entire document?
21. How does `PathMismatch` differ from `PathInvalid`?
22. Can `createPath()` create unintended fields from typos?
23. Does a failing multi-spec mutation commit partially?
24. How do atomicity and exactly-once across retries differ?
25. Why are `increment`/`arrayAppend` non-idempotent?
26. Why must an operation ID stay stable across retries?
27. What limitation does a `last_operation_id` marker have?
28. What does an authentication failure require instead of retries?
29. Why shouldn't business services auto-create collections?
30. What must be inspected on `DurabilityImpossible`?
31. Is it safe to silently downgrade durability to boost availability?
32. Which backoff and bounds should accompany `TemporaryFailure`?
33. How must the data model change on `ValueTooLarge`?
34. Does Spring `TransientDataAccessException` guarantee a write is safe to retry?
35. How should `OptimisticLockingFailureException` be handled?
36. Why inspect the exception cause chain?
37. Why avoid parsing `getMessage()` to decide retries?
38. How many total attempts does `Retry.backoff(2, ...)` make?
39. Which conditions must a retry filter check?
40. Why is `Mono.defer` crucial when retrying lookup + CAS?
41. Why never blindly retry an entire payment flow?
42. How does `onErrorResume` differ from `doOnError`?
43. Why is blocking sleep dangerous on a WebFlux event loop?
44. Which timings belong in an end-to-end retry budget?
45. How does jitter prevent thundering herds?
46. What role does a circuit breaker play?
47. When should you `STOP_AND_ESCALATE`?
48. How does GSI lag differ from KV exceptions?
49. Which metrics expose retry amplification?
50. What risk do side effects pose inside retried transaction callbacks?
51. Does cancelling a reactive publisher prove a write did not happen?
52. Why must ambiguous tests simulate response loss **after** potential commit?
53. Why never return raw `ErrorContext` to clients?
54. What types of tests does a sound recovery policy require?

## 39. References

1. [Couchbase Java SDK — Handling Errors](https://docs.couchbase.com/java-sdk/current/howtos/error-handling.html): request lifecycle, idempotency, `AmbiguousTimeout`/`UnambiguousTimeout`, `RequestCanceled`, `BestEffortRetryStrategy`, `RetryReason`, and Reactor retries.
2. [Couchbase Java SDK — Error Messages](https://docs.couchbase.com/java-sdk/current/ref/error-codes.html): KV/Query/Auth/Durability error groups, encoding, and decoding.
3. [Couchbase Java SDK — KV Data Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): GET/INSERT/REPLACE/CAS and retries.
4. [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): JSON path errors, multi-spec lookup/mutation atomicity.
5. [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): `QueryOptions.readonly`, query parameterization, and consistency.
6. [Couchbase Java SDK — Failure Considerations](https://docs.couchbase.com/java-sdk/3.12/concept-docs/durability-replication-failure-considerations.html): durability SyncWrites, replicas, and timeout ambiguity.
7. [Couchbase Java SDK — Distributed Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): transaction retries/commit outcomes and multi-document keys.
8. [Spring Data Couchbase — Template and Exception Translation](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): Template, direct SDK operations, `DataAccessException` translation.
9. [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Version`, `@Field`, type hints, and storage contracts.
10. [Spring Framework — DataAccessException](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/DataAccessException.html): hierarchy of transient, non-transient, and recoverable data access errors.
11. [Project Reactor — Error Handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html): `retryWhen`, retry exhaustion, and transient bursts.
12. [Project Reactor — RetryBackoffSpec](https://projectreactor.io/docs/core/release/api/reactor/util/retry/RetryBackoffSpec.html): jitter, max attempts, filter, and backoff settings.

> **Conclusion:** With Spring Data Couchbase and the Java SDK, **do not retry every exception**. Distinguish transient failures safe to retry, CAS conflicts requiring reload and state verification, ambiguous writes requiring reconciliation, path/schema/SQL++ failures requiring input fixes, and RBAC/index/bucket/durability issues requiring configuration or topology fixes. The SDK already retries internally; application retries help only when operations are idempotent or guarded by operation IDs, bounded by deadlines, backoff, jitter, and concurrency limits. **Data correctness and controlled recoverability matter far more than an apparent success rate achieved through unconditional resends.**
