# Log management permission

Logs aid troubleshooting, operational monitoring, and linking privileged operations to the actor. However, someone with log management permissions can also read sensitive data, export evidence externally, or eliminate observability. Therefore, log management permission is part of application privilege management, not merely permission to use a search tool.

An engineer permitted to restart an application is not implicitly allowed to read all production logs. A service needing to send events to the logging system also does not need permission to delete indices or alter retention periods. Similarly, someone investigating an incident needs to read evidence, yet normally does not need permission to modify the very place preserving that evidence.

This lesson builds how to design, grant, and test log management permissions within Privileged Access Management (PAM). Roles, APIs, and policies below are architectural examples, not configuration syntax of a specific product.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish log-read permissions from write, configuration, export, retention, and destruction permissions.
- Define access boundaries by application, environment, tenant, log type, and time.
- Grant temporary investigation permissions without handing over administrative control of the entire logging platform.
- Separate event-generating identities, collectors, operators, and approvers.
- Protect audit logs of log-administration operations themselves.
- Verify effective permissions across APIs, live log streams, export jobs, and copy storage locations.

## 2. Why do log permissions become privileged?

Suppose a support group has a shared account with log-system administrative permissions. The account is used for three tasks: viewing login errors, downloading logs for investigation, and cleaning old data.

Such a credential can simultaneously:

1. Read events across multiple applications and multiple tenants.
2. Collect identifiers, internal metadata, or accidentally logged secrets.
3. Alter filters so failed login events are no longer stored.
4. Shorten retention periods, causing evidence to be purged early.
5. Delete data or disable alerts before making another change.

Risk does not lie solely in direct delete commands. Altering log routing, data transformers, read permissions, or encryption keys can also render evidence unusable.

In PAM, both directions must be examined:

- **Data confidentiality:** who can observe and take information out of the system?
- **Evidence protection:** who can alter how logs are created, collected, retained, and inspected?

These two directions cannot be solved by a single generic role named `LogAdmin`.

## 3. Classify data before granting permissions

Log types carry different purposes and sensitivities.

| Data type | Example | What to watch when granting permissions |
| --- | --- | --- |
| Application logs | Job processing errors, timeouts, correlation IDs | May contain customer identifiers or business data |
| Access logs | Principal calling API, resource, outcome | May expose usage patterns, network addresses, and admin paths |
| Privileged audit logs | Permission grants, config changes, vault access | Evidence of permission changes and administrative activities |
| Logging platform logs | Retention changes, policy edits, data exports | Must observe who is administering the logging system itself |
| Detailed diagnostic data | Stack traces, controlled logged payloads | Read scope usually needs to be narrower than routine operational logs |
| Archives and exports | Archives, snapshots, investigation outputs | Have separate permissions and lifecycles, easily becoming secondary access paths |

A field named `message` does not make the data inside less sensitive. Contents may include emails, session identifiers, or credentials mistakenly logged by applications.

Classification should rely on actual data and exposure impact. If contents are unknown, do not assume all development team members may read all production logs.

### 3.1. Source data reduction and authorization are two complementary layers

Applications must avoid logging passwords, access tokens, private keys, session cookies, and other secrets. Personal data or business contents unnecessary for observability should be limited.

However, data filtering does not replace authorization. Filters can miss a new format; seemingly non-sensitive data can become sensitive when combining multiple sources.

Conversely, tight authorization is no reason to put secrets into logs. When secrets are found logged, handle related credentials and control copies per incident response procedures, rather than merely narrowing read permissions and treating the incident as over.

## 4. Inventory actions, not just role names

Before designing roles, list the actions the system actually supports.

| Permission group | Illustrative actions | Primary risk |
| --- | --- | --- |
| Discovery | List sources, indices, schemas, dashboards | Exposing system names, tenants, or data structures |
| Read | Search, read records, live-tail logs | Accessing data outside assigned tasks |
| Export | Create exports, download files, share results | Creating copies outside initial access-revocation mechanisms |
| Write | Send events, batch write, replay data | Forging, polluting, or overloading evidence |
| Transform and route | Edit parsers, redaction, filters, sinks | Dropping events or routing data elsewhere |
| Retention | Change retention, archive, lifecycle | Prematurely destroying evidence or retaining data beyond needed scope |
| Destruction | Delete records, indices, snapshots, or backups | Losing data and investigation capability |
| Access management | Edit roles, grants, service accounts | Self-granting permissions or expanding reachable people |
| Protection management | Edit holds, retention policies, encryption key permissions | Disabling evidence preservation measures |
| Alerting and auditing | Edit rules, disable monitoring, change audit destinations | Concealing privilege usage |

Names differ across platforms. What must be checked is actual effect, including permissions inherited from groups, higher-level administrative permissions, and permissions on underlying storage.

An account without a "Delete logs" button can still destroy logs if permitted to delete buckets, revoke encryption-key access, or alter storage lifecycles.

## 5. Access scope model

A useful read permission needs to describe more than "allowed to view logs."

An access decision can be expressed as:

```text
Authenticated principal
  + action
  + application or log source
  + environment and tenant
  + data type, data fields
  + data time window
  + permission expiration and usage conditions
  -> allow or deny
```

Example:

> An on-call engineer may search operational logs with sensitive data masked for `billing-worker` in production within the data window related to the assigned incident. Permission is valid for 45 minutes; excludes file export, identity audit logs, or configuration edits.

Time values in the example only illustrate a specific grant, not standard durations for every organization.

### 5.1. Distinguish two types of time

**Data time** is the timestamp range of events permitted to be read.

**Permission duration** is how long the principal may use the grant.

An active grant does not mean users can broaden queries across years of data. Conversely, being permitted to read old events does not mean access credentials should persist long-term.

If the collection system has ingestion latency, define policy on using event time vs. ingest time, and how late-arriving events are handled. Do not let clients alter time interpretation to bypass query limits.

### 5.2. Scope must be enforced using trusted data

Applications may attach `tenant_id` to events, yet determine who creates and controls that value. A client-supplied tenant field does not by itself create a trust boundary.

In multi-tenant systems, separating datasets, storage, or authorization mechanisms per platform documentation may be required. If required boundaries cannot be guaranteed, do not use a UI filter to claim data is isolated.

Mapping log sources to tenants and environments must be protected. Editing source labels can affect read permissions even when policies remain unchanged.

## 6. Separate identities by function

A typical logging chain has multiple principals:

```text
Event-generating application
          |
          v
Collector / intake gateway
          |
          v
Log store and query layer
          |
          +--> Operator reading within scope
          +--> Investigator reading under temporary grant
          +--> Export job with separate identity

Audit of management operations
          |
          v
Monitoring destination with separated admin permissions
```

### 6.1. Application write identity

An application only needs to send data to its assigned source or stream. It usually does not need to list all indices, read other applications' logs, change retention, or manage roles.

If collectors are responsible for creating datasets, do not grant dataset creation and administration permissions to every application because of that.

Write credentials must bind to defined workloads or source groups, with owners and rotation mechanisms. Avoid one shared write secret across all environments: a compromised test workload should not write into production audit sources.

### 6.2. Collector identity

Collectors may need permissions to read sources, forward to destinations, or create specific storage structures. These permissions must be examined separately.

A collector allowed to receive data from a source does not mean it may edit all historical events. If the collector performs redaction or routing, permission to edit collector configuration is also sensitive permission needing auditing.

### 6.3. Human identities

Human log users need individual identities or mechanisms enabling attributable linkage. A shared account named `ops-log` weakens the ability to distinguish who read or modified data.

Workload credentials should not become shortcuts for humans to bypass temporary access workflows. If operational exceptions must exist, exceptions need scope, expiration, accountable owners, and usage evidence.

### 6.4. Credentials in the PAM lifecycle

Platform-supported workload identities can reduce the need to store long-lived secrets. When static credentials must be used, store in appropriate secret vaults, restrict retrievers, and design verified rotation.

Rotation must verify the workload uses the new credential, old credentials are revoked per plan, and no secrets appear in deployment logs. Do not grant extra log-admin permissions merely to make credential retrieval easier for a job.

## 7. Reference permission matrix

The table below describes functional roles. It does not require every organization to create this exact number of roles.

| Function | Needed permissions | Permissions to separate or grant independently |
| --- | --- | --- |
| Application log writer | Send events to exact source | Read history, edit retention, delete data |
| Application operator | Read operational logs within assigned scope | Read sensitive data, bulk export, edit pipeline |
| Assigned investigator | Read case source and time window | Self-expand grants, delete evidence, self-approve exports |
| Export executor | Generate exports per approved scope | Choose arbitrary storage, share publicly, delete source |
| Log platform operator | Modify assigned technical configs | Read all content, self-grant investigation permissions, remove holds |
| Retention manager | Enforce approved retention policies | Independently decide deletion of preserved data |
| Auditor | Read policies, grants, and appropriate evidence | Edit roles, edit audit, alter investigation outcomes |

A platform may attach data-read permissions to technical administrative roles. In that case, document this effective permission and choose appropriate controls: split admin domains, use narrower admin tools, limit duration, or add monitoring.

Do not document that administrators "cannot read data" if system permissions actually allow them to self-grant or exercise read permissions.

## 8. Log read permissions: more than searching

### 8.1. Apply scope server-side

A dashboard displaying only billing sources does not stop users from calling the API to search payroll sources.

Authorization decisions must apply at the query-processing boundary or storage system with corresponding enforcement capabilities. When using an intermediary service querying with broad credentials, that service itself must ensure it does not turn into a read tool for unauthorized users.

Illustrative API example:

```text
POST /log-search
{
  "source": "billing-prod",
  "from": "2026-01-10T02:00:00Z",
  "to": "2026-01-10T02:15:00Z",
  "query": {
    "correlation_id": "req-example-17"
  }
}
```

The server must map `source` to the actual dataset, reconciling principal, grant, data window, and permitted fields. Do not trust only the source name the client sent.

If using flexible query languages, control constructs that can read other sources, subqueries, or data-access functions outside scope. When tools cannot guarantee boundaries via policies, provide query templates or narrower interfaces for corresponding user groups.

### 8.2. Derived results can also expose data

Permissions for statistics, counts, schemas, or value lists can reveal information even when raw records are hidden.

For example, permission to count by email or tenant name can show whether an account exists or a sensitive event occurred. Data scope must apply consistently to aggregations, search suggestions, and related metadata.

### 8.3. Pagination is not a new permission

Subsequent pages must continue bearing the principal's constraints and initial query scope. Do not allow a cursor to be reused by someone else to read out-of-permission results.

For result caches, partition by appropriate permission context and handle permission changes. Results generated under high privilege should not be returned to someone issuing the same query with lower privilege.

### 8.4. Live log tailing and long-lived connections

A connection opened before a grant expires can continue streaming data if the system checks permissions only at connection start.

Determine how expiration is enforced for long-lived connections: session duration limits, re-verification per supported mechanisms, or active termination upon permission revocation. If revocation latency exists, know actual limits and do not describe it as immediate.

Also check permissions for newly added sources in the stream. Permission to follow one source does not automatically expand to all sources appearing afterward.

## 9. Write permissions: protecting evidence provenance and quality

Permission to send logs does not prove all sent content is truthful.

A compromised application can emit forged events, omit real actions, or set wrong timestamps. Thus, application logs should be reconciled against audits at other boundaries when possible, such as authentication systems, PAM portals, or target resources.

### 9.1. Distinguish producer-asserted data from collector-verified data

Keep separate:

- Producer identity determined by the authenticated intake channel.
- Time the collector received the event.
- Event occurrence time asserted by the application.
- Principal performing the action per source context.
- Correlation IDs with other audit sources.

Do not let producers arbitrarily alter fields the system treats as trusted metadata. If an application sends an `actor` field, know whether it is an application assertion or an identity verified by an independent boundary.

### 9.2. Limiting log forgery and pollution

Apply appropriate schemas, size limits, and quotas. Monitor rejected, dropped, or delayed data volumes to detect collection issues.

Structured formats help separate data fields from record structure. Untrusted data must be encoded or escaped per format and display UI, avoiding an input string looking like multiple events or a fake administrative notice.

Normalization should not silently drop information needed for investigation. If keeping raw data in a separate tier, that tier also needs corresponding read permissions and retention policies.

Quotas help control overload; they do not replace source authentication. When events must be dropped, emit signals about data loss rather than a dashboard continuing to show normal status.

## 10. Export permissions

Exporting logs creates a new object with its own permission lifecycle. Revoking search permission on the source does not revoke files a user already downloaded.

An export workflow should define:

1. Requesting principal and reason.
2. Dataset, data fields, and time range.
3. Permitted data quantity or limits.
4. Approver when sensitivity level requires.
5. Job execution identity.
6. Permitted storage destination, allowed downloaders, and retention duration.
7. Evidence of creation, download, sharing, and export destruction.

### 10.1. Do not let export jobs expand scope

Jobs should not accept an arbitrary query and run it with all-privileged credentials.

Approved requests must bind to specific export content. When jobs start after a wait, apply explicit policies on grant expiration, revocation, and approval validity; do not assume request-time permissions remain valid at every subsequent moment.

If users edit filters, storage locations, or data types, the system must determine whether it remains the approved request or requires re-approval.

### 10.2. Control download endpoints and storage objects

Someone knowing a job ID is not implicitly permitted to view status or download files. Result APIs must check permissions on corresponding objects.

A signed URL can allow anyone holding the link to access within its duration and conditions. If access must bind tightly to identities or revoke per person, choose an appropriate mechanism rather than assuming signed URLs satisfy that.

Check buckets, shared folders, local downloaded copies, and transfer channels. Do not send sensitive logs via unapproved sharing locations merely because initial export was approved.

## 11. Pipeline and alerting configuration permissions

Pipelines determine which events go where and in what form. Editing pipelines can:

- Drop events carrying specific error codes.
- Route logs to storage controlled by another party.
- Remove redaction, causing sensitive data to appear in broadly read sources.
- Mislabel sources or tenants, thereby affecting authorization.
- Alter timestamps or parsers, causing investigative queries to miss events.
- Degrade quality or stop alerts completely.

Therefore, pipeline configuration permissions must be governed like application or infrastructure change privileges.

Changes should have owners, before-and-after content, justification, impact-based approval, and recovery plans. Verify with controlled test events to confirm the new route actually receives logs and does not leak data.

For alert rules, distinguish view permissions, condition-edit permissions, destination-change permissions, and rule-disable permissions. Someone handling alerts does not necessarily get to alter rules detecting their own behavior.

If alerts must be silenced temporarily during maintenance, limit scope and duration; preserve audits of the actor and auto-restore or have termination verification mechanisms per design.

## 12. Retention, deletion, and evidence preservation

### 12.1. Retention is policy, not just storage capacity

Retention durations must tie to usage purpose, sensitivity, investigative needs, and requirements applicable to the organization. There is no single day count fitting all log types.

Too short a period can make evidence vanish before incidents are detected. Keeping all data indefinitely also increases costs and data scope needing protection.

Separate policy decision-makers from principals executing data cleanup when impact requires. Cleanup jobs should hold only permissions needed for assigned datasets and conditions.

### 12.2. Deletion permissions must be examined across all paths

Do not check only the application's delete API. Examine:

- Deleting datasets, indices, buckets, or volumes.
- Editing lifecycles so data is purged early.
- Deleting archives, snapshots, or backups.
- Changing access permissions so data becomes unreadable.
- Affecting encryption keys, losing decryptability.
- Deleting or modifying metadata needed to trace data.

A deletion block in the log UI does not protect data if the same principal holds permission to destroy underlying storage.

### 12.3. Immutable storage mechanisms have concrete limits

Some systems support write-once, read-many storage or configured retention locks. Verify actual mechanisms: which objects are protected, which periods apply, who holds exception admin permissions, and which admin tiers can still intervene.

Do not infer that enabling an "immutable" feature makes every copy indestructible in every situation.

Also verify collection completeness. Uneditable storage can still miss events if upstream pipelines were turned off.

### 12.4. Retaining data for investigations

When data preservation requests exist, define datasets, time ranges, owners, hold mechanisms, and authority to release holds.

Routine retention jobs must respect hold statuses per designed mechanisms. Avoid workflows where individuals under investigation can self-release holds and delete logs.

Deleting accidentally logged sensitive data while under preservation requests must follow authorized workflows. Do not let operators arbitrarily edit evidence to "clean logs."

## 13. JIT/JEA permissions for investigations

Just-in-Time (JIT) limits how long privileges exist. Just-Enough-Administration (JEA), within this lesson's scope, aims for administrative functions just sufficient for the task.

An illustrative investigation grant can be described as:

```json
{
  "requester": "engineer-example",
  "case": "INC-example-204",
  "action": "logs.search",
  "source": "billing-prod",
  "dataWindow": {
    "from": "2026-01-10T02:00:00Z",
    "to": "2026-01-10T03:00:00Z"
  },
  "dataProfile": "operations-redacted",
  "grantExpiresAt": "2026-01-10T04:00:00Z",
  "exportAllowed": false
}
```

This is a grant description, not a body clients can self-assert and have the server trust.

The server must verify identity, assignment records, approval scope, and current policies. Expiration must be calculated using system-trusted time sources and mechanisms, not client-controlled clocks.

Workflows may include:

1. Investigator requests permission for a specific case.
2. System verifies request permission and obtains approval if needed.
3. Issue narrow grant or temporary access session.
4. Check grant when used on real APIs.
5. Expire or revoke permission and handle remaining sessions and jobs.
6. Reconcile actual activity against granted purpose.

A valid ticket does not replace access permissions. Nor should merely finding a ticket ID string in the reason field be treated as an approved request.

If the system cannot verify a grant, do not fall back to general administrative permissions. Designed error behavior and emergency paths are needed.

## 14. Auditing log management permissions

The log management system itself must record events such as:

- Granting, extending, revoking permissions, or changing privileged group memberships.
- Changing policies, pipelines, collection sources, or storage destinations.
- Altering retention, hold status, or encryption key permissions.
- Creating and downloading exports.
- Executing delete operations, including denied requests.
- Disabling, editing, or changing alert destinations.
- Using emergency access paths.
- Changing audit configuration of the logging platform itself.

A useful audit record must connect requesting principal, executing principal, action, resource, timestamp, outcome, and authorization or change reference IDs.

Do not take `actor` in the request body as trusted identity. For automation, preserve both workload identity and links to the initiating human or process when possible.

### 14.1. Separate monitoring destination from monitored permissions

If one person can edit both log data and all audits about log modification, tampering detection will be weak.

Administrative audits can be sent to a separate storage or administrative domain, with read and modification permissions designed independently. Separation must account for high-level permissions, credentials, platform accounts, and key systems; merely renaming a bucket does not prove independence.

No design is trustworthy merely because a diagram has two boxes. Check what actual principals can do in each place.

### 14.2. Do not audit by creating additional sensitive data

Queries may contain emails, customer identifiers, or case data. Query audits need sufficiency for investigation without necessarily copying all values verbatim into broadly read sources.

Record source, operation type, time range, result count, and references to protected query records. Whether to store full queries or sanitized representations must fit investigative purpose and design.

### 14.3. When auditing fails

Pre-define behavior for each operation group. For instance, changing roles or deleting evidence may require durable recording before continuing; reading logs for emergencies may need controlled alternative access paths and audit compensation.

Do not mechanically apply a "stop the entire application on any log error" rule. Distinguish business logs, mandatory audits of privileged actions, buffering mechanisms, remaining capacity, and risks of each failure behavior.

What must be avoided is permitting unlimited privileged changes while losing all trace without anyone knowing.

## 15. Practical exercise: investigating billing errors

An enterprise has:

- Billing and payroll applications in production.
- Operational logs and permission-grant audits on the same search platform.
- Separate collectors for each application.
- An archive store and a data-cleanup job.
- On-call support needing to investigate billing errors.

The initial design grants on-call staff an admin role over the entire logging platform. This role can read payroll, edit collectors, export data, and delete indices.

### 15.1. Identify the real task

The task is finding billing errors within the incident window and linking them to related requests. Most work only needs operational logs with sensitive data masked.

From there, separate needs:

| Need | Task-aligned permission approach |
| --- | --- |
| View billing errors | Read permission on exact source and data window |
| Check permission-change actions | Separate grant for relevant audits when justified |
| Obtain export for investigation | Separate export flow with controlled destination |
| Edit collector configuration | Change workflow of pipeline operators |
| Protect evidence from cleanup | Preservation request handled by authorized person |
| Purge expired data | Job holding permissions per retention policy |

### 15.2. Design execution paths

On-call staff log in with individual identities and receive temporary grants for billing. The query service applies server-side constraints and uses permissions only to needed datasets per architecture.

If export is needed, the system creates another request. Users cannot alter datasets or send files to arbitrary buckets after approval.

The billing collector uses a separate log-writing principal. On-call staff do not receive this credential. The retention job also uses a different principal and cannot independently release holds.

Administrative audits go where routine operational roles cannot delete evidence of their own permission usage.

### 15.3. Handling when a grant ends

Upon expiration, new queries are denied per policy. Tail connections are closed or handled per designed session limits.

Pending export jobs are handled per defined policy, rather than silently continuing with shared administrative credentials. Created files have separate access permissions and lifecycles; revoking source read grants must not be misreported as revoking all copies.

## 16. Testing effective permissions

Tests must pass through real APIs and execution paths. Having the UI display only certain sources is insufficient.

| Test scenario | Outcome to prove |
| --- | --- |
| Billing reader queries payroll via API | Denied or unable to access out-of-scope data |
| Principal with staging permission selects production source | Staging permission cannot read production |
| Tenant A admin swaps tenant in request | Cannot read tenant B data |
| Alters query to use another source or subquery | Data boundaries remain in effect |
| Views out-of-scope schemas, aggregates, or suggestions | No data leaked via derived paths |
| Uses another person's cursor or job ID | Cannot hijack result read permission |
| Grant expires while tailing | Connection obeys designed expiration mechanism |
| Grant revoked while export is pending | Job checked or canceled per defined policy |
| Reader requests export via direct endpoint | Cannot bypass separate export permission |
| Producer self-asserts another source or tenant | Cannot use self-asserted field to cross write boundary |
| Producer sends payload resembling an audit record | Not treated as another principal's audit |
| Operator edits filter to drop sensitive events | Change requires appropriate permission and is audited |
| Reader calls retention or index-delete API | Denied |
| Cleanup job encounters preserved set | Respects data-hold mechanism |
| Admin edits audit destination or alerts | Controlled with evidence outside corresponding self-concealment scope |
| Uses storage or key permissions for indirect destruction | Effective permissions match protection design |
| Audit store or grant checker fails | Does not auto-escalate to broad admin permission |
| Principal with valid grant executes valid query | Completes task with usage evidence |

Also test access paths via CLI, API keys, service accounts, support tools, and emergency admin sessions if they exist. A well-protected API can be bypassed if users still hold direct credentials to the datastore.

Tests that destroy data, alter keys, or change retention must use permitted test environments and objects. Do not delete real evidence merely to prove delete permissions were restricted.

## 17. Transitioning from broad to narrow permissions

### 17.1. Inventory effective permissions

List principals, groups, roles, log sources, direct access paths, export destinations, and permissions on archives, backups, and encryption keys.

Distinguish direct, inherited, and self-grantable permissions via administrative roles. A role named "read-only" does not prove a principal can only read if permissions remain at another layer.

### 17.2. Map permissions to active work

Reconcile permissions against duties: application support, security investigation, pipeline management, storage operations, and auditing.

Do not revoke in bulk without knowing fallback paths for periodic tasks or incident response. Design narrow grants, support tools, and emergency workflows before closing corresponding broad permission paths.

### 17.3. Test and observe

Test within controlled scope, including both valid and denied scenarios. Monitor incomplete tasks, unusual elevation requests, and collection data-loss incidents.

If transition exceptions exist, record owner, scope, expiration date, and closure conditions. Do not let exceptions become all-privileged accounts with no remediation plan.

### 17.4. Periodic review

Review personnel changing groups, decommissioned workloads, unused permissions, new log sources, and data changing sensitivity.

Also monitor evidence quality: latency, collection gaps, parser errors, dropped logs, and discrepancies between source and destination. Correct permissions with missing events still cause investigations to fail.

## 18. Signs needing investigation

The following behaviors may need reconciliation against operational schedules and valid cases:

- A principal begins reading many never-before-used sources.
- Queries expand sharply in time range or result count.
- Repeated attempts switching tenants, sources, or job IDs.
- Bulk exports to new destinations.
- Retention changed immediately before another privileged change.
- Collectors, parsers, redaction, or alerts disabled off-schedule.
- Permissions altered on archives, backups, or encryption keys.
- A write-only workload starts calling read or administrative APIs.
- Emergency accounts used without records or post-use reconciliation.

These signals do not by themselves prove an attack. They are starting points to check identities, granted scope, related changes, and evidence across multiple sources.

When write or query credential compromise is suspected, check where the credential was used, data that could have been exported, and pending jobs. Revoking credentials is one step; it neither restores deleted evidence nor pulls back downloaded files.

## 19. Self-practice exercise

You are tasked with designing log permissions for an application with three environments and multiple tenants. Support needs to troubleshoot errors for assigned tenants; security needs case-based investigation; platform manages pipelines.

Describe:

1. Which data and actions must be classified.
2. Which identities may write, read, export, modify configs, and purge data.
3. How the server reliably determines tenant and environment.
4. Two time limits of an investigation grant.
5. How to control live tailing, cursors, and export jobs after revocation.
6. Who may change retention, release holds, and affect keys.
7. Where audits of log management privilege usage are stored.
8. Direct tests capable of detecting permission-bypass paths.

A good answer does not consist solely of a role table. It must connect each permission to tasks, enforcement boundaries, and verification evidence.

For example, "support views only assigned tenants" is insufficient. Explain the assignment mapping source, where scope applies, how aggregates are handled, and what prevents an API request from altering the tenant.

## 20. Completion criteria

Log management permission design meets objectives when it can be proven that:

- Log data and administrative impacts are classified.
- Read, write, export, configuration, retention, and destruction permissions are examined separately.
- Principals hold just enough permission for applications, environments, tenants, and duties.
- Human and workload identities are attributable, and credentials are lifecycle-managed.
- Scope is enforced at appropriate APIs or data tiers, covering derived results as well.
- Temporary permissions have verified expiration and revocation across long-lived sessions and async jobs.
- Exports, archives, and backups have separate permissions and lifecycles.
- Changing pipelines, retention, keys, alerts, and auditing cannot become activity-concealment paths.
- Administrative evidence is protected from the very permissions being monitored within realistic design limits.
- Testing proves both valid tasks and out-of-scope requests.

Managing logs in PAM is managing observability and the ability to affect evidence. Sound permissions help assigned staff find needed information while keeping clear who accessed data, who modified the system, and what evidence remains for inspection.
