# Eventual consistency risk: when stale data authorizes business actions

## 1. How does eventual consistency affect business logic security?

In the **Distributed Consistency** chapter, eventual consistency describes a form of guarantee in which replicas may differ temporarily and then converge according to the protocol once synchronization conditions are met. This does not automatically guarantee that every read is the latest, every event arrives in order, or data synchronizes within a fixed time bound.

Security risk arises when a stale copy is used to authorize an action that is no longer valid: shipping goods after an order was cancelled, reading a document after permissions were revoked, redeeming a voucher more times than allowed, or applying an expired price.

Within the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, the central question is:

> Which business invariant can a decision based on lagged data violate, and which service holds authority to finalize that decision?

An analytics page lagging by a few seconds may be acceptable. An API using that same replica to authorize payment or shipment needs a different contract. Display latency and authorization to execute side effects are two requirements that must be defined separately.

## 2. Data convergence is not enough to protect invariants

### 2.1. Safety and liveness

Two properties to distinguish:

| Property | Question | Example |
| --- | --- | --- |
| Safety | Does a prohibited action ever occur? | Is a shipment created for an order where a cancellation operation already won decision authority? |
| Liveness | Does a valid operation reach an outcome? | Does an accepted order leave the pending state once the system recovers? |

A system can converge to `CANCELLED` on every screen yet have already dispatched the parcel beforehand. Identical final data does not reverse real-world side effects. Similarly, two regions both granting a "once per person" benefit and then merging into `used = true` still does not erase the two benefits already granted.

Conversely, rejecting every action when information is incomplete preserves safety but prevents operations from progressing. The design must explicitly state when to wait, when to reject, and how to recover after failure.

### 2.2. Do not assume a fixed latency bound

An ordinarily observed latency of 100 ms does not mean every replica is fresh within 100 ms. Messages can be retried, sit in a dead-letter queue, be processed out of order, or stall at an unhealthy consumer. During a network partition, lag can last much longer.

If the business requires a hard bound, the system must have a mechanism to prove that condition and a fallback for when it cannot be proved. An average latency chart is not proof that a specific object's data is fresh enough for the current operation.

## 3. Scenario: order cancelled, yet the warehouse still sees it as approved

Suppose the order service owns order state. The warehouse service maintains a projection to find orders ready for processing:

| Time | Authoritative order state source | Warehouse projection |
| --- | --- | --- |
| T0 | `APPROVED`, version 17 | `APPROVED`, version 17 |
| T1 | Valid cancel request commits: `CANCELLED`, version 18 | Has not received event yet, still at version 17 |
| T2 | Still `CANCELLED` | Worker reads `APPROVED` and calls carrier |
| T3 | `CANCELLED` | Receives version 18, updates to `CANCELLED` |

At T3, both places have converged, yet the rule "a successfully cancelled order must not be granted a new shipment authorization" has been broken.

An error-prone handler snippet:

```text
order = fulfillment_projection.find(order_id)
if order.status == APPROVED:
    carrier.create_shipment(order)
```

Signing the `OrderApproved` event does not solve freshness. That event may be authentic and once true, yet the authorization inferred from it is no longer valid at T2.

Even calling an API to read the latest state right before calling the carrier still has a TOCTOU window: cancellation can commit between the read and the action. A step that **claims dispatch authorization** atomically in contention with cancellation is required, rather than a plain read.

## 4. Identify the owner of each invariant

Do not solve every problem with a vague requirement to "read fresher data." First, bind each rule to its authoritative decision point:

| Invariant | Where the decision is finalized | Appropriate role for asynchronous data |
| --- | --- | --- |
| Cancellation and dispatch authorization are mutually exclusive | Owner of order control state | Warehouse finding candidate orders to process; UI displaying progress |
| Do not over-allocate stock of a warehouse/SKU | Owner of inventory or pre-allocated stock entitlements | Product pages and approximate stock reports |
| A customer receives a benefit at most once per period | Owner of quota/entitlement | Promotion lists and analytics |
| Side effects must use the exact approved content | Owner of content and approval decision | Replicas serving search or history views |
| Revoked permissions can no longer be used per contract | Authoritative authorization point or clearly defined grant protocol | Permission caches within published bounds and policies |

Here, an owner is a logical coordination point, not necessarily a single process. Multiple instances still need shared data constraints or a coordination protocol to protect contending decisions.

Hard invariants should be finalized where they can be enforced atomically, or via a protocol proving the right has been allocated. If a rule is checked only on independent replicas, you must prove why two concurrent decisions still cannot violate that rule.

## 5. Granting dispatch authorization at the authoritative source

### 5.1. Defining the winning point between cancellation and dispatch

An illustrative state machine:

```mermaid
stateDiagram-v2
    [*] --> AWAITING_APPROVAL
    AWAITING_APPROVAL --> APPROVED: Approved for exact content
    AWAITING_APPROVAL --> CANCELLED: Valid cancellation
    APPROVED --> CANCELLED: Cancellation wins decision
    APPROVED --> DISPATCH_COMMITTED: Dispatch authorization wins
    DISPATCH_COMMITTED --> SHIPPED: Warehouse confirms handed to carrier
    CANCELLED --> [*]
    SHIPPED --> [*]
```

In this model, `DISPATCH_COMMITTED` means dispatch authorization has been durably granted; it does not yet assert the parcel has left the warehouse. After that point, cancellation—if supported—must go through a separate intercept-shipment or return workflow, rather than transitioning back to `CANCELLED` as if dispatch authorization were never granted.

"Successful cancellation" is defined by the state-transition transaction at the source, not when the user clicks a button or when the request enters the network. This makes the outcome deterministic when two requests contend.

### 5.2. Binding checks to the state transition

An illustrative SQL statement at the service owning state:

```sql
UPDATE order_control
SET status = 'DISPATCH_COMMITTED',
    version = version + 1
WHERE tenant_id = :tenant_id
  AND order_id = :order_id
  AND status = 'APPROVED'
  AND version = :expected_version
  AND approved_content_version IS NOT NULL
  AND approved_content_version = content_version;
```

The columns mean: `version` is the order control state version; `content_version` is the version of the content requiring approval; `approved_content_version` records which content was approved. Content includes meaningful fields such as items, quantities, prices, and addresses per product policy. Editing content must not reuse an approval decision from an older version.

The source must verify the caller's permission on the tenant and order before granting dispatch authorization. Permission conditions that can change must be protected at the decision point per the relevant authorization model; checking once at the gateway does not by itself keep all permission sources consistent.

The cancellation transition contends on the same source state. Per the DB's locking and transaction model, only one valid branch commits. When 0 rows are updated or the engine reports a conflict, the caller must re-read the outcome or retry per policy; it must not proceed to ship based on a stale projection.

### 5.3. Permit, receipt, and outbox committed together

Authorization flow at the source:

```text
authenticate caller and normalize request

BEGIN TRANSACTION
  lock and read order_control
  verify object-level authorization

  if receipt exists for the same request key:
      verify same fingerprint
      return stored permit subject to current authorization

  attempt APPROVED -> DISPATCH_COMMITTED transition with version/content conditions
  require exactly one row updated
  create dispatch_permit and store stable receipt
  write outbox to deliver permit to warehouse
COMMIT

return committed permit
```

The permit needs a stable identity and business constraints so an order cannot be granted multiple independent dispatch authorizations. For example, a unique constraint `(tenant_id, order_id)` fits when each order has only one logical dispatch. If split shipments are allowed, a shipment plan and separate source-managed keys are needed; do not turn every new event ID into a new shipment wave.

Receipt, permit, order state, and outbox must share the same local transaction. If the response is lost after commit, retrying with the same key recovers the old permit. If the DB did not grant authorization or the outcome is unknown, the warehouse waits or resolves—never treat a network error as an implicit dispatch authorization.

The warehouse receives the permit over an authenticated channel, checks tenant, target recipient, and action scope, and creates the shipment task using an inbox and local business lock. The relay may send duplicates; receiving two messages does not mean creating two parcels. Outbound carrier calls also need a stable operation identity and a lookup path if outcomes are unknown.

## 6. Choosing freshness policies by impact

Not every endpoint needs the same consistency level, but every endpoint needs an explicit contract:

| Task | How lagged data may be used | When sufficiently fresh evidence is missing |
| --- | --- | --- |
| Displaying daily order counts | Allow replicas and indicate freshness as needed | May display stale data per contract |
| Listing potentially in-stock products | Used for search, does not promise stock reservation | Check and claim stock at owner during checkout |
| Reading documents requiring active permission | Per defined authorization and revocation policy | Deny or wait if required permission cannot be proved |
| Granting shipment dispatch authorization | Claim permit at source, not just read status | Hold pending or resolve; do not ship autonomously |
| Finalizing price or approving content | Verify exact version at finalization point | Require re-confirmation or return version conflict |
| Sending external side effects | Based on committed business intent and granted rights | Do not infer authorization from stale messages or network errors |

For sensitive decisions, missing information must not silently become permission. Waiting for resolution is a valid business choice when the system lacks sufficient evidence. Distinguish "verifying" from "accepted" so clients do not act further on a nonexistent result.

A signed token or permit proves its content was issued by the corresponding source under the protocol. It does not by itself prove the right has not been revoked, expired, or already used. Verify the correct principal, tenant, object, action type, target, expiration if any, and reuse rules.

For the dispatch permit above, authorization has been delegated at `DISPATCH_COMMITTED`; cancellation policy after that milestone must coordinate with the existing authorization. You cannot simultaneously promise that a permit can execute independently while the source is disconnected and promise that every revocation at the source takes immediate effect everywhere without an additional protocol.

## 7. Preventing projections from regressing or losing updates

### 7.1. Outbox and inbox protect delivery, not rules

The source can write state changes and outbox in the same transaction, and a relay then publishes events. The consumer writes to the inbox in the same transaction as updating the projection, ACKing after durable results. These steps help recover when processes crash or the broker redelivers.

However:

- Outbox does not guarantee the consumer updated immediately when the source committed.
- Inbox prevents the same event identity from being processed twice; it does not automatically block an older event carrying a different ID.
- Successful delivery does not prove the state inside the message still authorizes executing side effects.
- A message stuck in a dead-letter queue can halt a projection's progress even while other messages continue flowing.

Therefore, projections need version and source management in addition to delivery mechanisms.

### 7.2. Full-snapshot events

Suppose an event carries the complete replacement state for an order and has a version increasing per source for that order:

```json
{
  "eventId": "evt-order-18",
  "tenantId": "tenant-a",
  "orderId": "ORD-2048",
  "aggregateVersion": 18,
  "status": "CANCELLED",
  "contentVersion": 4,
  "deleted": false
}
```

A conditional projection update:

```sql
UPDATE order_projection
SET status = :status,
    content_version = :content_version,
    deleted = :deleted,
    source_version = :incoming_version
WHERE tenant_id = :tenant_id
  AND order_id = :order_id
  AND source_version < :incoming_version;
```

If version 18 has already been applied, a snapshot for version 17 arriving later must not overwrite it. If no row exists yet, an insert path with a unique key `(tenant_id, order_id)` and DB-appropriate concurrency handling is needed; 0 updated rows does not always mean a stale copy was received.

This condition protects the projection only under its assumptions: same valid source, meaningful version for the same aggregate, and the snapshot genuinely contains all fields to replace. It does not make version 18 guaranteed to be the latest current state at the source; the source may already be at 19.

Authority to emit snapshots must also be restricted. If an unauthorized source can send an arbitrarily large version or swap tenants, it can poison the projection. Version is ordering evidence within a trusted protocol, not an authority blindly accepted from the body.

### 7.3. Delta events need gap handling

Do not mechanically apply "accept higher version, drop lower version" to every event type.

```text
Version 11: add 100 units to a counter
Version 12: subtract 10 units
```

If 12 arrives first and 11 is dropped as stale, the counter may miss the +100 addition. For sequence-dependent deltas, detect the next expected version, buffer while waiting or recover the missing piece, or rebuild from an authoritative snapshot. Operations with custom merge protocols must prove protocol correctness and duplicate-operation detection.

Do not record a "completed" receipt for an unapplied delta merely because it arrived early. Waiting, retrying, or staging in temporary storage needs appropriate durable state so messages do not vanish from recovery workflows.

### 7.4. Tombstones and deleted data

If a projection row is hard-deleted without keeping a deletion version marker, a late-arriving create/update event can resurrect the object. A tombstone storing identity and deletion version detects that case under the chosen data-storage protocol.

Tombstones also have retention periods and recovery rules. Purging historical markers while still allowing replay of old events can reopen the possibility of resurrecting removed data or permissions. This must be designed together with retention and backfills, not merely as a table-cleanup job.

## 8. Permissions, prices, and approvals with multiple dependencies

### 8.1. One version does not represent every source

A decision may depend simultaneously on:

```text
order: ORD-2048, version 18
approval: APR-71, approved content version 4
price: PRICE-25, version 6
policy: tenant-a, version 12
inventory: reservation RSV-91 still holds valid usage rights
```

Do not directly compare "policy 12 is greater than price 6" to conclude one is newer than the other. Versions belong to different domains. What must be verified is the exact dependency relationship: which content the approval decision applies to, which price version was accepted, which reservation holds inventory rights, and which policy grants execution permission.

Sequentially reading multiple "latest" APIs also does not automatically create a shared atomic snapshot. One source may change after it was read. For hard invariants spanning multiple sources, you need a grant/reservation protocol, an appropriate decision finalization point, or data reorganization to protect the condition.

### 8.2. Permission revocation and partitions

Suppose a user has permissions revoked at the authorization service, yet an API holding a stale cache still allows operations. Data may eventually synchronize afterward, yet information has already been exposed or changes executed.

If the contract requires blocking all new operations after revocation, the grant point and revocation point must be coordinated under that contract. When the verification point is unreachable, you cannot automatically know whether a permission is still valid or was revoked on the isolated side.

A system may choose to grant permissions with an expiration or lease under explicit rules. In that case, you must accept and accurately document the window during which permissions remain valid by design, along with clock and revocation conditions. Setting a cache TTL does not automatically turn it into an instant revocation protocol.

### 8.3. Approvals bound to content

For example, an order is approved when the total is 1 million, then edited to 10 million while a projection still shows `approved = true`. A boolean flag does not prove the new content was approved.

The source must store the link between the approval and the approved content version or fingerprint, and verify it at the finalization point. If content changes, transition back to requiring re-approval per policy. A stale `Approved` event must not re-grant authorization to new content merely because it shares the same order ID.

Similarly, cached prices or quotas can assist display, but the amount and benefit eligibility at checkout must be established by the authoritative source or an issued quote/benefit with an explicit scope.

## 9. Latency-reduction techniques and their limits

| Technique | What does it help with? | What does it NOT guarantee on its own? |
| --- | --- | --- |
| Read from authoritative source | Avoids depending on a lagged replica for that read | Conditions do not change between read and write |
| Read-your-writes | User session observes its own writes per protocol | Other principals' updates or all permission changes are seen |
| Wait for at least a version | Projection has applied up to the required milestone for that object/scope | That milestone is still the latest state when deciding |
| Sticky sessions | Can reduce reading across different replicas | Consistency on failover or when data is updated by others |
| Cache TTL and invalidation | Reduces typical duration of stale data | Hard bound across all failures, message ordering, or cache-repopulation races |
| Transactions and conditional updates at source | Binds checks to effects within that source's scope | Atomicity across multiple DBs or external side effects |

When using version milestones, specify which aggregate, partition, or source the milestone belongs to. A processed partition watermark does not represent all partitions; a "system-wide lag = 0" number does not automatically prove every dependency of an order is properly present.

A recent `last_synced_at` is also insufficient if a specific message is stuck or dropped. Conversely, an object not updated for a long time has an old timestamp yet may still be accurate. Track both delivery paths and meaningful versions, not just a row's age.

Timestamps from multiple machines can skew and do not automatically establish causal order. Picking the "latest" record by wall-clock time is not a substitute for state machines, source versions, or proven merge protocols.

## 10. Multi-region quotas: coordinate or pre-allocate rights

### 10.1. Two replicas both seeing remaining quota

Suppose a campaign has exactly one voucher left. Regions A and B both see `remaining = 1`. If each region grants one voucher independently and then sends updates to the other, the total granted is 2. Merging counters afterward cannot make two issued voucher codes un-issued.

One option is routing all decisions for the same quota to an owner capable of atomic updates. Ownership can be sharded by tenant, campaign, or business key, provided routing is system-controlled. Clients must not pick a different region or shard to claim the same benefit again.

When the decision source is unavailable, the operation may have to wait. Do not let both regions become independent owners of the same unallocated right.

### 10.2. Pre-allocating non-overlapping rights

For certain countable resources, consumption rights can be partitioned upfront:

```text
Total right Q = 100
Allocated to region A: qA = 60
Allocated to region B: qB = 40

Each region enforces atomically:
  0 <= cA <= qA
  0 <= cB <= qB

Implies:
  cA + cB <= qA + qB = 100
```

This works only if allocated rights are genuinely not double-counted, each region blocks spending beyond its share, and every grant path obeys the protocol. Transferring rights between two regions also requires durable state and evidence; do not allow the same quota to remain usable at the sender while already usable at the receiver.

Splitting a total quantity protects the aggregate cap, not automatically a "once per person" rule. One person could still claim in both regions if user-level action identities are not coordinated. Each invariant requires its own argument.

### 10.3. Ownership transfer and stale workers

During ownership handoff or partition recovery, an old worker may still be running. An expired lease in a lock service does not automatically stop the old process from producing side effects.

If using fencing tokens, the component actually receiving commands must verify and reject stale tokens per the protocol. Merely attaching a monotonically increasing number in logs without the DB or target service enforcing it does not stop stale workers. For external services lacking such mechanisms, an appropriate grant and idempotency design at a controllable boundary is required.

Right allocation, owner coordination, and waiting policies are all conditional design choices. No single cache or local lock automatically solves all cross-region invariants.

## 11. Recovery and compensation must not legitimize invalid effects

### 11.1. Pending states must have exit paths

States such as `PENDING_VALIDATION`, `WAITING_FOR_VERSION`, or `RESOLVING` need entry/exit conditions, retry limits, progress storage, and observability. Do not mark success just to drain queues when the source has not granted authorization.

When dependencies recover, workers must re-read state and reuse the same operation identity. Conditions at retry time may have changed: the order cancelled, permissions revoked, or quote expired. Do not continue using an old decision merely because the first attempt reached that step.

If a version is missing, the system can request replay of the missing piece or fetch an authoritative snapshot per protocol. If a schema-invalid message sits in a dead-letter queue, handle it or provide an equivalent recovery path; an "eventually consistent" promise does not turn a broken message into a valid one.

### 11.2. Sagas are not instant rollbacks

Sagas organize multiple local transactions and compensating steps for a distributed workflow. They help manage partial outcomes, yet do not automatically guarantee every intermediate state is permitted to perform every side effect.

If funds were captured but dispatch authorization was never granted, the system may need to wait, void authorization, or refund per policy. If the parcel already left the warehouse, compensation is not like rolling back a DB row. If information was disclosed after permission revocation, a compensating message cannot make the recipient unsee the information.

Therefore, unauthorized side effects must be blocked before hard-to-reverse boundaries. Compensating steps must reference original side effects, have their own authorization and idempotency; do not issue a refund simply because a read model temporarily displays an un-updated status.

### 11.3. Reconciliation and backfill

Reconciliation should compare the control source, issued permits, and warehouse tasks using relevant business identities. Distinguish normal lag from impossible states, such as a shipment job lacking a source permit.

Because each service may be read at different times, a fragmented snapshot can produce temporary mismatch alerts. Use version milestones, receipts, processing timestamps, and follow-up verification steps to conclude. Do not overwrite one side with the other simply upon seeing two different values.

Projection backfills should write to targets and modes suited to reconstruction purposes. Replaying history must not accidentally grant permits, create shipments, or issue real refunds. Authority to execute those effects must remain governed by the live business flow.

## 12. Testing risks with controlled delivery schedules

### 12.1. Scenario matrix

| Scenario | How to set up the condition | Invariant to verify |
| --- | --- | --- |
| Lagged warehouse projection | Hold back `OrderCancelled` so warehouse still sees `APPROVED` | Do not create new shipment task if source cancelled before permit grant |
| Cancellation racing permit grant | Two competing transactions at the source | Only one outcome wins per state machine |
| Out-of-order snapshots | Deliver version 18 before 17 | Projection does not regress to 17 |
| Missing delta | Deliver delta 12 when 11 is absent | Gap detected; effect of 11 is not lost |
| Duplicate delivery message | Relay or broker resends permit | One logical shipment task per business key |
| Permit grant response lost | Source commits, then cuts off response | Retry with same key recovers old permit |
| Permission revoked | Keep stale permission cache, act after revocation point | Result conforms to chosen revocation contract |
| Edit content after approval | Change quantity, price, or address within approval scope | Old approval decision does not authorize new content |
| Source unavailable | Cut connection to decision finalization point | Wait or reject per policy; do not auto-allow |
| Wrong source or tenant | Send snapshot/permit from unauthorized principal | Does not poison projection and does not execute side effect |
| Delete then replay stale event | Delete at newer version, deliver older update | Does not resurrect object violating tombstone rules |
| Two regions contend on same quota | Each region sees the same remaining amount | Total consumption does not exceed coordinated/allocated rights |
| Ownership transfer | Let stale worker send command after rights moved | Receiver enforces protocol blocking stale commands |
| Stuck dead-letter queue | Keep a dependency message in DLQ | Prolonged wait detected; object not treated as fresh enough |
| Replay to build reports | Replay history into a test projection | Does not create real side effects in warehouse, payment, or benefits |

### 12.2. Reproducing cancel-first, warehouse-reads-stale-later

A deterministic fixture sequence:

```text
1. Source and projection both have APPROVED, version 17.
2. Pause event delivery from source to projection.
3. Execute cancellation at source and wait for CANCELLED, version 18 commit.
4. Verify projection still shows APPROVED, version 17.
5. Run warehouse worker following production flow.
6. Worker must request permit at source and be rejected by state.
7. Verify no new permit and no shipment job from the attempt.
8. Resume event delivery and verify projection converges to CANCELLED.
```

If a test simply waits for the projection to finish updating before running the worker, it skips the exact risk window being tested. Do not assert only the final state; assert the count of shipment intents and side effects created during the lag window.

### 12.3. Reproducing the cancellation vs. authorization race

Use two connections and two separate workers, bringing them to a barrier before the source state transition. After both finish or retry per policy:

```text
If cancellation is confirmed to win:
  source status = CANCELLED
  no dispatch permit from the competing authorization attempt
  no shipment job created from that attempt

If dispatch authorization is confirmed to win:
  exactly one committed business permit exists
  cancellation is not reported as succeeded under the pre-dispatch branch
  redelivering the permit does not create a second logical shipment job
```

Do not require the same side to always win every schedule. What must always hold is that the system never simultaneously reports cancellation succeeded under this branch and issues a new dispatch authorization for the same scope.

### 12.4. Testing both safety and liveness

After restoring communication, verify valid operations do not wait forever and projections reach expected milestones. Use polling with a deadline per the test contract, rather than a single `sleep` assuming every environment has synchronized.

Test deadlines detect lack of progress; they do not by themselves create a production latency guarantee. Tests must include slower-than-normal runs, duplicate messages, reordering, and lost responses at commit points.

For carriers or external services, verify side effects against that boundary's real idempotency contract. A warehouse inbox alone does not prove the external party will not duplicate if the adapter generates a new ID on every retry.

## 13. Observability per object and per decision point

Logs should correlate tenant, order, request key in an appropriate form, observed source version, approved content version, permit ID, message ID, grant outcome, and correlation ID. Do not log signing secrets, full tokens, or sensitive data beyond investigative needs.

Meaningful metrics include:

- Version distance or processing milestone lag per source/scope, not just average lag.
- Number of requests rejected due to stale projection or content version.
- Number of operations awaiting source verification and wait duration by dependency type.
- Number of permit grants, replays returning old permits, and fingerprint conflicts.
- Number of delta gaps, out-of-order events, replayed tombstones, and messages in DLQ.
- Number of jobs lacking source authorization evidence, along with reconciliation outcomes.
- Allocated, consumed, and in-transit quota shares across regions if an allocation model is used.

A green dashboard based on average latency does not replace evidence for a specific action. When investigating an order, you must know which service decided, based on which version, which right was granted, and which effect committed.

Define separate alerts for prolonged waiting states and invariant discrepancies. High lag needs sync pipeline recovery; a shipment without a permit requires investigating a path that bypassed controls. Those two issues should not be lumped into one "slow cache" error.

## 14. Implementation checklist

- [ ] Distinguished display data from data authorized to trigger business side effects.
- [ ] Every invariant has a defined owner or allocation/coordination protocol.
- [ ] Cancellation, dispatch, payment, and approval have clear decision points and contention rules.
- [ ] Permission and version checks are bound to the active operation, not just an earlier read.
- [ ] Permits or reservations have scope, identity, expiration if needed, and duplicate handling.
- [ ] Projections prevent regression; snapshots and deltas have distinct gap-handling policies.
- [ ] Versions and watermarks are interpreted within their exact source/aggregate/partition scope.
- [ ] Permission revocation, price changes, and edits to approved content have explicit freshness contracts.
- [ ] Disconnection from the source does not silently permit sensitive side effects.
- [ ] Outbox, inbox, retries, and DLQ have durable recovery paths.
- [ ] Multi-region quotas prove no duplicate rights are granted, even across ownership handoffs.
- [ ] Compensation is not used to skip checks before hard-to-reverse side effects.
- [ ] Tests cover held-back events, out-of-order delivery, replays, and races at the source.
- [ ] Observability and reconciliation exist per object, authorization evidence, and version.

Eventual consistency can fit many read and data-exchange flows, but authorization to execute side effects must rest on a clear foundation. Protecting invariants right at the authorization point keeps the system safe while replicas are out of sync, rather than merely hoping the final state will undo the aftermath.
