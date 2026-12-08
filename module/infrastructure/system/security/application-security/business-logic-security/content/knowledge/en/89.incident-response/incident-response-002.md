# Emergency feature disablement

This lesson belongs to the **Incident Response** chapter of the business logic security module (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`). It focuses on how to halt an abused capability while upholding rules for authorization, state, transactions, approvals, and duplicate-execution prevention.

When an API is found to bypass approvals or execute refunds multiple times, fixing code usually takes time to deploy. An emergency disablement mechanism limits damage in the meantime. However, flipping a switch to "OFF" does not prove workers have stopped sending commands or that in-flight requests can no longer produce side effects.

The goal of this lesson is to design a mechanism that can answer: **which action is being blocked, in what scope, from which decision point, and what evidence shows the block is effective?**

After this lesson, you should be able to:

- Select a disablement scope based on the business operation and risk level.
- Distinguish halting admission, freezing execution, and handling transactions that already produced effects.
- Place guards across APIs, application services, workers, and effect-producing boundaries.
- Handle misconfigurations, stale caches, disconnected nodes, and races with transactions.
- Preserve state machines and idempotency during a pause.
- Protect permissions for changing emergency controls and preserve operational evidence.
- Test activation, effectiveness verification, and controlled reopening.

## 1. What does emergency feature disablement actually change?

**Emergency feature disablement** is the ability to move a portion of system behavior into a restricted state following a pre-prepared procedure. The restricted target may be an operation, a payment method, a tenant, a deployment region, or a processing flow version.

For example:

~~~text
Allow viewing refund request statuses.
Pause creating new automatic refund requests.
Freeze workers sending refund commands if the execution path is being exploited.
Continue receiving valid results for already-sent commands for reconciliation.
~~~

This is an operational policy change with business impact. You must define both the blocked behaviors and the processing paths to maintain so incurred obligations are not lost.

AWS Well-Architected describes an emergency lever as a rapid, pre-tested procedure used to disable, limit, or alter behavior during an incident, with clear activation and release criteria. This lesson applies that idea to containing business logic abuse. [AWS: Implement emergency levers](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel05-bp07.html).

### 1.1. Related mechanisms

| Mechanism | Primary purpose | Considerations for business logic incidents |
|---|---|---|
| Release feature flag | Select versions or user cohorts enabled for a feature | Older branches may also contain the bug; targeting must match scope |
| Emergency switch | Restrict harmful actions under a predefined contract | Must cover all execution paths and produce effectiveness evidence |
| Circuit breaker | Reduce calls to a failing dependency based on operational signals | A healthy dependency can still execute an invalid business operation |
| Code rollback | Revert to a previous software version | Does not automatically reverse data or already-sent commands |
| Object/tenant lock | Isolate a specific object or scope | Must verify identity and object-level permissions server-side |
| WAF or route blocking | Reduce a class of traffic at the edge | Can miss workers, other APIs, or internal flows |

These mechanisms can work together. A flag only becomes a reliable emergency control when its usage, control permissions, fallback behavior, and enforcement points satisfy the incident contract.

## 2. Start from the violated invariant

Suppose an automatic refund system must protect:

~~~text
Each new refund does not exceed the remaining refundable amount; total refunded does not exceed the order's eligible refund value.
The request belongs to the right tenant and a principal authorized on the order.
Required approvals are complete, bound to the exact amount and version.
One business operation produces only one refund effect.
~~~

An incident occurs when two workers execute the same request concurrently or when the amount data is altered after approval. The operation that must be prevented is **producing additional uncontrolled refund effects**, not merely viewing a UI screen.

Write the containment objective in a verifiable form:

~~~text
Scope: automatic refunds for tenant T.
Danger point: sending a refund creation command to the provider.
Objective: no new dispatches after the confirmed effective boundary.
Managed exceptions: commands sent before the boundary with unknown outcomes.
Continued paths: viewing status and reconciling authenticated results.
~~~

If it is unclear whether the bug lies solely in admission or inside the worker, prioritize a blocking mode covering the harm path. Letting an existing queue drain is a business decision requiring evidence that those jobs are safe.

## 3. Define scope and precedence order

### 3.1. Disable by business action

A name like `refund.enabled` easily causes different teams to interpret it differently. One service interprets it as "hide the button," another as "stop creating requests," while the worker keeps sending funds.

A clearer contract:

| Action | Example identifier | Meaning |
|---|---|---|
| Admit new intent | `CREATE_REFUND` | Create a new refund request |
| Produce effect | `EXECUTE_REFUND` | Send a new refund command |
| Read outcome | `READ_REFUND_STATUS` | View status within authorized scope |
| Reconcile | `RECONCILE_REFUND` | Query and record actual outcomes per workflow |

Separate permission to "query results" from "resend command." A function named `reconcile` that automatically resends when no result is found can reopen the exact path being blocked.

### 3.2. Scope must come from trusted context

A combination can be used:

~~~text
environment + businessAction + tenant + region + provider
~~~

`tenant`, actor identity, and object permissions must be resolved from authenticated context and server-side data. Never let clients supply a header like `X-Emergency-Bypass: true` or swap the tenant in the payload to escape a lock scope.

Jobs in a queue must link to durable objects; workers re-verify required context per contract. Stale or client-initiated metadata does not grant execution authority on its own.

### 3.3. Restriction decisions must have clear precedence

An example model:

~~~text
Every active deny covering the action and scope must be respected.
A local recovery allow takes effect only when covering denies have been adjusted.
Normal release configuration must not automatically overwrite an emergency lock.
~~~

Do not merely compare version numbers of two records with different scopes to pick the "newest" one. System-wide locks and tenant-specific locks may both be active; the combined policy must be evaluated.

## 4. Operating modes need explicit contracts

An illustrative design uses three modes:

| Mode | Create new requests | Execute existing requests | Authorized read/reconcile |
|---|---|---|---|
| `NORMAL` | Per normal guards | Per normal guards | Per normal guards |
| `ADMISSION_STOPPED` | Blocked | May continue if draining is permitted and all guards still hold | Maintain paths assessed as safe |
| `FROZEN` | Blocked | Block new effect-producing attempts | Maintain paths assessed as safe |

`ADMISSION_STOPPED` fits when limiting new input and pending work has been confirmed safe. If the vulnerability lies in execution, select `FROZEN` for that scope.

Do not mark a held request as `FAILED`, `CANCELLED`, or `REFUNDED` merely to clear queue backlog. State must reflect business truth.

### 4.1. Emergency stop does not mean cancelling transactions

~~~text
REQUESTED → APPROVED → READY → SUBMITTED → SUCCEEDED
                                      ↘ UNKNOWN → reconcile

READY --emergency lock--> held, command not yet sent
SUBMITTED/UNKNOWN --------> verify whether effect occurred
~~~

The hold state can be a coordination field or a dedicated state depending on the model. It must preserve the original business state, hold reason, and conditions to resume. Never move `SUBMITTED` back to `READY` when it is unknown whether the provider executed it.

## 5. Cover every effect-producing path

Hiding a button in the UI informs users of the status. Enforcement must occur server-side, including paths that can bypass the UI:

- REST, GraphQL, or legacy API versions.
- Admin portals, support tools, and batch imports.
- Workers, schedulers, retry consumers, and recovery jobs.
- Webhooks or event streams capable of triggering new operations.
- Internal services calling application services or provider adapters directly.

OWASP recommends enforcing authorization server-side with a final check right before executing transactions. For emergency locks, operational guards can be added at the corresponding boundaries; these guards must still accompany authorization and transaction data checks. [OWASP: Transaction Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

A pipeline can be arranged as:

~~~text
API: reject locked input early
  → Application service: authenticate actor, object, state, and policy
  → Transaction: check data and durably record decision consistently
  → Outbox/queue: persist intent durably
  → Worker: re-evaluate current lock before a new execution attempt
  → Provider adapter: protect dispatch boundary per contract
~~~

Repeating checks across boundaries is useful when timing and responsibilities differ. Share consistent policy semantics so the API does not think the scope is frozen while the worker thinks only admission stopped.

These guards alone do not create atomicity between an external configuration system and a database or provider. The next section defines the actual guarantees at that boundary.

## 6. Effective boundaries and in-flight requests

### 6.1. Distinguish request-to-disable time from blocked time

~~~text
t0: operator submits lock request
t1: control plane records revision R
t2: nodes in scope apply R
t3: work past the decision point is handled or isolated
t4: verify containment condition per contract
~~~

These are logical milestones; do not assume timestamps across multiple nodes reflect exact ordering. Supplement with revisions, operation IDs, durable state, and confirmation events.

Do not report "completely stopped" at `t1` alone. The system needs an observable criterion—for instance, all executors serving the scope have applied `R` or been isolated, and no new executions occur outside the identified in-flight set.

### 6.2. Race between reading a flag and producing an effect

~~~text
Worker A reads NORMAL at revision 41.
Operator sets FROZEN at revision 42.
Worker A proceeds to send command based on stale decision.
~~~

Re-reading right before sending narrows the window but still leaves a race gap. A requirement of "zero effects after the control plane accepts the command" may exceed what an asynchronous configuration architecture can guarantee.

Choose and state the guarantee clearly:

| Desired guarantee | Design direction to consider |
|---|---|
| Nodes stop initiating within a bounded operational delay | Config distribution, freshness measurement, application ack, and isolating stale nodes |
| Acceptance decisions do not bypass the lock on the same database | Guard within the same transaction boundary with verified locking or serialization |
| Stale executors cannot continue writing after losing authority | Fencing/version mechanism checked by the effect-producing target |
| Block dispatches to external provider | Enforced egress point, or equivalent mechanism supported by the provider |

A plain read of `enabled` inside an ordinary transaction does not automatically serialize against policy updates. For databases, verify isolation levels, locks, update statements, and actual contention order. For providers, an internal transaction cannot recall a request already accepted externally.

### 6.3. Operations that already went external

Classify based on evidence:

- Not yet sent: can be held before a new execution attempt.
- Sent and confirmed succeeded: record accurately; do not resend.
- Sent and confirmed failed without effect: handle per state machine.
- Timeout or lost connection, unknown outcome: route to reconciliation.

Do not turn an HTTP timeout into a conclusion of "not refunded." Canceling a local task does not prove the provider canceled the effect either.

## 7. Control plane and data plane during an incident

The **control plane** is the path for changing policies. The **data plane** is where policy is enforced per operation. They have distinct requirements:

| Component | Preparation needed |
|---|---|
| Control plane | Operational permissions, scope validation, versioning, audit, and access when primary paths fail |
| Distribution | Revision application capability, latency, reconnects, restarts, and anti-rollback protection |
| Data plane | Suitable local/synchronous decisions, cache limits, fallback, and telemetry |
| Verification | Observe executor nodes and business effects, not just the admin UI state |

Do not make the switch changeable only through the very API being frozen. At the same time, backup admin paths need narrow permissions, protection, and prior drills; an endpoint skipping authentication creates another attack vector.

### 7.1. Configuration needs sufficient semantics

The example below is an illustrative data contract, not a specific product's configuration:

~~~json
{
  "policyKey": "automatic-refund",
  "environment": "production",
  "scope": { "tenantId": "tenant-T", "provider": "provider-P" },
  "mode": "FROZEN",
  "revision": 42,
  "incidentId": "INC-EXAMPLE-17",
  "reasonCode": "DUPLICATE_EXECUTION_RISK",
  "reviewRequired": true
}
~~~

`Revision` helps detect stale configurations within a defined ordering domain. It does not by itself guarantee replay protection, source authentication, or atomicity with effects. Design how revisions persist across restarts and how to handle config-source rollbacks.

Do not include tokens, full payment details, or descriptions containing personal data in public reasons. Users need appropriate status messages; operators need links to access-controlled incident records.

### 7.2. Disconnections and stale caches

Distinguish between:

~~~text
Read fresh and trusted NORMAL.
Read fresh and trusted FROZEN.
Only stale NORMAL beyond freshness limit remains.
Missing configuration, invalid schema, or unverified source.
~~~

For sensitive effect-producing actions in the example, an indeterminate state must block or hold per contract. Holding stale `NORMAL` indefinitely lets a disconnected node keep producing effects while other nodes are locked.

Freshness limits must rely on an appropriate time source; clock backward jumps must not make a cache look forever fresh. On restart, do not reuse local ticks from the previous process. If sample age cannot be determined, treat config quality as insufficient for operations requiring fresh samples.

### 7.3. Fallback depends on flag semantics

A flag `refund.execution.allowed` may require a default of `false` on the effect-producing path. With the inverted name `refund.execution.blocked`, the corresponding safe default is `true`.

OpenFeature specifies that flag evaluations under abnormal execution return the application-provided default; thus defaults must be chosen per business semantics. Receiving a boolean value does not by itself prove the provider is healthy or the configuration is fresh. [OpenFeature: Flag Evaluation API](https://openfeature.dev/specification/sections/flag-evaluation/).

Adapters must map errors, missing data, unexpected schemas, and stale conditions into deliberate outcomes. Maintained read or reconciliation paths must also pass their own authorization and guards; never create a blanket bypass branch called "safe mode."

## 8. Java example: policy decisions with explicit outcomes

The Java 17 example below models policy evaluation for a scope already resolved by the adapter. It does not invoke a specific feature flag SDK and does not perform transactions or provider requests.

~~~java
import java.util.Objects;

final class EmergencyPolicy {
    enum Action {
        CREATE_REFUND,
        EXECUTE_REFUND,
        READ_REFUND_STATUS,
        RECONCILE_REFUND
    }

    enum Mode {
        NORMAL,
        ADMISSION_STOPPED,
        FROZEN
    }

    enum Quality {
        CURRENT,
        STALE,
        UNAVAILABLE,
        INVALID
    }

    enum Outcome {
        PERMIT,
        BLOCKED,
        POLICY_UNCERTAIN
    }

    record Snapshot(Mode mode, long revision, Quality quality) {
        Snapshot {
            Objects.requireNonNull(mode);
            Objects.requireNonNull(quality);
            if (revision < 0) {
                throw new IllegalArgumentException("negative revision");
            }
        }
    }

    record Decision(Outcome outcome, long revision, String reason) {}

    Decision evaluate(Action action, Snapshot snapshot) {
        Objects.requireNonNull(action);
        long revision = snapshot == null ? -1 : snapshot.revision();

        if (action == Action.READ_REFUND_STATUS
                || action == Action.RECONCILE_REFUND) {
            return new Decision(
                    Outcome.PERMIT, revision, "RECOVERY_PATH_NOT_BLOCKED");
        }

        if (snapshot == null || snapshot.quality() != Quality.CURRENT) {
            return new Decision(
                    Outcome.POLICY_UNCERTAIN,
                    revision,
                    "CURRENT_POLICY_REQUIRED");
        }

        if (snapshot.mode() == Mode.FROZEN) {
            return new Decision(
                    Outcome.BLOCKED, revision, "EXECUTION_FROZEN");
        }

        if (snapshot.mode() == Mode.ADMISSION_STOPPED
                && action == Action.CREATE_REFUND) {
            return new Decision(
                    Outcome.BLOCKED, revision, "ADMISSION_STOPPED");
        }

        return new Decision(Outcome.PERMIT, revision, "POLICY_PERMITS");
    }
}
~~~

### 8.1. Conditions for using the example correctly

- `Snapshot` has already been resolved for the right environment, action, and scope from trusted context.
- The adapter is responsible for verifying source, schema, revision, and freshness; do not assign `CURRENT` merely because JSON parsed.
- When the adapter cannot supply a snapshot, pass missing data or map to `POLICY_UNCERTAIN`; do not fabricate a `NORMAL` snapshot.
- `PERMIT` only means the emergency guard did not block. The application service still checks authorization, approval, amount, state, and version.
- `RECONCILE_REFUND` in this contract only queries, ingests evidence, and updates valid outcomes; if sending a new command is needed, `EXECUTE_REFUND` must be evaluated.

A revision value of `-1` indicates no snapshot in the illustrative outcome. It is decision-explanation metadata, not permission to skip checks.

### 8.2. Guarantees the code does not yet provide

Reading a snapshot does not prevent the policy from changing afterward. The layer above does not yet enforce contention control against locking, prove every node received the new revision, or protect the provider boundary. Test the corresponding execution layers before declaring a containment boundary.

Do not cache a snapshot captured at HTTP request arrival to reuse indefinitely when a job runs minutes later. Conversely, do not apply a new policy to erase business outcomes already completed in the past.

## 9. Combining guards with transactions and idempotency

An application service flow can be described in pseudocode:

~~~text
Authenticate caller and resolve tenant from server context.
Verify object access permission and command result-read permission.
Look up idempotency by scope and command fingerprint.

If a completed result exists with matching payload and authorized caller:
    Return stored result; do not create a new operation.

If key conflicts on payload or operation has an unknown outcome:
    Handle per explicit contract; do not treat as a new request.

For a new operation:
    Evaluate emergency guard for CREATE_REFUND.
    Within designed consistency boundary:
        Check state, remaining refundable amount, approval, and version.
        Apply authoritative guard at decision point per contract.
        Persist intent, idempotency link, and outbox consistently.

Worker before a new dispatch:
    Re-resolve scope and guard EXECUTE_REFUND.
    Verify execution permission, state, and duplicate prevention.
    Hold job if blocked or policy is uncertain.
    Dispatch only when all conditions and required concurrency controls hold.
~~~

The steps above express responsibilities, not a copy-paste transaction algorithm. Claiming idempotency keys, preventing two workers from dispatching simultaneously, and racing against emergency locks must be implemented with appropriate data constraints and concurrency controls.

### 9.1. Retries while frozen

| Operation status | Behavior to define |
|---|---|
| Key never used | Temporarily block/hold new operation per policy |
| Same key, same payload, already succeeded | May return stored result after verifying permissions; do not resend |
| Same key but different payload | Report conflict; do not attach new data to old result |
| In progress or provider action unknown | Return appropriate status or reconcile; do not arbitrarily initiate a new dispatch |
| Key retention expired but object already completed | Invariants on the object must still prevent duplicate effects |

Do not delete idempotency records so users can "retry cleanly." A prolonged incident can make key retention windows critical; consider retention and durable business constraints.

### 9.2. Approvals and amounts must not freeze with the wrong semantics

Upon reopening, a long-waiting request may have an expired approval, an expired quote, or a changed remaining refundable balance. Waiting in a queue does not extend validity.

If material content changed, re-apply approval rules per business logic. Do not use emergency mode to bypass approval just to drain a backlog quickly.

## 10. Queues, outboxes, and pending work

### 10.1. Holding must differ from technical errors that retry

If every frozen job immediately throws an exception and requeues, the system can trigger a retry storm, spike load, and obscure the root incident.

Design how work is held:

- Pause or throttle consumers for the specific scope when the architecture supports it.
- Persist hold status and reason in a durable orchestration mechanism.
- Use bounded retry schedules tailored to the broker and recovery window.
- Preserve links between operation ID, idempotency key, and business state.

Do not ACK and drop messages without a durable record ensuring work will resume. Nor should you hold database locks or transactions open while waiting for operators to reopen.

### 10.2. Distinguish commands from events of past facts

~~~text
Command: "execute refund"
  → may need to be held before a new execution attempt.

Event: "provider confirmed refund succeeded"
  → must record the fact accurately and prevent duplicate processing.
~~~

Blocking every event containing the word "refund" can desynchronize ledgers and order states. An event can also trigger downstream effects; consumers must recognize and guard those new effects.

Webhooks continue processing only when source authentication, replay checks, and operation matching succeed per design. Emergency mode does not turn an arbitrary callback into trusted evidence.

### 10.3. Do not purge the backlog as a default containment step

The backlog may contain valid requests, dispatched commands with unknown outcomes, and data needed for investigation. Classify first:

| Work group | Handling direction |
|---|---|
| Not executed, still valid | Hold for re-evaluation upon recovery |
| Expired or no longer approved | Terminate per state machine and record reason |
| Shows signs of abuse | Isolate and preserve evidence per procedure |
| Dispatched, outcome unknown | Reconcile before any resend decision |
| Already succeeded, event delayed | Complete recording; do not re-execute |

## 11. Protecting switch control permissions

A mechanism able to halt a critical business flow can also be abused to cause an outage or reopen an attack path.

### 11.1. Permissions must be scoped by action and target scope

Separate permissions:

~~~text
View policy status and history.
Activate restrictions for an assigned scope.
Expand restriction scope.
Narrow or lift restrictions.
Modify the enforcement mechanism and fallbacks themselves.
~~~

Emergency activation permissions can be designed to be faster than reopening permissions, following pre-approved policy. If two-person approval is used, a clear emergency path is needed so containment is not delayed indefinitely. This is an organizational operational choice, not a requirement that every system have dual approval.

Break-glass paths require individual traceable identities, time-bound access, scoped permissions, and review mechanisms. Avoid shared admin accounts that obscure who acted.

### 11.2. Concurrent updates and unintended changes

If two operators edit policy concurrently, a change based on stale data can inadvertently reopen a newly locked scope. Use expected-revision checks or equivalent conditions; return a conflict rather than silently overwriting.

Control operations also need request IDs or appropriate idempotency controls. Losing a response after an update does not mean the update did not occur; operators must read the authoritative state before continuing.

A deployment or periodic config sync must not wipe out active locks. Test separately starting new nodes, changing app versions, and restoring the control plane from backup.

### 11.3. A review deadline is not an auto-reenable trigger

A review milestone reminds the owner to assess status. If the incident is not yet under control, hitting that milestone must not automatically lift the lock just to keep configuration from lingering.

If the system uses a TTL for overrides, explicitly define the post-TTL state. For security restrictions protecting an invariant, falling back to `NORMAL` can reopen the incident. A timer also does not substitute for recovery criteria and required evidence.

## 12. Activation and verification runbook

A runbook must be specific enough for on-call responders operating under time pressure and cognitive load. The steps below form a practical framework; fill in actual system names and permissions before applying.

### Step 1: Identify harmful behavior and incident commander

Record the incident ID, coordinator, detection signal, and invariant at risk of violation. Do not wait for full root cause analysis before containing if evidence already meets prepared activation criteria.

### Step 2: Select scope and mode

Identify the environment, tenant, provider, region, and actions to restrict. Verify the scope covers the exploited execution path. Without grounds to permit draining, do not choose an execution-continuing mode merely because the backlog is large.

### Step 3: Write policy through the protected control path

Submit the change with reason, incident ID, and expected revision. Record the update result and operator identity. When a response times out, verify actual state before submitting further changes.

### Step 4: Verify rollout level

Monitor API nodes, workers, and egress points within scope. Identify disconnected nodes, newly started nodes, or nodes that have not applied the target revision. If isolating a node, consider whether it can still send outbound requests; merely removing a node from a load balancer does not stop its workers.

### Step 5: Verify business behavior

Use prepared probes or test accounts without creating unintended real refunds. Verify new operations are blocked and maintained read/reconciliation paths still function with proper permissions.

Inspect durable data and dispatch points to cross-check. If you only have evidence that the policy was applied, report only that level; continue inspecting effect boundaries before declaring containment.

### Step 6: Classify in-flight work and preserve evidence

Catalog dispatched, held, unknown-outcome, and completed operations. Preserve config history, decision logs, traces, and provider links. Avoid direct data edits that erase pre-incident state.

### Step 7: Maintain restrictions and prepare recovery

Assign a review owner, criteria to keep the lock, and conditions to reopen. Fixes, reconciliation, and backlog plans must go together. User messaging should explain status and how to check results, avoiding nudging them to create multiple duplicate requests.

## 13. What evidence proves the block succeeded?

Combine at least three perspectives:

| Perspective | Evidence | Limitation |
|---|---|---|
| Control intent | Written policy, revision, actor, scope, reason | Does not prove executors applied it |
| Execution decision | Active revision, snapshot quality, block counts per action | Does not prove unguarded paths do not exist |
| Business effect | New dispatches, durable operations, provider results, and reconciliation | Must distinguish effects initiated before vs. after the boundary |

Examples of metrics to have:

- Count of executors in scope that applied the target revision and list of exceptions.
- Latency from update to application and time to containment per contract.
- Counts of `blocked`, `uncertain`, and `permit` decisions by controllable action/scope.
- Count of held jobs, oldest job age, and related storage usage.
- Count of operations with unknown outcomes, new dispatches, and invariant violations.
- Health status of maintained read and reconciliation paths.

Do not put high-cardinality operation IDs or user IDs into broad metric labels; use access-controlled logs/traces to investigate individual cases. Do not log secrets or full payment details in decision logs.

An audit record can include:

~~~text
incidentId, changeRequestId, operatorIdentity
policyKey, environment, scope, oldMode, newMode
expectedRevision, committedRevision
decisionPoint, appliedRevision, policyQuality
operationId, outcome, reasonCode
evidenceReference, reviewOwner
~~~

Audit design must account for audit-store failure: which changes are rejected, which emergency changes can be written via a durable fallback path, and how they are reconciled afterward. Never use an audit error as a default excuse to bypass all controls or disable containment.

Do not conclude safety simply because successful request counts drop to zero. Traffic may have dropped, telemetry may be lost, or workers may have switched to an unobserved call path.

## 14. Controlled reopening

Emergency disablement buys time to resolve the incident. Recovery requires confirming the system is safe enough to resume, including data and pending backlog.

### 14.1. Pre-reopen conditions

- The invariant-violating path is identified and fixed, with appropriate test evidence.
- Equivalent execution paths and older versions have been accounted for.
- Operations with unknown outcomes are classified and have a reconciliation plan.
- Guards for permissions, state, approvals, amounts, and duplicate prevention remain active.
- Serving nodes run the required code/policy versions.
- There is a decision owner, a monitor, and criteria to re-lock.

Do not use "alerts stopped firing" as the sole condition while the feature is still blocked and no safe test traffic has run.

### 14.2. Reopen by verified scope

Example progression:

~~~text
FROZEN across full affected scope
→ permit a controlled test scope
→ open a small cohort with load limits and monitor invariants
→ expand scope incrementally
→ return to NORMAL when conditions are met
~~~

Recovery scopes must rely on trusted data; clients must not self-declare as canary. Adjust covering denies per precedence rules so a test allow does not inadvertently unlock the entire system.

### 14.3. Drain backlog with re-validation

Before each new effect, re-check that conditions still hold. Pace work appropriately to avoid flooding the provider or creating fresh contention.

Do not blindly resend all `UNKNOWN` operations. Do not reuse approvals for altered data. Do not batch-mark statuses as succeeded just to drive backlog counts to zero.

If the invariant is violated again, the freeze mechanism must remain usable. Retain history across lock/unlock cycles instead of erasing evidence from prior runs.

## 15. Pre-incident testing of the mechanism

Testing must cover both policy decisions and final effects. Gate unit tests can prove the mode/action table; integration tests are needed to test real execution paths.

| Scenario | Expectation to verify |
|---|---|
| API frozen, called directly via HTTP | No new intents or effects violating the contract |
| Bypass UI and call legacy/admin/batch endpoint | Guard is still enforced or that path is isolated |
| Job created before lock, runs after lock | Worker uses policy at the defined execution point |
| A node disconnects and retains stale NORMAL | Beyond freshness limit, blocks/holds or isolates node per design |
| Node restarts while scope is frozen | No default NORMAL window producing effects |
| Missing, invalid-schema, or untrusted config | Config error does not become new execution permission |
| Two operators edit the same revision | Conflict detected; lock is not overwritten with stale data |
| Stale NORMAL arrives after newer FROZEN | Policy does not downgrade within the same revision domain |
| Lock occurs between check and send | Behavior matches published guarantee; no claims stronger than evidence |
| Provider times out after receiving command | Does not resend arbitrarily; routes to unknown-outcome path |
| Retry completed key while frozen | Same result, same permissions, no new effects |
| Client swaps tenant or claims bypass | Does not escape lock or bypass object permissions |
| Jobs held for many hours | No retry storm, no lost jobs, no long-held transactions |
| Config deploy/restore while lock is active | Does not accidentally clear active restrictions |
| Review deadline reached before bug is fixed | Does not auto-revert to NORMAL |
| Reopen after approvals expire | Requests are re-validated; expired approvals are not used |
| Late-arriving success event | Records exact single effect; does not trigger new policy-violating commands |

### 15.1. Controlling races with barriers

A deterministic test can place a latch/barrier at the chosen boundary:

~~~text
1. Advance worker right up to the decision/send boundary under test.
2. Hold worker at the test-controlled barrier.
3. Apply FROZEN revision and wait for required application evidence.
4. Release worker.
5. Inspect data, provider test-double call counts, and outbox.
6. Retry the same operation; verify no new effects occur.
~~~

Barrier placement determines what the test proves. Placing it before the policy read only proves a fresh read sees the lock. To test a request already holding a stale permit, place the barrier after that read and evaluate enforcement at the next boundary.

If the contract allows a set of requests already past the decision point to proceed, the test must identify that set and reconcile them. Never assert "zero effects after t0" for an architecture that guarantees effectiveness only after propagation.

### 15.2. Pass criteria must bind to invariants

For a fixture with zero commands sent before the lock, frozen may require zero new commands, unchanged refund totals, and zero fake success events. For a fixture with one command already accepted by the provider, the real result must be recorded exactly once and no second command sent.

Also verify that out-of-scope tenants continue to be served with proper permissions under the chosen policy. Successful containment must pair with the ability to understand and manage the impact caused by the restriction.

## 16. End-to-end scenario: duplicate refunds

Operations detects that two distinct operations can trigger refunds for the same request due to a worker race bug. The system has a request-creation API, an outbox, and multiple consumers.

| Logical milestone | Action | Required evidence |
|---|---|---|
| Detection | Link refund attempts to the same request; confirm invariant breach signal | Operation ID, persisted state, provider result |
| Activation | Set `FROZEN` for automatic refunds in affected scope | Actor, incident ID, scope, revision 42 |
| Propagation | Inspect all executors; isolate one consumer missing the policy | Applied revision and evidence of revoked send capability |
| Verification | Safe probe and observe new dispatch attempts | Blocked at the exact action, not just hidden in UI |
| Reconciliation | Classify sent commands, UNKNOWN, and unsent jobs | Operation set traced to actual outcomes |
| Fix and test | Fix race condition along with deduplication constraints | Concurrency tests and retry regressions |
| Recovery | Open narrow scope, re-validate backlog, ramp traffic gradually | Invariants hold and no duplicate effects occur |

If a consumer that missed the revision is only removed from the load balancer yet still polls the queue and calls the provider, containment is insufficient. If callbacks are disabled alongside the entire refund route, responders may lose the signal telling whether pre-lock commands succeeded.

These two observations show why the new-dispatch boundary and the path recording past facts must be verified separately within the same runbook.

## 17. Common mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Only disabling a UI button | APIs and workers keep running | Enforce server-side on business paths |
| Calling every mode OFF | Responders do not know if old queues still run | Define modes and contracts per action |
| Defaulting to NORMAL when flag provider fails | Config loss reopens sensitive effects | Map unknown states according to risk |
| Reading flag once on request arrival | Jobs use stale permits when executing late | Check at meaningful decision points |
| Assuming a re-read is atomic with external calls | Race remains after the read | Design and publish realistic guarantee boundaries |
| Immediately retrying every frozen error | Causes retry storms and overload | Hold jobs durably with suitable schedules |
| Blocking recording of already-occurred results | Causes inconsistency and hinders reconciliation | Maintain authenticated recovery paths |
| Deleting keys or resetting UNKNOWN to resend | Produces duplicate effects | Reconcile and preserve state/idempotency |
| Letting clients choose scope or bypass | Escapes locks and bypasses permissions | Resolve context server-side |
| Auto-reenabling after a fixed duration | Reopens exploit before fixing | Separate review deadlines from recovery conditions |
| Declaring containment from dashboard OFF | Stale nodes or egress still produce effects | Combine config, executor, and business evidence |
| Releasing entire backlog at once | Overload, stale approvals, heightened contention | Open by scope, rate-limit, and re-validate |

## 18. Practice exercises

### Exercise 1: Write a stop contract

Choose a voucher-redemption or refund feature. List actions, scope, modes, and paths that must remain active. Distinguish the goal of stopping new admissions from stopping effect production.

### Exercise 2: Map all execution paths

Diagram the API, admin tools, queue, workers, and provider. Mark where policy is fetched, where permissions are checked, and where effects irreversible by internal rollback occur. Identify one path that can bypass an API-level guard.

### Exercise 3: Untrusted configuration

Simulate stale `NORMAL` cache, provider loss, invalid schema, out-of-order revisions, and restarts while frozen. Define expected outcomes for create, execute, and reconcile operations.

### Exercise 4: Races and unknown outcomes

Pause a worker after it reads a permit, activate the lock, then resume it. Identify what the current architecture proves. Add a case where the provider received the command but the response timed out; explain why retrying with a new key is dangerous.

### Exercise 5: Build a reopening plan

You have 1,000 unsent jobs, 20 `UNKNOWN` operations, and a group of expired approvals. Define the classification, evidence to collect, release ordering, and re-lock conditions. Numbers are exercise fixtures, not recommended operational thresholds.

## 19. Design self-check

- Can precisely state which actions and scopes are locked.
- Each mode clearly specifies handling of new inputs, old jobs, and already-occurred results.
- Clients cannot control trusted scope or grant themselves bypass permissions.
- Every effect-producing path has a verified guard or isolation measure.
- Fallbacks, config freshness, restarts, and downgrade/rollback protection have contracts.
- Containment boundaries match the system's actual consistency guarantees.
- In-flight requests and unknown-outcome commands are traced and reconciled.
- Idempotency, approvals, object permissions, and state machines remain intact.
- Switch operators have appropriate permissions and traceable history.
- Activation, degraded paths, reopening, and re-locking are tested.
- Recovery re-validates the backlog rather than blindly resending everything.
- Effectiveness conclusions rest on business effects combined with policy application evidence.

An emergency feature disablement mechanism is useful when responders can use it to block the exact harm path, account for work still in progress, and recover without breaking business invariants. The switch is the starting point; the execution contract and containment evidence determine its protective value.
