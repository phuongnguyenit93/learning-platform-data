# Directory synchronization

## 1. What problem does directory synchronization solve?

Directory synchronization is the process of transferring and reconciling identity data across identity stores, HR management systems, group management services, and target applications. Data may include accounts, profile attributes, employment statuses, group memberships, and organizational scopes.

For example, the HR system records an employee transferring from support to accounting. The central directory must receive the change, while the support application must remove obsolete permissions. If sync updates only the department name while skipping old access groups, the profile displays right while effective permissions remain wrong.

In security requirements design, the goal is not merely making two database tables look identical. It requires ensuring **right identity, right authoritative source, right attributes, right scope, and right deadlines**, while detecting unapplied or misapplied changes.

Directory synchronization relates to—but is not synonymous with—the following activities:

| Activity | Primary question | Relationship to directory sync |
|---|---|---|
| Authentication | Who is requesting access and how do they prove identity? | May use directory data, yet syncing accounts does not authenticate users |
| Federated login | Does the application accept authentication outcomes from another source? | Federated login does not guarantee group data or account lifecycles are synced |
| Provisioning | How are accounts and access relationships created, updated, or disabled? | A set of tasks often executed during synchronization |
| Authorization | What may an identity do in the current context? | Synced data is an input; decisions depend on policy and enforcement points |
| Reconciliation | Does target state match permitted state? | Detects drift from lost events, application failures, or direct target edits |

A system with centralized login can still harbor local accounts, old sessions, or unrevoked access groups. Specifications must identify each synced layer and each layer's separate controls.

## 2. Identifying authoritative sources

### 2.1. Decision authority per data type

A directory is not necessarily the source of truth for every attribute. HR may dictate contract status; the corporate directory dictates usernames; access governance dictates special privileges; apps own user display preferences.

| Data | Authoritative source in example | Security rule to clarify |
|---|---|---|
| Employee ID and employment status | HR system | Target apps must not auto-flip a departed employee back to active |
| Display name and work contact info | Corporate directory | Sync only permitted fields, handling invalid values cleanly |
| Organizational groups | Directory or HR per design | Never automatically treat every org group as an app permission |
| Privileged admin groups | Approved access governance system | Changes must satisfy grant conditions and separation of duties |
| UI preferences | Target application | Connectors never overwrite outside delegated scope |
| Source-identity-to-target-account link | Controlled identity-linking service | Changing links requires grounds and trails, never relying solely on email |

Specifications must define authority per attribute, group relationship, and operation rather than merely writing "two-way sync." One source may update names without being allowed to reactivate accounts or add members to admin groups.

### 2.2. One-way and two-way synchronization

One-way sync has a clear decision direction: source A pushes managed state to B. Direct edits at B must be preserved, rejected, or reconciled back per field-level policy.

Two-way sync requires conflict-resolution and anti-loop rules. If A sets account state to disabled while B sets it active, a "last write wins" rule can restore unauthorized access. Server clocks can also drift, so timestamps are insufficient alone to pick the right source.

For security-sensitive data, define clear authoritative sources or an approval workflow for conflicts. Every change needs origin identification and corresponding versions so A does not consume back the exact change it pushed to B and trigger update loops.

## 3. Identifiers and identity mapping

### 3.1. Never use display names as linking keys

Full names, usernames, and emails can change or be reused. If a connector looks up accounts by email and overwrites, a new employee may link to a former employee's account and inherit leftover permissions.

Linking keys should rely on stable source object IDs paired with source namespace and tenant when needed. Target account IDs must be stored alongside links so future updates hit the exact right target.

```text
Source identity key:
    sourceSystemId + sourceTenantId + sourceObjectId

Managed link:
    source identity key -> targetSystemId + targetTenantId + targetObjectId
```

Never assume `sourceObjectId` is unique across all directories or tenants. When a source cannot guarantee IDs are never reused, add lifecycle-disambiguating metadata or verification workflows before restoring old links.

Email normalization, case sensitivity, or special characters must match the actual contract of source and target systems. Normalization must never silently merge two distinct identities. Multi-match cases must route to manual/conflict handling rather than picking the first match.

### 3.2. Linking pre-existing accounts

Target applications may hold accounts before sync rolls out. Specs must state conditions for linking to source identities, who confirms, and how business history is preserved.

Without strong linking grounds, connectors must not hijack pre-existing accounts merely for matching names or contact addresses. Admin accounts, shared accounts, and service accounts require separate workflows rather than auto-mapping into standard employee accounts.

## 4. Lifecycle specification and permission mapping

Business statuses like pre-hire, active, on leave, terminated, and rehired need exact mappings to technical states at each target. "Missing from query results" is a data observation, not conclusive proof an employee departed.

| Source event | Target behavior to specify | What to verify |
|---|---|---|
| Eligible new employee | Create or link account, grant exact baseline permissions | No duplicate creation and no permissions before effective date |
| Department transfer | Recompute managed group memberships | Remove old permissions when policy requires, not just add new groups |
| Account suspension | Disable access capability per policy | Existing accounts, sessions, and credentials handled per requirements |
| Offboarding / termination | Prioritize access revocation, then lifecycle data processing | Never wait for regular sync cycles if urgent deadlines apply |
| Group change | Apply exact membership changes and assess permission impact | Do not feed out-of-scope groups into app permissions |
| Rehire | Verify lifecycle and approve current permissions | Never auto-restore all permissions from prior employment |
| Source object deletion | Process per disable, tombstone, and final deletion policy | No mistaken deletion from partial source results or lost read rights |

Group-to-role mappings must be explicitly allowlisted. Arbitrary group name strings must never pass straight through as valid target roles. Someone permitted to create directory groups must not thereby create `application-admin` and inherit application admin privileges.

Nested group relationships also need explicit rules: whether indirect members expand, depth limits, cycle detection, and handling when lacking read rights on intermediate groups. Inability to compute full membership must record an undetermined state, never an empty group.

## 5. Full synchronization vs. delta synchronization

### 5.1. Full synchronization

Full sync reads all managed objects in scope to construct desired state and compare against targets. It helps during initialization, periodic reconciliation, or recovering after losing change cursors.

Specs must clarify pagination, filtering, result consistency, and criteria confirming a complete read pass. A connector reading page one then failing on page two must never treat that as the complete list.

Inferring deletions from absent objects is permissible only with sufficient proof of completeness, scope, and read consistency, or upon verifying absence via fitting mechanisms. For sources mutating during pagination, rely on consistent-read capabilities or supplemental reconciliation; never assume pages read at different times form one consistent snapshot.

Collection, diff evaluation, and application can be split to catch anomalies before mutating state. Storing intermediate snapshots does not guarantee correctness; still check completion criteria and source revisions.

### 5.2. Delta synchronization

Delta sync processes events or reads changes since a saved cursor. This cuts latency while needing tolerance for duplicate events, out-of-order arrivals, disconnects, and expired cursors.

Critical requirements include:

- Every change binds to exact object, source, and source-guaranteed version or sequence info.
- Re-receiving the same change must not spawn extra accounts or restore revoked permissions.
- Stale changes must not overwrite newer state if the source provides comparison grounds.
- Cursors advance only after data is applied or durably persisted for guaranteed continued handling.
- With durable queues, track received position separately from applied position; pending errors still count as unconverged.
- When cursors expire or completeness is unprovable, fall back to recovery and reconciliation workflows.

Never arbitrarily compare versions across two independent sources. If a source gives opaque unordered version tokens, do not treat lexicographically larger tokens as newer changes. Conditional writes against target versions or re-reading current authoritative state may be needed.

Source events, when available, do not eliminate reconciliation. Receiving an event proves only notification intake, not that target accounts and permissions reached desired state.

## 6. Error handling, stale state, and recovery

### 6.1. Retrying without duplicating effects

Suppose account creation succeeds at the target yet the connector times out before receiving the response. Retrying with a fresh create call may spawn duplicate accounts. Connectors need idempotency keys, unique constraints, or reliable link lookups to ascertain results before repeating operations.

For group updates, operations target exact membership relationships and matching versions. When multiple parties manage a group, connectors must never overwrite the whole membership list with only their own managed subset.

Errors unresolvable automatically go to an error-handling queue with reason, priority, and accountable owner. Dumping errors into a queue and ignoring them indefinitely fails sync requirements.

### 6.2. Blocking stale events from reactivating accounts

A dangerous scenario occurs when an offboarding event takes effect yet the connector later receives a stale active profile update. Blind overwrites reactivate the account.

Designs must ensure stale updates cannot reverse newer disable decisions. Use source versions, state transition rules, and conditional update checks. For sources lacking reliable ordering, re-read authoritative state before sensitive operations like activation or privilege grants.

Post-deletion, retain a tombstone: a minimal record marking an object or link as lifecycle-ended. Tombstones block stale events from recreating accounts. Retention duration must align with event replay windows, sync lag potential, and data policies. If disconnect duration exceeds tombstone retention assumptions, recovery must reconcile current state before replaying old data.

### 6.3. Detecting anomalous bulk changes

A filter bug or connector losing read access can shrink a source list from thousands of accounts to a handful. Auto-deleting every absent object turns a read error into a widespread outage.

Set alert thresholds and hold inferred changes from insufficiently trusted datasets. Thresholds are investigation signals; they neither prove changes right nor wrong. Verified offboarding events via urgent channels must still meet their separate deadlines, avoiding bulk-delete safeguards accidentally keeping departed users' permissions open.

When sources or targets go unreachable, specs must define handling for existing permissions, new grants, and urgent revocations. No single option fits all systems: continuing grants from stale data risks wrong access, while disabling everything on disconnect risks severe outages.

## 7. Access revocation and cross-system consistency

Never assume one atomic transaction spans HR, directory, identity service, and every target application. One app may disable an account while another is still retrying.

```mermaid
flowchart TD
    A[Change at authoritative source] --> B[Ingest and durably persist change]
    B --> C[Validate identity, scope, and version]
    C --> D[Apply account state and managed relationships]
    D --> E[Reconcile each target system]
    E --> F{Desired state reached?}
    F -->|Yes| G[Record evidence and applied markers]
    F -->|Not yet| H[Retry, alert, or emergency handle]
    H --> D
```

For offboarding events, "disabled in directory" does not mean "all access blocked." Login sessions, self-contained tokens, API keys, local app credentials, or authorization caches may persist.

Requirements must clarify revocation endpoints: accounts cannot make new logins, active sessions stop performing sensitive actions, managed keys revoke, or all of these within defined scopes. If old tokens stay accepted until expiry, reflect that bound in revocation deadlines or solve via fitting status-checking mechanisms.

Never re-grant permissions at targets that revoked cleanly just to make them match failing targets. Once source state confirms disablement, recovery continues pushing lagging targets into permitted state while explicitly recording delays.

## 8. Protecting the synchronization channel itself

Connectors typically hold permissions to read bulk identity data and mutate target accounts. Thus they are high-security-impact components, not mere background data pipes.

Requirements must cover:

- Source and target authentication, in-transit data protection, and certificate or connection identity validation per chosen mechanism.
- Least privilege for connectors: read only needed attributes, modify only objects, groups, and fields within delegated scope.
- Store connection secrets appropriately with rotation and leak handling; never log tokens or passwords.
- Validate schemas, sizes, values, and tenant scopes of incoming data before applying.
- Protect event-ingestion channels from spoofing and replay per source capabilities.
- Control edits to mapping configs and privileged group lists with actor trails and projected impact.
- Ensure one tenant's error never reads or modifies another tenant's objects.

Do not sync passwords or authentication secrets automatically just because profile sync exists. If separate credential sync requirements exist, define specialized protection mechanisms and bounds; never export raw passwords or source secrets as regular profile attributes.

Attributes received from sources are also not automatically trustworthy for every purpose. A self-editable user field, such as job-title description, must never trigger admin privileges merely because it appears in the directory.

## 9. Translating into measurable requirements

Timeframes and thresholds below are examples for a hypothetical system. In practice, replace them with values finalized against risk, source/target capabilities, and operational requirements.

| ID | Sample requirement | Expected evidence or verification scenario |
|---|---|---|
| DS-01 | Every synced object must link via tenant-scoped source and target ID pairs; never auto-link solely by email. | Two different identities using the same email at different times never share accounts or permissions. |
| DS-02 | Connectors update only registered attributes and groups; out-of-scope requests are denied and logged. | Attempt updating unmanaged fields and admin groups outside allowlist. |
| DS-03 | New accounts remain unpermitted to access until mandatory creation controls and baseline grants complete. | Account creation succeeds while mandatory constraint step fails. |
| DS-04 | Under normal operations, 99% of valid profile changes converge at designated targets within 10 minutes from source effective time. | Cross-check source timestamps and target state evidence across changes in a defined window. |
| DS-05 | Confirmed offboarding events produce access denial at enforcement points in scope within at most 5 minutes; unconfirmed outcomes alert and trigger emergency workflows. | Check new logins, old sessions, and each target system post-event; measure beyond receipt time. |
| DS-06 | Full scans missing pages, losing read rights, or failing consistency conditions must not infer deletion of absent objects. | Inject mid-pagination errors and verify zero bulk deletions from incomplete data. |
| DS-07 | Reprocessing the same change creates no extra accounts or memberships; stale changes never reactivate newer disabled states. | Replay duplicates and invert order between profile updates and offboarding events. |
| DS-08 | Applied cursors advance only after processing state and results persist durably; unapplied changes keep deterministic recovery paths. | Stop connector after target apply yet before cursor save, then restart. |
| DS-09 | Full-scope reconciliation runs at least every 24 hours and alerts on unresolved permission drift past defined SLAs. | Directly edit a group membership at target and observe detection, triage, and remediation. |
| DS-10 | If objects inferred for deletion exceed 10% of managed set in one pass, hold those inferences for verification; this rule must never block confirmed urgent revocation flows. | Simulate a filter bug while simultaneously submitting a valid offboarding event. |
| DS-11 | Every permission change traces from source, mapping config version, identity, target op, to reconciliation outcome. | Follow a group change end-to-end without logging authentication secrets. |

DS-04 measures across a change distribution, whereas DS-05 caps latency for a specific security event. Specify handling for SLA breaches; meeting aggregate metrics does not excuse a delayed emergency revocation.

Source timestamps reflect event effective time, not connector read time. Where source markers cannot be reliably observed, state measurement limits rather than substituting receipt time and claiming end-to-end latency. Clock-dependent metrics assume explicit time synchronization and skew handling.

## 10. Example: department transfer in a multi-tenant platform

Employee Lan holds source identity `hr-a/employee-246` and target account `support-app/tenant-a/user-915`. Lan transfers from tenant A's support team to internal accounting. HR is authoritative for department and employment status; special privilege groups are managed separately by access governance.

A fitting workflow includes:

1. Receive department change, verify source, and link exact `employee-246`; never search solely by Lan's email.
2. Recompute managed groups from approved mapping rules. Moving to accounting does not auto-grant payment approval roles if those require separate approvals.
3. Remove connector-managed support group memberships and apply new baseline groups once grant conditions hold.
4. Reconcile the support app to verify tenant A access was handled per requirements, including active sessions or caches within defined scope.
5. Record data versions, mapping configs, per-target results, and pending errors; confirm convergence only with evidence.

If the accounting app is failing, hold the new permission grant incomplete. Never restore old support groups just because new provisioning failed, unless an authoritative business and security decision approves it.

An illustrative config illustrating scope, not a mandatory product schema:

```yaml
sourceSystem: hr-a
targetSystem: support-app
targetTenant: tenant-a
direction: SOURCE_TO_TARGET
identityKey:
  fields:
    - sourceSystemId
    - sourceTenantId
    - sourceObjectId
managedAttributes:
  - displayName
  - employmentStatus
  - departmentCode
managedGroups:
  - support-basic
  - support-tenant-a
privilegedRolePolicy: SEPARATE_APPROVAL_REQUIRED
missingObjectPolicy: VERIFY_BEFORE_LIFECYCLE_ACTION
partialScanPolicy: DO_NOT_INFER_DELETION
```

Declaring `managedGroups` must not mean the connector can strip unrelated members from those groups. Contracts must also delineate which memberships the connector owns versus those managed by other sources.

## 11. Scenarios to include in acceptance

Scenarios below serve future verification design, not executed test results.

**Email change:** Identity keeps same source ID while changing email. System updates the right linked account without creating duplicates or losing permission history.

**Email reuse:** New employee receives an email once used by a former employee. With a different source ID, system never attaches to the old link or restores past groups.

**Same local ID across two tenants:** Two sources both have `objectId=123`. Changes in one tenant must never mutate accounts in the other.

**Timeout after successful creation:** Connector misses the account-creation response. After retry, only one properly linked account exists with history showing handling results.

**Out-of-order events:** Stale profile update arrives after a disable event. Final status never reverts to active from stale data.

**Incomplete scan:** One group page returns errors or connector loses read rights on a directory branch. System flags insufficient data instead of bulk-revoking on a false empty set.

**Lost cursor:** Connector restarts after change cursor expired. System triggers recovery reconciliation instead of marking caught-up by skipping lost data windows.

**Partial target apply:** Profile updates cleanly yet group revocation fails. Item surfaces the lingering-permission error separately, retrying or escalating per priority.

**Unauthorized mapping config edit:** Someone with sync-ops privileges tries mapping a standard group to an admin privilege. Changes are blocked per config authority and special privilege conditions.

**Recovery after prolonged disconnect:** Stale event data may exceed tombstone or change-history retention. System verifies current state from fitting sources before recreating accounts or granting permissions.

## 12. Operational observability and common specification errors

Watching one "sync successful" log line is insufficient. Separate received data, applied data, and reconciled permission state. Metrics should cover latency by change type, open errors, oldest error age, time since last successful source read, reconciliation coverage, and count of drifted accounts.

Denominators must be explicit. If a source is disconnected, never measure only connector-known events and conclude all changes met deadlines. Unobservable sources must surface as separate limitations or alerts.

Operational logs should retain stable identity IDs, source, target, versions, operations, outcomes, error codes, and correlation IDs. Content must suffice for investigations without exposing tokens, passwords, or unnecessary full personal profiles. Log view rights and retention windows must also be specified.

| Error-prone specification | Consequence | What to add |
|---|---|---|
| "Sync users every few minutes" | Unknown which data, targets, and completion criteria | Scope attributes, groups, deadlines, and result confirmation points |
| "Two-way sync, latest wins" | Less authoritative sources may restore permissions or loop | Field-level authority, versioning, and conflict resolution |
| "Delete if missing from source" | Partial source reads wipe accounts widely | Full-read conditions, absence verification, and lifecycle policy |
| "Event received equals synced" | Changes sit in queues yet report success | Separate intake, application, and reconciliation |
| "Group removed means revoked" | Old sessions, tokens, or other grant paths still grant access | Enforcement-point requirements and effective deadlines |
| "Connector manages all users" | Over-privileged connector, hard to isolate direct edits | Boundaries on connector-managed objects, tenants, attributes, and relationships |
| "Errors will auto-retry" | Security failures can linger indefinitely | Time caps, alerts, accountable owners, and emergency procedures |

Directory synchronization must establish a traceable chain from valid source changes to permitted target states. Security requirements must clarify both happy paths and periods of missing data, stale events, or targets failing to apply updates.
