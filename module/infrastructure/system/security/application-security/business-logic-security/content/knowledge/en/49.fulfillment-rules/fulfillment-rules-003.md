# Fulfillment assignment — Securely assigning order fulfillment tasks

Fulfillment assignment is the decision of which person or system is authorized to execute a portion of an order's work: picking, packing, handover, delivery, or service provision. A flaw at this step can allow two workers to handle the same parcel, an unqualified person to receive inventory, a cross-tenant partner to read recipient details, or a worker whose task was revoked to still confirm completion.

In the **Fulfillment Rules** chapter, securing assignment means protecting a business decision that grants execution authority. That decision must preserve invariants regarding objects, work scope, eligibility, and state, even under concurrent requests, retries, reassignments, or cross-service failures.

## 1. Objectives and model used in this lesson

After this lesson, you should be able to:

- Distinguish a dispatcher's assignment authority from an assignee's execution authority.
- Identify the unit of work that requires exclusive assignment, rather than assuming an entire order always has a single handler.
- Design invariants for assignees, workload capacity, task versions, and revoked permissions.
- Coordinate transactions, locks, versioning, and idempotency to prevent duplicate assignment.
- Explain the limits of timeouts, leases, notifications, and transactions when work has physical side effects.
- Test ways of bypassing assignment rules or abusing assignee changes.

This lesson uses an example system that assigns warehouse picking and packing tasks. Each clearly scoped **task** is assigned to at most one active executor. Dispatchers can assign tasks; warehouse staff can self-claim tasks if policy permits.

This is a modeling choice for the example. If a job requires multiple co-executors, model it as a group with roles, maximum headcount, and an accountable lead, or split it into subtasks. Do not mechanically apply a single-assignee rule to every fulfillment workflow.

## 2. Why is assignment a security boundary?

Suppose the backend exposes this API:

```http
POST /fulfillment-tasks/task_701/assignments
Content-Type: application/json

{
  "assigneeId": "worker_19",
  "warehouseId": "warehouse_other",
  "tenantId": "tenant_other",
  "status": "ASSIGNED",
  "eligibilityChecked": true,
  "capacityOverride": true
}
```

If the backend only checks that the caller is logged in and binds the payload into an entity, the caller can switch warehouse scope, bypass capacity limits, or assign tasks belonging to another tenant.

A narrower command contract for a dispatcher might accept only:

```json
{
  "assigneeId": "worker_19",
  "expectedTaskVersion": 12
}
```

Tenant, warehouse, task scope, assignment eligibility, and new state must come from the authentication context and authoritative data. `assigneeId` is the proposed recipient; it must still be checked against the task's scope and policy.

For self-claiming, the assignee should be derived from the authenticated identity:

```http
POST /fulfillment-tasks/task_701/claim
Content-Type: application/json

{ "expectedTaskVersion": 12 }
```

Do not let workers self-claim by submitting an arbitrary `assigneeId` and acting on someone else's behalf.

Typical abuse scenarios include:

| Action | Consequence if controls are missing |
| --- | --- |
| Changing task ID or assignee ID in request | Assigning someone else's work or assigning out-of-scope personnel |
| Claiming work at an unauthorized warehouse | Access to inventory, customer data, or internal operations |
| Sending parallel claim requests | Two people both obtain evidence that they claimed the same task |
| Assigning multiple tasks to one worker simultaneously | Exceeding capacity even though each individual request looks valid |
| Reusing an old assignment after reassignment | Continuing to pick goods or confirm completion without authorization |
| Letting a lease expire and auto-reassigning | Two people handle the same task if the first already started offline/physically |
| Spoofing a partner callback as an assignment command | Switching executors outside permitted workflows |

## 3. Choosing the right unit to protect

### 3.1. Order, task, and assignment are three distinct objects

An order can split into two parcels from two warehouses. Each parcel may go through picking, packing, and delivery. Putting a single `assignee_id` column on the order usually cannot express these relationships.

You can distinguish:

- **Order**: commercial commitment, order lines, and overall state.
- **Fulfillment task**: a specific work scope, such as picking two units of SKU X at warehouse A for parcel P.
- **Assignment**: a grant of authority for one principal to execute a task, with start time, end time, and reason for change.
- **Work offer**: a time-limited invitation, if the workflow has an acceptance step; not yet execution authority.

A model may send multiple offers simultaneously while allowing only one person to accept the task. In that case, the exclusivity invariant must apply to the active assignment, not the number of notifications sent.

### 3.2. Splitting an order must not create extra fulfillment capacity

If an order allows fulfilling 5 units, creating two tasks for quantities 3 and 3 creates the possibility of over-fulfillment. Therefore, beyond per-task exclusivity, there is an allocation-level invariant:

```text
Sum of committed quantities across valid tasks
+ already fulfilled quantity
<= quantity permitted for fulfillment under current revision
```

Explicitly define which task states hold an allocation. A task cancelled before execution may release quantity; a task under reconciliation after picking must not be treated as if it never existed.

Creating, splitting, or merging tasks must check this sum under appropriate concurrency control. Locking individual tasks does not protect the total allocation of a shared order line.

### 3.3. Fulfillment revision defines "what is being assigned"

An order may change address, quantity, item configuration, or fulfillment warehouse. An assignment must reference the confirmed scope, such as `fulfillmentRevision = 7`.

Not every note edit needs to invalidate tasks. Policy should define which changes affect scope or execution conditions and require a new revision. When such a change occurs, old tasks and assignments must be cancelled, updated, or routed to reconciliation via a controlled flow.

If orders and tasks reside in separate services, a local replica stating "order is still valid" may be stale. The system needs to define the execution-authority cutoff point and how late cancellations are handled; you cannot assume a previously received event is permanent proof the order is still shippable.

## 4. Core invariants

### 4.1. Right scope and right principal

1. The task belongs to the right tenant, warehouse, and fulfillment revision.
2. The dispatcher has authority to assign that task type within that scope.
3. The assignee is active and authorized to take work in the corresponding warehouse or zone.
4. Subsequent step executors match the current assignment or have explicitly defined delegation rights.
5. Service accounts, partners, and admin tools must also go through corresponding policy checks.

Owning an order as a buyer does not grant permission to pick which warehouse worker fulfills it. Conversely, a worker permitted to view a task list does not automatically have permission to assign tasks to others.

### 4.2. Eligibility to accept and execute

Conditions may include:

- Active certification or skills for the item type.
- Access rights to the warehouse, delivery zone, or customer segment.
- Shift and availability status per policy.
- Capability to handle cold-chain, special-handling items, or equipment-dependent tasks.
- Sufficient remaining capacity after adding the task.
- Segregation of duties, if an approver cannot simultaneously act as executor.

Not every system needs all of these conditions. What matters is that conditions required by the business are checked server-side, with clear data sources and evaluation timing.

### 4.3. Exclusivity over the selected scope

In this lesson's single-assignee model:

```text
For each task:
  active assignment count <= 1

If task is ASSIGNED or IN_PROGRESS:
  there must be exactly one active assignment

If task is READY, COMPLETED, or CANCELLED:
  no assignment permits starting new operations
```

An ended assignment remains in history but no longer grants authority. Do not delete history just to make a "no duplicate assignments" query look clean.

### 4.4. Workload capacity

If capacity is measured in load units:

```text
0 <= in_use_units <= capacity_units
```

`in_use_units` must include reserved or in-progress work per system definition. Do not use "number of tasks visible on UI" as the decision source.

If tasks carry different loads, limiting by task count can fail. A 10-load-unit job must not fit into 1 remaining unit just because it counts as "one task".

### 4.5. Authority bound to the current assignment generation

Each grant or revocation needs a monotonically increasing authority generation, called `assignmentEpoch` here:

```text
Execution request is accepted only if:
  actor is allowed to act
  assignmentId is the current assignment
  assignmentEpoch matches the current generation
  task is in a state permitting that action
  revision and mandatory conditions remain valid
```

The fact that a request was once valid does not prove it remains valid after reassignment.

## 5. Authoritative data sources

| Data | Authoritative source | What client may propose |
| --- | --- | --- |
| Tenant and actor identity | Verified authentication context | Cannot self-declare to expand privileges |
| Task, warehouse, task type, allocation | Task record and fulfillment revision | Task ID to indicate intended target |
| Assignee | Staff or partner profile plus policy | Assignee ID if actor has dispatch rights |
| Skills and licenses | Controlled capability management source | Reject self-declared "eligible" flags |
| Remaining capacity | Concurrency-controlled capacity data | Reject client-computed free slots |
| New state | Server-side state machine | Business command, not arbitrary target state |
| Timestamp and epoch | Server-managed clock and version | Client time can only be reference metadata |
| Reassignment reason | Dispatch command and audit trail | Reason text within permitted bounds |

"Online" status or recent location is a supporting signal, not proof that someone has authorization and capacity. If licenses or warehouse access can be revoked, determine whether re-checks are needed at start time or before sensitive actions.

Do not trust a callback just because it carries `assignedBySystem = true`. The sender must be verified, and that event type must be authorized to mutate that exact slice of data in the integration model.

## 6. State machine: assignment is not sending a notification

A simplified state machine:

```mermaid
stateDiagram-v2
    [*] --> READY
    READY --> ASSIGNED: Valid assignment
    ASSIGNED --> ASSIGNED: Reassigned before start
    ASSIGNED --> READY: Revoked before start
    ASSIGNED --> IN_PROGRESS: Current assignee starts
    IN_PROGRESS --> COMPLETED: Completed within scope
    READY --> CANCELLED: Cancelled before execution
    ASSIGNED --> CANCELLED: Safely cancelled before execution
    ASSIGNED --> HOLD: Uncertain situation
    IN_PROGRESS --> HOLD: Needs reconciliation or handover
```

In the example, only an `ACTIVE` assignment of a task in `ASSIGNED` or `IN_PROGRESS` grants corresponding execution authority. Upon entering `HOLD`, the system blocks regular actions until reconciliation decides next authority.

| State transition | Key conditions |
| --- | --- |
| READY → ASSIGNED | Actor permitted to assign; valid assignee; sufficient capacity; matching revision |
| ASSIGNED → IN_PROGRESS | Actor belongs to current assignment; matching epoch; start conditions still valid |
| ASSIGNED → ASSIGNED (new assignee) | Reassigned under dedicated permission; no physical execution to resolve; close old assignment |
| ASSIGNED → READY | Revoke authority and release corresponding capacity once |
| IN_PROGRESS → COMPLETED | Sufficient evidence and outcome per task type; prevent duplicate completion |
| Pre-execution state → CANCELLED | Cancellation leaves no active execution authority or wrongly held capacity |
| Incident state → HOLD | Preserve context, block normal flows, require controlled resolution |

Do not allow direct reassignment by default once a task is `IN_PROGRESS`. If the previous worker already holds the goods, changing `assignee_id` in the database does not physically transfer the goods to the new worker. Handover, custody confirmation, or reconciliation is needed before granting subsequent authority per policy.

Sending a push notification, email, or device alert is not an assignment state transition. A notification can arrive late, duplicate, or drop; the source of truth remains current server state.

## 7. Data model and constraints

You can use these entities:

```text
FulfillmentTask
  id, tenant_id, warehouse_id
  fulfillment_revision, task_type, allocation
  status, version, assignment_epoch

FulfillmentAssignment
  id, tenant_id, task_id, assignee_id
  assignment_epoch, status
  assigned_by, started_at, ended_at, reason

AssigneeCapacity
  tenant_id, assignee_id
  capacity_units, in_use_units, version

CommandResult
  scope, idempotency_key, request_fingerprint, response

OutboxEvent
  event_id, aggregate_id, aggregate_version, event_type, payload
```

The task can also store `current_assignment_id` for fast lookup. If you store both this pointer and status on the assignment table, update them consistently in the same transaction and verify the relationship belongs to the same task; never let two sources of authority contradict each other.

### 7.1. Constraint against two ACTIVE assignments

Example using PostgreSQL conditional index syntax, assuming the assignment table has appropriate non-null columns and foreign keys:

```sql
CREATE UNIQUE INDEX uq_task_one_active_assignment
ON fulfillment_assignments (tenant_id, task_id)
WHERE status = 'ACTIVE';

CREATE UNIQUE INDEX uq_task_assignment_epoch
ON fulfillment_assignments (tenant_id, task_id, assignment_epoch);
```

The first index blocks two `ACTIVE` assignments for the same task, even if a write path omits an application check. The second index prevents reusing an assignment generation.

Foreign keys should ensure task and assignee belong to the right data scope. If tenant is denormalized across tables, composite foreign keys including tenant can protect that relationship. A foreign key on ID alone does not prove same-tenant relationship if IDs are not already scoped that way.

Unique indexes do not prove the assignee has the required skills, is under capacity, or that the task is still eligible for execution. Those are separate defense layers.

### 7.2. Do not just update a single assignee column

A reassignment may require:

1. Ending the old assignment and recording the reason.
2. Releasing the old assignee's load if that load is still genuinely held.
3. Checking and reserving load for the new assignee.
4. Creating a new assignment with a higher epoch.
5. Updating the task and version.
6. Recording the command result, audit, and event.

If these tables share a database, coordinate them in a transaction. If external services are involved, represent intermediate incomplete states and failure handling rather than treating a local transaction as completing the entire handoff.

## 8. Safe assignment flow in a single database

Conceptual flow for initial assignment:

```text
1. Authenticate actor; validate command structure.
2. Begin transaction.
3. Load and lock task within authorized tenant/scope.
4. Check actor's authorization for command type and object.
5. Claim idempotency key or return already-completed result.
6. For new command: verify expected version, state, and revision.
7. Load assignee; verify scope, skills, and mandatory conditions.
8. Reserve workload capacity via conditional update.
9. Create ACTIVE assignment with new epoch; update task.
10. Record idempotency result, audit, and outbox.
11. Commit; return assignment ID, epoch, and new task version.
```

A retry of an already-succeeded command may carry the old version. The system should recognize the already-processed command before treating that version as a conflicting new command. However, returning the stored result must still verify the current caller is permitted to receive that data.

### 8.1. Locking the task to serialize claiming the same task

```sql
SELECT id, warehouse_id, status, version,
       fulfillment_revision, assignment_epoch
FROM fulfillment_tasks
WHERE id = :task_id
  AND tenant_id = :tenant_id
FOR UPDATE;
```

Tenant comes from the authenticated context. After loading the task, policy must still check warehouse, task type, and specific dispatch scope. If unauthorized, make no changes.

When two people claim the same task simultaneously, the one acquiring the lock first can move the task to `ASSIGNED`. The second must re-read state under the lock and see it is no longer available; do not continue relying on the `READY` state read before the transaction.

### 8.2. Locking the task is not enough to protect assignee capacity

Two transactions claiming two different tasks might both see the assignee has one free slot left. Because they lock different tasks, both can still exceed capacity if capacity is checked via plain reads.

Capacity can be reserved via a conditional update on the shared capacity record:

```sql
UPDATE assignee_capacity
SET in_use_units = in_use_units + :load_units,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND assignee_id = :assignee_id
  AND enabled = TRUE
  AND :load_units > 0
  AND in_use_units <= capacity_units - :load_units;
```

This assumes `load_units` is bounded to business domain ranges, and capacity and in-use units have appropriate non-negative constraints. Verify that exactly one row is updated. If capacity cannot be reserved, roll back changes and respond per contract; do not create the assignment anyway and rely on a background job to fix it.

If the transaction fails while creating the assignment, the capacity reservation in the same transaction must roll back as well. On completion or revocation, reducing load must be tied to a single successful state transition; duplicate callbacks must not decrement in-use load twice.

### 8.3. Locking conventions must cover all write paths

Assignment, self-claim, reassignment, cancellation, completion, and admin task flows must follow the shared locking protocol. For reassignment, if both old and new assignee capacity records must be locked, lock them in a deterministic order to reduce deadlock risk.

Locking a task does not automatically protect order-line allocation totals or parent-order conditions. When those can mutate concurrently, define shared lock boundaries or compatible version controls. If multiple object types must be locked, define a global lock ordering across all flows.

Optimistic locking can replace some pessimistic locks, but all dependent writes must reside in a transaction that rolls back if version checks fail. Do not report a conflict after already committing capacity holds or assignment creation.

## 9. Java example: domain rule validation

The snippet below illustrates checks for **initial assignment from READY**. Snapshots must be structurally validated internal data, not objects deserialized directly from JSON.

```java
import java.util.Objects;
import java.util.Set;

public final class AssignmentRules {
    public enum TaskState {
        READY, ASSIGNED, IN_PROGRESS, HOLD, COMPLETED, CANCELLED
    }

    public record TaskView(
            String tenantId,
            String warehouseId,
            TaskState state,
            long version,
            int loadUnits,
            Set<String> requiredSkills) {}

    public record AssigneeView(
            String tenantId,
            boolean enabled,
            Set<String> allowedWarehouseIds,
            Set<String> skills,
            int freeUnits) {}

    public static void validateInitialAssignment(
            TaskView task,
            AssigneeView assignee,
            long expectedTaskVersion) {

        Objects.requireNonNull(task);
        Objects.requireNonNull(assignee);

        if (!Objects.equals(task.tenantId(), assignee.tenantId())) {
            throw new IllegalStateException("Tenant mismatch");
        }
        if (task.state() != TaskState.READY) {
            throw new IllegalStateException("Task is not ready");
        }
        if (task.version() != expectedTaskVersion) {
            throw new IllegalStateException("Task version changed");
        }
        if (!assignee.enabled()) {
            throw new IllegalStateException("Assignee is disabled");
        }
        if (!assignee.allowedWarehouseIds().contains(task.warehouseId())) {
            throw new IllegalStateException("Warehouse not allowed");
        }
        if (!assignee.skills().containsAll(task.requiredSkills())) {
            throw new IllegalStateException("Required skills missing");
        }
        if (task.loadUnits() <= 0
                || assignee.freeUnits() < task.loadUnits()) {
            throw new IllegalStateException("Insufficient capacity");
        }
    }

    private AssignmentRules() {}
}
```

This function does not check actor authorization, certification expiry, parent-order revision, assignment uniqueness, or idempotency. Those must be implemented in the appropriate components of the business flow.

Specifically, `freeUnits` is a snapshot. Returning successfully from this method does not guarantee capacity remains at commit time. A conditional update or lock on the shared capacity record determines whether capacity is actually reserved.

Skill sets and warehouse permissions must be constructed from authoritative sources, with explicit update and revocation policies. A list sent by the client does not become trustworthy merely by being passed into a class named "Rules".

## 10. Idempotency: one assignment intent produces one effect

An assignment may commit while its response is lost. If the client resends and the backend creates a new assignment or reserves capacity again, state can corrupt even though the assignee is the same person.

A deduplication record should include:

```text
scope = tenant + actor + task + command_type
key = identifier of a single operation intent
fingerprint = command + assignee + expectedVersion + meaningful parameters
result = assignmentId + epoch + taskVersion + completed outcome
```

The server builds the fingerprint from a normalized command representation. Same key with a different assignee, task, or meaningful payload must be rejected per contract, not silently applied to the new content.

| Scenario | Behavior to guarantee |
| --- | --- |
| Same key, same content, command already succeeded | Return stored result; do not reserve capacity or emit new effects |
| Two concurrent requests with same key | Only one flow processes; the other waits or receives appropriate status |
| Same key with changed assignee | Report key-reuse conflict |
| Assignment rolled back | Do not leave a false "success" result persisted |
| Two actors use different keys to claim simultaneously | Task exclusivity invariant still blocks duplicate claim |
| Key retention expires | State rules and uniqueness constraints continue protecting data |

The unique constraint on scope and key must coordinate with the assignment transaction. A "check key doesn't exist, assign, then insert key" pattern can execute twice under concurrent requests.

Idempotency only recognizes retries of the same intent. It does not stop distinct commands from targeting the same resource; transactions and invariants remain essential.

## 11. Reassignment and revoking stale authority

### 11.1. An example of a late request

Suppose worker A receives a task at epoch 8. The dispatcher reassigns to B and creates epoch 9. A's device still holds the old screen and sends:

```http
POST /fulfillment-tasks/task_701/start
Content-Type: application/json

{
  "assignmentId": "assignment_old",
  "assignmentEpoch": 8
}
```

The backend must verify actor A, assignment ID, epoch, and current state inside a concurrency-controlled operation. The request must be rejected because A no longer holds current authority; checking only "A was once assigned this task" is insufficient.

The client-sent epoch is a proposed condition to match against, not authoritative truth. New epochs must be generated and stored by the server. Epochs also do not replace authentication: someone guessing the right epoch still cannot act for the current assignee.

### 11.2. Check and act must share the same protection boundary

The following pattern has a race window:

```text
Read assignment: A still has authority
Dispatcher switches to B
A records task start based on stale read
```

For database mutations, checking current authority and writing the state transition must be locked or conditionally updated within the same transaction.

For an external warehouse service or device, propagate assignment context and enforce stale-request rejection where the side effect executes. Storing epochs only in the coordination service without the warehouse service checking them provides inadequate protection.

### 11.3. Fencing tokens and their limitations

A monotonically increasing epoch can act as a fencing token: the target resource rejects commands from superseded generations. However, comparing a token only against "highest value seen so far" does not cover every revocation scenario. If the target resource has not yet learned of epoch 9, a late epoch 8 command can still be accepted.

The design must specify how the target resource knows the valid generation: checking the current authority source, registering the new generation before allowing further operations, or using a suitable revocation protocol. Checking and acting at the target resource must also avoid race windows.

QR codes, links, or signed tokens issued for an old assignment may remain cryptographically valid while being operationally revoked. For sensitive operations, verify current state or use a corresponding revocation mechanism.

## 12. Timeouts, leases, and physical side effects

Leases can time-bound a work offer or an active authority grant. Distinguish:

- **Expired unclaimed offer**: usually safe to release the invitation if execution authority was never granted.
- **Expired granted assignment**: requires knowing whether the previous worker already started and might continue acting offline/externally.
- **Expired device connection**: indicates loss of communication, not proof that goods were not picked.

For example, A picked a parcel and their phone lost connectivity. Automatically returning the task to READY and assigning B can cause two conflicting physical actions. One option is moving the task to HOLD, verifying item location, and performing a handoff before reopening.

Lease renewals must bind to the exact active assignment, actor, and epoch. Do not let a late heartbeat extend revoked authority. The expiration clock must be server-controlled; device-reported timestamps must not extend authority.

For offline operations, the system needs an explicit risk-acceptance and reconciliation model. Immediate revocation cannot be guaranteed on an unreachable device if that device is still allowed to perform physical actions.

## 13. Coordinating with external services and notifications

### 13.1. Committing assignment and event emission intent

If writing the assignment succeeds but publishing the event fails, the assignee may not know they were assigned work. If the event is published before commit, the assignee may see an assignment that later rolled back.

The outbox pattern stores the assignment and event emission intent in the same local transaction:

```text
Transaction:
  reserve capacity
  create assignment
  update task/version/epoch
  write CommandResult
  write OutboxEvent
Commit

Publisher:
  emits event with eventId, taskId, assignmentId, epoch, and version
```

Outbox alone does not guarantee single processing by consumers. Consumers must detect duplicate events and prevent stale events from overwriting newer state.

For example, an "assigned A, epoch 8" event arriving after "assigned B, epoch 9" must not cause a screen or warehouse service to revert to treating A as the current assignee. Caches and read models must check version/epoch; sensitive actions must still check the appropriate authority source.

### 13.2. External partners may require an acceptance step

If handoff to a carrier is not guaranteed to succeed immediately, use an intermediate state indicating requested or pending acceptance. Only mark as assigned/dispatched per business definition once required conditions are met.

A timeout calling a partner does not prove the partner did not receive the request. Before assigning to another partner, use a stable identifier to query, cancel, or reconcile the old request per integration capabilities.

Do not hold database locks open across unbounded network calls. Design states, retries, idempotency, and compensation to handle parts outside the transaction. If cancellation is unconfirmed, represent that uncertainty rather than granting two exclusive execution rights in parallel.

## 14. Data access rights accompanying assignment

Assignment may open read access to recipient details, warehouse bin locations, or handling instructions. Determine when and how much data is truly necessary:

- Task lists for selection may show only zone, job type, and estimated load.
- Once validly claimed, the executor gains access to data required for the job.
- After revocation, mutation and sensitive read APIs must re-verify current authorization.
- Past executors may still read partial history if reconciliation policy requires; that access must be separately defined.

Document download URLs or long-lived tokens may continue working post-revocation without proper controls. Consider lifetimes, scopes, and status checks at access time.

Revoking server-side access cannot erase information already screenshotted or cached on a device. Therefore, minimize exposed data from the start and enforce application data-handling policies suitable for the operational model.

## 15. Testing logic-attack scenarios

Do not test only whether the API returns success or failure. Verify active assignments, capacity, versions, epochs, history, and side effects after transactions finish.

| Scenario | Invariant to observe |
| --- | --- |
| Actor without dispatch rights sends assign command | No assignment created or capacity reserved |
| Swap task ID to another tenant or warehouse | Object scope protected, no unauthorized data leaked |
| Self-claim injecting someone else's assignee ID | Assignee identity still derived properly or request rejected |
| Inject flags bypassing capacity, state, or tenant in payload | No effect on authoritative data |
| Assign to disabled worker or worker lacking skills | No execution authority granted |
| Two workers simultaneously claim one task with different keys | Only one ACTIVE assignment; loser holds no capacity |
| Two tasks race for a worker's last unit of capacity | Capacity never exceeded, even though tasks have separate locks |
| Same command retried after lost response | Same result returned, capacity reserved and effects created once |
| Same idempotency key with changed assignee | Conflict reported, no silent reassignment |
| Reassign A to B then A sends old start or complete command | Old epoch and assignment no longer hold authority |
| A starts concurrently with reassignment to B | Only one valid decision committed per state machine |
| Order cancelled concurrently with assignment | No authority granted on invalidated revision per chosen protocol |
| Failure after reserving capacity but before creating assignment | All local changes roll back |
| Duplicate completion or revocation events | Capacity not decremented twice or completion recorded twice |
| Assignment A event arrives after assignment B event | Read model and execution authority do not revert to stale epoch |
| Lease expires while previous worker already picked goods | No new execution authority granted bypassing reconciliation |
| Repeated task splitting to exceed order-line quantity | Total allocated and fulfilled never exceeds fulfillment entitlement |
| Certification revoked between assignment and start | Re-check rule at sensitive step is enforced |
| Background job or admin tool reassigns worker | Invariants and audit trail preserved like all other write paths |

For concurrency testing, use synchronization barriers so both threads reach task or capacity acquisition together, rather than relying on sending requests "close together". After both finish, inspect data from the committed source.

Some invariant assertions can be expressed as:

```text
For every task in the single-assignee model:
  ACTIVE assignment count <= 1

For every assignee:
  0 <= in_use_units <= capacity_units

For every mutating command:
  actor and current assignment match policy
  task state permits action
  epoch and revision remain valid

For every successful reassignment:
  old history remains intact
  old assignment no longer holds execution authority
  new authority generation is greater than the replaced one
```

If workload is derived from multiple assignments, reconcile that sum against stored counters per status definitions. Also test command chains such as claim → retry → reassign → stale heartbeat → stale completion, because flaws often surface in how commands compose rather than in a single endpoint.

## 16. Audit, discrepancy detection, and design self-check

An audit record should help answer:

- Who requested, who was assigned, and what role did the actor hold at that time?
- Which warehouse, tenant, and revision did the task belong to?
- What were the assignment ID, epoch, and before/after versions?
- Which policy or condition allowed or denied the decision?
- Were any conditions bypassed under exception authority; who approved and why?
- How much load was reserved or released, and are any external side effects still uncertain?

Record appropriate correlation IDs and command identifiers; do not log authentication tokens or unnecessary recipient data. "Successfully assigned" records must reflect committed decisions; avoid logging success for a transaction that later rolls back.

Monitor signals such as repeated requests with stale epochs, an actor attempting out-of-scope assignments, repeated capacity conflicts, or `ACTIVE` assignments mismatched with task state. These signals can also stem from offline devices or buggy integrations; context is needed to distinguish causes.

Before implementation, be able to answer:

1. Which unit is assigned exclusively, and where is total quantity across tasks protected?
2. Does the actor have dispatch authority or only claim authority; is it scoped by warehouse, tenant, or task type?
3. Where do assignee conditions come from, and at which steps are they re-checked?
4. What mechanism arbitrates two requests racing for the same task or last unit of capacity?
5. Does retrying a successful command create a new assignment, capacity hold, or notification?
6. Upon reassignment, how are stale requests blocked at both the authority source and execution point?
7. If connectivity drops after picking goods, how does the system represent and resolve that state?
8. Notifications, callbacks, and caches can be stale; what source determines final execution authority?

A secure assignment design identifies the authorized principal, execution scope, active conditions, and current authority generation. When those decisions are guarded on write and cross-checked at each sensitive action, payload tampering, concurrent claims, or stale request replays cannot manufacture fulfillment authority outside business rules.
