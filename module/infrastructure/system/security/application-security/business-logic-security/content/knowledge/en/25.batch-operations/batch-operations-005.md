# Batch size restriction: limiting batch size by cost and business rules

In the **Batch Operations** chapter, batch size restriction is limiting the amount of work a single batch request or task is permitted to introduce into the system. Size is not just the count of IDs in JSON; it can also be input payload size, the number of objects actually affected, the number of expanded relationships, and the cost of calling other systems.

In the Business Logic Security module, an oversized batch can exhaust resources, hold locks for too long, consume quotas, or cause a workflow to miss permission and state checks. Splitting one request into multiple batches can also exceed cumulative limits if the system only checks each individual request in isolation.

This lesson uses an expense-request batch approval example. Limit numbers are strictly illustrative of the contract, not performance benchmark results or recommendations to apply verbatim to every system.

After this lesson, you will be able to:

- Distinguish item-count limits from payload size, processing cost, and business quota limits.
- Place checks at the right stage, before allocating resources or creating effects.
- Preserve per-object authorization, version, and snapshot checks within a batch.
- Clearly define atomicity when splitting chunks or processing in the background.
- Design retries and idempotency so completed items are not repeated.
- Test duplicate batches, cross-tenant batches, concurrent requests, and limits spanning multiple batches.

## 1. A syntactically valid batch can still cause major impact

Suppose an endpoint accepts an array of requests to approve. Each item has only an ID and a few version preconditions, yet one request could contain tens of thousands of items.

If the system loads the entire data graph, checks permissions, holds locks, and writes audits in one long transaction, that request can:

- Consume excessive memory and database connections.
- Hold locks that force other valid operations to wait.
- Trigger numerous calls to policy engines or dependent services.
- Generate huge volumes of events, notifications, or follow-up jobs.
- Make recovery, retries, and outcome explanation hard to control.

Business risks are equally critical. An implementation might check permissions on the first item, skip not-found items, or continue after errors and still report the entire batch succeeded. Large batch sizes often make these shortcuts harder to detect.

Batch limits constrain the scope of a single execution. They do not replace per-item authorization, transactions, or aggregate quotas.

## 2. Multiple independent limit types exist

| Limit | What does it protect? | Illustrative example |
| --- | --- | --- |
| Request payload size | Input ingestion and parsing resources | Decoded body at most 64 KiB |
| Raw item count | Number of elements to ingest and validate | From 1 to 50 items |
| Distinct object count | Actual business work scope | Reject two items for the same request in a batch |
| Depth and nested data | Parser and processing graph resources | Accept only narrow command schemas with structural bounds |
| Weighted cost | Uneven work across items | Total estimated cost within processing budget |
| Pending or running batch count | Fairness and processing capacity | Limits per actor, tenant, and system |
| Whole-job scope | Total work even when split into chunks | Job has maximum item count and deadline |
| Business quota | Permitted value or resource usage | Total approved amount in period per policy |

A small body can still reference an object with a vast number of child elements. A batch with only a few items can still exhaust a budget if each item carries a large amount.

Limits must be set from authoritative configuration data. Clients may suggest batch or page sizes, but cannot raise the ceiling with `limit`, `adminMode`, or `unlimited=true`.

## 3. Example contract for batch approval

Suppose the endpoint chooses:

- At most 50 items per request.
- Each item is an approval intent on a specific request and snapshot.
- Duplicate request IDs or client item IDs are disallowed within the same batch.
- The actor must be authorized and eligible on every request.
- This batch uses all-or-nothing semantics where either all succeed or no approval decision commits.
- Value and quota limits are still checked using server-side data.

```http
POST /expense-requests/batch-approve
Idempotency-Key: batch-approve-20261122-01
Content-Type: application/json

{
  "items": [
    {
      "clientItemId": "item-1",
      "requestId": "expense-17",
      "expectedVersion": 7,
      "expectedSnapshotId": "snapshot-3"
    },
    {
      "clientItemId": "item-2",
      "requestId": "expense-18",
      "expectedVersion": 4,
      "expectedSnapshotId": "snapshot-2"
    }
  ]
}
```

The HTTP example uses readable IDs; the Java code later uses UUIDs as an illustrative representation. Real contracts must standardize on one format.

Do not trust a client-declared `itemCount` as the sole basis. The server counts the actual array. Do not accept target state, approver, arbitrary amount, or arbitrary limit inside each item.

The example's 50-item limit does not guarantee a 50-item transaction is always fast enough. Measure with real query counts, relationships, and effects, then adjust policy accordingly.

## 4. Validate early, without skipping execution-time checks

A pipeline might look like:

```mermaid
flowchart TD
    A["Connection and input size limits"] --> B["Parser with structure and item-count limits"]
    B --> C["Authenticate actor and tenant"]
    C --> D["Validate item count, duplicates, and command schema"]
    D --> E["Admission and processing resource checks"]
    E --> F["Load scoped data, evaluate per-item permissions"]
    F --> G["Check cost, state, quota, and version"]
    G --> H["Execute under promised atomicity"]
    H --> R["Durable outcome, audit, and safe retry"]
```

Size headers can support early rejection, but actual bytes read must be bounded by the system's HTTP mechanism. Do not trust a small declared header value when the data stream continues past the ceiling.

If compression is supported, wire size limits and post-decompression size limits must be enforced separately. Limiting only compressed bytes does not protect the parser from an oversized decompressed payload.

Checking item count after materializing a massive array still blocks business logic, but leaves the parsing stage unprotected. Enforce body caps and parser limits, or bounded streaming reads if supported by the platform.

Re-check the batch contract at the service layer as well. Calls from workers, imports, or internal tests may bypass the HTTP gateway, so never rely on one outer layer as the sole safeguard.

## 5. Java illustration: limiting item count before expanding work

The code uses Java 16+ records. It only validates the structure of a batch already bounded by the parser; it does not replace payload caps, object authorization, or transactions.

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

record ApprovalItem(
        UUID clientItemId,
        UUID requestId,
        long expectedVersion,
        UUID expectedSnapshotId) {
}

final class BatchApprovalInput {
    private static final int MAX_ITEMS = 50;

    private BatchApprovalInput() {
    }

    static List<ApprovalItem> validateAndCopy(List<ApprovalItem> rawItems) {
        Objects.requireNonNull(rawItems);
        require(!rawItems.isEmpty(), "BATCH_EMPTY");
        require(rawItems.size() <= MAX_ITEMS, "BATCH_ITEM_LIMIT_EXCEEDED");

        Set<UUID> requestIds = new HashSet<>();
        Set<UUID> clientItemIds = new HashSet<>();
        List<ApprovalItem> accepted = new ArrayList<>(rawItems.size());

        for (ApprovalItem item : rawItems) {
            require(item != null, "NULL_BATCH_ITEM");
            require(item.clientItemId() != null
                    && item.requestId() != null
                    && item.expectedSnapshotId() != null,
                    "MISSING_ITEM_REFERENCE");
            require(item.expectedVersion() >= 0, "INVALID_VERSION");
            require(clientItemIds.add(item.clientItemId()),
                    "DUPLICATE_CLIENT_ITEM_ID");
            require(requestIds.add(item.requestId()),
                    "DUPLICATE_REQUEST_ID");
            accepted.add(item);
        }

        return List.copyOf(accepted);
    }

    private static void require(boolean valid, String code) {
        if (!valid) {
            throw new IllegalArgumentException(code);
        }
    }
}
```

The raw element count is checked before building ID sets. If a client sends thousands of copies of the same ID, counting only after deduplication will fail to reflect input ingestion and validation cost.

The example assumes the list is produced by the request parser and not mutated concurrently by another thread. When handing the command off to background processing, keep immutable copies and stable identifiers rather than sharing a collection that can still be modified.

`expectedVersion` and snapshot are only proposed preconditions. They do not prove the request belongs to the tenant or that the actor is allowed to approve it. The illustrative exceptions must be mapped to API errors per contract.

## 6. Duplicates, implicit expansion, and weighted cost

Item-count limits must go hand in hand with rules on the objects actually affected.

For example, a single item might contain:

```text
customerId → all records of the customer
folderId → every document inside
filter = all pending requests
includeChildren = true
```

A 10-item array can expand into tens of thousands of objects. If the endpoint only supports explicit IDs, the schema must reject undefined expansion mechanisms. If the business requires them, bound the expanded result set and its corresponding cost.

You can model this as:

```text
cost(batch) = sum of estimatedCost(item)
cost(batch) <= processingBudget
```

Cost is computed from a server-side model, not from a client-supplied `estimatedCost=1`. It can reflect row counts, relationships, permission checks, or dependent calls.

An estimate is not a guarantee of actual execution cost. Enforce expansion ceilings, call counts, and runtime resource caps; if forced to halt, outcomes must preserve atomicity and committed state rather than reporting everything finished.

When child objects can grow concurrently, use snapshots, versions, or appropriate read mechanisms so the execution set does not unexpectedly expand beyond the bounded set.

## 7. Size limits do not replace per-item authorization

Even a small batch can still contain:

- A request from another tenant.
- An item outside the permitted department.
- A request created by the reviewer themselves.
- An already-canceled or already-decided object.
- A snapshot that no longer matches current content.

Data-loading queries must preserve tenant and relationship bounds:

```sql
SELECT id, department_id, requested_by_person_id,
       state, version, content_snapshot_id, amount, currency
FROM expense_request
WHERE tenant_id = :authorized_tenant_id
  AND id IN (:bound_request_ids);
```

The ID list must be bound using an appropriate parameterization mechanism. After loading, check each object against policy; never apply the first item's authorization to the entire batch.

If the record count does not match the requested set, do not silently skip missing items and report batch success. Under this example's all-or-nothing contract, the batch must produce no decisions when any item lacks established authority.

Do not run global queries to disclose to an unauthorized caller exactly which items exist in another tenant. Any errors and per-item outcomes must follow the resource-disclosure policy.

## 8. Choose atomicity before chunking

There are two common contracts:

| Contract | Meaning | What must be ensured |
| --- | --- | --- |
| All or nothing | Either all items are valid and commit together, or no business changes occur in the batch | Appropriate transaction boundaries and required data |
| Partial success | Each item or group commits independently per contract | Durable per-item outcomes and retries that do not repeat finished items |

For the example approval batch:

```text
BEGIN TRANSACTION
  load and protect scoped requests in consistent lock order
  verify all items, permissions, state, version, and snapshot
  check value limits and related quotas
  write decisions and perform conditional status updates
  write audit, outbox, and batch outcome
COMMIT
```

If 1,000 items are split into 20 transactions and committed piecewise, the result is no longer an all-or-nothing transaction for 1,000 items. A final error response does not automatically roll back earlier commits when a later chunk fails.

Therefore, small size limits help keep an atomic contract feasible. If large jobs are needed, design an explicit job and partial-outcome contract, or another appropriate business mechanism.

Compensation is also not equivalent to rollback: a notification or external effect that has already occurred may not be revocable simply by flipping a status column back.

## 9. Splitting into multiple batches must not reset business quotas

Splitting one large batch into several smaller batches is legitimate usage when clients need to obey technical limits. It becomes a rule-bypass path if each batch makes the system forget a limit meant to span multiple calls.

For example:

```text
max 50 items per request
differs from
an actor may only approve up to a certain total value per period
```

If only the sum within each batch is checked, an actor can send consecutive or concurrent batches to exceed the cumulative limit. Amounts must come from verified requests and currencies, never from a self-declared total in the body.

Limits may be needed at multiple levels:

- Requests or jobs per actor.
- Pending and running jobs per tenant.
- Total value processed within a period per policy.
- Shared resources such as budgets, reservations, or organizational quotas.
- Groups of related intents if business rules forbid transaction splitting (structuring).

Checking and consuming limits need a consistent mechanism across requests and instances. Two batches both reading "enough quota left" must not jointly exceed the limit at commit.

Separate business quotas for accepted effects from anti-abuse limits based on attempts or validation cost. A batch full of invalid items may consume no approval limit yet still require rate and processing-resource limits.

## 10. Batch-level and item-level idempotency

If the server commits and the client loses the response, a retry must not create additional decisions or re-charge quotas as a new batch.

Key scope can include tenant, actor, and operation type. The fingerprint must bind the item set, versions, snapshots, and all meaningful command data.

Whether order is part of the intent must be defined. If items are independent and order is meaningless, normalization via a stable rule is possible. If order determines resource allocation or outcomes, never reorder when comparing.

| Scenario | Behavior to uphold |
| --- | --- |
| Same key, same committed batch | Return corresponding outcome per current permissions; do not re-run |
| Same key, changed items, snapshot, or meaningful atomicity | Reject reusing the key for a different intent |
| Different key containing already-approved objects | State machine and decision constraints prevent duplicate effects |
| Partial-success job restarts | Identify committed items; do not re-execute those parts |
| Uncommitted and rolled-back batch | Never return success from an ineffective outcome |

With partial processing, durable per-item identifiers and outcomes are needed, usually linked via batch ID and client item ID or corresponding operation. Storing only a batch-accepted flag is not enough to know 15 items committed before a worker stopped.

An idempotency key does not allow exceeding batch size or bypassing permissions. Long-term constraints on objects must still hold after the key record's retention expires.

## 11. Asynchronous jobs must bound total work

Putting a batch in a queue does not make the cost disappear. Bounding only the active chunk without bounding the whole job still lets an actor enqueue an unbounded amount of work.

A job must define:

```text
total item count or accepted work scope
chunk size and concurrency level
time-to-live or deadline
pending and running job limits
processing budget, retry count, and stop conditions
permissions to read results, cancel, or resume
```

If accepting file uploads, limit both size and actual line count, validate structure, and restrict supported decompression formats. To uphold an all-or-nothing contract, do not start committing early lines before knowing whether the end of the file exceeds limits or is invalid, unless another appropriate atomic design is in place.

For filter-based selection, define whether the item set is static or dynamic. A job for "all pending requests" can keep pulling in unexpected new records if the query re-runs without boundaries.

You can freeze a bounded set of IDs or snapshots while still checking permissions and state at the job's effective boundary. Never let pagination turn a small request into unbounded processing.

`202 Accepted` only indicates the work was accepted per contract, not that every item succeeded. Jobs need queryable states and outcomes within the proper scope.

## 12. Fan-out and downstream dependency limits

One item can spawn many downstream tasks: writing audits, sending notifications, checking policies, generating documents, or calling external systems. Account for that fan-out when choosing batch ceilings.

Do not spawn unbounded futures or threads for every item simply because the request passed the item-count check. Concurrency must be capped to match connection pools, workers, and downstream limits.

Control layers can include:

- Limits on concurrent in-flight calls.
- Queued work limits per tenant and system-wide.
- Controlled timeouts and retries per dependency type.
- Backpressure mechanisms to avoid accepting beyond committed capacity.
- Outbox and deduplicating consumers for post-commit effects.

Never hold database locks while waiting for a batch of external APIs to respond. If business logic requires distributed effects, design explicit operations and intermediate states instead of assuming a local transaction spans every system.

A timeout does not prove the external side did not execute. Retries must resume the exact operation and never multiply side effects merely because the batch was re-partitioned.

## 13. Limit responses and outcomes must not be ambiguous

For a batch exceeding item count, a domain error code can be returned such as:

```json
{
  "code": "BATCH_ITEM_LIMIT_EXCEEDED",
  "maxItems": 50
}
```

Publishing the item limit in the contract helps clients split batches. There is no need to load another tenant's objects or return private data to explain a size error.

Distinguish error categories:

| Category | Meaning to convey |
| --- | --- |
| Payload too large | HTTP `413` may fit the payload contract |
| Too many items or invalid batch structure | Consistent API input or domain code |
| Rate or admission quota exceeded | Corresponding limit response, with retry guidance when determinable |
| Item unauthorized or not found in scope | Do not disclose out-of-scope data |
| Incompatible version or state | Business conflict needing resolution, not blind retries |
| Transient error after admission | Identifier to query or retry the same intent |

Never silently truncate to the first 50 items and report success for the entire input. If an endpoint supports partial processing, return explicit outcomes and identifiers for each item per contract.

Succeeded, failed, and pending item counts must accurately reflect the work accepted and committed. A batch rejected at schema validation should not fabricate hundreds of item results as though per-object authorization had been evaluated.

## 14. Configuration, cost measurement, and audit

Limits must be based on real work, not just a convenient UI number. Measure cases with high relationship counts, query counts, and effects within the supported scope.

Useful metrics:

- Raw item count and distinct object count.
- Ingress bytes, post-decompression bytes, and data depth where relevant.
- Query counts, dependency calls, and fan-out work items.
- Lock wait duration, transaction duration, and queue depth.
- Rejected batches, partially succeeded batches, and jobs exceeding deadlines.
- Cost by actor, tenant, and operation type.

Never take one fast 50-item test run as proof for all inputs. Items with identical input shapes can have vastly different processing costs.

If limits vary by tenant or administrative job, read them from server policy and keep finite resource ceilings. Never let the client self-declare role or tier to raise limits.

Audits should link actor, tenant, batch ID, command type, item count, limit policy, individual operations, and committed outcomes as needed. Never log full payloads, credentials, or out-of-scope object data just for batch counting.

## 15. Testing input limits and work expansion

| Test case | Result to uphold |
| --- | --- |
| Empty array | Reject per contract, create no meaningless job |
| One valid item | Serve as a genuinely succeeding positive control |
| Exactly at maximum | Process cleanly when all other conditions are valid |
| Exceeding limit by one item | Reject before disallowed work begins |
| Many copies of the same ID | Do not reduce accounted cost merely via post-ingestion deduplication |
| Duplicate client item ID with different request IDs | Do not mis-map outcomes or retries |
| Small body referencing many child objects | Expansion ceiling or cost cap remains effective |
| Oversized body or declared metadata lower than reality | Does not exceed system read and parser ceilings |
| Decompression bomb if compression supported | Post-decompression ceiling remains effective |
| Deep payload or unsupported expansion fields | Does not build a work graph outside the schema |
| Client sends large `limit` or bypass flag | Does not alter server policy |
| Endpoint accepting filter instead of ID list | Total job scope and expanded data remain bounded |

Observe how far the parser, repository, and worker actually ran. Merely asserting an error at the end does not prove an oversized request was blocked before consuming disallowed resources.

Memory or timing tests need environment-appropriate criteria. Prefer structural evidence such as byte caps, item counts, call counts, and concurrency levels; do not rely on an arbitrary timing threshold as the sole oracle.

## 16. Testing per-item authorization, state, and quota

Prepare a batch containing items with independently controlled states and permissions:

| Test case | Result to uphold |
| --- | --- |
| All items valid tenant, permission, snapshot, and version | Batch valid under chosen atomicity |
| One item in another tenant | Do not process that item or leak out-of-scope data |
| First item valid, later item outside department | Does not inherit first item's permission |
| One request created by the reviewer themselves | Non-self-approval rule still applies |
| One item already canceled or decided | Do not skip it and report full batch success |
| One snapshot mismatch | Do not approve new content using stale evidence |
| Total value exceeds quota though each item is below limit | Blocked by authoritative aggregate limit |
| Splitting into multiple batches below item-count ceiling | Cross-batch quota is not reset |
| Same actor across multiple devices or instances | Actor-level limit is not multiplied per client |
| Large job split into multiple chunks | Total scope and atomicity reflect the contract |

For all-or-nothing batches, verify every object and quota remains unchanged when a mandatory condition fails. For partial batches, verify precisely which items committed and which can be retried.

Expectations must be grounded in business rules and independent fixtures, rather than merely counting what the production handler returned and treating it as correct.

## 17. Testing concurrency, retries, and mid-step failures

| Scenario | Invariant or behavior to uphold |
| --- | --- |
| Two batches sharing remaining quota | Total consumption does not exceed limit after commit |
| Two batches with overlapping items | Do not record two invariant-violating decisions for the same task |
| Same key arriving concurrently | Only one execution authority granted for the same intent |
| Lost response after commit | Replay does not deduct quota or create extra effects |
| Worker stops partway in partial mode | Restart does not re-execute already-committed items |
| Mid-batch failure in atomic batch | Local data must roll back completely |
| Failure sending outbox or notification after commit | Retrying delivery does not re-run the business decision |
| Permission or state changes while job waits | Behavior aligns with defined effective boundary |
| Child data grows after cost calculation | Work does not expand beyond contract unchecked |
| Multiple jobs accepted across instances | Pending and running job ceilings still obey policy |

Oracles must observe decisions, states, versions, quota ledgers, reservations if any, jobs, per-item results, outbox, and calls to fake providers. An error response is insufficient if an effect already occurred earlier.

Use execution schedules with synchronization points and appropriate storage to create real contention. Mocking a quota balance or calling two batches sequentially does not prove quota reservation is atomic.

Distinguish logs of rejected attempts from success audits. Never let batch summary numbers make unrun items look validly processed.

## 18. How to establish batch size restrictions for an operation

1. Identify the unit of work, actually affected objects, and implicit expansion paths.
2. Set ceilings on payload size, parser, raw item count, distinct objects, and nested data.
3. Define processing cost, fan-out, concurrency levels, and whole-job limits.
4. Choose atomicity before deciding to chunk or enqueue.
5. Verify per-item authorization, tenant, state, version, and snapshot.
6. Protect business quotas across requests using authoritative data and consistent mechanisms.
7. Design keys, item identities, and durable outcomes so retries never re-run effects.
8. Return clear errors or statuses; never truncate batches or drop items silently.
9. Measure real work, audit full scope, and test boundaries alongside concurrent schedules.

Batch limits are effective when they bound actual workload and business consequences rather than merely the length of an array. Input ceilings, per-item authorization, cumulative quotas, and commit boundaries must hold together even if callers split batches, retry, or offload work to background processing.
