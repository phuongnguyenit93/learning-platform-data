# Threat Model Maintenance

## 1. The Model Must Continue to Accurately Describe the Running System

In the **Threat Modeling** chapter of the **Business Logic Security** module (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`), **threat model maintenance** is the process of keeping a threat model aligned with current business rules, architecture, deployment setup, and evidence.

A model that once described the system accurately can become invalid when:

- Orders become editable in a state previously locked against edits.
- Confirmation commands move from synchronous handling to a queue.
- Support staff receive an additional administrative privilege.
- A tenant is permitted to share data with a partner.
- Idempotency key retention time is shortened.
- Old and new workers run concurrently during a deployment.
- A data-fixing tool introduces a new write path outside the main flow.

If documentation still says "permissions are checked right before execution" while commands actually wait hours in a queue, the development team is relying on an assumption that no longer holds.

The goal of maintenance is to answer:

> Which guarantees must the current system uphold, which abuse paths remain feasible, which mechanisms block them, and which evidence still applies?

It is an engineering activity tied to change and operations, not merely updating a date on a document.

## 2. Which Parts Need Maintenance?

A threat model for business logic typically has many interconnected components:

| Component | Content to Keep Accurate |
| --- | --- |
| Assets | Money, benefits, states, data, and evidence to protect |
| Actors | Identities, roles, capabilities, and actual scope |
| Trust boundaries | Which source is authoritative for which data or decision |
| Data and command flows | APIs, queues, workers, databases, caches, files, and integrations |
| State machine | States, transition edges, and preconditions per edge |
| Business invariants | Relationships that must hold at chosen consistency boundaries |
| Attacker goals | Rule-violating outcomes an actor may want to achieve |
| Abuse paths | Steps, preconditions, and race schedules leading to outcomes |
| Controls | Guards, authorization, transactions, constraints, and coordination |
| Evidence | Tests, configurations, traces, or data confirming mechanisms |
| Residual risk | Unresolved scope, decisions, and review triggers |
| Responsibilities | Who owns rules, controls, and verification |

Updating only an architecture diagram without updating authorization assumptions or test oracles can leave a model that looks visually consistent yet is wrong about its guarantees.

### 2.1. Each Component Has a Different Lifecycle

An invariant like "never confirm unapproved content" can stay stable across many releases.

The mechanism upholding the invariant might shift from row locking to conditional updates. Tests and evidence must change accordingly.

Therefore, keep stable identifiers for rules whose meaning remains intact, while versioning and tracking history for mechanisms, assumptions, and conclusions.

### 2.2. Threat Models Have Scope

A conclusion must carry its scope, such as:

```text
Business flow
Application and worker versions
Related policies or configuration
Schema and data mechanisms
Deployment topology
Verified environment
Assumed conditions
```

Evidence from a single-process setup does not prove a multi-worker flow under contention is correct. A test using a restricted database role is not representative if production uses a broader role.

## 3. When Must the Model Be Re-examined?

### 3.1. Business Changes

| Change | Security Question to Re-ask |
| --- | --- |
| Allow post-approval edits | To which content does the old decision still apply? |
| Add partial refunds | How are aggregate caps and line-item allocations upheld? |
| Allow stacking multiple promotions | What are per-campaign limits and net payable minimums? |
| Add admin exceptions | Which actors may grant exceptions and which invariants stay mandatory? |
| Change cancellation policy | When are funds, inventory, or benefits released? |
| Cross-tenant data sharing | Which objects, fields, and actions are shared? |

Changes modifying very few lines of code can still alter the product's security claims.

### 3.2. Actor and Privilege Changes

Re-examine when adding roles, editing scopes, changing identity sources, allowing acting on behalf of users, or changing how privileges are granted and revoked.

For example, an `order.confirm` permission previously scoped to one tenant is now granted to a platform-wide service. Every command from that service still needs verified scope; broad service identity does not create authorization for each incoming request.

### 3.3. Architecture and Consistency-Boundary Changes

Notable changes include:

```text
Synchronous → asynchronous
Single database → multiple data services
Single worker → multiple workers
Direct reads → reading caches or projections
Direct calls → receiving webhooks
Single version → multiple versions running concurrently
```

Each change can affect check timing, retry likelihood, message ordering, and what a transaction actually covers.

### 3.4. Configuration and Operational Changes

Do not restrict maintenance triggers to source-code edits. The following changes can break assumptions:

- Database roles or privileges bypassing data policies.
- Cache configuration and TTLs.
- Retry, concurrency, and timeout policies.
- Retention duration of idempotency or deduplication records.
- Tenant routing, credentials, or integration endpoints.
- Data cleanup tasks, backup restores, or message replays.
- Support tools and repair scripts.

A data-restore operation can revert internal state while an external service already executed the effect. Models must address recoverability, not just normal operation.

### 3.5. New Evidence and Incidents

An incident, test result, or operational report can invalidate an assumption even with zero feature changes.

For instance, an event previously assumed to arrive in order may actually be replayed. The model must update that assumption and re-examine every control relying on ordering.

Scheduled periodic reviews can catch unlogged drift. Frequency should reflect rate of change, flow impact, and specific organizational requirements.

## 4. Running Example: Moving Order Confirmation to a Queue

### 4.1. Initial Model

Suppose the initial version processes:

```text
Receive ConfirmOrder
→ authenticate actor and tenant
→ load order inside transaction
→ verify privileges, state, and approval for exact revision
→ confirm and save related outbox
→ commit
```

Policy requires:

```text
CONFIRMED
⇒ has approval for exact contentRevision
   ∧ actor has privileges at defined decision time
   ∧ validity conditions still hold
```

The critical assumption was that evaluation and application occurred inside the same local processing boundary with proper concurrency control.

### 4.2. Proposed Change

To reduce latency, the API accepts the command and places it on a queue. A worker executes it later.

The system also permits creators to edit content while a command is pending. Under the illustrative policy:

- Edits affecting approval must increment the revision and invalidate the prior decision.
- The order returns to `PENDING_APPROVAL`; pending commands for the old content are no longer eligible to confirm.
- Actor privileges and quote validity must be evaluated when the worker makes the execution decision.
- Retries and replays must not create additional confirmation outcomes.
- The worker uses a service identity while preserving the initiating actor and command scope.

These are the example's policy choices. A system forbidding edits while commands are pending requires a different model.

### 4.3. Why Is the Old Model No Longer Enough?

```text
API already checked
→ command waits
→ content or privileges change
→ worker uses stale check result
```

Queue delay can make checks stale. Worker identity can mask the initiating actor. Queues introduce retries, replays, and out-of-order delivery. During rolling deployments, old workers may interpret messages under old assumptions.

The model must incorporate these factors before concluding the old invariant still holds.

### 4.4. Asset and Actor Scope After the Change

| Component | Added or Changed Elements |
| --- | --- |
| Assets | Pending commands and acceptance evidence |
| Actors | Producer, worker, users editing orders while pending |
| Data | `commandId`, `targetRevision`, initiating actor, tenant, contract version |
| Trust boundaries | API to queue, queue to worker, service identity to business privileges |
| Timing | Intake time differs from execution time |
| Concurrency | Edit and confirm can interleave |
| Recovery | Retries, replays, and backlogged commands |
| Evidence | Tests for interleaved schedules, stale messages, and revoked privileges |

## 5. Maintaining by Change Slice and Its Dependencies

### 5.1. Establish a Baseline Before Updating

A useful baseline must know:

```text
Current model version
Business scope
Invariants and assumptions
Current actors and boundaries
Deployed controls
Evidence and verified environments
Unresolved risks
```

If anything is missing, record the gap explicitly. Never fill in a "secure" status solely because old documentation listed no threats.

### 5.2. Describing Changes as Before-and-After Relationships

| Relationship | Before Change | After Change |
| --- | --- | --- |
| Evaluation time | During confirm handling | Intake first, delayed execution later |
| Executing principal | User-request-handling service | Worker holding service identity |
| Referenced content | Loaded inside decision transaction | Command may refer to a stale revision |
| Scope | Built from authenticated request | Must travel and be verified via message |
| Retries | Mostly client or transaction retries | Adds queue retries and replays |
| Deployment | Existing synchronous flow | Potentially mixed producer and consumer versions |

This table helps spot ripple effects. Changing processing timing can cascade into actor changes, contract fields, and testing.

### 5.3. Tracking Impact on Assumptions

Examples of assumptions needing review:

```text
A1: API-level privilege check suffices for the decision point.
A2: Content cannot change between acceptance and execution.
A3: Each command executes at most once.
A4: All workers interpret the same message contract.
A5: Authoritative tenant cannot change in transit.
```

After the change:

- A1 must be replaced by worker-side privilege checks per chosen policy.
- A2 no longer holds because business rules allow edits while pending.
- A3 must not be relied upon as a delivery guarantee if the system supports replays.
- A4 needs a compatibility plan and deployment evidence.
- A5 needs explicit trust sources, scoping, and resource matching.

Assumptions are documented so they can be verified and replaced, not to offload security responsibility onto a sentence in a doc.

## 6. Updating Behavior Models and Trust Boundaries

### 6.1. New Diagram Must Show Decision Points

```mermaid
flowchart LR
    U[User] --> A[Intake validation API]
    A --> D[(Orders and commands)]
    A --> O[Outbox]
    O --> Q[Queue]
    Q --> W[Worker]
    W --> P[Policy and privilege source]
    W --> D
    E[Content editor] --> A
    W --> R[Confirmation outcome]
```

Read the diagram alongside transaction and scope descriptions. Connecting to the same database does not prove steps run inside the same transaction.

In the example policy, the worker makes the final confirmation decision. The intake API must not return business semantics implying the order is confirmed while the command is merely pending.

### 6.2. Updating the Command Contract

An illustrative structure:

```text
ConfirmOrder
    schemaVersion
    commandId
    tenantId
    orderId
    expectedContentRevision
    initiatingPrincipalId
    acceptedAt
    authorizationReference if used by model
```

Fields need clear sources and semantics:

| Field | What to Specify |
| --- | --- |
| `tenantId` | Verified privilege source and how worker cross-checks it |
| `expectedContentRevision` | Content version the confirmation intent targets |
| `initiatingPrincipalId` | Original actor, not unbounded service privileges |
| `acceptedAt` | Intake timestamp; does not replace validity evaluation time |
| `authorizationReference` | If present, what it proves and its expiration |
| `schemaVersion` | Which consumers are allowed to interpret this version |

An `authorized = true` field does not replace the above.

Messages must come from permitted producers and be validated against the contract. A worker with credentials spanning multiple tenants is not automatically permitted to accept arbitrary tenants from payloads.

### 6.3. Updating State Machine and Stale-Command Behavior

Critical transitions in the example:

| Situation | Behavior to Define |
| --- | --- |
| Accept confirm for revision 7 | Persist command and bind pending status to that command |
| Worker runs while revision and conditions hold | Transition to confirmed via guarded decision |
| User edits to revision 8 while pending | Invalidate prior approval, return to pending approval per policy |
| Worker receives command for revision 7 | Must not confirm revision 8 |
| A newer command superseded an older one | Older command must not overwrite newer command's state |

A common bug pattern is a worker detecting an old command failed and running:

```text
set order.status = APPROVED
```

without checking the revision and command currently attached to the order. That statement can overwrite newer valid state.

Therefore, model maintenance must examine both **happy paths and rejection, failure, or recovery paths**.

## 7. Updating Threat Catalogs and Controls

### 7.1. Creating or Updating Threats from Changes

IDs below are illustrative for tracking:

| ID | Threat | What Must Be Proven |
| --- | --- | --- |
| THR-QUEUE-01 | Worker confirms modified content | New content cannot use prior approval |
| THR-QUEUE-02 | Privileges revoked yet command still executes | Exact validity policy enforced at execution point |
| THR-QUEUE-03 | Message leverages broad worker privileges to cross tenants | Command scope and privileges verified |
| THR-QUEUE-04 | Replay produces additional confirmation outcome | Same obligation produces no duplicate effects |
| THR-QUEUE-05 | Old consumer skips new preconditions | All running versions uphold required guarantees |
| THR-QUEUE-06 | Failure branch of old command overwrites newer state | All writes bind to exact command and version |

You do not need a new record if an existing threat keeps the same meaning. Update its paths, conditions, and evidence while preserving history.

### 7.2. Linking Each Threat to Concrete Mechanisms

| Threat | Candidate Control |
| --- | --- |
| Content changed | Revision guard, approval evidence, and source status |
| Privileges expired | Worker-side privilege check per policy using proper authority source |
| Cross-tenant bypass | Verified context, scoped repositories, resource cross-checks |
| Replay | Idempotency, conditional transitions, and business uniqueness |
| Old consumer | Versioning contracts, routing, and verified rollout ordering |
| Old command overwrite | `currentCommandId`, `revision`, or `rowVersion` conditions on write |

Controls must specify enforcement point and data scope. Saying "uses a transaction" does not reveal what the transaction locks, reads, or which interleavings it blocks.

### 7.3. Assigning Accountable Owners

Different responsibilities may be needed:

```text
Business owner:
    Confirms rules and exceptions.

Service owner:
    Designs and maintains guards, state machines, and data.

Verifier:
    Creates and maintains tests and evidence.

Operator:
    Confirms live config, rollouts, queue backlogs, and recovery.

Risk decision authority:
    Accepts residual scope when organizational policy permits.
```

One team may hold multiple roles, yet each responsibility needs a clear person or unit assigned.

## 8. Keeping Traceability Among Model, Implementation, and Evidence

### 8.1. A Meaningful Traceability Chain

Example:

```text
INV-ORDER-01:
    Confirmed requires approval matching contentRevision.

THR-QUEUE-01:
    Content modified after command intake but before worker runs.

CTRL-REVISION:
    Worker verifies revision, approval, and active command
    within an appropriate concurrency mechanism.

TEST-QUEUE-EDIT:
    Hold command, edit content, then allow worker execution.

EVIDENCE:
    Post-commit data and effects prove new content
    is not confirmed by old decision.
```

This chain lets any change in an invariant or control immediately pinpoint affected tests and conclusions.

### 8.2. Evidence Has Applicability Conditions

A test result must capture at least the influencing factors:

```text
Code version and message contract
Policies or feature flags
Database schema and role
Required isolation level or concurrency mechanism
Concurrent execution pattern
Tested data and schedules
Observed results
Conclusion limits
```

You do not need to log every environmental detail irrelevant to the argument. Record enough to know when a result ceases to be representative.

### 8.3. Changes That Require Re-verifying Evidence

Example:

| Change | Affected Evidence |
| --- | --- |
| Adding multiple workers | Deduplication tests with one consumer no longer suffice |
| Changing database role | Row-policy or data-privilege results need review |
| Changing dedupe retention | Guarantees against older replays need re-evaluation |
| Changing revision-increment rules | Content and approval binding tests need review |
| Adding recovery branches | Happy-path-only tests fail to cover them |
| Changing statuses or message contracts | Old consumer tests may no longer match scope |

Mark stale evidence as needing review for the new version while keeping it as history. Never wipe all old results or continue displaying them as proof across all configurations.

### 8.4. Automation Supporting Consistency

Automated checks can flag:

- Changes to modeled components missing impact-review links.
- Threats lacking assigned owners or tracked controls.
- Modified controls whose linked tests were not reviewed.
- Expired risk acceptances.
- Evidence tied to a retired version.

Such checks remind teams and maintain structure. They cannot tell on their own whether an invariant was stated properly or an abuse branch was blocked.

## 9. Models Must Cover Rolling Deployment Transitions

### 9.1. Multiple Versions Coexisting Is a System State

During rollout, there may coexist:

```text
Old API + old worker
New API + old worker
Old API + new worker
New API + new worker
Old messages still in queues or retry stores
```

Never evaluate only the final steady state while ignoring realistic intermediate combinations.

If an old worker ignores `expectedContentRevision` or current privileges, having the new producer send extra fields does not prove the worker upholds the rule.

### 9.2. Incompatible Contracts Need Explicit Handling

You may need versioning, routing, or consumption limits so only capable consumers process messages.

For legacy messages missing required tenant, actor, or revision fields, never fill in a default tenant, service privileges, or the latest revision. Doing so turns missing facts into unintended decisions.

Establish explicit handling: tracked rejection, routing to verification, processing from sufficiently trusted historical evidence, or a designed migration workflow.

### 9.3. Migrations Must Not Fabricate Evidence

If a new schema needs `approvedRevision`, you cannot blindly backfill it with the current `contentRevision` for every order ever marked approved.

Such a backfill is valid only with evidence that the old decision actually applied to that content. Otherwise, classify and handle under policy, such as requiring verification or re-approval.

Similarly, flipping an old pending status to succeeded just to shrink backlogs does not make external effects real.

### 9.4. Rollbacks Also Need Safety Conditions

Reverting to old code may break against:

```text
Newly written statuses
New messages still in flight
Migrated data
Changed privileges or policies
Idempotency records under the new contract
```

Recovery plans must know which versions still understand the data and uphold invariants. "Can redeploy the old binary" does not prove rollback preserves business rules.

## 10. Re-verifying the Exact Guarantees Affected

### 10.1. Matrix for the Queue-Confirmation Change

| Scenario | Guarantee to Verify |
| --- | --- |
| Valid command, unchanged data | Normal flow still confirms properly |
| Edit revision 7 to 8 before worker runs | Command for revision 7 does not confirm revision 8 |
| Edit and worker run concurrently | All committed states preserve content–approval alignment |
| Privileges revoked before execution | Worker applies exact execution-time privilege policy |
| Quote expires while waiting | Time constraints evaluated at defined boundary |
| Message for tenant A carries orderId from B | Broad service privileges cannot cross scope |
| Replay same command | Creates no extra outcomes or business effects |
| New command with different key for already confirmed order | State machine and uniqueness still hold |
| Old command runs after newer command | Does not overwrite newer state or evidence |
| Failure after partial write before commit | Leaves no partial state, reservation, or outbox |
| Old message missing required fields | Does not fabricate scope or decisions via dangerous defaults |
| New producer meets old consumer | Realistic combinations do not drop new guarantees |
| Queue retries after dedupe purged | Behavior stays valid within committed windows and policies |
| Restore from backup data | Does not re-trigger external effects already executed |
| Rebuild projections | Results match source at chosen consistency point |

This is a verification plan for the example, not a report claiming these scenarios ran on a specific system.

### 10.2. Choosing the Right Test Levels

**Unit tests** fit state, revision, scope guards, and policy interpretation.

**Integration tests** are required for transactions, locks, conditional updates, idempotency, and consumer behavior against the actual database used.

**Contract tests** verify producer and consumer share the same semantics for fields, versions, and statuses.

**Deployment and recovery tests** must examine version combinations, in-flight messages, role configs, retries, and rollbacks.

Mock repositories do not prove database locks. A JSON-schema-valid contract test does not prove tenant fields are properly authorized.

### 10.3. For Concurrency, Assert Invariants Rather Than Hardcoding a Winner

In the example:

```text
If edit is accepted first:
    old command must not confirm.

If confirm is accepted first:
    subsequent edit behavior must follow policy for confirmed orders.

In all cases:
    no committed state uses an approval for mismatched content.
```

Use barriers or latches to construct the interleaving under test. Running two tests back-to-back or using sleeps does not prove the schedule was exercised.

### 10.4. Checking Live Configuration and Conclusion Boundaries

Evidence loses meaning if:

- Test feature flags differ from production.
- Live database roles bypass a policy tests relied upon.
- Old consumer versions still run despite being absent from test environments.
- Retries or retention differ from assumptions.
- An admin tool path skips the tested guard.

You do not need to re-run every single test for every minor edit. Identify affected slices and broaden when changes, bugs, or unresolved assumptions arise.

Conclusions must state accurately what was proven and which conditions still require confirmation.

## 11. Managing Threat and Residual Risk Statuses

### 11.1. Separate Work Progress from Certainty

"Code written" is an implementation status. "Evidence of blocking branch in chosen config" is a verification status. Do not merge the two.

A tracking scheme might include:

| Status | Meaning |
| --- | --- |
| Newly recorded | Change or hypothesis needing triage |
| Under analysis | Identifying actors, paths, and scope |
| Planned | Control and owner selected |
| Implemented | Mechanism included in designated version |
| Verified in scope | Evidence exists for defined version and configuration |
| Residual risk accepted | Authorized decision for specific scope and conditions |
| Retired / Not applicable | Path or feature no longer exists in evaluated scope |

A "not applicable" status needs rationale. Removing a UI button does not prove APIs, workers, or old messages vanished.

### 11.2. Risk Acceptance Must Carry Conditions

A residual risk acceptance decision should state:

```text
Threat and achievable goal
Affected scope
Evidence and confidence level
Remaining impact
Compensating controls or active bounds
Authorized decision-maker
Expiry or review trigger
Monitor/owner
```

Do not turn "accepted" into a permanent label surviving all changes. Adding tenants, raising limits, or opening new channels can make old decisions unrepresentative.

Implementers must not infer risk was accepted merely because a ticket closed or a release deadline approached.

### 11.3. New Evidence Can Reopen a Conclusion

For example, initial tests proved replays caused no duplicate confirmations while dedupe records lasted. Later retention was shortened while messages could still be replayed longer.

You must re-examine guarantees outside that window and business uniqueness. Never keep the conclusion "replays handled" while dropping its time condition.

Similarly, a new recovery path might use different credentials and skip guards. API controls remain, yet the threat model must reflect the new path.

## 12. Feeding Operational Signals Back into the Model

### 12.1. Tracking Assumption-Verification Signals

Useful signals for the example include:

| Signal | Assumption or Mechanism to Observe |
| --- | --- |
| Pending command age | Do wait times exceed design assumptions? |
| Rejections due to stale revision | How are edit and confirm flows interacting? |
| Rejections due to changed privileges | Is validity policy enforced? |
| Command replays or duplicates | What load are dedupe and uniqueness handling? |
| Unsupported message version | Is there contract drift or an old consumer? |
| Tenant–resource mismatch | Scope-source bug, routing error, or unauthorized behavior? |
| Prolonged unknown outcomes | Are recovery and reconciliation working? |
| Confirmed state missing matching revision proof | Violation or recording bug needing investigation? |

Some rejections represent healthy protection when users edit data legitimately. Do not classify every metric increase as an attack.

Conversely, zero alerts does not prove safety if metric emission or reconciliation stopped working.

### 12.2. From Incident to Model Update

A feedback loop can look like:

```text
Observe incident
→ determine actual outcome and scope
→ reconstruct actor, data, and ordering
→ locate wrong assumption or missing mechanism
→ update abuse paths and impact
→ fix controls
→ add regression tests and evidence
→ review other flows sharing the same assumption
```

If an incident shows a worker used service privileges instead of the initiating actor, inspect other commands using the same mechanism. Fixing only one case can leave sibling paths with the same root cause.

Investigation data should retain sufficient relationships while limiting unnecessary secrets or personal data. Audit access also needs proper tenant and role authorization.

### 12.3. Recovery and Replay Are Modeled Flows

When restoring backups, the internal database may revert prior to an already executed external effect. A worker seeing the old state may attempt to execute again.

The model must answer:

```text
Which identifier still recognizes the original effect?
How is external evidence reconciled?
Is there a verification step before reopening processing?
Which idempotency and history are preserved or restored?
Which commands must be quarantined to determine outcomes?
```

Never assume restoring internal data undoes external effects.

Similarly, purging dedupe or tombstone tables can make an old event look unprocessed. Data purging must align with replay windows and longer-lived business guarantees.

## 13. Maintenance Habits That Create a False Sense of Security

| Practice | Problem | What Must Be Added |
| --- | --- | --- |
| Only update the "last updated" date | Proves neither assumptions nor flows remain accurate | Scoped impact evaluation |
| Update only diagrams | May miss state machines, privileges, and oracles | Full linkage across affected components |
| Copy conclusions verbatim from prior release | Evidence may no longer apply | Record conditions and version of evidence |
| Mark handled upon code merge | Lacks evidence the control blocks the path | Testing and confirmation of relevant config |
| Review only happy paths | Error or recovery branches may write wrong state | Model rejections, retries, and rollbacks |
| Evaluate only steady state post-rollout | May miss transitional version combinations | Compatibility matrix and in-flight data |
| Backfill old messages with new defaults | Turns missing evidence into new privileges or content | Transition rules or dedicated handling |
| Backfill `approvedRevision` with current revision without history | Creates appearance of approval lacking real decision | Use true evidence or require reprocessing |
| Log risks without owners | Work may go undone | Owner, review triggers, and status |
| Treat every change as a full redraw | Turns maintenance into costly ceremony | Track changed slices and dependencies |
| Rely solely on automated checklists | Valid structure does not prove valid logic | Reason about invariants and verify behavior |
| Delete old threats without rationale | Loses track of assumptions and decisions | Retain history with out-of-scope rationale |

A concise model accurately capturing decisions and evidence is far more useful than a sprawling document out of sync with the running system.

## 14. Handover Template for a Threat Model Update

Use the following structure to keep discussions concrete:

```text
Model ID and version:
Business scope:
Owner:

Change under review:
Business purpose:
Related code, policy, and configuration versions:

Baseline:
Assets:
Actors and scope:
Trust boundaries:
State machine:
Business invariants:
Active assumptions:

What changed:
Before-and-after relationships:
Invalidated assumptions:
New data or privileges:
New effect and recovery paths:

Threats:
Rule-violating goals:
Preconditions and execution schedules:
Scope and impact:
Confidence level:
Open questions:

Controls:
Enforcement points:
Consistency boundaries:
Retry and idempotency policies:
Authority and validity conditions:
Implementer:

Verification:
Related tests or evidence:
Applicable config and versions:
Results and limits:
Old evidence needing review:

Deployment:
Coexisting version combinations:
Legacy messages and data:
Migration:
Rollback and recovery:

Residual risk:
Decision and authorized approver:
Review triggers or expiry:

Operations:
Signals to monitor:
Incident response plan:
Monitor owner:
Changes that trigger the next review:
```

For the queue-confirmation change, an update can be considered sufficient for the chosen scope once the team can explain what happens to old commands after content or privileges change, which rules every running version enforces, and what evidence shows committed outcomes still uphold invariants.

Remaining gaps should surface as tracked questions, work items, or owned risk decisions rather than being hidden behind a "documentation updated" status.
