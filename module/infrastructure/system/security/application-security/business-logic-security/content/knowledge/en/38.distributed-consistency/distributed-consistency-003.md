# Read after write behavior

## 1. When a write just succeeded yet reads still show stale state

In the **Distributed Consistency** chapter of the business logic security module, read-after-write behavior directly affects how users and services decide the next step.

Suppose a user cancels an order. The write API confirms the order transitioned to `CANCELLED`, yet an immediate GET hits a replica that has not received the change and still returns `CONFIRMED`. The user may click cancel again, an operator may continue processing the order, or another service may decide to ship based on stale data.

A wrong status on screen might merely cause confusion. However, if the system uses that same stale data to authorize a new side effect, the issue becomes a business logic vulnerability.

**Read after write behavior** is how a system handles reads that occur after a write, especially when the write has been confirmed successful while data has not yet synchronized to all read locations.

This lesson helps you:

- Distinguish read-your-writes from stronger consistency models and from invariant checks.
- Identify which replicas, caches, snapshots, and read models can return stale data.
- Design write responses, read routing, and version tokens to uphold read-after-write contracts.
- Protect sensitive operations even when the UI or projections still lag.
- Test disconnections, failovers, cache-reordering races, and multi-session reads.

## 2. Define the contract before choosing a solution

"Read after write" by itself may only describe an API call ordering. It does not specify what the system guarantees. A concrete contract must state which readers, which resources, and which conditions apply.

A common form is **read-your-writes**:

> After a write is confirmed per the contract, reads within the guaranteed scope must reflect that write or a newer state compatible with the authoritative history.

Example:

```text
Write: order_27 transitions to CANCELLED, version=42.
Guaranteed read: must not return order_27 version=41 as the current state.
```

Read-your-writes does not require reads to return the exact snapshot version 42. If another valid operation produces version 43, the newer result can be a valid answer.

Nor does it follow that every user and every service immediately sees the write. A session-scoped guarantee applies only when session context or version markers are propagated properly.

| Concept | Core meaning | What does NOT follow automatically |
| --- | --- | --- |
| Eventual consistency | Replicas can converge once changes are propagated and processed | A specific GET already sees the write that just finished |
| Read-your-writes | Readers within the guaranteed scope see their own writes | Every other session immediately sees the same state |
| Monotonic reads | A sequence of reads within the guaranteed scope does not regress to older observed history | The reader has seen all latest writes |
| Causal consistency | Causal relationships are preserved per the system model | All operations share a global real-time total order |
| Linearizability | Operations can be viewed as occurring at a point between invocation and response, respecting real-time order | Every business invariant is written correctly or all services share one transaction |

These concepts apply within the system and data scope protected by the protocol. A standalone `version` column does not automatically produce all of these guarantees.

## 3. At what milestone is a write confirmed?

Before demanding "reads see what was just written," you need to know what the write response actually confirms.

| Milestone | Example | What can be promised to be readable? |
| --- | --- | --- |
| Request just entered memory | API received body, not yet durably saved | Cannot treat business change as persisted yet |
| Command durably accepted | Work written to inbox or queue per contract | Acceptance status of command, not necessarily final outcome |
| Business transaction committed | Order state and command outcome saved in same transaction | Change committed at authoritative source, within committed durability limits |
| Projection processed event | Read model updated up to a specific milestone | Projection data at or after that milestone |
| External effect confirmed | Provider confirmed payment or refund | Known external outcome per reconciliation protocol |

Do not return "refunded" if you only recorded a refund request for a worker to process. A response like `202 Accepted` can fit asynchronous work, accompanied by a command ID and a status lookup location. HTTP status codes are part of the contract, not a substitute for defining business states.

Similarly, "transaction committed" does not automatically guarantee every replica, search index, or cache has updated. If the system requires that, an explicit mechanism is needed rather than relying on heuristic wait times.

In this lesson, the primary example assumes the write API confirms an order change only after the transaction at the authoritative source has committed. Side effects such as sending emails or processing refunds carry their own statuses.

## 4. Places that can produce stale reads

### 4.1. Replicas that have not applied the change

```mermaid
sequenceDiagram
    participant U as Client
    participant A as API
    participant P as Authoritative writer
    participant R as Read replica
    U->>A: Cancel order_27, expectedVersion=41
    A->>P: Transition state in transaction
    P-->>A: Commit, CANCELLED, version=42
    A-->>U: Success, version=42
    Note over P,R: Replication and apply still lagging
    U->>A: GET order_27
    A->>R: Read without version constraint
    R-->>A: CONFIRMED, version=41
    A-->>U: Returns stale state
```

Applications can process many requests per second within the replication lag window. Callers may intentionally exploit that lag window rather than merely encountering it by accident.

### 4.2. Caches not yet refreshed or repopulated out of order

Deleting the cache after a write does not automatically resolve every race:

```text
1. Read request A fetches version=41 from a lagged read source.
2. Write request B commits version=42.
3. B deletes cache.
4. A finishes late and writes version=41 back into cache.
```

The cache once again holds stale data even though invalidation ran. Cache update events can also arrive out of order: version 42 event gets processed before version 41 event.

You can use versioned cache updates, fencing mechanisms keeping a minimum watermark, or bypass the cache when freshness requirements are high. Comparing versions solely against an existing cache entry is insufficient if deleting the entry also erases the protection watermark and a stale read can refill the gap.

### 4.3. Read models and search indexes not yet processing events

In CQRS or outbox-based systems, a command may have committed while the projection remains at a previous version. Order detail pages and search listings may go through two different read models and thus observe different progress.

A lagging read model does not automatically mean the original transaction failed. Do not recreate an order or new payment merely because search does not show the result yet.

### 4.4. Snapshots and caches inside the application process itself

Even when reading the primary, a long-running transaction using an older snapshot can still fail to see new changes. ORMs, local caches, or a previously loaded object can also return stale data without issuing a new query.

"Read primary" is meaningful only when the read actually goes to the authoritative source and uses a sufficiently fresh read context per contract.

### 4.5. Failover and multi-writer setups

After failover, a node promoted to primary might not contain every previously confirmed write if replication and failover configuration allows losing acknowledged writes. That is a durability and data-history limit, not merely waiting for a replica to catch up.

In multi-writer models, identical local version numbers can represent two different histories. Do not compare version numbers as a total order unless the protocol guarantees they belong to the same authoritative history.

## 5. Distinguishing display bugs from authorization-of-effect bugs

A stale order list may be confusing. A shipment decision, price modification, or permission grant from stale data can break invariants.

| What is stale data used for? | Risk | Guardrail needed |
| --- | --- | --- |
| Displaying a just-edited name | User thinks save failed | Clear write response and reads with a version floor when needed |
| Showing a newly created order in search | User creates another because it looks missing | Command ID, processing state, idempotency, and proper lookup path |
| Deciding to ship a recently cancelled order | Creates an effect no longer permitted | Check state at authoritative source before issuing dispatch command |
| Accepting a price sent by a stale screen | Sells at an expired price or quote | Server verifies price, quote, and version per business rules |
| Checking permissions after revocation | Permits operations using revoked rights | Appropriate revocation policy and permission decision source |
| Checking remaining quota | Exceeds total quota via concurrent requests | Atomic updates, transactions, and invariants on authoritative source |

Improving read-your-writes for the UI is not enough to protect side effects from other sessions or other services. Conversely, properly enforcing invariants does not automatically eliminate UI status flickering. Design both layers for their respective purposes.

## 6. Write responses should carry progress evidence

After commit, the API can return the written resource or business result along with its identity and version:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": "ord-27",
  "state": "CANCELLED",
  "version": 42,
  "commandId": "cmd-801",
  "readToken": "<opaque-consistency-receipt>"
}
```

This is an example contract, not a mandatory field set for every API.

Clients can use this result to update the UI immediately and attach a minimum milestone to subsequent read requests. There is no need to force the client to guess whether replicas have synced or add a fixed `sleep`.

Important notes:

- Version and snapshot must come from the committed outcome, not values predicted before the transaction.
- If another write created version 43 before the GET, returning valid version 43 is acceptable instead of forcing version 42 back.
- If the API has only accepted the command, the response must reflect acceptance status, never fabricate a final outcome version.
- Business intent and command ID aid lookup when responses are lost; they are not access rights to the resource.
- A write response should not require immediately calling a replica that can return stale data and treating that stale result as "final confirmation."

The UI may temporarily retain the confirmed snapshot rather than regressing to a lower version. However, client-side retention does not replace backend guarantees and must not hide valid newer states such as a deleted resource.

## 7. Strategies for providing read-your-writes

### 7.1. Read at the authoritative source

A straightforward option is routing post-write reads to the exact primary or leader for that resource.

Preconditions:

- The write has been confirmed committed per contract.
- Routing identifies the exact shard, tenant, and current authoritative source.
- Not blocked by stale caches or stale snapshots at the application tier.
- Failover configuration preserves committed writes within the guaranteed scope.

In return, the primary bears additional read load. Not every analytical query or long list requires the same guarantee level as a recently modified transaction status page.

### 7.2. Pin reads to primary for a duration

After a write, the session is pinned to the primary for a short window. This can be a useful optimization, yet without a guaranteed replication-lag bound, pin expiration does not prove replicas have caught up.

Pinning to the same application instance is also insufficient if that instance still reads a lagged replica. Session pinning can break across device switches, lost cookies, region shifts, or handoffs to background jobs.

If used as part of a strict contract, pair it with progress milestones, fallbacks, or actually enforced staleness limits. A TTL based on average lag is merely a heuristic.

### 7.3. Read with a minimum version

Client or service passes a requirement:

```text
Read order_27, require at least version=42.
```

The read layer only returns data meeting that milestone within the same resource history. If caches or replicas have not reached the milestone, the system performs a bounded wait, routes to an appropriate source, or reports the requirement cannot yet be satisfied.

```text
cache version=41     -> insufficient, skip
replica version=41   -> insufficient
primary version=42   -> sufficient
replica version=43   -> sufficient if in same valid history
```

This is a **floor** on read progress, not an exact-version requirement. Nor does it guarantee seeing all latest changes across the whole system.

### 7.4. Wait for replica or projection to reach milestone

A system can return a replication or projection progress marker after a write. The read tier only uses a read source once it confirms that source has applied at least the corresponding marker.

Log, shard, or partition markers differ from a single resource's version. Do not compare markers from two different logs as shared integers. If an operation spans multiple scopes, a token or mechanism describing all required dependencies is needed.

Waiting must have deadlines and resource bounds. If a marker cannot be satisfied due to failover or outage, do not silently return stale data as though the contract were met.

### 7.5. Honestly return a syncing status

If the floor cannot be met and no suitable fallback source exists, the API can return a temporary error or not-ready status per contract, along with guidance on how to re-query.

This does not mean the write failed. The message must distinguish "unable to read up to required milestone yet" from "command was rejected." Clients must not create a new intent to handle a read error.

## 8. Designing safe version tokens and read receipts

### 8.1. Distinguish three easily confused identifiers

| Value | Purpose |
| --- | --- |
| `expectedVersion` | Condition to perform a mutation based on known version |
| `minVersion` | Minimum milestone a read result must satisfy |
| `idempotencyKey` or business intent ID | Identify retries of the same business intent |

Do not use `minVersion=42` as proof the caller is authorized to modify resource version 42. Do not use an idempotency key as a replication progress marker unless the system explicitly defines it as such.

### 8.2. Tokens must be bound to the right scope

A read receipt can conceptually represent fields:

```text
token_version
tenant_id
resource_type and resource_id
authoritative_history or routing epoch, if needed by the model
minimum_resource_version or replication marker
principal/session binding, per contract
audience
issued_at and expires_at
```

Tokens can be integrity-protected data or random references to server-side records. Do not put sensitive data inside a token just because clients do not need to parse it; encodings like Base64 are not encryption.

The server must still authenticate and check current authorization before returning data. A server-issued token does not waive authorization, allow switching tenants, or act as an access capability unless the system has an explicit capability design.

### 8.3. Do not let clients force unbounded waits

If accepting an arbitrary `minVersion` from query parameters, an attacker can request a huge value to force primary fallbacks, polling, or long-held connections.

Constrain:

- Token format, size, and valid value domain.
- Resource and history scope to which the token applies.
- Validity or provenance of the marker per contract.
- Read deadlines, polling counts, and fallback costs.
- Caller quotas and permissions.

An expired valid token does not prove the old write vanished. Authoritative reads, command-based lookups, or issuing a fresh receipt after verification can be used. Do not re-execute a command simply because an old read token is unusable.

### 8.4. Multiple resources need multiple milestones or a true common milestone

Order version 42 cannot be compared against wallet version 42. If a screen needs both order status and held funds, satisfying the order floor does not prove the wallet reflects the corresponding change.

Propagate required dependencies, use a suitable snapshot at the authoritative source, or explicitly accept and describe parts that may update asynchronously. Taking `max(version)` across independent resources does not create causal consistency.

Even for a single resource, comparing version numbers makes sense only if all relevant changes increment version properly and versions belong to the same authoritative history. A stale branch after failover must not be treated as newer just because it carries a large counter.

## 9. Read flow with a version floor

A conceptual flow:

```text
readOrder(request, authenticatedContext):
    receipt = parseAndValidateReadRequirement(request)
    resource = identifyRequestedResource(request)
    authorizeRead(authenticatedContext, resource)
    bindReceiptToAuthorizedScope(receipt, resource, authenticatedContext)

    deadline = boundedReadDeadline()
    floor = requiredProgress(receipt)

    cached = loadScopedCache(resource)
    if cached proves progress >= floor in the right history:
        return authorizedRepresentation(cached)

    candidate = readEligibleReplica(resource, deadline)
    if candidate proves progress >= floor in the right history:
        return authorizedRepresentation(candidate)

    if policyAllowsAuthoritativeFallback:
        current = readAuthoritativeSourceInFreshContext(resource, deadline)
        if current proves progress >= floor:
            return authorizedRepresentation(current)

    return readRequirementNotCurrentlySatisfied
```

This is pseudocode. Production systems must handle missing tokens, expired receipts, deleted resources, permission changes, and exceeded deadlines.

If waiting on a replica, base the wait on observed progress and a time budget, rather than `sleep 500ms` assuming data is fresh.

You do not necessarily have to try every tier for every request. For critical operations, routing directly to the authoritative source can be simpler and easier to verify than a complex cache–replica–fallback chain.

### 9.1. `404` must also be interpreted carefully

After creating a resource successfully, a replica that has not yet seen it may return `404`. That "not seen yet" result does not prove the resource does not exist at the authoritative source.

When a floor or creation receipt is present, do not treat negative caches or replica absence as the final answer unless you prove the read source has reached the required milestone.

Conversely, a resource may genuinely be deleted after a write. A tombstone or appropriate progress evidence at the authoritative source can indicate history has passed the required milestone and the resource no longer exists. In that case, a not-found response per contract may be right.

Do not force every post-create read to return the resource forever. Nor should tombstones or receipt errors leak the existence of a resource the caller is not permitted to know about.

## 10. Business decision points must have their own guardrails

Suppose fulfillment reads a replica and sees the order still `CONFIRMED`, while the user already cancelled at version 42. That stale read must not lead straight to an external shipment command.

A conditional state transition at the authoritative source can arbitrate:

```sql
BEGIN;

UPDATE purchase_order
SET state = 'SHIP_PENDING',
    version = version + 1
WHERE tenant_id = :tenantId
  AND id = :orderId
  AND state = 'CONFIRMED'
  AND version = :expectedVersion
RETURNING id, state, version;

-- Only if UPDATE returns exactly one row:
-- write the shipment command to outbox in the same transaction.
-- If no row returned, do not issue dispatch command from stale read data.

COMMIT;
```

This example only illustrates the state-transition guardrail. The system must still verify service authorization, payment conditions, addresses, quotas, and required business invariants.

If the order is already `CANCELLED` at version 42, a command based on `CONFIRMED` version 41 will not update successfully. This protects side effects even when the caller lacks read-your-writes.

Once a shipment command has been accepted, subsequent cancellation must follow the system's state machine and coordination mechanisms. Outbox does not pull back a shipped parcel; external side effects still need idempotency, reconciliation, and appropriate compensation policies.

### 10.1. Permission revocation extends beyond the editor's session

An administrator revoking a permission and seeing the updated configuration does not prove requests in other sessions have stopped using the old permission. The administrator's read-your-writes is not a system-wide revocation guarantee.

If the business requires revoked permissions to take effect before an effect-producing step, the authorization path must use sources and protocols meeting that requirement. If permission caching with bounded lag is allowed, the lag bound and impact must be an explicit policy, not an accidental consequence of replication lag.

### 10.2. Prices and approvals must bind to the proper version

One screen reading the new price does not prevent another request from submitting an old price. The backend must fetch the authoritative price or validate the quote, expiration, and approved version.

Similarly, an approval decision for old content must not apply to a request whose amount changed merely because a projection still shows `APPROVED`. Invariants must bind decisions to the exact business object and version.

## 11. Retries, lost responses, and asynchronous processes

### 11.1. Do not use a stale read to conclude a write failed

```text
1. Order-creation command commits successfully.
2. Response is lost.
3. Client searches for the order on a lagged search index and finds nothing.
4. Client creates a new command with a new intent.
```

Without invariants or idempotency, two orders can be created. The safe path is retaining the original intent identity, retrying per contract, or querying on an authoritative path.

Negative search results and timeouts are not evidence that the transaction rolled back.

### 11.2. Track commands rather than guessing outcomes from projections

For asynchronous workflows, command status can be provided:

```text
ACCEPTED -> PROCESSING -> COMPLETED
                       -> REJECTED
                       -> UNKNOWN / RECONCILING, if outcome is undetermined
```

Command status and related resource state must have clear meanings. An accepted command does not mean a payment gateway captured funds; a projection missing an event does not mean the command was rejected.

Command status also needs a sufficiently reliable read contract. If the status endpoint itself reads an overly stale replica without a floor or fallback, it can repeat the exact same issue.

### 11.3. Duplicate and out-of-order event delivery

Workers updating projections must detect duplicate events, preserve proper ordering within the same aggregate, or handle versions per protocol. Blindly overwriting state from every later-arriving event without checking versions can regress a projection from `CANCELLED` back to `CONFIRMED`.

Not every event can be dropped upon seeing a lower version. For delta events, arbitrarily dropping an event can corrupt totals; gap detection, replay, or proper reconstruction is needed. Distinguish snapshot events from cumulative change events before choosing an update algorithm.

A read floor does not fix a miscomputed projection. Version progress has value only when the pipeline guarantees all corresponding changes were completely and accurately applied.

## 12. Choosing guarantees by read path type

| Read path | Guarantee that may be needed | Reason |
| --- | --- | --- |
| Detail page immediately after editing resource | Read-your-writes or version floor | Avoid confirming success then displaying regression |
| Checking payment outcome after timeout | Authoritative source or command status satisfying receipt | Avoid recreating effects from misinterpreting as failed |
| Low-sensitivity search listings | Eventual consistency may be acceptable | Declare appropriate lag; do not use as authorization barrier |
| Analytical reports | Snapshot or declared lag per reporting requirements | Do not assume real-time data |
| Decisions to debit, reserve, or ship | Authoritative check and invariants at effect-creation step | Fresh display data alone does not stop races |
| Authorization after permission revocation | Permission consistency policy matching specific risk | Revoker's RYW does not cover other sessions |
| Screens combining multiple dependent aggregates | Progress evidence for all dependencies or suitable snapshot | One separate version does not prove the whole screen is consistent |

You do not need to route every GET to primary if the business tolerates lagged data. Nor should you apply eventual consistency to a sensitive authorization check merely because the endpoint uses HTTP GET.

Choices must depend on the impact of read data, scope of guarantee, and behavior when unmet. "Replicas usually lag only a few milliseconds" is an operational observation, not a security invariant.

## 13. Read-after-write test matrix

Assume the resource has versions increasing along an authoritative history and write responses return a receipt for the committed milestone:

| Test case | Outcome to observe |
| --- | --- |
| Write version 42 then read from replica still at 41 | Do not return 41 as satisfying floor 42 |
| Cache 41, replica 42 | Bypass stale cache and return sufficiently fresh source |
| Cache 43 in same history, floor 42 | May validly return 43 |
| Same version number but token belongs to another resource | Do not misapply floor or read wrong resource |
| Token from another tenant or unauthorized caller | Reject per policy; do not leak data |
| Client supplies huge self-chosen `minVersion` | Do not wait infinitely or trigger unbounded fallback |
| Waiting on replica hits deadline | Return unsatisfied status or fallback per contract; do not pretend success with stale copy |
| Cache populated with version 41 after invalidation of 42 | Does not break floored read guarantee; cache mechanism handles race per design |
| Snapshot event 42 arrives before snapshot 41 | Projection does not regress to 41 |
| Delta events duplicated or have gaps | Totals are neither double-counted nor missing changes |
| Immediately after create, replica returns not found | Do not treat absence before reaching milestone as proof create failed |
| Resource validly deleted at newer version | May return not found with progress evidence and proper authorization policy |
| Switch app instance or region after write | Receipt and routing preserve the committed guarantee scope |
| Switch device when contract is session-scoped | Do not mistakenly assert global guarantee; provide authoritative lookup path when needed |
| Read primary inside stale snapshot transaction | Test detects floor is unmet and opens fresh read context |
| Failover after confirmed write | Behavior matches committed durability and history; no blind version comparison |
| Write response lost then missing from search | Retry same intent or query; do not create second side effect |
| Fulfillment reads pre-cancellation state | Conditional update at authoritative source blocks invalid dispatch command |
| Permission revoked then request arrives from another session | Matches revocation policy, not relying solely on admin's RYW |
| Receipt expires though command already committed | Do not re-execute command as a new intent |
| Another write creates version 43 before GET | Returns valid newer state; does not force reverting to 42 |
| Screen reads order meeting floor while wallet not updated | Do not claim all dependencies are consistent without evidence |

Tests should actively hold back replication, projections, or consumers at a milestone to reproduce lag. Use synchronization barriers for cache races and concurrent operations, rather than waiting a random duration hoping to hit stale data.

Inspect responses, chosen read source, returned version, count of durable side effects, and final invariants. A screen looking right after a few seconds does not prove no invalid transaction occurred during that lag window.

## 14. Operational observability and cost management

Useful signals:

- Replication and projection lag along scopes meaningful to routing.
- Count of cache or replica misses failing the floor.
- Fallback rate to authoritative source and latency of receipted reads.
- Timeouts while waiting for progress, expired receipts, or unusable markers.
- Reads detected regressing in version within the same session or aggregate.
- State-transition conflict counts caused by callers acting on stale data.
- Command retries and invariants blocking duplicate effects after read errors.

Do not place individual tokens, order IDs, or session IDs as unbounded-cardinality metric labels. Logs should correlate requests, commands, and progress without storing access tokens or unnecessary sensitive payloads.

Heavy fallback to primary can overload it when replicas lag. Use deadlines, quotas, concurrency limits, and proper load-shedding strategies. For requests with committed floors, load shedding must not silently return an older version; return an explicit temporary error or prioritize sensitive read paths per policy.

Read policies and cost must be monitored together. Looking only at average response time can hide very slow fallbacks or requests served at the wrong consistency level.

## 15. Sample contract and key takeaways

An illustrative contract for an order detail page after a command:

```text
Write confirmation:
  Return order change result only after commit at the authoritative source.
  Response includes command ID, state, and written version.

Read-after-write scope:
  Applies to the exact tenant and order when a valid read receipt is supplied.
  Caller must still hold current authorization.

Read requirement:
  Do not return a version below the receipt's milestone as satisfying the contract.
  May return a newer state within the same authoritative history.

Routing:
  Use cache/replica when proven to have reached the milestone.
  Bounded wait or fallback to an appropriate source.

When unmet:
  Distinguish read-not-caught-up errors from failed commands.
  Do not ask clients to recreate business intents.

Sensitive side effects:
  Check permissions, state, version, and invariants at the effect-granting point.
  Do not issue commands from an insufficiently trusted projection.

Recovery:
  Retries reuse the same intent; provide lookup path when responses are lost.
  Failover, resource deletion, and receipt expiration have explicit policies.
```

Read-your-writes prevents a system from immediately contradicting a change it just confirmed to a user. Yet protecting business logic requires an extra principle: **stale read data must never become permission to create new side effects**. Combine write-confirmation contracts, read-progress evidence, and invariant guardrails at the authoritative source so lagging replicas or caches cannot turn into avenues for business logic abuse.
