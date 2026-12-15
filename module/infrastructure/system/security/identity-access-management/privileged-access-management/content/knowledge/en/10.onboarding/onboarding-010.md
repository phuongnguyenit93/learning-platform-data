# Rolling Back Failed PAM Onboarding

## 1. Purpose of Rollback

In Privileged Access Management (PAM), **rolling back failed onboarding** is the process of handling an unsuccessful attempt to bring an account, credential, resource, or access path into PAM so the system converges to a defined and verifiable recovery state.

The recovery state does not necessarily mirror the exact pre-onboarding state. If the old credential was already exposed or old privileges were overly broad, reverting everything as it was can restore the very risk the organization was trying to eliminate.

Goals must be defined by scope:

- Maintain or restore necessary work.
- Keep access rights within authorized boundaries.
- Bring credentials, consumers, and configurations to a consistent state.
- Address remaining grants, accounts, and sessions.
- Retain evidence for auditing, investigation, and the next deployment attempt.

For example, onboarding a service account may have changed the password at the target without updating consumers yet. Merely deleting the object from the vault leaves the service unable to log in. Resetting the old password when that password was already exposed may get the service running again yet restores the intrusion path.

Therefore, rollback must rely on **actual state at each component**, not solely on the success or failure status of the PAM task.

## 2. Why Is PAM Onboarding Not a Single Transaction?

One onboarding attempt may impact multiple systems:

| Component | Changes That May Have Occurred |
|---|---|
| Resource catalog | Created asset, linked owner, nodes, and environment |
| Vault | Created object, credential versions, and usage permissions |
| Target system | Created account, changed password, installed keys, or modified roles |
| Broker or connector | Configured issuance, verification, rotation, or reconciliation methods |
| Consumer | Changed secret reference, updated config, or cached values |
| Directory or identity platform | Altered groups, grants, bindings, or account state |
| Gateway | Switched access path, opened or managed sessions |
| Automation | Enabled rotation, refresh, revocation, or config deployment schedules |
| Audit | Recorded events and correlated evidence |

Changes do not necessarily share a single commit mechanism. One system may complete while another times out, is unreachable, or has not yet received new data.

~~~text
Vault has new object
  ≠ target accepted credential
  ≠ consumers switched to that credential
  ≠ privileges match scope
  ≠ old sessions closed.
~~~

Even a single operation can have an indeterminate outcome: the target applied the change yet the response was lost before the connector received it.

You cannot use an "undo" button in PAM to automatically reverse all external effects. Compensating actions, reconciliation, and per-object verification are needed.

## 3. Distinguishing Recovery Approaches

| Concept | Meaning | Example |
|---|---|---|
| Rollback | Returning part of configuration or state to a chosen recovery milestone | Restoring the prior access path within permitted scope |
| Compensating action | Performing a new operation to address effects that occurred | Revoking a dynamic account created but never handed over |
| Roll forward | Completing or fixing missing parts to reach the new design | Updating consumers to the already-effective new credential |
| Reconcile | Cross-checking and bringing related states into sync via authorized mechanism | Aligning vault and target account to the same valid credential version |
| Offboarding | Ending management or removing objects per lifecycle plan | Revoking privileges and removing an account no longer needed |
| Disaster recovery | Restoring platform or data after a broader-scope outage | Restoring vault service under a separate recovery plan |

Names do not replace goals. A plan called rollback that actually generates a new credential and migrates consumers to it must still be described by the actions performed.

Do not use full platform restoration as the default action for a single account onboarding failure. Old backups may overwrite valid changes to other objects and desynchronize with still-operating target systems.

## 4. Preparing Rollback Capability Before Onboarding

### 4.1. Recording a Scoped Initial State

A useful baseline includes:

- Identifiers of resources, accounts, and credential sources.
- Owners, consumers, and access paths.
- Effective privileges or references to privilege evidence.
- Credential references, versions, or management state.
- Configurations related to the change.
- Existing grants, sessions, and automations.
- Recovery access options.
- Pre-existing drift and exceptions.

Do not put secret values into plain-text baselines. Recovery credentials, if needing retention, must be protected through appropriate management mechanisms.

Baselines can also grow stale when multiple changes happen concurrently. Attach timestamps, scope, and confirming subjects, and re-verify before use.

### 4.2. Designing Checkpoints Around Observable Outcomes

~~~text
Object registered
  → connectivity checked
  → target identity verified
  → credential authenticated
  → privileges verified
  → lifecycle change applied
  → consumers migrated
  → access paths controlled
  → accepted.
~~~

Checkpoints must distinguish "request sent" from "outcome verified." A checkpoint recording only that an API returned success may be insufficient to determine final state at the target.

### 4.3. Keeping a Usable Recovery Path

A recovery path may be an independent administrative identity, console, reconciliation account, or pre-designed emergency workflow.

Know what that path depends on. If every way to retrieve credentials requires the exact failing component, the recovery plan may be unusable when needed.

An open administrative session can assist remediation yet should not be the sole proof of recoverability. Sessions can expire, disconnect, or lack privileges for subsequent steps.

## 5. Determining When to Stop or Recover

Common signals:

| Signal | What Needs Clarifying Before Choosing Action |
|---|---|
| Login check fails | Network error, trust, account, credential, or account lockout? |
| Rotation timeout | Target did not change or changed yet response was lost? |
| Service fails after switching secret reference | Consumer reading wrong object, keeping stale cache, or lacking read permission? |
| User cannot open session | Identity, policy, gateway, or target-side privilege error? |
| Effective role broader than expected | Mapping, inherited privileges, or connector created wrong privileges? |
| One node succeeds, another fails | Per-node or cluster-wide credential, has sync completed? |
| Missing evidence alert | Collection error, storage error, or decision occurred outside monitored path? |
| Signs of credential compromise | Must pivot to incident handling and stop treating old secret as safe option |

Do not choose rollback merely because a dashboard turns red. Sometimes errors stem from flawed tests or delayed telemetry; other times the dashboard is green while consumers or target privileges are wrong.

Stop conditions should tie to impact and verifiability: risk of losing management access, out-of-scope privileges, indeterminate outcomes, or agreed operational conditions no longer guaranteed.

## 6. Stabilizing the Situation Before Fixing

### 6.1. Stopping Overlapping Concurrent Changes

Identify jobs that may continue acting on the same objects:

- Rotation or reconciliation schedules.
- Connector retries.
- Application deployment pipelines.
- Controllers or configuration management tools.
- Consumer credential refresh tasks.
- New grant or session issuance flows.

Pause or restrict strictly for the involved accounts, assets, and scope. Do not turn off management mechanisms across unaffected objects just to simplify handling.

If pausing a task also halts revoking leases or temporary privileges, assign personnel and alternative mechanisms to track those objects. Do not let stabilization create indefinite standing privileges.

### 6.2. Checking Whether Prior Tasks Are Still Running

Client timeouts do not mean target-side processes finished. A new request may execute alongside the old request and change credentials yet again.

Query status where possible, keep request IDs, and identify which tasks remain capable of causing effects. Do not merely cancel the task window and assume all changes were canceled.

### 6.3. Protecting Evidence and Access Capability

Record timestamps, objects, operations, observed outcomes, and unknowns. Limit creating additional failed login attempts that could lock accounts.

Do not delete PAM objects, history, or logs merely to make the UI look clean. That data may be vital evidence for knowing which credential was used and which accounts were created.

## 7. Mapping the Actual State

### 7.1. Multi-Dimensional Assessment

A reference state model:

~~~text
Identity state:
  Which accounts exist and remain active?

Credential state:
  Which credential is valid at the authentication source?

Vault state:
  Which objects and versions is PAM managing?

Consumer state:
  Which version is each consumer reading and using?

Authorization state:
  Which roles, groups, and grants are in effect?

Session state:
  Which sessions or connections remain active?

Automation state:
  Which tasks can still alter the states above?

Evidence state:
  What is verified, and what is still inferred?
~~~

You do not need to know every dimension's value immediately. The key is explicitly recording unknown rather than assuming a state convenient for continuing.

### 7.2. Choosing Authoritative Sources for Each Question

| Question | Sources to Inspect |
|---|---|
| Does the account exist? | Account management source or target system |
| Does the credential work? | Authentication mechanism at right source, with suitable test method |
| Which version does vault store? | Object state in the vault |
| Which reference does consumer use? | Consumer config and runtime state |
| Was the grant removed? | Authorization source and enforcement point |
| Is the session still open? | Gateway or session-managing target |
| Did rotation complete? | Combination of task events, target, vault, and consumers |

A "password changed" log at the connector may not prove the vault saved properly or consumers received it. Conversely, a new version in the vault does not prove the target accepts that credential.

### 7.3. Bounding Checks to Avoid Creating New Incidents

Do not bulk-test all old and new secrets across every target. That can lock accounts, generate load, or obscure event correlation.

Use identifiers, versions, events, and bounded checks suited to platform capabilities. When evidence is insufficient, authorized reconciliation or recovery workflows may be needed rather than continued guessing.

## 8. Choosing an Acceptable Recovery State

The recovery state should be concretely described:

~~~text
Which accounts continue to exist?
Which credential is the active valid credential?
Which consumers may use that credential?
Which access paths are permitted?
Which roles and grants must be kept or revoked?
Which sessions continue or terminate?
Which automations are re-enabled?
Which remaining exceptions have what owners and deadlines?
~~~

Do not write generic goals like "return system to normal." Two people may interpret "normal" differently: one restores direct login via shared accounts, another keeps the gateway path and fixes consumers.

### 8.1. Evaluating Old State Before Reusing

The old state may contain:

- Widely known or suspected compromised credentials.
- Standing administrative privileges exceeding needs.
- Direct access paths lacking evidence.
- Shared accounts lacking owners.
- Configurations no longer fitting the current environment.

If the old state cannot be accepted, choose roll forward or another controlled interim state.

### 8.2. Distinguishing Technical Recovery from Risk Acceptance

Restoring service operation is a technical outcome. Allowing continued operation with an unmet control is a separate governance decision.

An exception must specify deviation, scope, owner, deadline, and exit conditions. Do not turn recovery actions into open-ended control waivers.

## 9. Action Selection Matrix by State

| Verified State | Potentially Suitable Handling | What Else Must Be Verified |
| --- | --- | --- |
| Only metadata created; target and consumers untouched | Remove or disable unused config per workflow | No active tasks or references remain |
| Vault holds credential yet target rejects | Fix registration or reconcile per right source | Not confusing endpoint, account, or auth source |
| Target changed, vault out of sync | Reconcile and update managed state via secure mechanism | Valid credential at target and right access permissions |
| Target and vault match, consumers still use old | Fix reference, read permissions, or refresh consumers | No caches or instances holding old version |
| Some consumers migrated, others did not | Choose common state and transition under control | Credential coexistence capability, service impact |
| Role created out-of-scope privileges | Revoke or narrow wrong grant, assess actions that occurred | Related sessions, credentials, and persistent changes |
| Indeterminate rotation outcome | Stop retries, verify or reconcile | Whether old task still runs and which source changed |
| Old credential suspected compromised | Use new credential and handle incident appropriately | Copies, sessions, and usage paths outside PAM |
| Dynamic account created yet un-handed-over | Revoke or clean up per verified lifecycle | No legitimate workloads currently using it |
| PAM path broken yet legacy path fits interim policy | Restore path with limits and evidence | Expiration, privileges, monitoring, and return plan |

This table is a decision framework, not an automated execution directive. Platform conditions and impact scope may make another approach more suitable.

## 10. Step-by-Step Recovery Runbook

### Step 1: Isolate Scope

Identify onboarding job, asset, account, credential source, consumers, and related environments. Check whether the credential or identity is used elsewhere.

If a centralized account serves many systems, actual scope may exceed the asset being onboarded.

### Step 2: Stabilize Changes

Control retries, rotation schedules, pipelines, and actors able to write to the same objects. Maintain tracking for temporary privileges and sessions needing revocation.

### Step 3: Preserve Initial Evidence

Record request ID, last verified checkpoint, error messages, timestamps, and unknowns. Protect data that may contain secrets or sensitive configs.

### Step 4: Reconcile State

Verify across identity, credential, vault, consumer, authorization, session, and automation dimensions. Do not pick actions solely from a single dashboard.

### Step 5: Choose Plan and Stop Conditions

Specify target state, actions to take, owners, and conditions to escalate to emergency recovery or incident handling. Clarify what is rolled back versus what is fixed forward.

### Step 6: Execute by Checkpoint

Perform scoped actions one by one, record results, and verify before advancing to dependent steps. Do not repeat state-mutating operations merely for lack of response.

### Step 7: Verify Entire Flow

Test fresh authentication, consumer operation, privileges, sessions, and configuration persistence within selected scope.

### Step 8: Re-Enable Automation Under Control

Check which actors will resume writing and their desired configurations. Do not re-enable a task still using old credentials or policies.

### Step 9: Technical Closure and Record Remaining Items

Record final state, evidence, exceptions, remediation tasks, and conditions to retry onboarding. Do not close merely because a support ticket SLA expired.

## 11. Recovering When Credential Rotation Fails

### 11.1. Distinguishing Three Core States

~~~text
Case A:
  Target still uses old credential.
  Vault and consumers unchanged.
  → Can fix root cause before retrying.

Case B:
  Target already uses new credential.
  Vault or consumers out of sync.
  → Must reconcile and finish transition or choose another state.

Case C:
  Unknown which credential target uses.
  → Stop guessing operations; verify or reconcile under control.
~~~

Cases can be more complex if the system supports multiple concurrent credentials, multiple nodes, or multiple authentication sources.

### 11.2. Do Not Default to Password Rollback

Resetting the old password may:

- Be disallowed by the platform under lifecycle policies.
- Break consumers that already migrated to the new credential.
- Create another desynchronization window.
- Reuse an exposed credential.
- Have no effect on already-authenticated sessions.

A more suitable option may be issuing a replacement credential and synchronizing components to it. Plan selection must rely on verifiability and operational impact.

### 11.3. Reconciliation Needs Right Source and Right Authority

A local account, directory account, and issuer-minted token have different recovery mechanisms.

Do not reset a centralized account as though it served only one machine. Reconciliation accounts need just enough privilege for managed scope, protection, and usage evidence.

If intrusion is suspected, combine credential handling with investigation and revocation of related access paths. Synchronizing a password alone does not prove an incident has ended.

### 11.4. Protecting Credentials During Recovery

Do not put secrets into debug logs, easily observable command-line arguments, tickets, or rollback reports. Use only references, versions, and identifiers when describing state.

If a secret was exposed during diagnosis, treat that as a credential lifecycle event needing handling, rather than merely deleting the log line and continuing.

## 12. Differences by Account and Resource Type

| Object | What to Watch During Recovery |
|---|---|
| Local admin account | Account, password, keys, and privileges may reside directly at target |
| Directory account | Changes can affect many systems and incur replication latency |
| Service account | Consumers, caches, and running connections dictate impact |
| Database account | Open sessions may continue despite credential change or grant changes |
| Network device | Must understand running config, persistent saving, nodes, and controllers |
| SSH key | Changing private key in vault does not remove old public key at target |
| API token | Value may not be re-readable after creation; may need new issuance and old revocation |
| Temporary credential | Lease in PAM and validity at target may be two separate mechanisms |
| JIT grant | Must address both privilege binding and formed sessions or tokens |
| Emergency account | Must manage usage, evidence, and post-recovery lifecycle |

There is no single rollback sequence right for every object.

In particular, a saved change in a controller may overwrite recovery configuration at a node. A credential changed at a central source may continue being cached on another system. Each relevant write source and copy must be identified.

## 13. Handling PAM Objects Without Losing Audit Trails

### 13.1. Disabling New Issuance Differs from Deleting Objects

When stopping usage of a faulty onboarding config, stopping new issuance, pausing rotation, or restricting policies may be needed. Those states differ from deleting credentials or history.

Before removing an object, know:

- Do consumers still reference it?
- Are running tasks or leases needing handling?
- Are credentials needing recovery or revocation?
- Are sessions still open?
- Which evidence must be retained per requirements?

Deleting objects too early can lose the ability to find valid credentials or mappings between target accounts and issuances.

### 13.2. Do Not Restore Broad Snapshots to Fix One Object

A snapshot may contain credentials, policies, and lease states from an older point in time. Meanwhile, target systems continued changing.

Restoring a broad snapshot can revert the vault to old secrets, lose recent events, or create orphaned objects. If platform restoration is genuinely needed, use a dedicated recovery workflow and reconcile against external state.

### 13.3. Preserving Decision History

Do not backdate timestamps or alter past outcomes so reports look like onboarding never happened.

History should clearly reflect what occurred, what was recovered, remaining states, and who confirmed. A failed job that was well recovered remains valuable operational information.

## 14. Recovering Consumers and Cached Data

### 14.1. Listing Actual Consumers

Do not look solely at deployment configs. Inspect instances, workers, scheduled jobs, backup tools, and standby components in scope.

A consumer may:

- Directly use injected secrets.
- Read secret references at startup.
- Refresh on a schedule.
- Cache in memory.
- Hold authenticated connections for many hours.

Restoring a reference does not guarantee updating running processes. Conversely, restarting all processes immediately can cause unnecessary disruption and trigger thundering-herd credential requests.

### 14.2. Transitioning Per Application Capability

Some applications support safe refresh or dual credentials during transition; others require recreating connections or coordinated restarts.

Plans must define ordering, success criteria, and service impact. Do not assume parallel use of old and new credentials is always possible.

### 14.3. Checking Post-Recovery Behavior

Observe:

- Fresh connections use the right credential or identity.
- Representative business tasks complete within test scope.
- No instances continue using wrong references.
- Authentication error and retry rates return to acceptable levels.
- Consumers do not write secrets to logs.
- Changes persist when redeploying per desired configuration.

An old connection still working does not prove consumers will survive the next reconnection.

## 15. Revoking Privileges and Handling Remaining Sessions

### 15.1. Policy Rollback Does Not Automatically Revoke All Effects

During onboarding, accounts may have been created, group memberships added, roles granted, sessions opened, or secrets returned to users.

Removing mappings in PAM typically blocks only a new decision path. Check at the target:

- Are grants still valid?
- Are issued tokens or credentials still usable?
- Are sessions still active?
- Do inherited privileges or direct access paths exist?
- Did the subject create any other persistent changes?

### 15.2. Existing Sessions and Activities Need Separate Handling

Terminating a session stops further ongoing activity, yet does not undo executed commands or changes.

If onboarding granted overly broad privileges or unauthorized access occurred, assess activity during that window. Restoring configurations does not remove the obligation to address impact and preserve evidence.

### 15.3. Do Not Lower Controls to Make Checks Pass

Do not skip server verification, open full privileges, disable auditing, or allow broad secret export merely to turn tasks green.

If a temporary change is required for recovery, clearly define goal, scope, conditions, deadline, and verification mechanism. That change should not be hidden inside a new connector profile.

## 16. State Model and Orchestration Pseudocode

~~~mermaid
flowchart TD
    F["Detect unsatisfactory onboarding"] --> S["Stabilize and isolate scope"]
    S --> O["Reconcile actual state"]
    O --> U{"Sufficient evidence to choose plan?"}
    U -->|No| E["Additional verification or authorized recovery"]
    E --> O
    U -->|Yes| D["Select recovery state"]
    D --> R["Rollback, compensating action, or roll forward"]
    R --> V["Verify target, consumers, privileges, and sessions"]
    V --> P{"Criteria met?"}
    P -->|No| O
    P -->|Yes| A["Re-enable automation under control"]
    A --> C["Technical closure and record remaining items"]
~~~

The handling loop does not mean retrying indefinitely. Runbooks need stop conditions, operation limits, and escalation when unable to verify or impact exceeds scope.

Pseudocode:

~~~text
recover_onboarding(job):
    scope = resolve_exact_scope(job)
    stabilize_concurrent_changes(scope)
    evidence = collect_state_without_exposing_secrets(scope)

    if evidence.has_signs_of_compromise:
        engage_incident_handling_for_scope(scope)

    if not enough_evidence_for_safe_action(evidence):
        return NEEDS_CONTROLLED_RECOVERY_OR_MORE_EVIDENCE

    plan = choose_recovery_target(evidence, authorized_constraints)
    record_plan_and_stop_conditions(plan)

    for action in plan.actions:
        verify_action_preconditions(action)

        result = execute_with_tracking_reference(action)

        if result is ambiguous:
            record_unknown_state(action)
            return RECONCILE_BEFORE_RETRY

        verify_postcondition(action)

    verify_target_consistency()
    verify_consumers()
    verify_grants_credentials_and_sessions()
    verify_evidence_and_remaining_exceptions()

    resume_automation_only_if_preconditions_hold()
    return TECHNICALLY_RECOVERED_FOR_DEFINED_SCOPE
~~~

This is a logical model, not an executable script. Specifically, safe repeatability of each action must be designed; sharing the same request ID does not automatically make every external system support idempotency.

## 17. End-to-End Scenario: Service Account Onboarding with Credential Drift

### 17.1. Context

A payment processing service uses a technical account on a database. The onboarding goal is placing the credential into the vault, reducing account privileges, and migrating consumers to retrieve secrets via a managed mechanism.

There are three application instances and a reconciliation job. A deployment tool maintains secret references in desired configuration.

During the change:

1. The vault object is created.
2. The credential at the database is changed.
3. The connector times out before finishing persistence.
4. One instance updated its reference; two instances and the reconciliation job did not update.
5. Old connections remain active, while fresh connections begin failing.

### 17.2. Easy Mistakes to Make

- Deleting the vault object because the job reported an error.
- Setting the old password back without knowing which instance migrated.
- Restarting all consumers immediately.
- Letting the connector continuously retry rotation.
- Marking recovered because a query over an old connection succeeded.

These actions can lose further information or turn a partial failure into a total outage.

### 17.3. Reconciliation and Choosing a Plan

The response team stops retries on the involved account, preserves evidence, and determines authentication source state via authorized methods.

Suppose it is verified that the new credential is active and the vault can be brought into sync via a secure recovery mechanism. The old credential is not re-selected because it was widely distributed and no longer fits objectives.

The selected recovery state is:

~~~text
Target uses verified new credential.
Vault manages right credential and version.
All consumers use the same approved reference.
Roles remain within verified scope.
No overlapping retry tasks remain.
Connections and jobs tested against defined criteria.
~~~

The plan is essentially rolling forward missing parts while resolving misconfigured desired state and out-of-sync consumers.

### 17.4. Execution and Verification

The response team updates managed state, fixes desired configuration, and migrates consumers according to the application's refresh capabilities.

Verification covers fresh connections across instances, the in-scope reconciliation job, authentication errors, target-side roles, and dependent consumers.

Automation is only re-enabled once using the right reference and no longer reapplying old configs. The record logs rotation, consumer update, and privilege outcomes separately, rather than a single "rollback done" label.

### 17.5. Follow-Up Items to Track

Remaining tasks may include removing old credential copies, checking access paths outside the new flow, or improving the connector to handle timeouts.

Those tasks need clear owners and statuses. Restoring service does not automatically mean all original onboarding goals have been accepted.

## 18. Recovery Record and Closure Evidence

A logical record may include:

~~~yaml
recovery:
  recovery_id: recovery-042
  onboarding_job_id: onboard-service-017
  scope:
    asset_id: payment-database-prod
    account_id: payment-service-account
    affected_consumers:
      - application-group
      - reconciliation-job

  failure:
    category: credential-state-divergence
    last_verified_checkpoint: target-credential-change-confirmed
    ambiguous_steps:
      - connector-result-persistence

  selected_strategy: roll-forward-consumer-transition
  target_state_reference: approved-recovery-target-042
  credential_reference: managed-secret-017
  credential_value_in_report: prohibited

  verification:
    target_authentication: verified-with-new-connection
    consumer_transition: verified-for-listed-consumers
    effective_privileges: verified-for-defined-role
    sessions_and_grants: reviewed-with-recorded-scope
    automation_resumption: verified

  remaining_work_reference: follow-up-042
  final_state: technically-recovered-for-defined-scope
~~~

Identifiers and values are illustrative only; they are not the output of a real incident or syntax of a specific product.

### 18.1. Evidence to Distinguish

| Claim | Appropriate Evidence |
|---|---|
| Stopped overlapping changes | Task, scheduler, and actor states in scope |
| Synchronized credentials | Authentication source, managed object, and related version evidence |
| Consumers recovered | Fresh connection and representative task checks |
| Privileges are right | Config or privilege evaluation outcome at enforcement point |
| Grants revoked | Grant state read back from authoritative source |
| Sessions closed | Confirmation from corresponding gateway or target |
| Automation uses right state | Config and outcome upon resuming processing |
| Exceptions governed | Scope, authority, owner, deadline, and exit conditions |

Evidence must match the claimed scope. One working consumer does not prove all consumers migrated; one closed session does not prove no other sessions remain.

### 18.2. Technical Closure Criteria

Technical recovery can be closed when:

1. Final state is verified within defined scope.
2. No indeterminate operations remain without an action plan.
3. Credentials and managed configurations are consistent per design.
4. Necessary consumers operate per criteria.
5. Related privileges, grants, and sessions are handled or limitations clearly stated.
6. Automation resumes under proper conditions.
7. Exceptions and remaining work have clear accountability.
8. Evidence is saved and correlated.

Technical closure, incident closure, onboarding completion, and risk acceptance are distinct decisions. Do not use one status to substitute for all of them.

## 19. Preparing to Retry Onboarding

Do not rerun the same flow merely because the service is back up.

Identify root causes and change failure-inducing conditions, such as:

- Connector cannot handle responses or timeouts.
- Missing exact functional privileges.
- Lacking post-credential-change reconciliation mechanism.
- Consumers do not support refresh as assumed.
- Controller overwrites configurations.
- Shared credential scope was unidentified.
- Missing evidence or tracking for completed steps.

Retries must use current state as the starting point. Do not assume the system remains at the previous attempt's baseline.

Split deployment into small cohorts, test key risk steps, and expand only after obtaining evidence. If a capability remains unverified, keep that status clear in the record.

Useful metrics include time to determine actual state, number of indeterminate steps, full consumer recovery rate, privilege revocation latency, and repeat failures with the same root cause. Short ticket closure time is not the sole metric of good recovery.

## 20. Common Mistakes and Applied Exercise

### 20.1. Common Mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Failure in PAM means target unchanged | Repeats operations and creates state drift | Reconcile before retrying |
| Deleting vault object to roll back | Loses references or recovery capability | Check dependencies, lifecycle, and evidence |
| Always resetting old password | Reintroduces risk or breaks new consumers | Choose credentials and target state by evidence |
| Using old sessions to confirm success | Misses failures at next authentication | Test with fresh connections |
| Fixing only vault, ignoring consumers | Services keep using wrong secrets | Verify all in-scope consumers |
| Fixing only consumers, ignoring desired config | Next deployment recreates failure | Update exact configuration write source |
| Stopping all schedulers including out-of-scope | Unnecessary impact, may delay revocation | Isolate scope and track paused tasks |
| Removing role in PAM means privileges gone | Grants, tokens, and sessions persist | Verify at enforcement points |
| Restoring broad snapshot for small error | Overwrites valid changes, creates state drift | Recover per object or separate disaster process |
| Skipping trust or audit to restore connectivity | Lowers controls during recovery | Fix cause and explicitly govern exceptions |
| Editing history to pretend onboarding never occurred | Loses investigative capability | Preserve true timestamps and outcomes |
| Closing right when service comes back up | Leaves lingering privileges and credentials | Close per criteria and evidence scope |

### 20.2. Exercise

A team onboarded an administrative account for a pair of network devices. The vault created the object, one node reported password change succeeded, and the other node timed out. The logical endpoint still allows login via an open session. The configuration management tool still holds the old settings. The team proposes deleting the vault object and rerunning onboarding immediately.

Analyze:

1. Which states are currently unknown?
2. Why does an open session not prove which credential is valid?
3. What could deleting the vault object lose?
4. Which actors must be controlled before fixing?
5. When to choose rollback, and when to choose roll forward or reconcile?
6. What evidence suffices to close recovery within the two-node scope?

Analysis hints:

- Need to know each node's state, sync model, source credential, vault, controller, and related sessions.
- Old sessions can persist independently of credential changes.
- Vault may retain references, versions, and history needed for reconciliation.
- Retries, rotation, controllers, and manual actions can overwrite each other.
- Strategy depends on verified state, safety of old credential, and consumer sync capability.
- Need outcomes at each relevant scope, fresh authentication, config persistence, privilege/session state, and conditions to re-enable automation.

## 21. Key Points to Grasp

Rolling back failed onboarding is a verifiable state-recovery process across multiple components. It may include reversing configs, compensating actions, reconciliation, or completing missing parts of the new design.

The starting point is actual state, especially when credential changes or privilege grants occurred yet responses were unclear. Do not erase trails, blindly repeat operations, or use one component's state to infer the entire system.

Recovery outcomes must clarify which credential is valid, which consumers migrated, which privileges and sessions remain, which automations resume, and what evidence confirms each part.
