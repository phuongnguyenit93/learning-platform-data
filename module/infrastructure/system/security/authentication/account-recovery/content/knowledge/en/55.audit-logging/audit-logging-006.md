# Audit access control

## 1. Recovery logs are also a sensitive resource

Audit logs of an account recovery flow can reveal who requested a password reset, when MFA was replaced, which methods were revoked, which staff approved, and which sessions were handled. That data aids investigation, but can also help an attacker find take-over-prone accounts or track users.

If someone executing an unauthorized change can erase the trail, investigative value drops sharply. If support agents can read entire recovery dossiers merely because they have permission to handle a ticket, the system creates another leak vector.

Audit access control is the permission design for both audit data and its operational functions: ingestion, writing, reading, searching, exporting, policy changes, and lifecycle deletion.

The [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#protection) requires protecting logs from unauthorized access, modification, and deletion; restricting read access and logging access activity. In the recovery module, this must be specified down to each action type and data scope.

Three foundational questions are:

- Who is permitted to perform which action on which data?
- Which component actually checks and enforces permissions?
- Who can detect when permissions are abused or configurations are altered?

Encrypting data or placing logs on an internal network helps, but does not by itself fully answer these questions.

## 2. Separating permissions by action

A broad permission like `AUDIT_ADMIN` easily bundles too many capabilities onto the same user or service.

| Action | Illustrative permission | Boundary to define |
| --- | --- | --- |
| Emit events | `audit.emit` | Allowed source, event type, tenant, and structure |
| Write to target store | `audit.append` | Only responsible ingestion components write |
| Read summaries | `audit.read.summary` | Minimized fields, account, and appropriate time window |
| Read details | `audit.read.detail` | Investigation dossier, data type, and permitted purpose |
| Search | `audit.search` | Row scope, fields, filters, and query limits |
| Export data | `audit.export` | Dataset, destination, expiry, and approval if needed |
| Manage policy | `audit.policy.manage` | Change workflow and separation of duties |
| Lifecycle deletion | `audit.retention.execute` | Authoritative retention policy, no arbitrary deletion by event ID |

Permission names are examples only. Separating permissions in documentation is insufficient if the backend still uses a single all-powerful credential and skips checks.

Read permission does not automatically include bulk export permission. Permission to emit events also does not automatically include permission to view stored events. Recovery application administration should not by default include editing or deleting audits.

## 3. Building roles from job needs

An illustrative matrix:

| Subject | Reasonable capability in example | Capabilities not granted by default |
| --- | --- | --- |
| Recovery service | Emit events within its managed scope | Search entire store or delete events |
| Audit collector | Authenticate sources and write valid events | Grant account recovery privileges |
| Support agent | View summaries of assigned cases | Read full investigation details across all tenants |
| Security investigator | Query details within approved scope | Alter recovery outcomes or delete own trails |
| Automated detection system | Read field set required by detection rules | Download full identity verification documents |
| Platform operator | Manage infrastructure per duty | Automatically read all audit contents |
| Lifecycle service | Process expired data per policy | Selectively delete an event unfavorable to an admin |

Not every product has separate teams for every role. In small teams, one person may wear multiple hats, yet sensitive actions must still be distinguished in permission mechanisms, usage timing, and control trails.

The [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html#recommendations) recommends least privilege, deny by default, and permission checks on every request. Applied here, having a support role is not enough; the user must also be authorized to access the specific event or case.

The matrices and schemas below are design proposals for this lesson, not mandatory OWASP formats.

## 4. Permission decisions require data scope

Roles answer part of the question. Scope also depends on other attributes and relationships:

- Principal's tenant and the data's tenant.
- Account or recovery request within an assigned dossier.
- Event type, sensitivity level, and field set to read.
- Time window to investigate.
- Access purpose and work reference.
- Approval status and expiration of temporary privileges.
- Authentication level and environmental conditions required by policy.

A user-entered ticket ID does not by itself prove they are assigned that ticket. The system must verify that relationship against an authoritative source.

Similarly, a `tenantId` parameter is the requested scope, not proof the caller has access to that tenant. Do not let users change a query parameter and view another organization's recovery history.

A decision model might be:

```text
allow reading detail when:
  principal is authenticated as required
  AND holds audit.read.detail permission
  AND allowed tenant set contains the event's tenant
  AND assigned case covers the account or request
  AND event timestamp is within granted window
  AND temporary privilege, if used, has not expired
```

This is an illustrative expression, not a mandatory condition list for every system. Cross-tenant investigative privileges may exist, but must be explicitly scoped and controlled.

Do not enforce checks only on the list view. Endpoints fetching a single event by ID, downloading exports, viewing alerts, querying dashboards, and reading archives must apply matching boundaries.

## 5. Enforcing permissions before data crosses boundaries

A dangerous design fetches all events, returns them to the browser, and then hides rows outside the tenant. Data has already left the server before controls take effect.

Constrain the dataset in the authoritative read path and filter fields before sending data across permitted boundaries.

Pseudocode:

```text
principal = get_verified_identity()
requestedScope = parse_and_validate_requested_scope()

decision = policy.authorize(
  principal,
  action = READ_AUDIT_DETAIL,
  requestedScope
)

if decision is denied:
  record access denied event with minimal data
  return appropriate response

events = repository.query(
  row_scope = decision.allowedScope,
  field_set = decision.allowedFields,
  valid_filters,
  result_limit
)

record access granted trail
return events projected to allowed fields
```

`allowedScope` must be produced by the policy engine or authoritative logic, not passed straight from a client object into the repository. Every search path must preserve scope constraints when appending extra filters.

Pagination cursors must also be bound to the query and authorized user, or re-validated upon use. Do not let a cursor become a way to bypass data scope.

Aggregate counts, search suggestions, and error messages can also disclose account or event existence. Scope them by permissions; do not return system-wide event totals while hiding only the detail list.

Unpredictable IDs reduce enumeration, but do not replace object-level authorization checks.

## 6. Readable field sets must fit the purpose

Two people allowed to view the same event do not necessarily need the same content.

For instance, a support agent may need to know "request was rejected for unmet conditions" and the next step for the user. They do not necessarily need all risk signals, anti-fraud rules, or data belonging to others.

One layering approach:

| Display tier | Potentially suitable data | Data requiring extra restriction |
| --- | --- | --- |
| History for account owner | Change type, timestamp, reporting instructions | Internal staff identities, detailed detection signals |
| Support summary | Status, reference code, safely interpreted reason | Out-of-case investigative data and sensitive anti-abuse rules |
| Investigation detail | Actor, subject, approval links, permitted context | Raw identity evidence if unnecessary for the task |
| Automated detection | Attributes needed for rules | Full profiles or unnecessary dossier content |

This is a purpose-driven design choice, not a claim that every field in the right-hand column is always prohibited.

Do not write tokens, OTPs, passwords, MFA seeds, or private keys into audit and then rely on access control to protect them. Minimizing data at event creation limits damage if read permissions are abused.

If identity evidence in a separate store must be cross-checked, audit read access should not automatically grant permission to download evidence. A dossier reference is linking data, not a capability granting access to all documents.

Masking data in the UI is only meaningful when APIs and data stores enforce the corresponding field sets. Do not send full fields and hide them with CSS or JavaScript.

## 7. Write and admin permissions must not erase trails

The recovery service usually needs to emit events, not edit or delete stored history. A leaked event-emitting credential causes far greater damage if it also allows reading the entire store and wiping trails.

At the ingestion layer, authenticate the emitter, validate event types, and cross-check tenant scope matching the emitter. Do not trust `tenantRef` or `producer` in the payload alone.

However, an authenticated emitter can still emit false data if the app is compromised or buggy. Append permission does not prove content accuracy. Retain ingestion source info and maintain the ability to reconcile against business data or independent sources.

Boundaries to examine include:

- Permission to emit events via API or message broker.
- Write permissions at the database or object store.
- Permission to change collection configurations and filters.
- Permission to edit SIEM or search system policies.
- Permission to change encryption keys, retention policies, and backups.
- Permission to disable alerts for logging stoppage.

If the application is restricted at the audit API but still holds database admin credentials, that boundary is insufficient.

Corrections need a source, reason, and link to the original event per policy. Do not let a "fix log bug" operation become permission to silently alter the actor, outcome, or timestamp of a recovery change.

## 8. Controlling search and data exports

Broad searches and file exports increase how much data can be extracted at once. They require separate permission decisions, volume limits, and appropriate access trails.

An export request should clearly specify:

```yaml
exportPurpose: incident-investigation
caseRef: case_example_72
tenantScope:
  - tenant_example_3
accountScope:
  - acct_example_19
eventTimeFrom: "2026-11-20T00:00:00Z"
eventTimeTo: "2026-11-25T00:00:00Z"
fieldProfile: recovery-investigation-restricted
approvalRef: approval_example_12
```

Values are illustrative only. The backend must validate purpose, case, scope, and approval; a user filling in valid-looking field names does not create authorization.

Authorize when creating the export request and at subsequent usage points per policy. A long-running job should not keep pulling new data outside granted permissions simply because authorization ran once when a button was clicked.

Exported result sets or snapshots must have clear scope and read permissions. When a user's access is revoked, know which mechanism blocks re-downloading the file and which handles already-downloaded copies.

Export files are copies of sensitive data. Restrict storage locations, recipients, and lifetimes; do not leave files in public directories or arbitrarily email attachments to caller-supplied addresses.

A signed URL or download token may carry independent access authority. If used, bound the resource, expiration, and distribution per policy. Do not claim revoking app permissions automatically invalidates every issued link if the storage mechanism does not support that.

Dashboards, alerts, caches, backups, and data forwarded to a SIEM must also be protected. Source-store permissions do not automatically follow copies into other systems.

## 9. Auditing audit access without infinite loops

It is necessary to know who viewed, searched, or exported recovery history. An access record may include:

- Acting principal and authentication source.
- Action: read, search, export, or admin.
- Work dossier and data scope.
- Allow or deny decision, with policy version.
- Timestamp, request ID, and result count suitable for monitoring.
- Approval reference or temporary privilege if applicable.

Do not copy entire query results into the access record. If a query contains sensitive data, keep only normalized forms or protected references as needed.

Reading access logs must also be controlled and audited. However, implementations must not synchronously re-invoke the exact monitored endpoint for every write operation, creating an endless loop.

A properly separated meta-audit stream can be used, with non-recursive writing and clear admin permissions. The label "meta-audit" does not exempt that data from protection.

Monitor indicators such as out-of-case queries, anomalous exports, repeated denials, or permission changes immediately prior to lookups. Indicators are investigative leads, not standalone proof of user abuse.

## 10. Emergency access and privilege lifecycle

During an account takeover investigation, urgent access may be required. Emergency access should have explicit scope, duration, and accountability rather than an always-on superuser account.

An illustrative workflow:

1. Responder authenticates per requirements for sensitive privileges.
2. Record emergency reason and incident dossier.
3. Grant temporary access sufficient for the needed scope.
4. Obtain independent approval if policy requires, or execute the defined emergency procedure.
5. Record and monitor all actions using the privilege.
6. Revoke upon expiration or task completion, then reconcile activity.

Do not allow users to submit `emergency=true` to bypass checks. Emergency access must originate from an authoritative granting mechanism.

Emergency read access does not imply permission to modify or delete audits. A recovery administrator should not be able to self-grant permissions, make changes, erase trails, and disable monitoring in one unreviewed sequence.

For standing privileges, handle role changes, team transfers, and departures. Do not just remove a UI button; address active sessions, service credentials, SIEM permissions, and remaining access paths via actual enforcement mechanisms.

Time-bound privileges must be enforced at data access points. An "expired" label on a ticket is insufficient if stored credentials remain valid.

## 11. Retention, deletion, and availability

Controlling audits does not mean keeping everything forever or forbidding all deletion. A dedicated lifecycle workflow is needed, with appropriate retention policies and restricted execution privileges.

The lifecycle service can process data eligible under policy. That authority differs from an individual picking event IDs and deleting events tied to themselves.

If data is under an authoritative preservation hold, lifecycle operations must respect that state. Specific durations must be set by organizational requirements, not inferred from default numbers in technical examples.

Encryption and tamper-detection help protect data, but key access, replicas, and storage configuration must also be reviewed. A read-only store does not stop an authorized reader from exfiltrating data.

Query limits, pagination, and export budgets also protect availability. Even an authorized query may need throttling if it exhausts resources needed for investigations.

When the authorization service is down, do not fail open by returning all data so as "not to block support". When log ingestion fails, follow pre-designed handling per operation; do not delete audits, widen privileges, or drop trails as a temporary workaround.

## 12. Applied scenarios

### Support agent alters tenant in URL

An agent assigned a case in tenant A changes the path to tenant B. The server cross-checks scope from the principal and case relationships, rejecting unauthorized data. Endpoints reading by event ID and downloading exports enforce the same boundary.

### Recovery service leaks event-emitting credential

The emitting credential only permits the necessary event scope, with no permission to query or delete the store. The system still needs to consider fake event emission, source tagging, and event reconciliation; restricted write permissions do not guarantee a compromised emitter tells the truth.

### Investigator needs urgent data export

Temporary access for the exact dossier and time window is granted via the emergency workflow. Export files have separate controls and accesses are logged. Upon expiration, continued download access must be handled via the storage location's actual mechanisms.

### Administrator wants to delete an unfavorable event

Recovery admin privileges do not permit selective audit deletion. If data is erroneous, use an audited correction workflow. If data has expired, use the authoritative lifecycle workflow—do not use ad-hoc deletion to alter history.

Audit access control preserves the investigative value of recovery flows by binding every action to an authorized actor, data scope, and legitimate purpose. Those boundaries must remain effective when data is searched, copied, exported, or administered in other systems.