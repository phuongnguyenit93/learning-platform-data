# Dual-Run Control in PAM Migration

## 1. What Problem Does Dual-Run Solve?

When replacing a Privileged Access Management (PAM) platform, organizations usually cannot move every administrative account, service account, and access path at a single moment. The legacy system still serves part of the workload; the new system must prove that access requests, approvals, authorization, connections, credential rotation, and revocation work properly.

**Dual-run** is a bounded operational phase in which two platforms coexist under an explicit control plan. The decisive point is not having two login interfaces, but knowing **which system is permitted to perform which action on each object at any given time**.

Example: legacy PAM continues serving unmigrated servers while new PAM serves the pilot group. This is dual-run with partitioned ownership. Conversely, letting both systems automatically rotate the same administrative account's password is not a harmless equivalence test. Both systems can alternately write different passwords to the target, desynchronizing credentials stored in one or both vaults.

In this lesson, "legacy system" and "new system" indicate migration roles, not an implication that the legacy system is always less secure. Examples use hypothetical environments not tied to a specific product.

After this lesson, learners should be able to:

- Distinguish parallel observation from parallel active modification.
- Define transition units and control authority over credentials, sessions, and entitlements.
- Design an ownership ledger, conflict-prevention mechanisms, and go/no-go criteria.
- Execute cutover, handle indeterminate states, and roll back without reopening uncontrolled administrative access.
- Collect sufficient evidence to explain who held what access throughout the migration window.

## 2. Why Can Two Active PAM Systems Be Dangerous?

### 2.1. Credentials Are Shared State

Suppose administrative account `adm-app-01` on an application server is managed by legacy PAM. New PAM is configured against the same account to test rotation:

1. Legacy system sets a new password and saves it in the legacy vault.
2. New system sets a different password and saves it in the new vault.
3. Legacy connector tries to connect using an outdated credential.
4. Legacy reconcile sets yet another password on the target.
5. Applications or operators hit authentication errors, or even lock the account due to retries.

Both jobs might individually report success at their respective timestamps. That does not prove the final state is valid. The issue is two actors writing to the same state domain without shared coordination.

### 2.2. Privileges Can Accumulate

Legacy system grants standing administrative privileges via one group, while new system grants JIT via another group. Checking only JIT expiration in the new system allows users to retain privileges through the legacy system after the new session ends.

Similarly, two approval paths could allow the same person to request in system A and self-approve in system B due to mis-mapped roles. Migration must not violate least privilege or separation of duties.

### 2.3. An Unrecorded Access Path Invalidates Conclusions

Users may reach targets through a fully recorded new gateway while another path via the legacy gateway or direct connection remains open. A report of "100% new sessions recorded" says nothing about sessions taking remaining paths.

Therefore, coverage must be measured against **all expected access paths and actual target events**, not solely what one PAM system sees itself.

### 2.4. Two Evidence Stores Create Two Half-Truths

A request approved in the legacy system might open a session on the new system; shared accounts make targets see only one username; clock skew makes two events look out of order. Without correlation identifiers, explaining whom a session belonged to and why it was granted becomes difficult.

Dual-run must include evidence controls, not just availability controls.

## 3. Define Transition Units Before Splitting Ownership

### 3.1. Do Not Default to One Server as an Independent Unit

A transition unit may include:

- Target or group of related targets.
- Administrative accounts, credentials, and credential copies.
- Rotation/reconcile mechanisms and accounts able to reset them.
- Connectors, gateways, or proxies used for access.
- JIT/JEA privileges, privileged groups, and approval policies.
- Applications, schedulers, pipelines, or services consuming credentials.
- Session recording, logging, and evidence storage locations.
- Tested emergency access paths.

If two accounts on two different machines actually share one secret, migrating one machine may not isolate write authority. If an application reads credentials from a shared endpoint, changing that endpoint can affect multiple instances at once.

**A transition unit should encompass the dependency domain that must move together to preserve consistent state.** When dependencies cannot yet be decoupled, keep the entire group under one ownership or design a dedicated separation step before migration.

### 3.2. Separate Control Planes

A single column `"owner = new PAM"` is usually insufficient. Ownership is needed per control aspect:

| Control Aspect | Question to Answer | Risk If Both Sides Act |
|---|---|---|
| Credential lifecycle | Who may create, change, reset, reconcile, or rotate keys? | Vault-target desynchronization, account lockouts |
| Credential release | Who may check out, inject, or return secrets via API? | Credential copies exist outside monitoring scope |
| Session admission | Who may open new sessions to the target? | Gateway bypass, unapproved sessions |
| Entitlement | Who may grant and revoke groups, roles, or JIT rights? | Privilege accumulation, expired in one system yet active in the other |
| Policy decision | Which policy is authoritative for new requests? | Non-equivalent approvals, self-approval |
| Evidence | Who stores requests, logs, recordings, and identity mappings? | Broken traceability across cutover time |

The new system may observe logs while the legacy system executes everything. Or the legacy system may hold recordings of draining sessions without accepting new sessions. Such splits are valid when explicitly documented, time-bounded, and verified enforceable.

### 3.3. Single-Writer-per-Conflict-Domain Principle

A practical invariant is:

> In every steady operational state, each credential or privilege-modification domain has exactly one authority permitted to write; during a handoff window temporarily neither side may write, but two independent sides are never permitted to write simultaneously.

"Authority" here means the party actually capable of executing the action, not merely a label in a tracking sheet. Disabling a rotation schedule is insufficient if in-flight jobs, queued retries, manual reconcile APIs, or legacy reset accounts remain active.

For credentials shared across multiple targets, the invariant must apply across the entire shared domain. For JIT, effective privileges must be controlled after merging all groups and grant paths.

## 4. Select an Appropriate Dual-Run Model

### 4.1. Shadow: New System Observes, Legacy System Enforces

The new system imports inventory, receives event copies, or evaluates policies in non-enforcing mode. The legacy system continues deciding and executing access.

The objective is checking identity mappings, target coverage, privilege classification, and decision deltas without altering credentials or entitlements.

Shadow does not mean granting the new system a full-privilege reset account and "promising not to use it." If the goal is observation only, the new connector's permissions must reflect that scope.

Shadow results can prove data collection works and policies interpret correctly. They **do not prove** that credential injection, JIT revocation, rotation, or actual session recording succeed.

### 4.2. Partition by Resource Group

The new system fully owns the pilot group; the legacy system owns the rest. No shared credentials, write connectors, or shared entitlements cross the boundary without analysis.

Example:

| Group | Enforcing Platform | Rotation | Accepts New Sessions | Purpose |
|---|---|---|---|---|
| Pilot application A | New PAM | New PAM | New PAM | Prove end-to-end operations |
| Unmigrated servers | Legacy PAM | Legacy PAM | Legacy PAM | Sustain current services |
| Group preparing to move | Legacy PAM | Legacy PAM | Legacy PAM | New system shadows only |
| Group just cut over | New PAM | New PAM | New PAM | Legacy PAM holds designated evidence/drain sessions only |

This is usually easier to reason about than having two systems manage the same credential. However, boundaries are trustworthy only if inventory identified account aliases, shared secrets, and shared consumers.

### 4.3. Two Access Paths, Only One Accepts New Sessions

During cutover, old sessions may linger on the legacy gateway while all new sessions must go through the new gateway. This is controlled parallelism:

- Block creating new requests or opening new sessions on the legacy system.
- Maintain a dedicated list of old sessions allowed to drain.
- Set end deadlines, owners, and actions when sessions do not terminate naturally.
- Continue storing recordings and logs for those sessions.
- Inspect targets for sessions missing from the drain list.

Do not assume changing a password closes existing sessions. Many protocols keep sessions alive post-authentication. Session revocation and credential rotation are two separate actions requiring separate tests.

### 4.4. Same Target, Separate Accounts per Platform

This model can suit a bounded pilot if each side uses distinct accounts revocable independently. It reduces rotation conflicts over the same secret, yet **does not automatically resolve** aggregate effective privileges, bypass paths, or both accounts modifying target configs simultaneously.

Limit pilot account lifetimes, map each account to real users, and revoke temporary accounts upon completion. Do not use the second account to circumvent controls on the primary account.

### 4.5. Do Not Assume Active-Active Support on the Same Credential

Two independent PAM products normally do not share locks, transactions, or retry states. Both having rotation features does not create a safe coordination protocol.

If a design genuinely uses a shared credential service with supported coordination, explicitly verify guarantees, stale-writer prevention, and error behavior. Do not infer safety from feature names or a single successful test run.

In typical migrations, keeping a single writer and transferring authority under verification is easier to control.

## 5. Ownership Ledger: Turning Intent into Verifiable State

### 5.1. Minimum Information

A record for each transition unit should include:

| Field | Meaning |
|---|---|
| Unit ID | Stable identifier independent of display name |
| Target/account IDs | Exact objects and reconciled aliases |
| Dependency set | Consumers, shared secrets, reset accounts, and related privilege groups |
| State | Legacy, shadow, frozen, new-owned, or other defined state |
| Credential writer | Sole authority permitted to change/reconcile |
| Release/session owner | Party returning credentials and accepting new sessions |
| Entitlement owner | Party granting/revoking privileges |
| Ownership version | Monotonically increasing version on each authority transfer |
| Freeze/cutover window | Change window, deadline, and timezone |
| In-flight work | Unfinished rotations, checkouts, queues, sessions, or JIT grants |
| Verification evidence | Execution and denial test results |
| Rollback trigger/owner | Conditions and authorized decision maker |
| Exception expiry | Expiration of exception if applicable |

Do not put password values, private keys, or tokens into this ledger. Store only secret identifiers and operation evidence; secret material resides in a controlled store.

The ledger needs a single source of truth and change history. Two teams keeping separate spreadsheets and messaging updates creates gaps like "the other team already turned it off."

### 5.2. Ownership Version Does Not Replace Write Prevention

Suppose unit `U-APP-07` is at version 12 owned by the legacy system. Cutover creates version 13 for the new system. An old job carrying version 12 must be rejected if execution infrastructure supports version checking.

However, if the legacy connector calls the target directly with a full-privilege reset account and no layer checks versions, the number 13 in a ledger will not stop it. Practical mechanisms are needed: revoking legacy connector reset rights, applying appropriate network restrictions, canceling jobs/queues, and testing rejection on the target.

Pseudocode can express the design requirement:

~~~text
request = {
    unitId,
    expectedOwnershipVersion,
    actor,
    action,
    correlationId
}

current = ownershipLedger.read(unitId)

deny unless current.version == request.expectedOwnershipVersion
deny unless current.state permits request.action
deny unless current.authorityFor(request.action) == request.actor

execute through a path that enforces the same authority
record result and observed target state
~~~

This is a logical description, not a complete distributed lock. If the ledger is checked and authority changes before the command reaches the target, a race still exists. Design must prevent in-flight jobs from crossing the handoff barrier, or enforce fencing at a point capable of blocking impact. Until proven, never allow two writers to operate simultaneously.

### 5.3. Sample State Matrix

| State | Legacy System | New System | Exit Condition |
|---|---|---|---|
| LEGACY_OWNED | Enforces under current policy | No action | Inventory and dependencies clear |
| SHADOW | Continues enforcing | Observes/evaluates without writing | Deltas analyzed |
| FROZEN | Halts new ops in migration scope, drains/cancels running work | Has not yet received write authority | No legacy writers remain able to act |
| NEW_OWNED | Keeps only permitted drain/read-only parts | Receives granted authority | End-to-end tests and reconciliation pass |
| STABILIZING | Accepts no new work | Primary operations, hypercare monitoring | Sufficient cycles and exit criteria met |
| RETIRED | No longer has target access | Primary operations | Evidence retained per policy |

The FROZEN state may disrupt opening sessions or rotations for an approved interval. That is a cost to weigh in design, not hide by calling it "zero downtime."

A unit may also enter `HOLD_UNKNOWN` when rotation results are unclear or the final writer is indeterminate. In that state, do not continue automated handoff. Observe the target, inspect jobs, and perform intentional reconciliation by a confirmed authority.

## 6. Preparation Before Enabling Dual-Run

### 6.1. Reconcile Inventory and Dependencies

For each unit, confirm:

1. Target ID, account ID, and actual login name.
2. Local account, domain account, or centralized managed service account.
3. Parties able to change/reset the credential, including tasks outside PAM.
4. Where the credential is consumed: apps, scheduled jobs, agents, pipelines.
5. Direct administrative paths and emergency paths.
6. Effective privileges via groups, roles, sudo, or other delegation mechanisms.
7. Long-lived connections not requiring re-authentication after credential change.

If a service account's consumers are unknown, do not use production rotation to "see what breaks." Put the account on hold, finish discovery, and run scoped tests first.

### 6.2. Map Policies by Control Outcome

Do not compare policy names alone. "Require approval" across two systems may differ in approvers, self-approval, duration, target constraints, or approval reuse.

Compare desired outcomes:

- Requester identified by individual identity.
- MFA and access conditions enforced at the appropriate point.
- Right approver, right scope, and right duration.
- JIT grants right privileges and revokes on time even if sessions error.
- JEA or command restrictions preserve control objectives.
- Credentials injected/checked out per approved rights.
- Sessions, commands, and denials logged at design-required detail.

Wherever non-equivalence exists, make an explicit decision: reconfigure, narrow pilot, or keep unit on the legacy system. Do not lower requirements just to make the migration dashboard look better.

### 6.3. Test Reversibility Before Needing It

Rollback can be blocked by changed credentials, consumers switched to new endpoints, or new sessions modifying business state. Prepare beforehand:

- Version-restorable old configs and mappings.
- Method to bring the current credential to the chosen authority.
- How to stop rotation/reconcile on the current owner.
- How to switch consumers without spreading secrets via files or chat.
- Who handles existing sessions.
- Emergency path and tested access evidence.
- Point where rollback is no longer simple and forward recovery is needed.

Configuration backups do not necessarily hold still-valid credentials. Restoring an old vault snapshot may restore secrets no longer matching the target.

### 6.4. Set Criteria Before Running

A pilot criteria set might include:

- Every account in the unit has an owner and no unidentified dependencies.
- Permitted session opens succeed; unpermitted opens are denied.
- Rotation/reconcile actions from the old authority are blocked after transfer.
- New rotation succeeds and consumers re-authenticate with current state.
- JIT expiration removes effective privileges, not just disappearing from the UI.
- Recordings and logs are retrievable and map to requests and users.
- No unresolved critical incidents or expired exceptions.
- Emergency path tested within approved scope.

Time thresholds and observation cycles depend on the environment. An app pilot with a weekly batch cannot be fully concluded from a few hours of interactive use.

## 7. Cutover Runbook for One Unit

### 7.1. Step 1 — Confirm Scope and Decision Authority

The coordinator reviews unit, target/account IDs, dependency set, current state, ownership version, and change window. PAM team, target team, and app owner confirm the same scope.

Explicitly assign go/no-go authority, connector operators, app validators, and timeline keeper. A rollback must not originate from two people deciding independently on two systems.

### 7.2. Step 2 — Place Barrier on Legacy System

Stop accepting new operations within migration scope:

- New session open or checkout requests.
- Scheduled rotation, rotation on check-in, and automated reconcile.
- Pending retries or queued jobs.
- API/manual actions capable of changing credentials.
- New issuance or extension of entitlements/JIT in the unit.

The list must match actual features of the legacy system. Turning off one scheduler toggle while forgetting password-change-on-session-close leaves a late writer.

Wait for or handle in-flight operations; record final state. If unsure whether a reset command reached the target, put the unit on hold to reconcile rather than assuming it was canceled.

### 7.3. Step 3 — Handle Active Sessions, Checkouts, and Privileges

List legacy sessions, credential checkouts, and unexpired JIT grants. Select one approved option:

- Drain sessions within deadline.
- Terminate sessions at change window.
- Keep designated sessions with owners, expiry, and continuous recording.

For credentials already revealed to users or consumers, UI check-in does not guarantee all copies vanished. Policy may require rotation before or after authority transfer to invalidate old copies; execute in an order compatible with consumers and draining sessions.

Revoke old entitlements and check effective privileges. An old session may retain loaded tokens or privileges; decide separately on that session's lifetime.

### 7.4. Step 4 — Prove Legacy Writer Is Blocked

Verify blocking layers suited to the architecture:

- Running jobs and queues drained/cleared.
- Legacy connector no longer has privilege to change/reset unit credentials.
- Old API or operator accounts cannot run unplanned actions.
- Legacy access path no longer accepts new sessions.
- A controlled negative test returns the expected denial.

Do not attempt real resets with both systems on a production account to prove "the old system is off." Use a test account with identical constraints or a safe product-supported permission check while reconciling actual policies on the account being moved.

Negative evidence must show the operation was denied because the control took effect, not merely because the connector happened to lose network connectivity.

### 7.5. Step 5 — Transfer Authority and Establish Current Credential

Update the ledger per transfer decision, increment ownership version, and enable exact required privileges for the new system. Onboard credentials via controlled channels; do not put secrets into tickets, operation logs, or migration docs.

Depending on design, the new system may ingest the current credential then rotate, or establish a new credential via an approved bootstrap mechanism. Verify actual target state afterward.

If rotation fails mid-flight, do not automatically re-enable the legacy writer. First determine:

- Did the target receive the change?
- Did the new vault save the current state?
- Which consumers switched and which have not?
- Do any retry jobs remain capable of writing?

While indeterminate, hold the barrier and treat as a state-consistency incident.

### 7.6. Step 6 — Switch Consumers and Open New Access

Switch endpoints, secret references, connectors, or injection mechanisms per tested plan. Test a genuine fresh authentication, not merely reusing an already-logged-in connection pool.

Test both permitted and forbidden paths. For example, a user with valid approval opens a session via the new gateway; the same user cannot open a new session via the old gateway or directly via unpermitted paths.

For service accounts, test application functions and reconnect behavior post-rotation. A health check using only a live session can miss a wrong credential.

### 7.7. Step 7 — Run End-to-End Verification Cycle

At minimum verify behaviors relevant to the unit:

1. Request and approval.
2. Correctly scoped privilege grant.
3. Open connection and perform test operation.
4. Session/log recording and identity mapping.
5. Session close, check-in, privilege revocation.
6. Rotation or reconcile per design.
7. Consumer reconnect.
8. Evidence retrieval and target reconciliation.

An interactive account without application consumers has a different test set from a service account. Do not force every account onto the exact same technical checklist, yet never skip functions the account actually uses.

### 7.8. Step 8 — Monitor and Close Window

Maintain stabilizing state for a representative duration. Continue watching for legacy connector access, non-owner rotations, prolonged retries, residual privileges, and uncorrelated sessions.

When the exit gate passes, revoke remaining legacy privileges per scope, update inventory and operational runbooks. Legacy evidence must be retained or migrated with verification before retiring the service used to read it.

## 8. Measuring to Detect Drift

### 8.1. Do Not Measure Only Successful Login Rate

During dual-run, a successful login may signal a bypass path. Combine success, proper denial, and coverage metrics.

| Metric | Useful Interpretation | Common Pitfall |
|---|---|---|
| Accounts with clear ownership | Owner-reconciled accounts over total in-scope accounts | Denominator contains only imported accounts |
| Writer conflicts | Credential writes mismatched with authority/version | Searching only new system logs |
| Rotation consistency | Rotation succeeds and subsequent auth/reconnect passes | Looking only at job SUCCESS status |
| Evidence completeness | Sessions needing recording have request, identity, target event, and recording | Recording file exists yet user cannot be traced |
| Entitlement residue | Effective privileges left after expiry/transfer | Checking membership of only a single group |
| Legacy path usage | New sessions via legacy path post-cutover | Mixing valid draining sessions with new access |
| Consumer health | App functionality and reconnect with current credential | Measuring only whether process runs |
| Exception age | Active exceptions with deadlines and owners | Keeping exceptions indefinitely |

For example, if 20 sessions require recording and 19 have complete evidence chains, coverage is 19/20. Do not drop unrecorded sessions from the denominator just because the new PAM didn't see them. Determine total sessions using appropriate independent sources like target auth and gateway logs.

### 8.2. Policy Deltas Must Be Classified

A request allowed by the legacy system but denied by the new system may be:

- Mis-mapped role or target.
- Intentionally stricter new policy already approved.
- Missing approver data.
- Difference in evaluation timing.
- Identity synchronization failure.

Do not assume every delta is a bug, nor assume every denial is a security improvement. Record the handling decision, confirmer, and retest.

### 8.3. Alerts Must Tie to Action

For example: detecting a reset from the legacy connector on a `NEW_OWNED` unit must trigger a hold, block jobs, and investigate credential state. An end-of-day email is insufficient for an active writer conflict.

Illustrative pilot thresholds might require zero writer conflicts and zero unexplained privileged sessions. That is an example design condition, not a universal standard applied to every organization.

## 9. Controlled Rollback and Forward Recovery

### 9.1. Rollback Is Another Authority Transfer

Rollback is not merely re-enabling the old rotation schedule. It needs a barriered handoff similar to cutover:

1. Authorized person confirms trigger and scope.
2. Halt new actions from the new system.
3. Inventory jobs, retries, sessions, and privileges created by the new system.
4. Determine current credential state on the target.
5. Select recovery authority and establish a safe credential.
6. Switch consumers, session admission, and entitlements per plan.
7. Run end-to-end checks before resuming operations.

Ownership version still increments, e.g., from 13 to 14 when returning to the legacy system. Do not reset to version 12 because old jobs may still carry that identifier. "Returning to the legacy platform" does not mean rewinding state history.

### 9.2. Do Not Restore an Old Password Just Because a Copy Exists

Credentials in old snapshots may have been checked out by users, revoked, or no longer match the target. Restoring them can re-enable access for pre-migration copies.

A safe rollback usually requires the recovery authority to hold the current credential or set a new credential per procedure. Consumers must receive updates via standard channels and re-authenticate. Exact execution depends on target mechanisms and PAM capabilities.

### 9.3. Distinguish Lost Connectivity from Indeterminate State

If the new vault stops responding while targets keep working, turning on the legacy vault with stale credentials can worsen the outage. If rotation times out, not knowing whether the command reached the target differs from a command rejected prior to execution.

Use the tested recovery path, observe target state, and pick one authority to resolve. Issuing new sessions may need pausing briefly to avoid spreading wrong credentials.

### 9.4. When Forward Recovery Fits Better

Once many consumers have changed authentication mechanisms or legacy accounts were removed, reverting may take longer and add risk. Forward recovery keeps authority on the new system and fixes the broken connector, mapping, or consumer.

Decisions must rely on proven recoverability and current state, not merely a wish to "go back to how things were." Either way, never let both systems run reconcile simultaneously fighting over the right state.

### 9.5. Break-Glass Remains Under Control

Emergency paths require accountable owners, scope/duration limits, and appropriate evidence logging. Afterward, re-verify privileges and handle credentials per procedure.

If both PAM systems become unavailable, an independent emergency path may be necessary. It must be pre-designed and tested, not improvised by creating standing uninventoried admin accounts mid-incident.

## 10. Example: Transitioning an Application Group with a Service Account

### 10.1. Context

Application A runs on three instances and uses one service account for background tasks. Legacy PAM manages credentials and the secret API; new PAM will take over both rotation and secret issuance.

Additionally, operations uses separate admin accounts to open sessions via a gateway. These two streams are split into two units if dependencies allow:

- Service unit: service account, three consumers, background job, and rotation mechanism.
- Admin unit: admin accounts, gateway, approvals, JIT, and recording.

Do not assume migrating the gateway means the service account migrated. Both units have distinct test criteria.

### 10.2. Shadow Phase

New system ingests account metadata and receives appropriate logs; cannot change credentials. App team confirms all consumers, including a job running only on weekends.

This finding alters observation duration: daytime interactive testing is insufficient to prove the weekend job works with secrets post-rotation. A representative test run can be executed in an approved window rather than waiting blindly.

### 10.3. Service Unit Cutover

Assumed runbook:

1. Place freeze on legacy rotation, reconcile, and credential release for the unit.
2. Complete or verify-cancel in-flight jobs.
3. Prove legacy connector can no longer reset the account.
4. Increment ownership version; grant authority to new system.
5. Establish current credential and update secret references across three consumers.
6. Force each consumer to perform fresh authentication safely.
7. Run new rotation and check reconnect of all three instances.
8. Run representative background task and retrieve correlated logs.

If step 6 passes on only two instances, the unit must not be marked complete. An old live connection pool on the third instance may mask misconfiguration.

### 10.4. Failure Scenario

After rotation, the third instance fails to reconnect. Investigation shows it still points to the old API, while the old API was blocked from releasing per plan.

Appropriate response: keep the legacy writer blocked, fix the third instance's secret reference to point to current authority, and retest. If unrecoverable within the window, invoke defined rollback/forward-recovery decision.

Inappropriate response: let the old API return secrets again and re-enable old rotation to "save one instance." That can create two credential sources and break the two healthy instances.

### 10.5. Evidence to Retain

Unit records include before/after ownership, proof legacy writer was blocked, rotation results, fresh authentication across three consumers, background job results, failure timeline, and resolution decisions.

For the admin unit, add requests/approvals, sessions via new gateway, legacy-path denial tests, JIT expiry, and recordings. Do not put passwords or secret responses into records.

## 11. Practice Exercise: Verifying Invariants

Execute in a lab environment with recoverable accounts and targets. The goal is proving controls, not creating credential conflicts in production.

### 11.1. Build Minimal Scope

Prepare two platforms or two simulated controllers, one target, one interactive account, and one service consumer. Build a ledger and explicitly define writer, session owner, and entitlement owner.

If using simulations, explicitly note limitations: testing ownership logic does not prove a real product connector enforces fencing.

### 11.2. Scenarios and Expected Outcomes

| Scenario | Expected Outcome |
|---|---|
| New system in SHADOW sends rotate request | Denied; target unchanged |
| Old job still in queue when freeze starts | Detected and handled before transfer |
| Legacy system tries accepting new session post-cutover | Denied by designed controls |
| An old session is draining | Has owner, deadline, and continuous evidence |
| New system rotates successfully | Target and vault consistent; consumer fresh-authenticates successfully |
| JIT in new system expires | Effective privileges revoked, including legacy grant paths |
| Rotation returns timeout | Unit enters hold until actual state determined |
| Legacy connector reconnects after outage | Cannot write under expired ownership |
| Rollback executed | Only recovery authority writes; version increments |
| Query any session | Finds requester, approval, target, and corresponding recording |

### 11.3. Analysis Questions

- Is a flag `rotationDisabled=true` sufficient to prove the legacy writer is blocked? List remaining write paths.
- If two PAMs use different accounts on the same target, where else must aggregate privilege and bypass possibilities be checked?
- Why can a rotation job reporting SUCCESS while consumers fail constitute a cutover failure?
- When reset results are indeterminate, what data helps choose reconcile, rollback, or forward recovery?
- What evidence must distinguish an acceptable draining session from an unauthorized new session?
- Why must the ledger increment version even when authority returns to the legacy system?

A strong submission identifies control enforcement points and verification evidence. Stating only "a process exists" or "operations was notified" does not prove invariants held.

## 12. Conditions to Exit Dual-Run

Dual-run should end only when in-scope units pass exit gates and no unexplained legacy execution paths remain:

- Ownership, credential writer, and entitlement owner aligned on the source of truth.
- Representative access, rotation, reconnect, and revocation cycles succeeded.
- Legacy privileges and paths revoked or held as owned, expiring exceptions.
- Draining sessions closed; old credential checkouts handled per policy.
- No remaining consumers depend on legacy endpoints outside accepted scope.
- Pre/post-cutover logs, recordings, and identity mappings retrievable.
- Alerting, runbooks, on-call, and incident workflows handed off to accountable teams.
- Rollback plan closed or replaced by formal operational recovery procedures.

Do not extend dual-run indefinitely simply because both systems "seem to be running fine." The longer it lasts, the harder it becomes to tell which platform is authoritative, and exceptions tend to harden into standing privileges.

The core value of dual-run control is transferring privileged control authority unit by unit with clear evidence: **one write authority at a time, controlled access paths, revoked privileges, and verified actual state after every handoff**.
