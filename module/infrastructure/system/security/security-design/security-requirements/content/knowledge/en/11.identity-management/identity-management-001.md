# User lifecycle — User lifecycle specification

## 1. User lifecycle is a security requirement

**User lifecycle** is the process of managing a user from the time a need arises to create an identity, be granted usage permissions, change roles or assignments, be suspended, or leave the system until the related data is processed according to the retention policy. The lifecycle is not merely creating and deleting a row in the `users` table.

In the **Identity management** chapter, the specifier's task is to turn events such as "an employee starts working", "transfers to another project", or "terminates collaboration" into concrete state transition conditions. Each state transition needs to specify who has authority, when it takes effect, which permissions are granted or lost, which credentials and sessions are affected, along with acceptance evidence.

An account with a strong login mechanism can still pose a risk if it retains permissions after the account owner changes positions or leaves the organization. Conversely, mistakenly disabling an account can disrupt work. Therefore, the user lifecycle must combine identity correctness, permission boundaries, timeliness, and operational recoverability.

The running example is a multi-tenant workspace portal for employees and partners. One person may participate in multiple tenants with different duties. Some users are managed from an HR system or IdP; others are invited by a tenant administrator.

## 2. Distinguishing people, accounts, memberships, and credentials

| Concept | Meaning | Lifecycle implication |
|---|---|---|
| Person or real-world subject | The individual whose relationship the organization is managing | Requires appropriate evidence to link with a digital identity |
| Identity | The record and identifier used to recognize a subject within a scope | Has a stable ID and a clear authoritative source |
| Application account | The entity with an access state in the product | Can be suspended even though the person still exists in the identity source |
| Membership | The relationship between an account and a tenant, project, or group | Ending one relationship does not necessarily close all other relationships |
| Assignment or entitlement | Roles, permissions, or scopes granted | Must change according to duties and have an accountable granting source |
| Credential and authenticator | Evidence or means used for authentication | Needs to be issued, protected, revoked, or re-registered based on events |
| Session and token | Access state issued after authentication | Does not automatically become invalid just by updating an account record |

For example, user Linh has memberships in tenant A and tenant B. When collaboration with A ends, the system must revoke permissions belonging to A. If the relationship in B is independent and still valid, do not close the global account by default. Conversely, when an account is suspected of compromise, a global suspension measure may need to block both.

> **UL-SCOPE-01:** Each lifecycle event must specify the scope of impact: global account, tenant membership, project relationship, or a specific permission set. A tenant administrator must not close a global account or alter memberships of another tenant solely from their own tenant administrator privilege.

The scope of each credential type must be defined. A user's API key for tenant A may need to be revoked upon leaving A; an independent service credential that the person previously managed needs to be handled under a separate handover and risk assessment process.

## 3. Authoritative sources and stable identity keys

### 3.1. Do not let every source write every attribute

A system may receive data from HR, an IdP, administrators, user self-service, and sync jobs. Authoritative sources must be defined per attribute and per state transition.

| Data or decision | Illustrative authoritative source | Required control |
|---|---|---|
| Employment relationship and end date | Integrated HR system | Source authentication, revision/version, and effective timestamp |
| Federated login identity | Approved IdP | Link using a stable identifier scoped to the issuer |
| Role within a tenant | Business owner or delegated administrator | Restrict grantable roles and check separation of duties |
| Display name and personal preferences | User within an allowed field set | Do not allow self-modifying state or permissions via the same API |
| Suspension due to security incident | Approved incident response role | Separate reason, scope, and unsuspension conditions |
| Account closure or deletion | Approved process per scope | Do not equate an outbound request with a completed result |

In the illustrative model, an HR "active" update does not automatically clear a security suspension. Those are two conditions with different sources and purposes. They must be separated in the state model instead of letting the last-write source win all decisions.

### 3.2. Identifiers must not depend on email

Internal account IDs must be stable and never reassigned to another person. Email addresses, usernames, and employee IDs may change or be reused by source systems; do not assume all such values are immutable keys.

For OIDC federated identities, the issuer and subject pair is the standard basis for identification within the issuer's scope. Other sources need an equivalent agreement on identifier stability and reuse behavior.

> **UL-ID-01:** Account creation, synchronization, or recovery must not automatically merge two people merely because their email addresses or display names match. Linking must rely on an approved source key or an appropriate proof-of-control workflow. A previously used internal account ID must not be reissued to someone else.

If an old email address is assigned to a new employee, the new employee must not receive the previous person's history, permissions, or files. When an identity conflict is detected, the system must transition to a controlled handling state instead of arbitrarily picking an account to update.

## 4. State model and transition conditions

An illustrative account model:

```mermaid
stateDiagram-v2
    [*] --> Pending: Creation request or invitation
    Pending --> Active: Sufficient evidence and activation conditions met
    Pending --> Cancelled: Cancelled or expired
    Active --> Suspended: Suspended with reason
    Suspended --> Active: Permitted to restore
    Active --> Disabled: Access ended
    Suspended --> Disabled: Relationship ended or incident handling
    Disabled --> Active: Reactivated through a new workflow
    Disabled --> Closed: Account closed per policy
    Closed --> DeletedOrAnonymized: Scoped data processing completed
```

State names may differ across products. What matters is defining the behavior, not just the list of values.

| State | Normal access | Primary conditions or responsibilities |
|---|---|---|
| `Pending` | Cannot use business functions yet | Awaiting verification, approval, or start date; activation token has narrow scope |
| `Active` | Only within valid permissions and memberships | Does not mean having all organization permissions |
| `Suspended` | Blocked according to suspension scope | Has reason, decision source, and reinstatement conditions |
| `Disabled` | Cannot create or use access in the terminated scope | Revoke related sessions, credentials, and permissions per contract |
| `Closed` | Account is closed, no normal login path | Pending or executing data processing per policy |
| `DeletedOrAnonymized` | No longer accessible via the processed record | Data impact must be explicitly described, not merely changing a state label |

Memberships and assignments have their own lifecycles. Do not force every group or project change into a global state change. When evaluating access, combine an active account, absence of applicable blocking holds, valid membership, and current permissions.

A record may have multiple blocking reasons simultaneously. Removing a security suspension reason must not automatically discard a still-valid collaboration termination decision. The design must manage these independent conditions.

## 5. From threat model to lifecycle requirements

| Risk ID | Threat scenario | Control objective |
|---|---|---|
| R-01 | Creating an account for the wrong person or linking via a recycled email | Source verification and stable identifier |
| R-02 | Account activated before start date or without approval | Explicit activation conditions enforced server-side |
| R-03 | User changing roles accumulates old permissions | Recompute permissions from current duties, terminate ungrounded permissions |
| R-04 | Departed user continues using old sessions or keys | Consistent revocation across all access paths in scope |
| R-05 | Stale event reactivates a disabled account | Versioning, ordering, and desired-state checks |
| R-06 | Tenant administrator modifies accounts outside their authority | Functional constraints and administrative scope |
| R-07 | Reactivation revives old credentials and permissions | Controlled re-issuance workflow, no blind restoration |
| R-08 | Departed account leaves orphaned jobs, files, and integrations | Inventory, handover, and termination of dependencies |
| R-09 | Incomplete deletion or excessive retention of identity data | Processing policy by data type and completion evidence |
| R-10 | Restoring an old backup reopens revoked access | Reconcile security state before opening the system |

Lifecycle requirements must tie risks to enforcement points, owners, and measurements. Terms like "revoke immediately" or "delete soon" must be replaced with concrete start markers, end markers, and measurement scopes.

## 6. Joiner — Onboarding and activating users

### 6.1. Pre-provisioning an account does not mean pre-granting access

The system may create a record before the start date to prepare devices, memberships, or invitations. During that time, the `Pending` state must not allow business usage if conditions are not yet satisfied.

> **UL-JOIN-01:** An account may only be activated when the creation source is valid, required evidence is complete, mandatory approvals are still valid, and server time is no earlier than the permitted start time. Initial permissions must belong to the minimal catalog of the approved duty.

Do not allow users to self-populate admin roles, active state, or arbitrary tenants via a registration form. Default permission bundles also need an owner and periodic review; "default" does not mean lacking business justification.

### 6.2. Invitations and verification

An invitation must bind to a tenant, an approved role or permission bundle, the intended recipient, and an expiration time. Tokens must be unpredictable, narrowly scoped, single-use, and protected from logs or unintended forwarding.

In the example, an invitation expires 24 hours from server issuance. The recipient must sign in or verify an appropriate channel, and the system must verify that the receiving identity matches the invitation's conditions before creating a membership. Expired or revoked tokens must not grant permissions.

Control of an email address proves control of that channel in the verification context; it does not by itself prove employment, job title, or administrative authority. If the business process requires other evidence, additional conditions must be enforced.

> **UL-INV-01:** Consuming an invitation and granting membership must be consistent; two concurrent requests must not produce two grant outcomes violating the contract. Opening a link to view instructions must not automatically complete a grant action outside the designed confirmation flow.

### 6.3. Provisioning to target systems

Creating an account may entail creating directory entries, assigning licenses, or registering in other applications. Per-target status is needed: pending, succeeded, failed, and requires intervention.

Do not report overall completion when only an event has been enqueued. If only part has completed, the system must know which parts are active and which permissions are not yet opened. Retries must not create duplicate accounts or grant extra permissions on each run.

## 7. Mover — Changing duties and access scope

### 7.1. Replace permissions, do not merely add permissions

When a user changes groups, tenants, or functions, the desired permission set must be determined from current relationships. A permission may remain valid because another independent granting source exists; or it may need to terminate immediately when the old duty ends.

For example, Linh transfers from project Red to project Blue in tenant A. Project Red permissions must end at the transfer time, while project Blue permissions are granted after corresponding approval conditions. Unrelated permissions in tenant B are kept only if they still have an independent basis.

> **UL-MOVE-01:** Every duty change must recompute assignments within scope from still-valid granting sources. The system must record permissions kept, added, and terminated along with reasons. Do not blindly append the new permission bundle onto all old permissions.

### 7.2. Do not create unintended permission overlap windows

If two duties cannot coexist due to separation of duties, the transfer workflow must prevent a period where the user holds both. In the sample profile, the system terminates conflicting permissions before opening new ones; any waiting period is explicitly surfaced for operations to handle.

If target systems do not update atomically, appropriate ordering, blocking points, and compensation mechanisms must be designed. "Emitting two events" does not prove there is no overlap window. Transition exceptions require separate expiration, scope, approval, and monitoring.

### 7.3. Changing sensitive attributes

Changing primary email, recovery channels, IdP links, or source identifiers requires separate authentication and controls. Do not allow an API that edits a display name to simultaneously write fields affecting identity and permissions.

Change notifications must be sent to appropriate channels per policy, not solely to the newly entered address. Affected sessions, recovery tokens, or credentials must be handled according to the change type and threat model.

## 8. Leaver — Terminating access

### 8.1. Defining the effective timestamp and revocation scope

A termination event may take effect immediately or at a scheduled time. Distinguish when the source records it, when the application receives it, when local state commits, and when each target system actually denies access.

| ID | Illustrative requirement | How to measure |
|---|---|---|
| UL-LEAVE-01 | After a local suspension or disable decision commits at T0, every new request starting at or after T0 plus 60 seconds must be denied within the blocked scope | Test all regions, APIs, sessions, and credentials in scope |
| UL-LEAVE-02 | For an immediate termination event at an authoritative source, access in scope must stop within at most 5 minutes from when the source records the event | Measure the full path from source, connector, processing, to enforcement points |
| UL-LEAVE-03 | For a validly received and scheduled end date, access must stop no later than 60 seconds after the effective time | Test boundary times and when scheduled jobs are delayed |

The 60-second and 5-minute values are illustrative decisions. To achieve 5 minutes, detection, transport, and enforcement budgets must sum within that limit. Up to 4 minutes for detection and up to 1 minute for enforcement is one evaluable allocation; polling every 5 minutes plus processing time does not satisfy it on its own.

If the source system cannot provide signals fast enough, either change the architecture or document the requirement adjustment and risk decision. Do not commit to a timeframe the application cannot observe or enforce.

For scheduled timestamps, do not rely solely on an infrequent job to flip a status label. Access decision points must respect `active_until` or an equivalent condition. Timezone rules, server time, and clock skew must be managed so access is not left open beyond the deadline.

### 8.2. What must be affected

When terminating access, inventory:

- Ability to create new sessions, including logins via an IdP that still returns valid assertions.
- Web sessions, mobile sessions, refresh tokens, and access tokens managed by the application.
- API keys and personal credentials belonging to the terminated relationship.
- Activation, password reset, and recovery tokens that could recreate out-of-scope access.
- Memberships, roles, groups, and active sharing permissions or download links.
- Queued background jobs, data export schedules, and result download permissions.
- Accounts or permissions in target systems covered by the management contract.

Changing a status in the `users` table does not automatically invalidate self-contained tokens. If an API only checks signature and expiration, old tokens may still work. Status checks, security versions, or equivalent mechanisms are needed to meet the chosen limit.

A successful login at the IdP must not automatically reactivate a blocked local account. First-login account creation flows must also recognize disabled links rather than creating an alternate account to bypass a termination decision.

### 8.3. Data handover and operational accountability

Records, documents, approval tasks, and integrations may need a new owner. Handover must not rewrite authorship history or make the recipient inherit the departing user's personal credentials.

If the person managed a service account, transfer responsibility, review secret access permissions, and decide whether to rotate secrets based on risk. Do not delete a business-critical service identity merely because the custodian left, nor leave that identity ownerless.

In-flight tasks need explicit semantics: they may be cancelled, stopped at the next checkpoint, or transferred to an approved independent service permission. Do not continue automatically under lost personal permissions. Data validly downloaded outside the system earlier cannot be clawed back solely by disabling the account.

## 9. Suspension, reactivation, and returners

### 9.1. Suspension requires a reason and termination conditions

An account may be suspended due to suspected compromise, administrative request, insufficient evidence, or a business condition. Each reason needs a scope, a decision source, and who is permitted to lift it.

Do not treat every infrequently logged-in account as a leaver. A seasonal partner or on-call backup user may have low usage while still holding active duties. Inactivity signals should trigger a policy-based review rather than automatically inferring an HR termination event.

### 9.2. Reactivation is a new decision

> **UL-REACT-01:** Reactivation must verify current relationship grounds, authority to perform the action, any remaining blocking reasons, and the desired permission set. Do not automatically restore revoked credentials, old sessions, or all historical assignments.

If suspended due to an incident, credential reset or authenticator re-registration may be required after appropriate verification. Reopening state does not make exposed keys safe. If the relationship had ended, a new permission-granting process based on current duties is required.

A returning user may be linked to an old account if stable grounds exist and policy permits, or given a new account. The decision must be explicit and never based solely on a matching email. Whichever approach is chosen, permissions from old duties must not automatically return.

If the record has already undergone data processing to the extent that the old link can no longer be verified, do not guess to merge them. An onboarding workflow matching available evidence is required.

## 10. Events, synchronization, and consistency

### 10.1. Event data contract

A lifecycle event needs sufficient context to process the right subject, right scope, and right order. Conceptual example:

```text
UserLifecycleEvent
  event_id                 idempotency / deduplication identifier
  source_id                authenticated emitting source
  source_subject_id        subject key within source scope
  entity_scope             ACCOUNT / TENANT_MEMBERSHIP / PROJECT_ASSIGNMENT
  target_scope_id          target scope if applicable
  source_revision          revision of the entity at the source
  event_type               permitted change type
  effective_at             effective start timestamp
  emitted_at               timestamp emitted by source
  received_at              timestamp received by system
  reason_code              categorized reason, minimizing personal data
  correlation_id           cross-component tracing identifier
```

This is a responsibility-illustrating structure, not a mandatory schema for every system. `received_at` does not replace `effective_at`; late receipt must not push back an authoritative termination time.

### 10.2. Deduplication and out-of-order events

> **UL-SYNC-01:** Reprocessing the same event must not create extra accounts, grant extra permissions, or extend validity periods. Stale events from the same source and scope must not overwrite newer state per agreed versioning rules.

Do not rely solely on message timestamps for ordering if source clocks are untrusted or can collide. Monotonically increasing revisions or another source-supported ordering mechanism may be used. HR revisions and security hold revisions are two different scopes; do not take the larger number between them to decide which side wins.

A future-dated effective event must be properly cancelled or superseded when the source sends a newer correction. Otherwise, an old scheduled termination might run after a contract was validly renewed. Schedule execution must verify the current desired version.

### 10.3. Separating desired state from applied results

```text
Accepted event
  -> Validate source, scope, revision, and state transition
  -> Commit desired state, security version, and sync intent
  -> Connector applies at each target system
  -> Record results, controlled retries, and reconcile
  -> Confirm completion only against committed scope criteria
```

Transactions with an outbox pattern can prevent local state from changing while losing outbound events. Consumers must be idempotent and check current state before applying. Do not let an old queued account-creation command re-enable a user who was just disabled.

For a leaver event, local access gates must block based on authoritative state within the design budget; do not wait for all data cleanup operations to finish. Provisioning results to target systems must still be tracked until the committed scope criteria are met.

### 10.4. Reconciliation and partial failures

Periodic reconciliation must detect orphaned accounts, excess memberships, drifted state, and assignments without a granting source. Retries must have load limits, alerting, and intervention paths; do not hide failures behind a "sent" status.

When an identity source is unavailable, the system needs staleness thresholds for data, behavior for new logins, sensitive permissions, and new grant requests. Do not auto-grant permissions from missing data or drop holds because the source is unreachable. If an emergency operating mechanism exists, it must have separate scope and auditing.

## 11. Account closure and data handling

Disabling access, closing an account, and deleting data are three different things. Business data may belong to a tenant; some audit events may need retention per policy; credentials and recovery tokens typically should not continue existing once their purpose ends.

| Data type | Decision to specify |
|---|---|
| Credentials, authenticators, and recovery tokens | When to revoke, what material to delete, and how to prevent reuse |
| Personal profile and contact channels | Fields to retain, delete, or transform; start point for retention period |
| Business documents and data | Tenant ownership, handover recipients, and access after user departure |
| Audit and decision history | Minimum content, read permissions, retention period, and how to preserve accountability |
| External identity links | How to prevent mistaken reassignment or unauthorized account recreation |
| Backups, indexes, and target systems | Copy processing timeframes and behavior upon restore |

> **UL-DATA-01:** Account closure or deletion results must be reported according to actual scope. Do not mark "fully deleted" if data remains in target systems or is pending policy processing. Each data type must have a corresponding owner, retention period, and processing evidence.

Keeping a pseudonymized ID does not automatically make data anonymous if it can still be linked back to an individual. If retaining a minimal record to prevent identifier reuse or support audits, describe that data, its purpose, and access permissions instead of broadly calling it deleted.

Retention and deletion requirements must be grounded in the organization's data policies and applicable obligations. Do not pick one arbitrary timeframe for all data types simply because they belong to the same user.

## 12. Logging, metrics, and safe recovery

### 12.1. Required evidence

A state transition must trace the initiating person or source, impacted scope, before and after states, reason code, approval source, revision, effective timestamp, and results at target systems. Grant, revocation, and reactivation events need cross-component correlation IDs.

Do not log passwords, tokens, MFA seeds, or detailed HR content. Reason codes and audit read access must be restricted so investigations do not become a leak path for personal data.

| Illustrative target | How to measure |
|---|---|
| 100% of sensitive assignments have a granting source and owner | Reconcile active assignment catalog against authoritative sources |
| Local revocation within at most 60 seconds | From commit to denial at each enforcement point |
| Termination events from source take effect within at most 5 minutes | From source recording time until access is blocked, not just until message receipt |
| Zero duplicate accounts from retries | Replay the same event and verify accounts, memberships, and permissions |
| Every deprovisioning failure has status and handling ownership | Reconcile failed jobs, alerts, and remediation outcomes |

Percentage metrics must have a clear denominator. If legacy APIs, target systems, or personal credentials have not been inventoried, revocation completion reports may miss still-active access paths.

### 12.2. Recovery must not revive old access

> **UL-REC-01:** Before opening service after data restoration, the system must reconcile blocked accounts, terminated memberships, revoked permissions, and security versions generated after the backup timestamp. When current state cannot be determined, access must not be automatically restored from old records.

Depending on the architecture, replaying authoritative history, resynchronizing desired state, or invalidating old sessions and tokens may be required. Queued messages and activation schedules must also be rechecked so permissions are not granted outside current state.

## 13. Traceability matrix and acceptance criteria

| Risk | Requirement or control group | Enforcement component | Acceptance evidence |
|---|---|---|---|
| R-01: identity confusion | UL-ID-01 | Identity store and connector | Reused email does not merge into prior person; conflicts handled safely |
| R-02: premature activation | UL-JOIN-01, UL-INV-01 | Onboarding API, invitations, and access checkpoints | Before start date or without sufficient evidence, no business access |
| R-03: privilege creep | UL-MOVE-01 | Entitlement service and provisioning | Duty change terminates ungrounded old permissions, keeps valid independent ones |
| R-04: residual access | UL-LEAVE-01 through UL-LEAVE-03 | Session store, APIs, workers, and targets | Old tokens, sessions, and keys blocked within committed timeframes |
| R-05: stale events | UL-SYNC-01 | Consumer and desired-state store | Stale updates do not reopen account; retries do not duplicate grants |
| R-06: wrong admin scope | UL-SCOPE-01 | Admin API and service layer | Admin A cannot edit membership B or close global account |
| R-07: overly broad reactivation | UL-REACT-01 | Recovery and grant workflows | Revoked sessions, credentials, and old roles do not automatically revive |
| R-08: orphaned resources | Inventory and handover | Task, data, and integration managers | Tasks have a new accountable owner or are terminated per policy |
| R-09: incomplete data handling | UL-DATA-01 | Data stores and target systems | Reports mark complete only upon reaching declared processing scope |
| R-10: restoring old state | UL-REC-01 | Recovery procedure | Terminated accounts and memberships remain blocked after restore |

### Behavioral test scenarios

```gherkin
Scenario: Account is prepared but not activated early
  Given an account has active_from equal to T and is still in Pending state
  And other conditions have been met
  When the user requests business access before T
  Then the system denies access
  And having an existing account record does not bypass the time condition

Scenario: Changing duties does not accumulate permissions
  Given Linh has project Red permissions from an old duty
  And the new duty only grants project Blue permissions
  When the duty change takes effect
  Then project Red permissions without a valid source are terminated
  And project Blue permissions are opened only after corresponding approval conditions

Scenario: Leaving one tenant does not close another independent relationship
  Given Linh has valid memberships in tenants A and B
  When an event terminates only the membership in A
  Then requests belonging to A are blocked per contract
  And membership in B is not closed by an out-of-scope event

Scenario: Old sessions and keys do not bypass termination decision
  Given an account has active sessions and API keys within scope
  When a local disable decision commits at T0
  Then new requests starting at or after T0 plus 60 seconds are denied
  And a successful federated login does not automatically reopen the account

Scenario: Stale event does not reactivate a departed user
  Given revision 12 terminated a membership
  When the consumer receives revision 11 requesting active for the same source and scope
  Then the membership remains terminated
  And no assignments or sessions are recreated for that relationship

Scenario: HR does not automatically clear a security suspension
  Given an account has an active security suspension
  When the HR source updates employment status as still active
  Then the suspension remains in place
  And access opens only when all corresponding blocking conditions are resolved

Scenario: Reactivation does not restore old credentials
  Given an account was disabled and old credentials were revoked
  When the reactivation workflow is approved
  Then only current permissions are granted per policy
  And old credentials and old sessions remain unusable

Scenario: Reused email does not transfer permissions to a new person
  Given an old account has email E and source identifier S1
  When the source creates a new person S2 with the same email E
  Then S2 is not automatically merged into S1's account
  And the new person does not inherit permissions or history of the previous person
```

Additional testing is needed at termination time boundaries, duplicate events, concurrent requests, schedule-modification events, and partial target failures. Revocation cases must test both caches holding stale data and existing active sessions. Use a controllable clock in test environments to verify exact effective timestamps.

## 14. Common specification mistakes

| Phrasing or decision | Problem | How to clarify |
|---|---|---|
| "Creating a user lets them log in" | Bypasses verification, approval, and start date | Separate preparation record from activation conditions |
| "Same email means same person" | Emails can change or be recycled | Stable identity keys and linking workflow |
| "Changing groups adds the new role" | Old permissions accumulate over time | Recompute permissions from still-valid sources |
| "Disabled in the table means revoked" | Sessions, tokens, and targets may still be active | Define timing contracts and check all enforcement points |
| "Source sends active so reopen" | May bypass security holds or newer events | Separate authoritative sources, revisions, and blocking reasons |
| "Leaving a tenant deletes the global account" | May affect other independent relationships | Define event scope and administrative authority |
| "Reactivation restores all roles" | New duties may differ from old duties | Re-grant per current grounds, keep revoked credentials invalid |
| "Sent deprovision means complete" | Target systems may not have applied it or may be failing | Track actual results and reconcile |
| "Deleting a user deletes all data" | Files, audits, backups, and tenant data have different lifecycles | Processing policy by data type and declared scope |

## 15. Outputs required before implementation

A user lifecycle specification must include the account, membership, and assignment model; authoritative sources; states and transition conditions; plus joiner, mover, leaver, suspension, and reactivation workflows. Each state transition must specify its impact on permissions, credentials, sessions, data, and target systems.

The development team needs event contracts, deduplication and out-of-order rules, consistency mechanisms, and error behavior. The testing team needs a matrix of allowed cases, denied cases, and measurements from source event to actual access. Operations needs to know what has completed, what is failing, and how to recover without reopening old permissions.

The expected outcome is that every lifecycle change answers: who has authority to request it, which identity and scope are impacted, when it takes effect, which access paths must be closed or opened, and what evidence confirms the system has executed it completely.
