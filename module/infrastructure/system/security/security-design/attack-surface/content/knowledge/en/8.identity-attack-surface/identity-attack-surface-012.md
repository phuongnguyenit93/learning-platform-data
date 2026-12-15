# Identity synchronization: inventorying and protecting identity sync flows

**Identity synchronization** is the process of exchanging and updating identity data across systems, such as human resources (HR) systems, enterprise directories, identity providers (IdP), SaaS platforms, internal applications, and cloud accounts. Synchronized data may include user profiles, employment status, groups, roles, organizational attributes, and memberships.

Identity synchronization ensures users receive permissions upon joining, adjust permissions when changing roles, and lose permissions when access is no longer needed. However, sync flows also establish a trust path capable of affecting many systems simultaneously. If source data is wrong, attribute mappings are overly broad, connectors are compromised, or termination events go unprocessed, permissions may be misassigned or persist after becoming invalid.

An **identity synchronization inventory** catalogs sync sources and targets, data types, transfer directions, technical identities, protocols, mapping rules, schedules, error-handling mechanisms, owners, and monitoring controls. Its goal is understanding which boundaries identity data crosses, which system holds authority over each attribute, and how changes are verified at the right place and time.

## 1. Distinguishing identity synchronization from authentication and authorization

These three activities are related yet answer different questions:

| Activity | Primary question | Example |
|---|---|---|
| Synchronization / provisioning | Which accounts and attributes should be created, updated, or disabled in target systems? | HR updates employee status; IdP creates or disables SaaS accounts via SCIM |
| Authentication | Who or which workload is accessing? | Logging in via SSO using OIDC or SAML |
| Authorization | What may the authenticated identity do on which resources? | Role permitting employees to read profiles within their department |

OIDC and SAML are typically used for federated login and exchanging authentication data. SCIM is designed for managing and provisioning identities, users, and groups. LDAP or vendor-specific protocols may also read or update directories. An organization may combine several mechanisms within one architecture.

A successful SSO login does not prove accounts across all apps were updated accurately. Conversely, an account created via SCIM does not mean the user can log in or access every feature. Inventories must describe provisioning flows, authentication flows, and authorization policies separately, then link them to the same identity.

## 2. Why does identity synchronization belong to the attack surface?

A sync flow can create, modify, disable accounts, or alter group memberships across multiple systems. Connector accounts often wield broad privileges to execute these changes. Thus, sync flows represent high-impact targets even without exposing a direct end-user interface.

Inventorying identity synchronization helps organizations:

- Identify the authoritative data source for each identity attribute.
- Know which systems receive data and can alter accounts or permissions.
- Spot over-privileged connectors, tokens, or service accounts.
- Ensure job transfers and HR status changes propagate accurately.
- Shorten time-to-revoke access when users depart or during incidents.
- Find orphaned, duplicate, ownerless, or unsynchronized accounts.
- Detect anomalous changes to groups, roles, statuses, and privileged attributes.
- Reconcile data across sources, IdPs, and target apps to detect drift.

A single mapping bug can impact numerous users. For example, if all employees map into an admin group due to a faulty department attribute rule, the error propagates to multiple apps within one sync cycle. Evaluate source trustworthiness, transformation logic, and connector permissions together.

## 3. Source, target, and sync direction models

Before configuring or reviewing, identify which system is the *authoritative source* for each data category. There is not always a single source for every attribute.

Examples:

- HR is the authoritative source for employee ID, employment status, start date, and end date.
- Corporate directory is the authoritative source for certain account attributes and internal groups.
- IdP is the authoritative source for login credentials, auth methods, and SSO link status.
- Business apps may be the authoritative source for app-specific entitlements or customer relationships.
- Vendor management systems may be the authoritative source for external identities and contract expirations.

Never allow two systems to freely overwrite the same attribute without arbitration rules. If HR governs employment status yet a target app lets users edit that status themselves, the next sync cycle may overwrite edits or cause conflicts.

### 3.1. Common synchronization models

| Model | How it works | Control points |
|---|---|---|
| Source-to-target push | Source or IdP pushes changes to target systems | Connector privileges, target auth, retries, and result confirmation |
| Target pull | Target system periodically queries the source | Read permissions, data scope, schedule, and credential protection |
| Directory synchronization | Syncs users/groups across directories | Filtering rules, OU/group scope, passwords, and account state |
| Just-in-time (JIT) provisioning | Creates or updates accounts on first user login | Creation conditions, account linking, and default permissions |
| Event-driven provisioning | HR/IdP events trigger near-real-time updates | Event authenticity, ordering, deduplication, and failed event handling |
| Periodic reconciliation | Periodically compares source state against targets | Detecting drift, deleting/disabling, and handling exceptions |

One-way sync generally clarifies data ownership, yet target-side mutations still require visibility. Two-way sync should be used only with explicit justification and per-attribute arbitration rules; otherwise, erroneous edits can propagate backward to the source or ping-pong endlessly.

### 3.2. Identity flow diagram

```mermaid
flowchart LR
    HR[HR system<br/>Authoritative HR source] -->|HR events and attributes| DIR[Enterprise Directory]
    DIR -->|Users and groups| IDP[Identity Provider]
    IDP -->|SCIM provisioning| SAAS[SaaS applications]
    IDP -->|Provisioning / API| CLOUD[Cloud accounts]
    IDP -->|OIDC / SAML sign-in| APP[SSO-federated apps]
    APP --> AUTHZ[In-app permissions]
    AUDIT[Audit and monitoring] -. monitors .-> DIR
    AUDIT -. monitors .-> IDP
    AUDIT -. monitors .-> SAAS
```

The diagram illustrates a common pattern. Real deployments may include middleware, multiple IdPs, multiple tenants, cloud directories, and custom connectors. Document data direction, protocol, and owner for every arrow; an SSO login arrow does not imply account provisioning.

## 4. Required fields in an identity synchronization inventory

Create records per source-target relationship or connector. If one connector syncs multiple attribute sets or tenants with differing permissions, split into separate records to assess scope accurately.

| Information group | Fields to record | Questions to answer |
|---|---|---|
| Identification | Sync ID, flow name, connector ID, config version | Which sync flow is this? |
| Source | Source system, tenant, owner, authoritative attributes | Who governs the source data? |
| Target | Application, directory, tenant, cloud account | Where is data sent? |
| Direction | Push, pull, one-way, or two-way | Which systems can write data? |
| Protocol | SCIM, LDAP, custom API, file exchange, event | How is data exchanged? |
| Technical identity | Service account, OAuth client, certificate, managed identity | Who executes the sync? |
| Scope | Users, groups, OUs, domains, apps, tenants | Which objects fall in scope? |
| Mapping | Source-target attributes, transforms, defaults, filters | How is data transformed? |
| Lifecycle | Create, update, disable, delete, rehire, transfer | How are lifecycle events handled? |
| Schedule and latency | Event-driven, interval, last/next run, SLA | How long do changes take to reach targets? |
| Security | TLS, token scopes, secret storage, network restrictions | How are the flow and credentials protected? |
| Error handling | Retries, dead-letter, alerts, reconciliation | How are failed updates detected and recovered? |
| Audit | Logs, correlation ID, retention, alerting | Can we trace who/which flow changed accounts? |
| Ownership | Owner team, operations, security contact | Who is accountable for discrepancies? |
| Lifecycle state | Active, paused, deprecated, last review | Is the flow still needed and when was it reviewed? |

If information is missing, mark `unknown` or `pending-validation` and assign an owner to verify. Never treat connector names or app names as proof of actual privilege scope.

## 5. Attribute mapping and stable identifiers

Mappings dictate which source attributes map to which target attributes, what transformations apply, and when updates occur. Faulty mapping causes identity confusion, wrong privilege grants, or overwriting valid data.

### 5.1. Use immutable identifiers for account linking

Emails or usernames can change, be recycled, or differ across systems. Use a stable identifier issued by an authoritative source—such as employee ID or a managed subject identifier—as the account-linking key where suitable.

Never auto-link two accounts solely on matching emails without verifying rules and source trustworthiness. Mis-linking can grant one person another's permissions or data. Handle email changes, name changes, rehires, subsidiary transfers, and guest accounts explicitly.

### 5.2. Common attribute mappings

| Source attribute | Target attribute | Notes |
|---|---|---|
| Employee ID | External ID / immutable ID | Use as linking key if stably managed |
| Work email | Username / email | Verify uniqueness, changes, and address confirmation |
| Given name / family name | Name fields | Handle Unicode, display names, and normalization |
| Department | Department / organizational unit | Never automatically treat department names as security roles |
| Manager ID | Manager reference | Handle unresolved references or ordered updates |
| Employment status | Active / inactive | Clearly define termination, extended leave, and suspension states |
| Start / end date | Activation / deactivation schedule | Define timezones and effective timestamps |
| Group membership | Group / entitlement | Group mappings need owners and inherited-privilege checks |
| Location | Office / region | Avoid using solely to grant sensitive privileges |

Sync only attributes required for business purposes. Avoid pushing full HR profiles to every app when an app only needs employee ID, work email, and account status.

### 5.3. Normalization and null handling

Transformation rules must specify case handling, whitespace, Unicode, timezones, null values, and absent source attributes. Never populate privileged defaults. For example, if `department` is missing, never default the user into an admin or broad-access group.

For conflicting data, define which system owns write authority for that attribute. If conflicts cannot be automatically arbitrated, route the record to a review queue and alert the owner instead of ping-ponging overwrites.

## 6. Provisioning and deprovisioning across the workforce lifecycle

Identity workflows must cover the full lifecycle, not merely account creation at onboarding.

### 6.1. Joiner: new hires

Upon hire or contract start events, the authoritative source transmits approved attributes. The workflow may create directory accounts, activate IdP access, assign baseline groups, and provision needed app accounts.

Controls should include:

- Verifying events originate from HR or an authoritative source.
- Using stable identifiers to prevent duplicate accounts.
- Granting permissions strictly per job role and approved needs.
- Aligning activation timestamps with start dates.
- Never granting default admin rights solely based on department.
- Recording accounts and groups created across each target system.

### 6.2. Mover: role or position transfers

When employees change departments, titles, business units, or locations, evaluate both new and old permissions. Adding new groups without stripping old ones causes *privilege accumulation* over time.

Mover workflows should define:

1. Which attributes changed and their effective timestamps.
2. Which groups/roles must be added.
3. Which groups/roles must be revoked.
4. Which apps no longer require access.
5. Whether privileged or temporary access requires re-approval.
6. How final state is verified across each target system.

### 6.3. Leaver: departures or contract termination

When users leave the organization, disable accounts within defined SLAs and policies. Cover directories, IdPs, SaaS, cloud, VPNs, internal apps, tokens, personal API keys, certificates, login sessions, and direct grants.

Disabling an account in one system does not automatically revoke all issued sessions or tokens. Explicitly revoke refresh tokens, sessions, credentials, and federated grants per platform capabilities. For apps with local accounts or connectors lacking deprovisioning, maintain owner-assigned manual procedures tracked to completion.

### 6.4. Rehires and exception accounts

Rehired personnel may carry prior employee IDs, emails, or old accounts. Define reactivation policies, identity linking rules, and reviews of historical privileges before reopening access. Never blindly restore all past permissions.

Contractor, guest, emergency, and service accounts follow distinct lifecycles from full-time employees. They need dedicated owners, sponsors, purposes, expiration dates, and renewal or revocation workflows; exclude them from generic workforce flows if mappings mismatch.

## 7. SCIM and provisioning protocols

SCIM (System for Cross-domain Identity Management) is an HTTP standard for automating identity management across domains or systems. SCIM typically uses JSON and resource endpoints like `Users` and `Groups`, enabling standardized creation, querying, updating, and disabling of objects.

### 7.1. Common SCIM operations

| Operation | Meaning | Controls to verify |
|---|---|---|
| `POST` | Create user or group | Check creation permissions, linking keys, and duplicate prevention |
| `GET` | Read resources or search | Restrict scope, returned attributes, and read permissions |
| `PUT` | Replace resource per endpoint semantics | Avoid accidentally wiping omitted attributes |
| `PATCH` | Partially update attributes or memberships | Validate path, operation, permissions, and final state |
| `DELETE` | Delete resource per service semantics | Verify deletion policy, data retention, and dependency impact |

In many implementations, deprovisioning sets the `active` attribute to `false` rather than deleting the object immediately. Specific behavior depends on the target system's contract. Verify whether disabling revokes sessions, tokens, groups, and permissions or merely blocks new logins.

### 7.2. Protecting SCIM connectors

SCIM connectors may hold bearer tokens or OAuth credentials authorized to create and update accounts. Enforce:

- TLS with server certificate validation.
- Separate tokens per application or tenant.
- Scopes and permissions restricted to exact object types, operations, and attributes.
- Credential storage in secrets managers; never in source code or logs.
- Token rotation, revocation, and verifying retired connectors lose access.
- Network or caller restrictions where supported, paired with application-layer auth.
- Audit logs for create, update, deactivate, delete, and group membership changes.
- Read and write controls on both source and target sides.

Never assume a SCIM endpoint sitting on a private network needs no strong trust checks. Verify connector identity and authorization for every operation.

### 7.3. LDAP, directory sync, and custom APIs

LDAP/Active Directory sync synchronizes objects and groups by OU scope or filters. Document bind accounts, read/write permissions, domains, OUs, filters, password attributes if applicable, and deletion/tombstone handling. Never use domain admin accounts for routine sync tasks.

Custom APIs or file exchanges require authentication, encryption in transit and at rest, integrity checks, data minimization, and error-file handling. If using CSV or batch files, protect staging areas, access permissions, and post-processing deletion.

## 8. Data consistency, event ordering, and reconciliation

Sync introduces latency and can face duplicate events, out-of-order arrivals, or transient failures. Designs must define how systems maintain accurate state under these conditions.

### 8.1. Idempotency and duplicate event handling

Events may be retried when connectors miss acknowledgments. Account creation must use stable identifiers and idempotent logic so retries do not spawn duplicates. Attribute updates should converge toward desired target state rather than accumulating unchecked mutations.

### 8.2. Out-of-order events

For instance, a department transfer event might arrive after a termination event due to queue delays or slow connectors. Processing a mover event after a leaver event without checking version or effective timestamps could accidentally reactivate the account.

Use versions, sequence numbers, trusted timestamps, or lifecycle state machines to reject stale events. Processing rules must clearly establish which source decides the final state.

### 8.3. Reconciliation and drift detection

Reconciliation periodically compares source state against actual state in target systems. It uncovers uncreated accounts, failed updates, wrong groups, orphaned accounts, or accounts remaining active after the source became inactive.

When drift is detected:

1. Record source, target, observation timestamp, and data versions.
2. Check whether the change was approved or executed manually.
3. Determine the authoritative source for the drifted attribute.
4. Assess the impact of automated correction, especially for special privileges and shared accounts.
5. Remediate state per procedure and log audit records.
6. Investigate root cause to prevent recurrence.

Never blindly overwrite every discrepancy. Certain special accounts or app-managed attributes may carry intentional sync exemptions; exceptions require owners and review dates.

## 9. Sync failures and recovery mechanisms

Sync flows can fail due to expired tokens, schema changes, API quotas, network outages, invalid data, identifier collisions, or unavailable target systems. Inventories must document detection, retries, quarantine, and recovery.

| Scenario | Potential consequence | Required handling |
|---|---|---|
| Connector credential expired | Accounts go unupdated or unrevoked | Pre-expiry alerts, rotation workflow, and post-change checks |
| Target API returns `429` or `5xx` | Change queues grow and state lags | Bounded backoff, retries, and latency alerts |
| Invalid attribute | Specific records rejected | Quarantine record, alert owner, never silently drop |
| Duplicate identifier | Account mis-linking or duplicate creation | Stable matching rules and manual resolution workflow |
| Out-of-order event | Account reactivated or stale rights retained | Version/timestamp checks and lifecycle state validation |
| Connector stopped | No updates or deprovisioning | Heartbeat monitoring, last successful run, and SLA alerts |
| Faulty mapping change | Mass mis-provisioning or attribute corruption | Versioning, approvals, canary rollout, and config rollback |
| Accidental mass deletion | Account loss or service outage | Dry-run mode, change thresholds, approvals, and recovery capability |

Retries need bounded backoff; unchecked continuous retries overload targets or repeat mutations. For large-scale permission changes, enforce anomaly thresholds or extra approval gates before bulk execution.

## 10. Monitoring and auditing sync flows

Monitor sync flows at both job and object levels. Logs should answer: who initiated the change, which source supplied it, which connector ran it, which object changed, which attributes or groups changed, what the outcome was, and when it finished.

Events to record:

- Account creation, updates, disablement, deletion, or reactivation.
- Group membership, role, and entitlement changes.
- Mapping, filter, scope, or connector configuration edits.
- Sync credential creation, rotation, usage, and revocation.
- Job start/end, success/failure counts, and latency.
- Manual target-side edits outside the sync flow.
- Reconciliation detecting drift or sourceless accounts.

Never log passwords, bearer tokens, private keys, or full personal attributes. Use object IDs and reference codes, restrict log access, set retention periods, and protect log integrity. If snapshots are saved for forensics, enforce clear purpose, scope, and data controls.

Critical alerts include:

- Unusual spikes in accounts disabled or added to privileged groups.
- Out-of-process connector mapping or scope changes.
- Jobs failing to run or succeed beyond SLA thresholds.
- Deprovisioning latency exceeding thresholds.
- Accounts active at target while inactive or absent at source.
- Accounts lacking authoritative sources or duplicate records sharing identifiers.
- Sync credentials used from unexpected sources or times.
- Bulk changes triggered by an unfamiliar connector or actor.

## 11. Risk prioritization and hardening measures

Prioritize based on connector blast radius, data sensitivity, write permissions, revocation capability, and source reliability.

| Finding | Potential impact | Initial remediation direction |
|---|---|---|
| Connector holds tenant-wide admin rights | Exposed token alters many accounts and groups | Narrow scope, split connectors by app and operation |
| No authoritative source for permission attributes | Rights get overwritten or misassigned | Establish attribute authority and arbitration rules |
| Leavers not deprovisioned in an app | Access persists after departures | Add connector or owner-assigned revocation workflow with SLA |
| Overly broad department-to-role mapping | Org transfer grants unsuitable access | Map via approved entitlements and review mappings |
| Email-only matching | Mis-linking accounts on email change or reuse | Switch to immutable IDs and verify linking rules |
| Unarbitrated two-way sync | Data overwrites back and forth or spreads errors | Define per-attribute write direction |
| Unrotated SCIM tokens | Exposed credentials stay usable | Move to secret manager, rotate, and revoke |
| No reconciliation | Account and permission drift persists long-term | Schedule periodic reconciliation and drift alerts |
| Special accounts inside general mappings | Break-glass or service accounts accidentally disabled | Isolate scopes, owners, and dedicated workflows |
| Unmonitored privileged group changes | Anomalous privilege expansion goes unnoticed | Audit memberships, alert, and review periodically |

A connector granting broad privileges across many apps typically outranks one syncing low-sensitivity profile fields. Still, evaluate both data and permissions the connector can mutate, not merely account counts.

## 12. Example identity synchronization record

The example below describes a flow from HR through an IdP to a SaaS app. Values serve purely to illustrate inventory structure.

```yaml
identity_sync:
  id: SYNC-HR-SAAS-001
  name: Employee lifecycle to collaboration platform
  source:
    system: hr-platform
    authoritative_for:
      - employee_id
      - employment_status
      - department
      - manager_id
  intermediary:
    system: corporate-idp
  target:
    system: collaboration-saas
    tenant: company-production
  direction: source-to-target
  protocol: SCIM-2.0
  scope:
    population: active-employees-and-approved-contractors
    groups:
      - collaboration-basic
      - collaboration-project-access
  identity:
    connector: collaboration-provisioner
    credential_type: scoped-oauth-token
    secret_storage: managed-secrets-vault
  mapping:
    immutable_key: employee_id
    user_name: work_email
    department: department
    active: employment_status
    group_membership: approved-entitlements
  lifecycle:
    joiner: create-and-assign-baseline
    mover: reconcile-and-remove-obsolete-groups
    leaver: deactivate-and-revoke-sessions
    rehire: manual-review-before-reactivation
  operations:
    mode: event-driven-with-daily-reconciliation
    retry: bounded-exponential-backoff
    failure_queue: enabled
    alert_on_deprovision_delay: true
  audit:
    account_and_group_changes: enabled
    credential_values_in_logs: prohibited
  ownership:
    owner_team: identity-platform
    business_owner: people-operations
  lifecycle_state:
    status: active
    last_reviewed: "2026-11-28"
  evidence:
    source: idp-provisioning-config-and-saas-audit
    validation_status: owner-confirmed
```

When verifying, check whether `employee_id` is stable and unique, how `employment_status` translates to SCIM status, which groups qualify for auto-assignment, and whether deactivation genuinely revokes active sessions. Also verify department transfers, rehires, contractor expirations, and connector disconnects.

## 13. Scoped testing

Testing identity synchronization requires approval because test mutations can create, disable, or grant privileges on real accounts. Prefer test tenants, synthetic accounts, and dry-run modes where supported.

Appropriate verification steps:

1. Cross-check authoritative sources, scopes, and mappings against approved docs.
2. Verify the connector holds only required privileges on target systems.
3. Use test accounts to verify create, update, group membership, and deactivate flows.
4. Verify mover workflows revoke old groups before or alongside granting new ones per policy.
5. Verify leaver workflows revoke sessions, tokens, and rights across in-scope systems.
6. Replay a test event to verify idempotent handling.
7. Simulate transient errors or expired credentials in test environments to verify retries and alerts.
8. Reconcile source and target state after reconciliation runs.
9. Confirm logs capture edits without storing tokens or unneeded sensitive data.
10. Verify rollback or recovery procedures if faulty mappings trigger mass mutations.

Never run bulk tests against production accounts, disable real users, or modify privileged groups without explicit scope and approval. For production deprovisioning checks, use designated test accounts and confirm dependencies beforehand.

## 14. Identity synchronization inventory checklist

- [ ] Authoritative sources are defined for every identity attribute and entitlement.
- [ ] Every flow clearly documents source, target, direction, owner, and environment.
- [ ] Provisioning is distinguished from SSO authentication and authorization.
- [ ] User, group, OU, tenant, and application scopes are constrained.
- [ ] Connectors use dedicated technical identities with least privilege.
- [ ] Tokens, certificates, and secrets are stored, rotated, and revoked safely.
- [ ] Mappings use stable identifiers and rules handling email/username changes.
- [ ] Null, transform, conflict, and attribute authority rules are defined.
- [ ] Joiner, mover, leaver, and rehire flows have procedures and SLAs.
- [ ] Deprovisioning covers sessions, refresh tokens, and residual permissions where appropriate.
- [ ] Guest, contractor, break-glass, and service accounts follow separate lifecycles.
- [ ] SCIM/LDAP/API connectors enforce scope, TLS, and auditing.
- [ ] Retries, idempotency, event ordering, and failure queues are handled.
- [ ] Reconciliation detects orphaned accounts and source-target drift.
- [ ] Privileged group/role modifications trigger audits and alerts.
- [ ] Testing uses approved accounts and environments.
- [ ] Logs contain no tokens, passwords, or excessive personal data.
- [ ] Mapping, scope, and connector configurations undergo periodic review.

## Conclusion

Identity synchronization is the pipeline carrying identity data and entitlements between identity sources and directories, IdPs, SaaS apps, and cloud platforms. Inventorying must pinpoint authoritative sources per attribute, sync direction, connectors, mappings, scopes, and lifecycle workflows. Using stable identifiers, constraining connector privileges, fully executing joiner/mover/leaver workflows, governing SCIM, reconciling drift, and monitoring privileged group modifications help organizations curb mis-provisioned access and lingering invalid accounts.
