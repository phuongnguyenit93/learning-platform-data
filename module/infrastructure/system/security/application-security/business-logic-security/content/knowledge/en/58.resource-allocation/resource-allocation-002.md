# Allocation priority: protecting priority order during resource allocation

## 1. Allocation priority is also a security rule

In the **Resource Allocation** chapter of the **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY** module, this lesson examines how to decide which request receives resources first when capacity is limited. The goal is to prevent priority spoofing, seizing another tenant's share of resources, resource starvation, or using a priority path to bypass business conditions.

Resources may be worker slots, virtual machines, connections, shared devices, or batch processing capacity. When everything is idle, order seems unimportant. When multiple requests compete, a `priority` field can determine who gets served and who must wait.

For example, a pool has only one slot left. Tenant A has a normal request waiting; tenant B has a recovery task confirmed by the system as urgent. If user A sends `priority = 999`, the backend must not treat that number as grounds to jump ahead of B.

This is business logic abuse even though the JSON is valid and the caller has a real account. The flaw lies in letting one party choose its own service order or claim rights it does not possess.

A secure design must simultaneously maintain:

- **Eligibility**: proper permissions, entitlement, quota, and resource type.
- **Service order**: priority computed from trusted sources and clear policy.
- **Fairness**: not easily bypassed by splitting requests or rotating technical identities.
- **Correctness under contention**: a unit of capacity is not granted to multiple requests in violation of rules.

## 2. Separating decisions across the allocation lifecycle

| Stage | Question to answer | What role does priority play? |
| --- | --- | --- |
| Admission | May the request enter the system? | May affect intake policy, but does not replace access permissions |
| Scheduling | Which eligible request is considered first? | This is the primary role of priority ordering |
| Reservation | Can capacity be reserved for the selected request? | Does not conjure missing capacity |
| Provisioning | Has actual provisioning completed? | Does not replace confirmation from the resource source |
| Preemption | May active resources be reclaimed to serve another request? | Requires separate policy and permissions |
| Release | When does the resource actually become available again? | Must not be returned early just to serve a higher-priority request |

An illustrative state diagram:

```mermaid
stateDiagram-v2
    [*] --> QUEUED: Valid admission
    QUEUED --> RESERVED: Selected and capacity reserved
    RESERVED --> PROVISIONING: Provisioning command sent
    PROVISIONING --> ACTIVE: Provisioning confirmed successful
    QUEUED --> CANCELLED: Cancelled while waiting
    RESERVED --> RELEASING: Cancelled or hold expired per protocol
    PROVISIONING --> RELEASING: Reclaiming or handling unneeded outcome
    ACTIVE --> RELEASING: Completed or valid preemption
    RELEASING --> RELEASED: Release confirmed
```

The diagram does not list every failure branch. Indeterminate outcomes when calling external systems require appropriate recovery states; a timeout is not enough to conclude nothing was allocated.

High priority does not permit skipping `RESERVED`, provisioning confirmation, or safe release steps. An urgent request may still have to wait if no compatible resources exist and there is no right to preempt currently running resources.

## 3. Data model and invariants

An allocation request may contain:

```text
request_id, business_operation_id
tenant_id, owner_id, requested_by
resource_kind, resource_requirements, target_pool_id
state, version
first_eligible_at, enqueue_sequence
derived_priority_class, priority_policy_version
priority_basis_ref, priority_valid_until
reservation_id, allocation_id
```

`requested_by` tracks the initiator; `tenant_id` and owner define the business scope. Long-running execution rights may belong to the tenant or depend on the initiator depending on product policy. Do not automatically infer that a job stays valid forever or must always be cancelled immediately when its creator leaves the organization.

Invariants to preserve:

| Code | Condition |
| --- | --- |
| R1 | Only eligible requests participate in allocation selection |
| R2 | Effective priority is determined server-side, with basis and expiration if needed |
| R3 | Priority never overrides object permissions, tenant scope, quota, or resource compatibility |
| R4 | All requests competing for the same capacity use a single authoritative accounting source |
| R5 | Selecting a request and reserving capacity never let two schedulers double-allocate the same resource share |
| R6 | Retries never create extra requests, reservations, or allocations outside rules |
| R7 | Priority changes, cancellations, and concurrent allocations resolve per state machine and version |
| R8 | Preemption makes capacity available again only when actual reclamation satisfies the protocol |
| R9 | Fairness policy is computed per business subject and appropriate cost unit, not merely request count |

For additive shared resources, for each resource dimension `d`:

```text
reserved[d] >= 0
allocated[d] >= 0
reserved[d] + allocated[d] <= capacity[d]
```

If overcommit is allowed, it must be explicitly modeled and controlled by separate rules. Do not use high priority as an implicit flag to bypass capacity invariants.

## 4. Computing priority from authoritative sources

### 4.1. Distinguishing user preference from granted level

Users may submit urgency or a deadline as part of a proposal. The backend must verify and translate that proposal into an effective level per policy.

The following fields do not automatically grant priority rights:

```json
{
  "poolId": "shared-pool",
  "priority": 999,
  "emergency": true,
  "plan": "PREMIUM",
  "skipQuota": true,
  "createdAt": "2000-01-01T00:00:00Z"
}
```

Valid sources can be a verified contract or entitlement, server-side task type, an approved incident, or explicitly scoped administrative authority. Self-declared deadlines should not turn every request into an emergency.

### 4.2. Classification example

| Class | Illustrative basis | Required limits |
| --- | --- | --- |
| Emergency recovery | Valid incident and actor authorized to trigger | Scope, duration, job type, and audit |
| Committed priority service | Active entitlement or contract | Cannot exceed quota and resource permissions |
| Standard | Admitted standard request | Queueing, fairness, and backlog limits |
| Background processing | Work deferrable per product | Clear progression rules or service schedule |

Class names and count are product choices. Avoid a blanket `isAdmin` flag that implicitly permits editing priority, increasing capacity, and revoking customer resources all at once.

An emergency exception should have `priority_basis_ref`, actual actor, reason, and `valid_until`. When the basis expires, waiting requests must be re-evaluated rather than keeping temporarily granted priority indefinitely.

### 4.3. Changing priority also requires object-level permissions

An administrator of project A must not be allowed to change priority for requests belonging to project B or another tenant. An internal support endpoint must also verify the actual actor, intervention rights, and permitted scope.

Do not bind an entire request entity via mass assignment. A priority-change DTO should only represent permitted proposals, while state, owner, pool, and priority basis are controlled via dedicated business commands.

## 5. Choosing algorithms that match fairness commitments

### 5.1. Strict priority can cause starvation

If the highest class is always picked and high-class load never stops, lower classes may wait forever. This is a consequence of policy, not merely an implementation bug.

You cannot simultaneously guarantee every high-priority request is always served first and guarantee low classes always make progress under unbounded high-priority load when there is only finite capacity.

You must explicitly choose where the product accepts strict priority and where it protects progress—for instance reserving a portion of capacity, using weighted service rounds, or capping the budget of the high-priority class.

### 5.2. Aging needs the right scope

Aging increases selection chance based on legitimate wait time. However, if the comparison order is:

```text
priority_class first
→ waiting_score second
→ enqueue_sequence for tie-breaking
```

then aging only helps within the same class; it does not prevent cross-class starvation. To allow promotion across classes due to long waits, you must define ceilings, conditions, and classes that cannot be surpassed.

Wait time must come from a server-recorded timestamp such as `first_eligible_at`, not a client-supplied timestamp. You must also decide whether time paused due to unmet prerequisites counts.

### 5.3. Fairness by tenant rather than by request row count

If every request receives an equal share, a tenant creating 1,000 requests can take nearly all turns over a tenant creating only 10 requests. Creating multiple API keys, users, or projects should not multiply the service share of the same tenant when policy limits per tenant.

A design may select a tenant by weight first, then pick a request within that tenant by class and wait order. When jobs differ in size or duration, corresponding resource costs should be accounted for rather than merely counting selected requests.

There is no single fairness unit right for every resource: homogeneous slots, CPU-time, and exclusive devices each have different accounting. Specify the unit explicitly to avoid "turn-based fairness" where one party receives only massive jobs.

## 6. Partitioning example and explainable selection

Suppose a pool has 10 homogeneous slots. The product reserves 2 slots exclusively for emergency recovery and shares the remaining 8 slots across tenants via weighted service.

In this simple model, emergency slots are not lent to regular jobs. That avoids promising instant preemption of a slot already given to a non-preemptible job earlier.

If borrowing reserved capacity is allowed, you must add reclamation conditions, delay tolerances, and eligible job types. You cannot just set `borrowed = true` and assume the resource can be taken back immediately.

For the shared portion, a 3:1 weight for A:B expresses the target service ratio when both have valid backlogs and equivalent resource conditions. It does not mean every instant always has 6 slots for A and 2 for B, especially when jobs have varying durations.

A decision should be explainable:

```text
Selected request Q17:
    belongs to tenant B whose turn is due per fairness state
    is the top eligible request in B's candidate group
    priority class is still valid
    requests one compatible slot
    B's quota is sufficient
    slot reserved under current allocation protocol
```

At the same time, distinguish "ahead in order but ineligible" from "chosen later due to policy". A request needing 8 slots cannot be granted solely due to high priority when only 2 compatible slots remain in the pool.

Letting small jobs jump ahead of large waiting jobs can improve utilization, but can also starve large jobs. Backfilling requires rules, such as not violating advance reservations of large jobs or capping how many times they can be skipped; do not let the algorithm skip indefinitely without observability.

## 7. Selecting and reserving resources within a consistent boundary

### 7.1. Two schedulers can pick the same winner

If a scheduler reads the queue and calls provisioning before durably reserving capacity, two instances can pick the same request or both consume the last slot.

Both request state and the shared capacity source must be protected. Locking only the request prevents double-allocating that request, but does not prevent two different requests from consuming the last slot.

### 7.2. Java pseudocode

The following is **pseudocode** describing required contracts; the functions are not specific library APIs:

```java
AllocationResult allocateNext(PoolId poolId) {
    return transactions.required(() -> {
        // Coordinates order selection, priority changes, and pool fairness state.
        var scope = scheduling.lockDecisionScope(poolId);
        var snapshot = queue.loadEligibleSnapshot(scope);
        var candidate = scheduler.select(snapshot, scope.fairnessState());
        if (candidate == null) {
            return AllocationResult.noEligibleCandidate();
        }

        // Same lock order as intersecting allocation, cancellation, and release paths.
        var budgets = allocationBudgets.lockInStableOrder(candidate);
        var request = requests.lock(candidate.requestId());
        request.requireState(QUEUED);
        request.requireVersion(candidate.expectedVersion());

        var context = eligibility.revalidateCurrent(request, scope);
        priority.requireStillValid(request, context);
        var plan = placement.buildCompatiblePlan(request, budgets);
        budgets.reserveOrThrow(plan);

        var reservation = reservations.insertUnique(request, plan);
        request.markReservedAndIncrementVersion(reservation.id());
        fairness.recordReservation(scope, request, plan);
        audit.appendAllocationSelected(request, reservation, context);
        outbox.appendProvisioningRequested(request, reservation);
        return AllocationResult.reserved(reservation.id());
    });
}
```

Implementation conditions:

- The scheduling lock scope must be well-defined. If strict ordering against queue mutations is required, enqueue, priority-change, and related cancel paths must coordinate on that same mechanism.
- "Highest priority" must be tied to a specific candidate set and decision point. Do not promise considering every request that appeared anywhere before network response receipt.
- Shared quota and capacity sources must be protected in a consistent locking order. A pool lock does not automatically protect a tenant quota shared across different pools.
- `revalidateCurrent` checks remaining required permissions per contract, entitlement, tenant, quota, and business blocks. The scheduler's service permissions do not replace the served request's permissions.
- Reservation, request, fairness accounting, audit, and outbox commit or roll back together in the local example.
- Do not make long network provisioning calls inside the transaction; workers execute after commit.

Locking per pool is easy to verify in an illustration, though it may limit throughput. Partitioned architectures or parallel selection need alternative protocols that still preserve invariants; do not simply drop locks for speed.

## 8. Priority changes, retries, and cancellations must not multiply chances

### 8.1. Changing priority by version and state

A priority-change command requires the request ID, expected version, and allowed proposed data. The backend verifies the basis, computes the effective level, and logs an audit entry.

A simple choice is allowing reordering only for requests in `QUEUED`. Once `RESERVED` or `ACTIVE`, changing priority does not grant rights to take extra resources or preempt someone else's.

If priority change races with allocation, a clear decision order is needed. The scheduler must use the exact version checked; do not mix an old score with a new basis or proceed after the request has been cancelled.

### 8.2. Idempotency keeps a business request stable

Losing a response after commit does not mean enqueue failed. Retrying the same command must find the existing request rather than creating multiple copies to boost selection odds.

Constraints may include:

```text
AllocationRequest:
    UNIQUE(tenant_id, business_operation_id)

Reservation:
    UNIQUE(request_id, allocation_generation)

IdempotencyRecord:
    UNIQUE(tenant_id, actor_id, action, idempotency_key)
```

Keys are illustrative. If a request may only be allocated once over its lifetime, a unique constraint directly on the request may be needed. If re-allocation attempts are supported, `generation` must be server-controlled and opened only after the previous generation has been safely resolved.

Same key with altered resource quantities or target object must be rejected as a conflict. Workers receiving duplicate provisioning messages must also use a stable allocation identifier to avoid double-provisioning.

### 8.3. Cancellation and recreation must not launder fairness state

If a tenant accrues service debt based on consumed resources, cancelling a request must not erase all of the tenant's debt history. Conversely, technical retries should not strip a request of its legitimate wait timestamp merely due to delivery failures.

Distinguish retrying the same operation, substantively editing a request, and a new operation. Do not trust old client timestamps to turn a new operation into a long-waiting request.

When cancelling a reservation, return capacity only via a valid transition and strictly once. If provisioning has already started, it may need to go through `RELEASING` and confirm reclamation rather than immediately decrementing reserved while an old command continues provisioning resources.

## 9. Priority does not replace the resource placement problem

### 9.1. Check all dimensions and compatibility

Requests may require CPU, RAM, devices, placement, trust zones, and permitted data classifications. Do not check only total slot count or only CPU while ignoring remaining conditions.

For example, two machines together have enough total CPU and RAM, but neither machine alone has enough for a single-node job. Pool-wide totals do not prove a valid placement exists.

A plan must specify the reserved resource or node, quantity, tenant, request, and constraints. For exclusive resources, there must be a constraint or synchronization mechanism preventing two active reservations from receiving the same unit.

### 9.2. Quota and capacity are two separate limits

10 free slots in a pool do not mean a tenant with a quota of 2 slots gets all 10. Conversely, remaining tenant quota does not mean the pool has compatible devices.

A high-priority request must simultaneously satisfy mandatory limits. If policy allows emergency quota bypass, the basis, ceiling, and separate accounting must be explicitly modeled; do not let a raw priority number do that automatically.

### 9.3. Infeasible requests need clear outcomes

A request demanding more resources than any supported configuration should not block the head of the queue forever. Return the infeasibility reason or route it through another controlled process.

If shortage is temporary, the request can keep waiting per policy. Reasons like insufficient capacity, exhausted quota, expired entitlement, and business blocks must be distinguished so operators do not mistakenly try to solve them by raising priority.

## 10. Preemption requires separate permissions and reclamation protocol

Priority can be an input to a preemption decision, but is insufficient as the sole basis. Check:

- Are the resource type and victim job eligible for preemption?
- Does the actor or service have authority in the relevant pool and tenant?
- Does the current state permit stopping, checkpointing, or cancelling?
- Are there non-preemptible commitments, lost-work costs, or other obligations to respect?
- Will the reclaimed resources actually enable a valid placement for the new request?

Do not pick an allocation belonging to another tenant simply because its ID is easy to look up. Having permission to view a high-priority request does not automatically authorize arbitrary actions on a victim allocation.

An illustrative workflow:

```text
Confirm preemption permissions and policy
→ select eligible victim and lock relevant state
→ mark RELEASING, write audit and reclamation command
→ send command with stable identifier
→ verify resource has actually been reclaimed per protocol
→ update available capacity
→ consider allocating to waiting request
```

If a worker or old resource holder can keep using the resource after the service returns the slot, the system can double-allocate. Fencing tokens, execution-point access controls, or strong reclamation confirmation from the resource source are required.

An expired lease in the database does not automatically halt a remote VM or job. When the outcome is indeterminate, hold an appropriate recovery state instead of assuming the resource is already free.

The arrival of a high-priority request does not mean it is immediately allocated once preemption starts. Reclamation time and confirmation conditions are part of the real commitment and must be reflected in state and operational observability.

## 11. Common logic abuse patterns

| Behavior | Exploited flaw | Required control |
| --- | --- | --- |
| Sending huge `priority` or emergency flag | Trusting client classification values | Server-computed priority with verified basis |
| Spoofing deadline or very old creation time | Using client timestamp for aging | Server-recorded wait timestamp and clear deadline rules |
| Creating thousands of tiny requests | Fairness by request count | Partitioning by tenant and appropriate resource cost |
| Rotating API keys, users, or projects to grow share | Keying fairness on easily created technical identities | Stable business subject and admission/backlog limits |
| Retrying to create multiple copies of one operation | Missing unique request and idempotency | Stable operation across API, outbox, and worker |
| Changing owner or pool in priority-upgrade command | Mass assignment and missing object permissions | Command-specific DTO, tenant and scope checks |
| Cancelling/recreating to wipe service debt | Accounting stored only on the request | Tenant fairness state with proper lifecycle |
| Two schedulers both taking the last slot | Non-atomic select and reserve | Protect capacity source and request state |
| Using high priority to bypass quota | Conflating ordering with eligibility | Check permissions, quota, and capacity independently |
| Releasing victim before actual stop | Treating local state as freed resource | Reclamation protocol, fencing, and source confirmation |
| Calling internal tools to bypass scheduler | Protecting only the public endpoint | Shared allocation service and internal permission checks |

High-volume behaviors also need rate policies and queue-length caps. However, throttling call rates does not fix bugs that allow editing another tenant's priority or double-allocating an exclusive resource.

## 12. Testing by policy and real effects

### 12.1. Permissions, basis, and ordering

Create at least two tenants, multiple request classes, a finite pool, and actors with varying permissions. Include users belonging to multiple tenants to catch using a role in A for a request in B.

| Scenario | Outcome to verify |
| --- | --- |
| Client sends unauthorized priority or emergency flag | Does not receive unauthorized level |
| Actor modifies priority of another tenant's request | Request, reservation, and effective order remain unchanged |
| Priority basis expires while waiting | Re-evaluated before allocation per policy |
| High-priority request lacks entitlement | Not allocated merely for being at the head |
| High-priority request has exhausted quota | Does not bypass quota via standard priority path |
| Two requests tie on conditions and score | Deterministic tie-breaking per server-defined order |
| Retrying the same operation | One request and one allocation chance per rules |
| Mass cancel/create | Does not erase service debt or multiply tenant share |

### 12.2. Contention over capacity

```text
Given:
    Pool has one available slot
    Requests A and B are both valid and need one slot
    Two schedulers are active

When:
    Two schedulers compete at the select-and-reserve step

Then:
    Only one reservation occupies the slot
    Selected request matches the defined snapshot and policy
    Total reserved + allocated does not exceed one slot
    Two valid provisioning commands are never generated for the same capacity unit
```

Use barriers or transaction coordination at contention points rather than only sequential calls or random `sleep`. Test against a datastore with transaction semantics matching the deployment environment.

Additional cases needed:

- Priority change racing with allocation: consistent version and decision ordering.
- Cancellation racing with reserve or provisioning: never both return a slot and continue producing the old effect.
- Two requests in two pools sharing the last tenant quota: never exceed shared limit.
- Inducing error after capacity reservation but before audit/outbox: roll back all local changes.
- Lost response after commit then retry: same request or reservation, no additional allocation.
- Duplicate outbox delivery: worker does not create additional allocation.
- Preemption timeout: do not mark capacity free until reclamation is proven.
- Old worker using prior-generation token: execution point blocks per fencing protocol if design relies on fencing.

### 12.3. Testing fairness and starvation under stated assumptions

Simulate backlogs from multiple tenants with varying sizes and durations. Measure allocated resources, wait times, and how many times requests are skipped per policy.

If using intra-class aging, test guarantees only within that scope. If using dedicated capacity partitions, verify they are not unlawfully seized by other classes. If using weighted sharing, test over the observation window and cost unit defined by the algorithm.

Do not write an assertion that lower classes always run after N steps if actual policy is unbounded strict priority. To make that guarantee, change the policy and state assumptions such as finite jobs, compatible resources, and protected capacity slices.

## 13. Auditing and observing allocation decisions

A critical decision should log request, tenant, actual actor or service, policy version, priority basis, deadline, resource source, reservation/allocation, and related versions.

To explain ordering, you can store effective class, wait timestamp, tie-breaker, necessary share or service debt info, and why a request was skipped in that round. Copying the entire queue into every record is unnecessary.

Distinguish events:

```text
allocation.priority_changed
allocation.request_selected
allocation.capacity_reserved
allocation.provisioning_confirmed
allocation.preemption_requested
allocation.capacity_released
```

Event names must reflect what actually happened. Recording `capacity_released` when merely sending a reclamation request can mislead operations and cause over-allocation.

Auditing successful changes should commit alongside local changes; exporting data or sending commands can go via outbox. Unauthorized priority-escalation attempts may require a separate security event not lost when the business transaction rolls back.

Monitor metrics such as:

- Wait time by class, tenant, and resource type.
- Service ratio by chosen cost unit.
- Emergency request count, duration, and frequency of basis changes.
- Backlog, skip counts, and infeasible requests.
- Stuck reservations, indeterminate provisioning outcomes, and reclamation lag.
- Drift between accounted capacity and physical resources.

If wait times for a class grow unboundedly, check both policy and incoming load. Do not mass-raise priorities to mask a design lacking processing capacity or progress protection.

When reconciliation detects capacity drift, use controlled, audited adjustment or reclamation commands. Do not reset counters to 0 while resources are still actively used externally.

## 14. Design self-check

1. Does priority express ordering, or is it being used to bypass eligibility conditions?
2. Does the priority basis come from an authoritative source, within scope, and remain valid?
3. Are priority-elevation permissions checked on the exact request and tenant?
4. Does policy promise progress for lower classes or accept strict priority?
5. Do aging and fairness operate on the right subject and cost unit?
6. Are request selection and capacity reservation atomic across all shared sources?
7. Does placement verify all resource dimensions, quotas, and compatibility constraints?
8. Do retries, cancellations, and priority edits preserve strictly one request lifecycle?
9. Does preemption confirm actual reclamation before re-allocating?
10. Can you explain and test why a request was selected or had to wait?

Safe allocation priority requires a clearly defined policy and an enforcement mechanism that preserves business invariants. When service order, operation permissions, fairness, and capacity are controlled together, the system can serve urgent needs without opening paths to resource hoarding or double-allocation.
