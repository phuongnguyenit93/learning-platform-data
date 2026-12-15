# PAM Admin Logs

## 1. Why Log Administrative Activity on the PAM System Itself?

Privileged Access Management (PAM) governs sensitive rights: who may retrieve credentials, open administrative sessions, execute tasks with elevated privileges, and use those privileges for how long. Yet PAM itself also has administrative accounts, policies, vault configurations, connectors, approval mechanisms, and evidence storage settings. Anyone modifying those components can affect many target systems at once.

Therefore, beyond knowing what an engineer did on a server, an organization must be able to answer: **who changed how PAM permits, limits, and logs that activity?**

For example, an SSH session may completely comply with policy at access time. Five minutes before that session, however, an administrator removed the approval requirement and disabled session recording for the production server group. Looking only at session logs, investigators would miss the change that enabled the access.

PAM admin logs are the audit trail of activity on the **PAM management plane**. In this lesson, “admin” encompasses human administrators, service accounts, pipelines, and API clients capable of altering platform configuration or permissions—not only users logging into the admin UI.

Learning objectives:

- Distinguish PAM admin logs from credential access logs, session logs, and operational logs.
- Identify administrative operations that require evidence.
- Design events indicating subject, change, outcome, and approval chain.
- Protect logs against modification, deletion, collection disablement, and read-privilege abuse.
- Use admin logs to detect dangerous changes and reconstruct an investigation scenario.

## 2. Boundaries of Admin Logs

A PAM platform typically emits multiple event groups. They complement one another without replacing one another.

| Log Group | Key Question | Examples |
|---|---|---|
| Admin audit | Who changed PAM governance mechanisms? | Edit JIT policy, assign vault admin role |
| Credential access | Who requested or used a secret? | Credential checkout, dynamic credential request |
| Session audit | Who opened a session and what happened inside? | Open RDP session via broker, attach session recording |
| Authentication | How was the subject authenticated? | Login, failed step-up authentication |
| Operational log | How is the platform operating? | Collector failed to connect to log destination |
| Target system log | What did the target resource actually receive and execute? | OS recorded admin group modification |

A single event may span multiple groups. Logging into the admin console is an authentication event while also providing critical context for subsequent admin actions. Reading a recovery credential for PAM maintenance can simultaneously be secret access and a sensitive platform admin activity.

Do not lump everything into an overly broad “admin activity” type. Classify clearly enough for investigators to tell whether it was a **login**, a **change request**, an **applied change**, or merely a **denied attempt**.

### 2.1. Account Name Does Not Determine Event Type

An account named `pam-admin` opening a session to an application server does not turn that entire session into a PAM configuration log. Conversely, a service account named `automation-reader` that holds policy-edit rights still produces admin activity when calling the policy update API.

Classify by **action and impacted object**, combined with actual privileges at action time. Do not infer solely from current username or role label.

### 2.2. PAM Does Not Automatically See Every Change Outside Itself

If a server administrator edits configuration files or databases directly without going through PAM APIs, the application may not emit the same event types as console changes.

Consequently, evidence scope must encompass the administrative paths that actually exist:

- Web console and management APIs.
- CLI, maintenance tools, and automation.
- Operating system, database, and platform running PAM.
- Infrastructure storing session recordings, audit stores, and backups.
- Identity providers or group management systems if they determine PAM admin rights.

Application-layer admin logs are one part of the evidence chain. They do not by themselves prove no changes occurred at lower layers.

## 3. Administrative Activities Requiring an Audit Trail

Do not log only successful changes. A denied request, an audit data export, or an operation altering logging settings themselves can all be significant.

### 3.1. Administrative Identities and Privileges

Events to consider include:

- Creating, disabling, restoring, or deleting administrative accounts.
- Assigning or revoking admin roles; modifying tenant, vault, or resource group scopes.
- Changing groups mapped from the identity provider.
- Creating API clients; altering permissions or ownership of automation identities.
- Modifying MFA requirements, federation mechanisms, or fallback login paths.
- Activating and terminating JIT admin privileges.
- Using break-glass accounts or procedures.

When logging role assignments, store the role and scope at that moment. A record saying only “user updated” fails to show whether the person just received report-reading rights or full vault admin rights.

### 3.2. Grant Policies and Session Controls

Changes directly affecting least privilege and JIT/JEA must be observable:

- Grant durations, concurrent session limits, allowed scripts or tasks.
- Approval requirements, approvers, and approval tiers.
- Device conditions, source network conditions, or authentication assurance levels.
- Credential masking mechanisms, file transfer, clipboard, or connection forwarding restrictions.
- Session recording requirements and behavior when the recording service is down.
- Exceptions for accounts, user groups, or resource groups.
- Automatic expiration and revocation rules.

Distinguish editing a draft policy from activating a policy for production. These two events carry different impact levels.

### 3.3. Vaults, Credentials, and Connectors

Examples of admin activities to log:

- Creating, changing owners, or altering scopes of vaults.
- Onboarding, regrouping, or offboarding privileged accounts.
- Changing rotation schedules, reconciliation mechanisms, or credential verification configs.
- Creating, editing, or disabling connectors and modifying target system scopes.
- Changing how applications retrieve secrets.
- Updating key references, certificates, or data protection settings.

**Logging secret-change activity does not mean logging secret values.** Logs can indicate which credential changed, which version activated, the outcome, and who performed it—never containing the new password, private key, or token.

### 3.4. Audit, Data, and Recovery Policies

This category is especially sensitive because it can impair the ability to prove all other activities:

- Enabling, disabling, or changing audit logging scope.
- Changing log destinations, transport authentication configs, or event filters.
- Modifying retention periods, deletion permissions, storage locks, or legal holds if present.
- Deleting, exporting, downloading, or changing read rights for logs and session recordings.
- Performing backups, restores, and configuration recovery.
- Upgrading, rolling back versions, or changing PAM cluster settings.
- Altering time settings, certificates, or evidence-protection keys.

Audit reading and exporting also require control: logs can reveal infrastructure topology, administrator identities, and incident details. Do not assume someone permitted to read reports should also download all raw records.

## 4. What Must an Admin Event Say?

Six questions can evaluate a record:

1. **Who** performed it, and if automation, on whose behalf?
2. **What** was done via console, API, CLI, or maintenance path?
3. **What was impacted**, with what scope and object version?
4. **What changed**, detailed enough for investigation without exposing secrets?
5. **What was the actual outcome**, applied or merely accepted?
6. **Under what privilege and approval**, at execution time?

### 4.1. Core Fields

| Group | Illustrative Fields | Meaning |
|---|---|---|
| Event identification | `event_id`, `event_type`, `schema_version` | Identify, classify, and parse structure accurately |
| Emitter | `source.instance_id`, `source.epoch`, `source.sequence` | Distinguish nodes and track gaps when source supports sequences |
| Timestamps | `occurred_at`, `received_at` | Separate occurrence from collector receipt |
| Subject | `actor.subject_id`, `actor.type`, `actor.session_id` | Stable identity and executing session |
| Delegation | `initiated_by`, `delegated_by` | Trace request origin when delegation exists |
| Access context | `channel`, `client_id`, `source_address`, `auth_context` | Execution path and relevant auth state |
| Target object | `resource.type`, `resource.id`, `resource.scope` | Impacted object and scope |
| Operation | `action`, `changed_fields` | Action with clear semantics |
| Outcome | `outcome`, `reason_code`, `effective_revision` | Processing state and reason |
| Linkage | `request_id`, `change_id`, `approval_id`, `job_id` | Connect request, approval, and execution |
| Verification | `integrity`, `export_batch_id` if any | Reference verification mechanisms or evidence packages |

This is an illustrative design model, not a mandatory schema for any specific product.

Not every system supports every field. Unsupported fields must be explicitly marked missing or not applicable; never auto-fill “MFA=true,” user machine address, or initiator identity without evidence.

### 4.2. Identities Must Be Durable Enough for Future Investigations

Display names and emails can change; accounts can be deleted. Therefore, preserve stable subject IDs alongside an appropriate snapshot of the display name at event time.

In multi-tenant or multi-directory environments, `subject_id=1042` may not be unique. Include the identity issuer or namespace and relevant tenant.

For automation, distinguish:

- The API client actually calling PAM.
- The pipeline or job generating the request.
- The launcher or approver if reliably recorded by the source system.
- The effective identity PAM used to make the decision.

Do not accept a client-supplied HTTP header as reliable proof of “the person behind it.” Delegated identities must be bound by proper authentication and authorization mechanisms.

### 4.3. HTTP-Layer Success Does Not Mean the Change Took Effect

An API may accept a request and enqueue it. Returning “accepted” does not prove the policy was applied.

State transitions can be separated as follows:

~~~text
Request received
        |
        v
Check privileges and conditions
        |
        +---- denied ----------> DENIED
        |
        v
Pending approval / pending execution
        |
        +---- error -----------> FAILED
        |
        v
Change committed ----------> APPLIED
        |
        v
Distributed to nodes ------> DEPLOYMENT_COMPLETED / PARTIAL / FAILED
~~~

State names depend on design. The core rule is never collapsing “valid request,” “committed,” and “all nodes running new config” into a single outcome when they are actually separate steps.

If a bulk update succeeds for only part of the objects, logs must reflect partial outcomes or link to a corresponding protected detail report.

## 5. Policy Change Event Example

Suppose `policy-prod-ssh` is edited to lower maximum JIT duration from 60 minutes to 30 minutes. Duration values are non-secret, so the diff can be logged directly.

~~~json
{
  "schema_version": "1",
  "event_id": "evt-7c1b9f23",
  "event_type": "pam.admin.policy.change.applied",
  "occurred_at": "2026-11-20T03:15:08.210Z",
  "source": {
    "instance_id": "pam-control-02",
    "epoch": "boot-31",
    "sequence": 48291
  },
  "actor": {
    "type": "human",
    "issuer": "identity-example",
    "subject_id": "user-184",
    "display_name": "quantri.a",
    "session_id": "admin-session-8f2",
    "effective_role": "policy-editor"
  },
  "channel": "admin-api",
  "auth_context": {
    "assurance": "step-up-verified",
    "authentication_event_id": "auth-64e"
  },
  "resource": {
    "type": "access-policy",
    "id": "policy-prod-ssh",
    "scope": "production/linux"
  },
  "action": "update",
  "change": {
    "previous_revision": 17,
    "effective_revision": 18,
    "changed_fields": [
      "jit.maximum_duration_minutes"
    ],
    "safe_diff": {
      "jit.maximum_duration_minutes": {
        "before": 60,
        "after": 30
      }
    }
  },
  "outcome": "APPLIED",
  "request_id": "req-3e1",
  "change_id": "change-826",
  "approval_id": "approval-551"
}
~~~

Source address, collector receipt timestamp, and collection pipeline tags can be added in an envelope at ingestion. Distinguish fields emitted by the origin application from fields added by the collector.

The record above is useful because it connects to:

- Authentication event `auth-64e`.
- Change request `change-826`.
- Approval decision `approval-551`.
- Policy revisions 17 and 18.
- Events distributing revision 18 to nodes.
- Administrative sessions initiated after the new revision took effect.

An `approval_id` present in JSON does not by itself prove the change was properly approved. Verify that the approval binds to the exact change content, scope, and revision—not an arbitrary ticket typed into a reason box.

### 5.1. When Changes Involve Secrets

For example, rotating a connector's credential should contain only safe metadata:

~~~json
{
  "event_type": "pam.admin.connector.credential.changed",
  "resource": {
    "type": "connector",
    "id": "connector-inventory-03"
  },
  "change": {
    "changed_fields": [
      "authentication.credential_reference"
    ],
    "secret_material_logged": false,
    "credential_version_after": "credential-version-12"
  },
  "outcome": "APPLIED"
}
~~~

This is an illustrative body omitting envelope fields, not a complete event replacing the schema above.

Never log old/new passwords, bearer tokens, session cookies, private keys, recovery codes, or raw request payloads. Nor assume hashing passwords before logging is safe: derived data can still create risks and is usually unnecessary for audit goals.

For configuration objects holding both public data and secrets, use an allowlist of loggable fields. Masking strings named “password” alone can miss secrets inside URLs, headers, or differently named fields.

## 6. Logging Clear Changes Without Turning Logs into a Sensitive Data Store

### 6.1. Store Controlled Diffs

“Updated configuration” is usually too little information. Storing the entire request body is usually too much.

A practical design is:

1. Identify object types and configuration fields permitted to appear in logs.
2. Record changed field names, before/after revisions, and safe diffs.
3. For secret fields, record only that they changed alongside version references if appropriate.
4. If full snapshots are needed for recovery, store them in a separate protected store and reference them in logs.

Protect both before and after values. A rotated credential may still remain valid elsewhere or during a transition window.

### 6.2. Bind Changes to Approvals

A trustworthy chain must link:

~~~text
Proposed change content
            |
            v
Approved version / content digest
            |
            v
Approver identity and decision
            |
            v
Operation applying that exact content
            |
            v
Effective revision and distribution result
~~~

If the executor edits the payload after approval, the system must detect the difference or require re-approval per policy. Logs should help distinguish “a ticket existed” from “this exact change was approved.”

For emergency changes, evidence can follow a separate break-glass procedure: reason, triggerer, scope, expiration, and post-incident review. Never synthesize fake approval records to make emergency procedures look like normal procedures.

### 6.3. Protect Log Formatting

Object names, change reasons, and error messages may contain user-supplied data. If written directly into line-oriented logs, newlines or delimiters can make one request appear as multiple events.

Use structured serializers, escape data properly for the format, enforce field length limits, and explicitly flag truncation. Never truncate `event_id`, identities, or outcomes while still treating the event as complete.

Error messages should suffice for investigation without arbitrarily dumping stack traces, connection strings, or credentials into general audit streams. Diagnostic details, if needed, belong in operational logs with different access controls.

## 7. Collecting Logs in Ways Hard for PAM Admins to Conceal

A collection pipeline can be organized as follows:

~~~mermaid
flowchart LR
    A[Console / API / automation] --> B[PAM control plane]
    B --> C[Audit events and durable queue]
    C --> D[Collector or forwarding pipeline]
    D --> E[Admin-separated audit store]
    E --> F[Search index / SIEM]
    E --> G[Investigative evidence packages]
    B --> H[Audit health monitoring]
    D --> H
    E --> H
    H --> I[Operational and security alerts]
~~~

This diagram describes an architectural goal; not every PAM automatically deploys in this exact layout.

### 7.1. Bind Event Recording to Changes

If an application updates policy successfully and then “tries to write a log,” a process crash between the two steps can lose evidence.

Depending on platform capabilities, design so changes and audit trail creation are reliably bound—for example, saving an audit record or durable outbox in the same transaction as the change, then forwarding independently. In distributed systems, steps outside the same transaction still need dedicated states and reconciliation.

Never assume placing a log statement right after an update call guarantees auditing.

### 7.2. Separate Source Admin Rights from Evidence Store Rights

A permission model can include:

| Role | Appropriate Permissions | Constraints to Consider |
|---|---|---|
| PAM operations admin | Manage PAM config within assigned scope | Cannot delete evidence in independent store |
| Audit writer | Submit events into collection pipeline | Cannot arbitrarily modify or query stored logs |
| Logging operator | Manage collectors and storage | Cannot grant self production access via PAM |
| Auditor / investigator | Read, search, export data within scope | Cannot modify policies or log contents |
| Sensitive-change approver | Approve per assignment | Avoid self-approving own changes when policy requires SoD |

This is a target model. Root privileges, cloud admin privileges, or encryption-key privileges can still affect evidence. Evaluate actual administrative paths rather than concluding logs are safe merely because the PAM UI lacks a “delete” button.

### 7.3. Integrity Does Not Equal Completeness

Append-only storage, retention locks, signatures, or hash chains can assist tamper detection or restriction after writing, depending on implementation. Yet an intact log chain does not prove every event that should have emitted was actually created.

Distinguish four properties:

- **Completeness:** whether activities in audit scope generated events and reached the destination.
- **Integrity:** whether stored data was altered or deleted outside procedure.
- **Provenance:** basis for identifying which component emitted the event.
- **Availability:** whether evidence can be searched, read, and exported during investigations.

A hash file stored right beside a log file where the same admin can alter both provides limited protection. If signatures or verification proofs are used, key custody, checkpoint storage, and verification privilege separation are all part of the design.

Even strong verification mechanisms do not guarantee emitter content is truthful if the emitter itself was compromised. Therefore, reconcile against identity logs, infrastructure logs, and target systems.

### 7.4. Prevent Log Loss and Manage Duplicates

Forwarding pipelines may retry and resend the same event. Keeping `event_id` stable across deliveries lets receivers identify duplicates. Never generate a new business event for each retry and miscount it as multiple policy changes.

If sequences are used, understand their scope: per node, stream, partition, or boot epoch. Do not compare two sequences from two independent sources and conclude logs were lost.

A sequence gap is a signal for reconciliation, not automatic proof someone deleted logs. Causes can also include filter routes, source restarts, or platform sequence allocation mechanics.

## 8. When Logging Fails, What Must PAM Do?

There is no universal answer of “always halt everything” or “always proceed.” Decisions must tie to operation risk and availability requirements.

Distinguish at least two situations:

1. Immediate delivery to SIEM fails, yet PAM still persists durably and the queue has capacity.
2. Unable to create or durably persist the audit record at the source.

These two situations represent different levels of evidence loss.

An illustrative policy:

| Condition | Illustrative Handling |
|---|---|
| SIEM sink slow, durable queue healthy | Proceed per policy, alert on latency, controlled retries |
| Queue nearing full | Early alert, prioritize pipeline recovery, restrict admin actions per defined thresholds |
| Unable to save audit for high-risk change | Block change per policy or use pre-defined emergency workflow |
| Audit pipeline disabled without authorization | Alert via independent channel and investigate |
| Logging recovery needed during incident | Use recovery runbook and record independent evidence to avoid circular dependencies |

A policy helps only if operators know it before an incident and have tested it in an appropriate environment.

A change disabling auditing must not be logged solely into the very audit stream just disabled. Independent evidence and signals are needed: external config monitoring, forwarding pipeline status, or related infrastructure events.

Metrics to monitor include forwarding latency, oldest unsent event age, queue utilization, error counts, dropped events, and integrity verification status. A heartbeat alone only proves a component is still sending heartbeats; it does not prove the business audit path is complete.

## 9. Time, Versions, and Investigating Action Chains

### 9.1. Preserve Both Source Time and Receipt Time

`occurred_at` and `received_at` serve two distinct purposes:

- Source time describes when the source recorded the event.
- Receipt time shows when evidence reached a collection point.

Use formats with explicit timezones, typically normalized to UTC on storage and rendered per user needs. When clock skew or delayed collector receipt occurs, preserve that metadata rather than silently altering original timestamps.

Sorting solely by timestamp can misorder events, especially in multi-node clusters. Combine `request_id`, revisions, properly scoped sequences, and causal links between events.

### 9.2. Preserve Effective Policy Versions

When investigating yesterday's access session, current policy does not necessarily match the policy active when the session began.

You must be able to link a session or grant decision to the revision active when the decision occurred. If changes happen mid-session, determine how the product applies policy to running sessions and check corresponding revocation or update events.

Never conclude access was “compliant” merely by comparing an old session against today's configuration.

### 9.3. Restores Can Also Alter How Evidence Is Read

Restoring PAM from backup can revert configuration to an older revision or reset local identifier sequences. Require restore events, backup source, restore scope, and appropriate epoch identifiers.

Logs already shipped to an independent store must be preserved during PAM restores. Never use a config rollback as justification to delete traces of changes that happened after the backup.

## 10. Detections from Admin Logs

Do not alert blindly on every admin action. Identify actions or action sequences significant to PAM control mechanisms.

### 10.1. Changes That Weaken Controls

Examples requiring contextual evaluation:

- Disabling session recording for a sensitive resource group.
- Removing approval requirements or lowering authentication levels for high privileges.
- Expanding JEA scope or significantly increasing JIT durations.
- Granting global administrative roles to new accounts.
- Changing audit destinations, lowering retention, or altering log deletion rights.
- Creating broadly privileged API clients and using them immediately afterward.

An illustrative rule in pseudocode:

~~~text
WHEN receiving policy.change.applied event:
    read safe diff and impacted scope

    IF changed_fields contains session.recording.required
       AND before value == true
       AND after value == false
       AND scope belongs to sensitive resource group:
        create investigative signal
        attach actor, change_id, approval_id,
               previous_revision, effective_revision
~~~

This is illustrative logic, not syntax for a specific SIEM. Handle missing fields: absence of `safe_diff` cannot be treated as proof that values stayed unchanged.

### 10.2. Change-Then-Access Chains

Individual actions may look valid while the sequence creates high risk:

~~~text
Grant policy edit rights
    -> disable approval requirement for production group
    -> issue JIT grant
    -> open privileged session
    -> restore original policy
~~~

Restoring the policy does not erase the impact of the exception window. Alerts should link actor, object, scope, and delegation relationships—not merely match usernames.

For instance, the policy editor is a pipeline while the pipeline launcher is the person opening the session. Comparing only `actor.subject_id` across two events can miss that relationship. If the system lacks evidence of the launcher, explicitly surface that limitation instead of guessing.

### 10.3. Failed Activity Is Also Valuable

Multiple denied admin role assignments may indicate an account misunderstanding permissions, broken automation, or privilege probing.

Aggregate by subject, action type, and scope within a time window. However, throttling or aggregating events to avoid overload must be carefully designed: preserve counts, time spans, grouping criteria, and investigative data; never silently drop all denials.

### 10.4. Valid Exceptions Should Not Become Blind Spots

A change with a ticket inside a maintenance window may lower priority, yet does not automatically become benign. Verify exact scope, executor, content, and approved duration.

Exceptions should have owners and expirations. Do not permanently suppress alerts for all activities of an admin account merely because that account frequently makes changes.

## 11. Realistic Scenario: A Valid Session After a Dangerous Change

A company uses PAM to grant temporary SSH access to production servers. Initial policy requires manager approval and session recording.

On an illustrative day, collected events show:

| UTC Time | Event | What to Verify |
|---|---|---|
| 09:00 | `user-184` activated policy editor privilege | Who approved, what scope and duration? |
| 09:03 | Policy revision 42 removed approval requirement | Was the exact content approved? |
| 09:04 | Revision 42 applied to relevant brokers | Which nodes took effect? |
| 09:06 | `user-184` received JIT grant for production group | Which revision did the decision use? |
| 09:07 | SSH session opened via PAM | Which target account and server? |
| 09:12 | Policy changed back to require approval | Config change only, or were active grants also revoked? |

An investigative approach:

1. Preserve admin, authentication, grant, and session records across the relevant timeframe.
2. Check provenance, latency, and missing-event indicators for each pipeline.
3. Determine whether policy editor privilege came from direct assignment, identity group, or JIT.
4. Compare revisions 41, 42, and the restorative revision, focusing on impactful diffs.
5. Reconcile approval against the exact payload of revision 42.
6. Link the grant decision and SSH session to the policy version actually evaluated.
7. Check credentials, entitlements, or sessions still active after policy restoration.
8. Reconcile target system logs to identify executed actions and real impact.

Do not conclude solely from “session started successfully.” That outcome shows the access mechanism accepted the session, not that modifying the acceptance mechanism was valid.

Nor conclude the user acted maliciously solely from a suspicious sequence. Logs establish grounds for investigation; conclusions require examining approvals, emergency context, in-session activity, and target-side evidence.

## 12. Retention, Access, and Evidence Export

### 12.1. Choose Retention Based on Real Needs

Do not apply an arbitrary retention number across all log types. Retention must satisfy investigative needs, change lifecycles, late-detection windows, internal rules, and organizational obligations.

Tiering can be used:

- Fast-lookup data for operations and alerting.
- Long-term archives for reconciliation and investigations.
- Preserved evidence packages for specific incidents.

Clarify which data is raw versus normalized or summarized. A dashboard counting events does not replace detailed records when proving who altered which policy.

### 12.2. Audit Read Access Is Also a Sensitive Privilege

Control by role and scope: an operator for one tenant should not automatically read another tenant's audits. When broad access is required for an investigation, grant it temporarily per procedure and log usage.

Bulk exports, access permission changes, and scheduled deletions require audit trails. Never let application administrators delete logs of their own data-deletion actions.

### 12.3. Evidence Packages Must Preserve Context

An investigative export package should record:

- Source scope and query time range, including timezone.
- Search criteria, filters, and known limitations.
- Record count, schema version, and normalization method.
- Raw data copies or reliable references to raw data.
- Hashes or verification data for exported files.
- Exporter, export time, purpose, and controlled storage location.
- Subsequent handoffs and handling of the evidence package.

Hashes help detect changes to a file relative to recorded values. They do not by themselves prove the export query retrieved complete data, source timestamps were accurate, or original contents were truthful.

If redacting data when sharing, preserve protected originals and explicitly document what the shared copy transformed. Never label a field-stripped copy as “original.”

## 13. Practice Exercise with Synthetic Data

Practice in a test environment or with synthetic event sets; never disable logging or lower production controls to generate training data.

### 13.1. Scenario Setup

Assume the following objects:

- Two identities: `user-policy-01` and `user-approve-02`.
- One automation identity: `svc-policy-deploy`.
- Policy `policy-lab-linux`, initial revision 10.
- A collection pipeline carrying source time, receipt time, and event identifiers.
- An evidence store where PAM admins lack permission to alter received records through the PAM admin UI.

Create a synthetic event sequence:

| No. | Event | Result |
|---|---|---|
| 1 | User proposes lowering JIT from 60 to 30 minutes | Request created |
| 2 | Another person approves exact payload | Valid approval |
| 3 | Automation applies revision 11 | APPLIED |
| 4 | Attempt to remove session recording without permission | DENIED |
| 5 | Resend of event #3 due to collector retry | Same `event_id` |
| 6 | Change log forwarding target per test request | Config change trail exists |
| 7 | One event arrives late due to pipeline interruption | `received_at` significantly later |
| 8 | Grant entitlement under revision 11 | References exact revision |

### 13.2. Tasks

1. Find all applied admin changes, separated from pending and denied requests.
2. Link the revision 11 application event to proposer, approver, and executing automation.
3. Identify the duplicate of event #3 while preserving delivery-attempt traceability.
4. Detect the attempt to disable session recording even though it failed.
5. Compute latency of the late-arriving event using the two timestamp fields.
6. Identify which event impacts audit collection capability itself.
7. Verify data contains no passwords, tokens, cookies, or secret payloads.
8. Export a small evidence package, documenting filters and data limitations.

### 13.3. Expected Outcomes

Learners must distinguish:

- **Proposer**, **approver**, and **executor** are three distinct roles.
- A `DENIED` request did not alter policy yet still carries security significance.
- Two deliveries with the same `event_id` are not automatically two business changes.
- Late arrival does not mean late occurrence.
- A log pipeline target change must be monitored even when approved.
- Missing approval or revision fields must be recorded as evidence limitations; never auto-fill synthetic data.

If testing collection outages in the lab, observe actual queue, alert, and failure-policy behavior. Never mark “audit complete” merely because a few records still appeared after the outage.

## 14. Common Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Logging only admin logins | Unknown what admins changed | Log actions and impacted objects |
| Logging only “configuration updated” | Hard to determine impact | Log changed fields, revisions, and safe diffs |
| Storing raw request bodies verbatim | Can leak secrets and sensitive data | Use audit schemas with allowlisted fields |
| Using display name as sole identifier | Hard to trace after renames or deletions | Preserve stable IDs and namespaces |
| Treating HTTP accepted as APPLIED | False conclusions about actual changes | Log processing states and final outcomes |
| Same admin controls PAM and all logs | Capable of hiding trails | Separate privileges and evidence stores per real architecture |
| Shipping logs out without queue monitoring | Silent log loss or late detection | Monitor latency, capacity, and forwarding errors |
| Relying solely on hashes to assert completeness | Misses events never emitted | Reconcile pipelines, sources, and independent data |
| Using current policy to judge old sessions | Misjudges privileges at access time | Retain effective revisions and link decisions |
| Suppressing alerts for all ticketed changes | Exceptions become blind spots | Verify exact content, scope, and expiration |
| Auditing only console, ignoring API and maintenance | Admin paths lack evidence | Inventory all supported change paths |
| Disabling auditing to fix audit pipeline without runbook | Loses evidence during recovery | Prepare independent logging channel and post-incident reconciliation |

## 15. Self-Check Questions

**1. With full SSH session logs available, why do we still need PAM admin logs?**

Session logs show activity inside the session. Admin logs explain why the session was allowed, who changed policies, privileges, or logging requirements beforehand. The two evidence groups answer different questions.

**2. Does a change carrying an `approval_id` guarantee valid approval?**

No. Reconcile the approval against exact content, scope, approver, and application time. A free-text ID alone does not prove that relationship.

**3. Should both old and new passwords be logged to prove successful rotation?**

No. Log credential identifier, version, rotation outcome, and related verification events per platform capabilities. Never put secret values into logs.

**4. Does an append-only log store prove no events were lost?**

No. That relates to protecting data after writing. Completeness must be evaluated via emission scope, forwarding pipelines, reconciliation, and audit health monitoring.

**5. Does a SIEM disconnect always force halting all admin changes?**

There is no universal rule for every system. Know whether the source still persists durably, change risk level, queue capacity, and approved policy. Losing source-side audit persistence is more severe than an analytics sink temporarily not receiving data.

**6. Does restoring a policy to its initial config prove the incident ended?**

No. Issued grants, credentials, or running sessions may require separate handling. Check revocations and residual impacts per actual mechanics.

**7. What makes a PAM admin log genuinely useful?**

Being able to link identity, privileges at action time, change content, approval, effective revision, and actual outcome—while having grounds for provenance, integrity, completeness, and evidence limitations.

PAM admin logs must help readers reconstruct how privileged mechanisms changed. Only when linked with authentication, grant, session, and target system logs does an organization gain the basis to evaluate both privilege usage and who altered the rules governing that usage.
