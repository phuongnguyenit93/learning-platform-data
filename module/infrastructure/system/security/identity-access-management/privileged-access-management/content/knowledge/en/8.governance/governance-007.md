# Password rotation policy

In Privileged Access Management (PAM), a **password rotation policy** defines which passwords must be rotated, when rotation occurs, who is accountable, and what evidence proves the process is complete. The goal is to reduce the window during which a privileged password can be misused while controlling impact on dependent systems.

This lesson belongs to the **Governance** chapter and focuses on passwords for PAM-managed administrative accounts, shared accounts, and service accounts on sensitive infrastructure. The policy must connect with entitlement inventory, ownership, least privilege, JIT/JEA, vaults, session monitoring, and incident response processes.

Changing a value in a vault does not prove the password on the target system changed. Changing a password at the target also does not prove every consumer updated, the old password is no longer accepted, or old sessions lost privileges. An operational policy must distinguish these states.

## 1. Learning outcomes

After this lesson, you can:

- Define scope and classify accounts requiring appropriate rotation policies.
- Combine periodic schedules with risk-based event triggers.
- Assign accountability for accounts, credentials, consumers, and execution mechanisms.
- Define completion criteria backed by evidence across the vault, target systems, and consumers.
- Handle partial failures, timeouts, desynchronization, and controlled recovery.
- Govern exceptions, time parameters, and metrics without hiding unverified objects.

## 2. Policy scope and concepts to separate

### 2.1. Do not apply one password-change schedule to every identity type

Shared administrative accounts, machine-managed service passwords, and individual human passwords have different characteristics. Do not assume a schedule designed for PAM-managed privileged accounts applies verbatim to every human password.

For each class, identify privilege level, exposure likelihood, usage pattern, automation level, dependencies, and operational requirements. Periodic schedules are part of the design; suspected password compromise events must never wait for the next scheduled cycle.

| Object | Considerations |
| --- | --- |
| Shared administrative account | Who can receive the password value, possibility of out-of-broker use, and per-use accountability |
| Emergency administrative account | Usability when normal infrastructure fails, custody, readiness testing, and post-use handling |
| Service account using static password | Consumer list, run schedules, caches, long-lived connections, and loading new versions |
| Personal administrative account | Individual authentication policy, privilege level, and revocation method; not assumed identical to shared accounts |
| Identity with short-lived or passwordless credentials | Dedicated issuance, expiration, and revocation mechanisms; never reported as handled merely by changing another password |

API keys, tokens, private keys, and certificates have separate lifecycles. A password policy may link to those credential policies without replacing them. Changing a password does not automatically revoke SSH keys, API keys, or independent tokens for the same account.

### 2.2. Distinguishing operations

| Concept | Meaning in this lesson |
| --- | --- |
| Password change | Replacing an account’s password using a target-supported mechanism |
| Password reset | Resetting via administrative or recovery authority, potentially without the current password |
| Managed rotation | Coordinating new value generation, target change, issuer/consumer updates, and outcome verification |
| Credential reconciliation | Determining actual state when vault, target, or orchestrator disagree |
| Privilege/session revocation | Terminating access capability or active sessions per relevant mechanisms |

A successful reset does not by itself satisfy all rotation requirements. Likewise, a closed session does not prove a password value was invalidated.

## 3. Inventory and ownership before setting schedules

Before applying policy, bind each password to its exact identity and management domain. Identical account names across two machines do not prove the same account or password.

Required information includes:

- Account identifier, authoritative source, target resource, and privilege level.
- Credential reference in the vault, secret fields, version, and distribution mechanism.
- Account owner, credential management unit, and consumer-accountable owners.
- People or workloads permitted to retrieve the password, use it via broker, or hold copies.
- Dependent services, scheduled jobs, pipelines, hosts, and applications.
- Change/reset capabilities, format constraints, and permitted recovery mechanisms.
- Confirmed change timestamps, latest checks, failure states, and exceptions.

The consumer list must include infrequently running jobs, recovery tasks, and off-hours systems. Observing no activity over a short window is insufficient to conclude a password is no longer needed.

### Typical responsibilities

| Role | Responsibility |
| --- | --- |
| Policy owner | Maintain account classes, conditions, deadlines, exceptions, and assessment criteria |
| Account/system owner | Confirm need, privileges, and change impact |
| Consumer owner | Update apps/jobs, verify usability, and handle failures |
| Vault/PAM operations unit | Protect new values, coordinate versions, issue, and reconcile |
| Target system admin unit | Provide or execute change/reset operations under authority |
| Incident response team | Prioritize isolation, revocation, and evidence preservation upon suspected exposure |

An ownerless account is a gap requiring remediation. Do not exclude it from denominators, treat it as exempt, or rotate passwords blindly without knowing impact.

## 4. Determining rotation timing

### 4.1. Schedule-based by classification

Organizations must specify per account class:

- Maximum password age or execution cadence matching risk.
- Operating windows and expected completion times.
- Pre-expiration warning timing and intake owners.
- Behavior when overdue or when last change cannot be verified.
- Deferral conditions and approving authority.

No single number fits every privileged account. Short intervals that cannot be enforced or continuously disrupt services do not make an effective policy. Consider reducing privileges, restricting secret export, or migrating to short-lived credentials alongside adjusting schedules.

Password age must rely on the last verified effective change at the target per policy criteria. Do not reset age merely for creating a new vault version, updating metadata, or running a job that failed to change the password.

If evidence of target change is missing, status is unverified. Never default an inventory creation date as a password change date.

### 4.2. Event-based triggers

| Event | Handling policy must define |
| --- | --- |
| Suspected or confirmed password exposure | Prioritize response, identify targets/consumers and active privileges; never wait for schedule |
| Privileged password disclosed directly to user | Specify post-use or pre-next-checkout change rules, handling concurrent use |
| Staff or support person no longer authorized for secret | Assess likelihood they know/hold copies and handle related credentials, privileges, and sessions |
| Onboarding account into PAM | Verify management rights, dependencies, and perform initial change via permitted flow |
| Emergency account usage | Post-use handling, readiness checks, and updating controlled custody |
| Unmanaged copy detected outside vault | Investigate scope, revoke or rotate appropriately, and remediate copy storage |
| Vault and target out of sync | Reconcile and recover via dedicated flow; do not treat as a completed rotation |

Not every brokered session means a user received the password. Policy may distinguish secret-hiding sessions from value-exposing checkouts, grounded in actual mechanisms.

During incidents, rotation speed must be decided alongside isolation and operational impact. Issuance or access may need restriction before new credential distribution finishes. Do not let fear of missing consumers cause indefinite delay; establish clear owners and decisions.

## 5. Policy requirements to specify

| Requirement group | Questions to answer |
| --- | --- |
| New value | Who generates it, by what mechanism, is it target-compatible, and is reuse prevented? |
| Secret protection | Where are new and old values stored; who may read them; could they leak via logs or process args? |
| Execution | Which identity performs the change; are privileges scoped by account and target? |
| Approval and windows | When is it automated, and when is change coordination or separate approval needed? |
| Dependencies | Which consumers must update and who confirms? |
| Verification | What criteria prove the target accepts the new value and handles the old one as required? |
| Failures | Under what conditions do retries, reconciliation, rollback, and escalation occur? |
| Sessions and tokens | Are previously issued rights still valid and how are they handled? |
| Exceptions | Who holds authority, how long can deferral last, and what are exit criteria? |
| Evidence | What is logged to verify outcomes without storing password contents? |

New passwords should be generated via cryptographically secure randomness suited to target constraints rather than derived from system names, dates, or trailing-number patterns. Check target input constraints beforehand to avoid silent truncation or unexpected character handling.

Do not place passwords in source code, unprotected config files, tickets, debug logs, or observable command-line arguments. Credential read access must also be scoped by task; job-runner accounts do not inherently need read access to every secret in the vault.

## 6. Lifecycle of a single rotation

Reference flow:

```text
Due date or event trigger
    ↓
Check account, target, ownership, and consumers
    ↓
Prepare new value in protected area
    ↓
Change password at target per selected strategy
    ↓
Verify target state and publish appropriate version
    ↓
Update/reconcile consumers and check functionality
    ↓
Verify old password handling and process sessions/tokens as required
    ↓
Complete evidence or route to reconciliation/recovery
```

No single vault–target–consumer update order is safe for every system. Policy must require strategies matched to target capabilities and outage tolerances; technical procedures implement those strategies.

### 6.1. Preparation

Verify exact target identity, management domain, and connection channel before transmitting credentials. Do not disable host verification or downgrade transport protection merely because a job fails.

Know whether multiple sessions or workloads actively use the account. For impactful changes, coordinate operating windows and appropriate issuance pauses. Human access approval policies and service change processes may link without replacing each other.

The new value can reside in a pending state inside the vault or equivalent protected store. Do not publish it to consumers as the active version before transition prerequisites are met.

### 6.2. Strategies to distinguish

| System capability | Selectable strategy | What to control |
| --- | --- | --- |
| Account accepts only one password | Coordinate change timing and consumer updates; outage window may be needed | Desync gap, caches, and recovery method |
| Target supports two concurrent credentials | Transition consumers to new credential, then retire old on deadline | Overlap window and evidence all consumers switched |
| Two alternating identities usable | Controlled switchover between two accounts with matching privileges | Total privileges, two identity lifecycles, and disabling old side |
| Suitable short-lived credential mechanism exists | Issue and expire per that mechanism | Consumer identity, re-evaluation, and real revocation |

Do not assume every account supports two simultaneous passwords. Two alternating accounts are also not one account with two passwords; inventory and govern privileges of both.

Overlap windows, if used, need deadlines and accountable owners. Do not retain old passwords indefinitely merely to avoid resolving an unknown consumer.

### 6.3. Outcome verification

Depending on capabilities and authorized scope, verification may include trusted change responses, scoped authentication checks on the exact target, issued version reconciliation, and consumer health checks.

Verification must avoid locking accounts, creating abnormal load, or testing passwords against out-of-scope targets. Never use bulk login attempts to infer where a password is shared.

Successful login with the new password does not prove all consumers updated. If multiple authentication paths, caches, or sync mechanisms exist, check relevant paths against acceptable system criteria and timing.

### 6.4. Completion criteria

A rotation may be marked complete only when applicable conditions are met, such as:

- Target changed and state verified.
- Issuance source publishes the exact verified version.
- In-scope consumers switched and required functions pass checks.
- Old password handled per strategy and will not be reissued unintentionally.
- Related sessions, tokens, or authentication paths assessed and handled as required.
- Evidence, timestamps, and remaining exceptions recorded accurately.

If any mandatory condition is missing, retain an incomplete or verified-exception status. Never mark success solely because the job reached its final step.

## 7. State management and partial failures

A state model might include:

```text
PLANNED → PREPARED → TARGET_CHANGE_REQUESTED
                           ↓
                TARGET_STATE_VERIFIED
                           ↓
                CONSUMERS_UPDATED
                           ↓
                 RETIREMENT_VERIFIED
                           ↓
                       COMPLETED

Any phase with unclear outcome:
    RECONCILIATION_REQUIRED → RECOVERY or resume after verification
```

This is an illustrative model. Systems may need additional states to separate confirmed errors, unknown outcomes, pending consumers, and pending session revocation.

### 7.1. Timeout does not mean change failed

The target system may have changed the password while the response was lost. If the orchestrator retries blindly or keeps issuing the old password, it can cause desynchronization or widespread authentication failures.

Use stable operation IDs, step histories, protected version references, and target-state reconciliation. Orchestration must handle duplicate calls; do not assume target password-change APIs are inherently idempotent.

An account should have only one active rotation flow at a time per orchestration mechanism. When using time-bounded leases/locks, handle stale workers still running after lease expiry. Locks in an orchestrator store do not create atomic transactions with target systems.

### 7.2. Target changed but vault failed to publish

Do not mark complete and do not continue issuing unverified credentials. Keep the pending value protected, reconcile the outcome, and publish once criteria are met. Identify which consumers still hold the old version and their impact.

If the new value cannot be safely recovered, an authorized reset and redistribution via recovery procedures may be needed. Never fish passwords out of debug logs or uncontrolled copies for a quick fix.

### 7.3. Vault has new version while target still uses old

The new version must remain in a non-ready state or follow the designed model. Issuers must not treat the latest version as active merely because it exists.

Fields like `created_at`, `published_at`, `target_change_verified_at`, and `consumers_verified_at` answer different questions. Store them separately to avoid confusing a vault write with a completed rotation.

### 7.4. Uneven consumer updates

Track unmigrated consumers and instances, including infrequent jobs. Distinguish configuration updates from in-process reloads or verified successful use. Never inspect one replica and assume the entire cluster transitioned.

When overdue, escalate or apply pre-defined decisions on revocation, controlled disruption, or exceptions. Do not extend retention of old credentials autonomously without accountability and end dates.

### 7.5. Never roll back to a suspected-compromised password

Service recovery does not necessarily mean restoring the old password value. If rotation was triggered by suspected compromise, restoring the old value can restore unauthorized access.

Use appropriate recovery options, such as another new credential or a governed backup identity. Retaining secret history or backups requires access and retention controls, plus preventing legacy restores from re-issuing revoked credentials.

## 8. Old passwords, tokens, and sessions are distinct objects

Changing a password may block some new authentications with the old value. However, it does not guarantee every existing session, connection, token, or other account credential loses validity.

Policy must specify when to:

- Terminate related administrative or broker sessions.
- Revoke tokens, refresh tokens, or derived credentials if supported.
- Close or re-authenticate service connections by risk level.
- Handle independent keys or API keys tied to the identity.
- Verify effective access ceased after a credential exposure event.

For scheduled rotation, handling of long-lived connections may differ from compromise response. That difference must be decided in policies and procedures rather than chosen ad hoc by each job.

JIT/JEA reduces privilege duration and scope, yet does not replace underlying password management if the privileged identity still uses a static password. Conversely, frequently rotated passwords do not prove account privileges are least privilege.

## 9. Example policy specification

The YAML below is an **illustrative model**, not executable configuration for a specific product. Concrete schedules and limits must be defined in referenced catalogs.

```yaml
policy_id: PAM-PASSWORD-ROTATION
version: 5
state: active
owner_ref: team-credential-governance
scope:
  credential_type: password
  account_classes:
    - managed_shared_admin
    - managed_emergency_admin
    - static_privileged_service
classification_rules_ref: credential-risk-catalog-v3
schedule_rules_ref: privileged-password-schedules-v4
event_triggers:
  - suspected_disclosure
  - confirmed_disclosure
  - authorized_secret_export_followup
  - emergency_account_use
  - unmanaged_copy_detected
  - vault_target_mismatch
prerequisites:
  verified_account_and_target_required: true
  accountable_owner_required: true
  consumer_inventory_required: true
  supported_recovery_plan_required: true
execution:
  single_active_rotation_per_account: true
  protect_pending_secret: true
  publish_only_after_defined_verification: true
  retry_requires_state_awareness: true
  unknown_target_result: reconciliation_required
completion:
  target_change_verified: required
  active_vault_version_verified: required
  consumer_transition_verified: required
  old_password_retirement_verified: required
  session_and_token_disposition_recorded: required
  evidence_without_secret_values: required
exceptions:
  authorized_decision_required: true
  explicit_expiry_required: true
  compensating_controls_required: true
```

Catalog references must point to real, version-controlled content. If schedules, consumers, or recovery capability remain undefined, do not treat policy as fully implemented merely because a YAML record validates.

`old_password_retirement_verified` must be interpreted per target capability. Repeatedly testing the old value is unnecessary when other appropriate verification exists; checks must be authorized and avoid account lockouts.

## 10. Scenario: database account with three consumers

Identity `svc-orders-db` is used by the production API, a batch worker, and a month-end backup job. Its password is managed in the vault. Operations looked only at seven days of logs and initially missed the backup job.

### Pre-rotation design

Confirm all three consumers, how each loads credentials, run schedules, owners, and testing conditions. In particular, verifying the backup job must not be deferred until month-end to discover whether the new password works; arrange an authorized verification method beforehand.

If the target supports only one password, plan the transition gap between target and consumers. Never assume old and new passwords can coexist for the same account to phase rollout. If choosing two alternating identities, assess privileges and lifecycles of both.

### Failure occurs

The target accepts the change request, yet connectivity to the orchestrator drops before a response returns. The vault still publishes the old version.

Handling approach:

1. Record unknown state at the target and block concurrent rotation or unsafe issuance per design.
2. Use operation evidence and the protected pending value to verify state, within appropriate retry limits.
3. If confirmed that the new value took effect, publish the matching version and proceed with consumer updates.
4. If state cannot be determined or safely recovered, route to an authorized recovery flow.
5. Verify API, batch, and backup alike; record pending items rather than marking everything complete.
6. Handle old credentials, connections, and tokens per event type; store outcomes without secret values.

If this cycle started due to suspected compromise, lingering old privileges or sessions require incident response handling. Do not stop after getting the application working again and close the credential-exposure finding.

## 11. Exceptions and hard-to-rotate systems

A legacy system may lack automated password change support or have consumers unable to update safely yet. Policy needs an exception mechanism rather than an indefinite exemption list containing only system names.

An exception should include:

- Account, resource, unmet requirements, and technical cause.
- Risk, accountable party, and authorized risk acceptor.
- Compensating measures such as source connection limits, reducing secret retrievers, narrowing privileges, or heightened monitoring.
- Inspection cadence, expiration, and remediation plan.
- Behavior upon suspected compromise or exception expiration.

Compensating measures do not eliminate the risk of an aging password. When a system cannot rotate within target timeframes, reflect true status accurately to inform prioritization and controls.

Do not treat “used in production” as sufficient reason to defer indefinitely. Nor rotate a service account with unknown dependencies abruptly solely to hit schedule metrics. Decisions require rationale, accountability, and remediation milestones.

## 12. Evidence and governance metrics

### 12.1. Evidence linking steps

| Evidence group | Information |
| --- | --- |
| Basis | Policy ID/version, account class, schedule or trigger event |
| Subject/Object | Identity, management domain, target, credential reference, and owner |
| Orchestration | Operation ID, timestamp, execution identity, steps, and outcomes |
| Target | Change and effectiveness verification via authorized method |
| Vault | Pending/active version, publication timestamp, and reconciliation results |
| Consumer | List, update status, checks, and incomplete items |
| Revocation | Handling of old password, tokens, sessions, and related auth paths |
| Exception/failure | Reason, accountability, timeframe, and disposition decision |

Password values need not be logged to prove rotation occurred. Records can use credential IDs, versions, operation IDs, and verification results. Avoid storing even password hashes in routine reporting stores as a substitute for secret protection; passwords can be guessed and that data creates its own risk.

Protect logs against unauthorized modification or deletion, restrict viewers, and maintain consistent timestamps to correlate events. Separate vault update time, target change time, and consumer completion time when needed.

### 12.2. Metrics with clear definitions

```text
Verified on-time rate =
    in-scope credentials meeting defined schedule/event
    and completion criteria
    / total credentials in assessment scope
```

Report on-time, overdue, unverified, failing, and active-exception groups separately. Exceptions should not vanish from risk reports or be auto-counted as successful rotations.

For example, given ten in-scope credentials: seven meet criteria, one is overdue, one is reconciling, and one holds an active exception. Do not report `10/10` complete. Report `7/10` meeting rotation criteria while stating the disposition of the remaining three per reporting rules.

Additional metrics may include:

- Time from suspected compromise detection to achieving defined revocation objectives.
- Vault–target desync counts and reconciliation duration.
- Percentage of consumers verified updated.
- Jobs causing authentication errors, account lockouts, or outages.
- Exception age and credentials lacking complete owner/consumer inventories.

Job run counts or newly created vault versions are not completed rotations. Better rates achieved by dropping failing targets from inventory also do not prove lower risk.

## 13. Exercise and acceptance matrix

### Design exercise

Choose a service account using a static password on synthetic data. Assume it has three consumers loading credentials differently. Write the applicable policy, ownership source, schedule and event triggers, transition strategy, completion criteria, and timeout handling.

Then add a scenario where the password was exposed. Identify what must change compared to scheduled rotation, especially regarding old passwords, active sessions, and recovery options.

### Acceptance matrix on an authorized practice environment

Do not use real credentials in documents, test data, or illustrative outputs.

| Test case | Expected outcome |
| --- | --- |
| Job creates new vault version without changing target | Not marked rotation complete; password age not reset |
| Target changes successfully but response is lost | Enters reconciliation; no blind retry or false failure conclusion |
| Vault fails to publish after target changed | Clear error status retained; pending value protected; issuance/recovery handled |
| Two jobs target the same account concurrently | Orchestration prevents conflict and handles stale workers per design |
| One consumer or replica has not received new version | Not assumed all consumers transitioned |
| Infrequently running job has no logs in observation window | Still verified via inventory and owner |
| Target does not support two simultaneous passwords | Overlap strategy not applied as though supported |
| New password works while old tokens/sessions remain active | Evaluated and handled per policy; not assumed fully revoked |
| Suspected exposure occurs right after scheduled rotation | Event response triggered; does not wait for next cycle |
| Error recovery risks restoring suspected-exposed value | Authorized safe recovery decision used |
| Password violates target formatting constraints | Detected before publication; avoids uncontrolled desync |
| Exception expires or owner becomes invalid | Detected, routed for handling, and accurately reflected in reports |
| Log and evidence inspection | Required operation IDs/versions present; zero secret contents |
| Completion assessment | Reconciles target, vault, consumer, and revocation requirements, not just job status |

An effective password rotation policy defines when rotation is needed, how to rotate safely, and what evidence proves the new state is in effect. Maintaining dependencies, ownership, and failure handling ensures rotation reduces risk while supporting system operations.
