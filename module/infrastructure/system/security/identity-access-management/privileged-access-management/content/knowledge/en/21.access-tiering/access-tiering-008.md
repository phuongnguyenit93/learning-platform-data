# Separating audit admins in the access tiering model

## Lesson objectives

In Privileged Access Management (PAM), operators can alter servers, use privileged accounts, or modify access configurations. If the same administrative privilege also allows deleting evidence and self-certifying that one's own activity was appropriate, independent audit value degrades.

In this lesson, **separating audit admins** means separating permissions to execute and administer privileged operations from permissions to review, manage, and protect evidence of those operations. Separation must examine humans, identities, roles, systems, and indirect control paths.

After this lesson, you will be able to:

- Distinguish operators, audit reviewers, and evidence-platform administrators.
- Design least-privilege permissions for each role within tiering scope.
- Identify paths to alter or destroy evidence via configuration, storage, IAM, and encryption keys.
- Protect log collection and session recording pipelines while supporting operational work.
- Handle exceptions, logging outages, and small-team independence constraints.
- Produce evidence to verify that separation is effective.

The roles, data structures, and scenarios below are design illustrations. Map them to actual product capabilities and policies.

## 1. The problem is more than one person having two account names

Suppose an administrator opens a PAM session, modifies a server configuration, and can then:

- Delete the session recording.
- Shorten log retention.
- Disable the collection source.
- Add themselves to the audit group.
- Edit reports to omit relevant events.

If verification relies solely on data that person controls at will, the organization struggles to verify what occurred and how procedures were followed.

Creating separate `admin` and `auditor` accounts for the same person can help separate sessions, purposes, and trails. It does not by itself create an independent reviewer if that person still controls both roles.

A design must answer separately:

1. Who can execute changes?
2. Who can decide on granting access?
3. Who can inspect evidence?
4. Who can destroy, alter, or change how evidence is generated?
5. Who can re-grant the permissions above to themselves?

The answers uncover real conflicts rather than merely checking group names.

## 2. Distinguishing audit and admin role types

### 2.1. Asset or workload administrator

This person operates servers, applications, or infrastructure within assigned scope. They may need to view operational logs for diagnostics.

Separation should not be misread as “admins cannot read any logs”. Distinguish logs serving permitted work from administrative rights over the entire evidence record and permissions to erase trails.

### 2.2. PAM administrator

This role may manage integrations, session settings, policies, technical accounts, or access paths.

Depending on the product, a global administrative account may simultaneously control auditing. Evaluate that permission rather than assuming PAM separates roles fully by default.

If a sensitive capability cannot be separated inside the product, document the limit and add controls at another layer where appropriate.

### 2.3. Audit reviewer

Reviewers inspect approval decisions, grants, sessions, configuration changes, and revocations. This role typically needs scoped read access and conclusion-recording capabilities.

Do not assume reviewers need rights to modify policies, retrieve credentials, open administrative sessions, or alter retention periods.

Read access to evidence can also be very sensitive. Session recordings may contain customer data, displayed secrets, or infrastructure details, so “read-only” does not automatically mean low-risk.

### 2.4. Evidence-platform administrator

This role operates systems that ingest, store, index, back up, or export evidence.

That person is not necessarily the one drawing audit conclusions. They may also hold capabilities affecting data integrity and availability.

Actions such as changing retention, deleting stores, altering collection routing, and rotating/changing related keys must be separated or controlled. Do not treat them as ordinary readers simply because the system they run is named “audit”.

### 2.5. Sensitive-change approver

Some changes require an independently authorized approver—for instance, shortening retention or granting broad access to the evidence store.

This role should review exact scope, impact, and conditions. Two approval steps performed by the same individual do not create independent two-person control.

## 3. Separation of duties in the context of tiering

Tiering restricts where an identity may administer and which scopes it can control. Audit/admin separation adds another dimension: whoever holds execution rights cannot simultaneously hold unilateral control over all evidence of that execution.

The two dimensions do not replace one another.

- A Tier 1 server administrator may operate only their own service.
- A reviewer may read evidence spanning multiple services without administering them.
- An evidence-store operator can impact data across multiple tiers and therefore must be protected commensurate with actual capability.

Tier names vary by organization. Do not assume a logging system is Tier 0 solely because it is important, nor assume it is an ordinary system merely because it runs no business applications.

Examine:

- In which scope does it hold permissions to edit policies or identities?
- Can it control agents, brokers, or source machines?
- Which tiers' secrets or data can it read?
- Who can administer its host, virtualization platform, backups, and keys?

A read-only audit tool carries a different risk profile from a platform that both collects logs and pushes privileged configurations. Classification must reflect that difference.

### Control paths to evaluate

```text
Operator -> PAM -> Target asset
             |
             v
      Events / session recordings
             |
             v
     Ingestion and evidence store
             |
             v
         Audit reviewer

Indirect paths:
IAM / permission groups -> who can edit or read
Storage / backups       -> whether data persists or is lost
Encryption keys         -> whether data remains readable
Source configuration    -> whether evidence is generated and sent
```

Separating rights in the audit UI while leaving the same admin with full rights on the host or storage store may still miss the goal.

## 4. Building a permission matrix from concrete actions

An illustrative matrix:

| Action | Asset operations | PAM administration | Audit review | Evidence-store operations |
|---|---|---|---|---|
| Open target admin session | Per grant and scope | Not by default | Not by default | No |
| Edit access policies | Not via target ops rights | Per assigned role | No | No |
| View asset operational logs | Per need and scope | Per support duty | Per review scope | Per permitted task |
| View sensitive session recordings | Separate permission when needed | Not full by default | Constrained read right | Not content-viewing by default |
| Export evidence packages | Separate right with justification | Not by default | Per case and export control | Per approved task |
| Change retention or delete held data | No | Not by default | No | Through separate authority and mechanism |
| Grant audit or store-admin roles | Cannot self-grant | Cannot self-grant out of scope | No | Cannot self-grant out of scope |

The matrix is a starting point. Phrases like “per scope” must be concretized into resources, actions, conditions, and durations.

### 4.1. Separating read, export, and delete

Viewing one record should not automatically include exporting the entire dataset. Operating indexes should not automatically include deleting retained original data.

Consider originals, copies, processed data, and reports alike. An altered copy must not be presented as intact original evidence.

### 4.2. Protecting privilege-granting permissions

If an operator can add themselves to the audit group or store-administration group, paper separation is easily bypassed.

Permissions managing membership, role assignments, and identity links must sit inside the separation model. APIs, service accounts, and recovery mechanisms capable of doing the same must also be examined.

## 5. Protecting the evidence creation and retention chain

A well-protected repository still fails to address a source that never emits events. The entire chain must be checked.

### 5.1. At the originating source

Sources may be PAM, IdP, gateways, target machines, or applications. Know which events are generated, which conditions drop events, and who can modify configuration.

Administrators with very high privileges on source machines can affect local logs or forwarding mechanisms. Do not claim all source tampering is prevented if the platform lacks that capability.

Risk can be reduced by shipping events early to another administrative domain, restricting configuration edits, and monitoring continuity. This mitigates impact rather than proving the source always tells the truth.

### 5.2. Ingestion and transport

Log-shipping accounts should hold only permissions needed to send data. Do not reuse the same credential to both write events and delete stores or change retention unnecessarily.

Address:

- Authenticating the legitimate sending source.
- Protecting data in transit.
- Disconnections, queuing, and capacity limits.
- Duplicate events, event-ID conflicts, or late arrivals.
- Monitoring stalled sources and configuration changes.

A heartbeat signal indicates whether a source is communicating, yet does not by itself prove all required events were generated. Reconcile against related sources and activities.

Absence of logs does not equal absence of activity.

### 5.3. Repository and retention

Append-only mechanisms, restricted modification/deletion, independent stores, or protected storage modes can be used if supported by the platform.

Inspect effective permissions of:

- Application administrators.
- OS and platform administrators.
- Storage or cloud account administrators.
- Backup and recovery accounts.
- Key management roles.

A log lacking an edit button in the UI is not necessarily immutable at the underlying storage layer. Retention settings must likewise be verified by enforcement capability, not just option names.

Do not assume one retention period fits every organization. Base it on purpose, applicable requirements, data types, and legal/record-hold procedures.

### 5.4. Encryption keys are an influence path

Encryption protects content, yet someone holding permissions to disable or destroy keys can render data unusable.

Evaluate read, usage, rotation, disable, and deletion permissions on keys per platform capabilities. Separating key management permissions can support the goal, yet roles able to re-grant themselves those permissions must also be examined.

Do not retain data long enough on paper while key lifecycles render data unreadable. Recovery plans must also account for keys and access rights.

### 5.5. Signatures and hashes have limits

Hashes help verify data against a known baseline. Hash chains or signatures can aid tamper detection under a designed model.

They do not by themselves prove data completeness, accuracy of source content, or authority of the event creator. If the same person controls both the data and all verification anchors, independence remains limited.

Store anchors and related evidence where administrative rights align with protection goals.

## 6. Separating permissions in PAM while still getting work done

### 6.1. Scoped operational support rights

Administrators may need to view outcomes of their own sessions to troubleshoot connection failures. Necessary information or an appropriate view can be provided without granting full audit privileges.

For example:

- Operations view status and error codes of sessions within their work scope.
- Reviewers inspect approval records, grants, and activities per duty.
- Viewing sensitive recording contents is granted separately.
- Export rights require justification and trails.

Do not use an overly broad “global support” role to solve every support need.

### 6.2. JIT for sensitive roles

Some audit-system administrative operations require temporary elevated privileges. Approvals, time limits, and exact resources can be mandated.

Policy intent example:

```yaml
temporary_evidence_admin:
  request_type: repair_audit_index
  beneficiary: evidence-operator-07
  scope:
    service: evidence-platform
    operation: rebuild_index
    dataset_reference: evidence-dataset-21
  excluded:
    - change_retention
    - delete_original_records
    - disable_collection
    - grant_self_additional_roles
  controls:
    independent_approval_required: true
    limited_duration_required: true
    record_administrative_activity: true
    verify_original_data_preserved: true
```

This is a descriptive model, not product configuration. Verify whether the `rebuild_index` task is genuinely separated from deleting original records.

JIT reduces privilege duration yet does not turn a broadly destructive permission into a safe one. If an operation can wipe all data in one minute, granting it for five minutes still carries severe impact.

### 6.3. Separating people and separating identities

When independent review is required, another accountable person must review, not simply another account of the same person.

Systems should recognize links across identities when checking conflicts. Different display names or emails are insufficient to prove two distinct people.

Approvers also need authority within the right scope. Do not pick an arbitrary person merely to satisfy step count.

### 6.4. Auditing audit-policy changes

Records must cover actions such as enabling/disabling collection, changing forwarding routes, modifying retention, editing read/export permissions, and altering data-masking settings.

If disabling auditing also disables the trail of that disable action, another control layer or reconciliation source is required. Know remaining limits instead of assuming the system protects itself completely.

## 7. Privacy, sensitive content, and evidence copies

Audit/admin separation does not mean reviewers may read all data.

Session recordings may display customer details, tokens, or sensitive configurations. Limit viewers, case scope, and purpose.

Redacted copies can be provided for certain tasks. In that case:

- Know which copy is original and which is derived.
- Redaction workflows must be controlled.
- Preserve links and explainability for removed sections.
- Do not silently overwrite originals with processed copies.
- Permissions to view sensitive originals must be granted separately when genuinely needed.

Export rights also require controls over destination and recipient. Downloading to an unmanaged device can bypass all authorization at the audit portal.

Viewing or exporting evidence should leave an appropriate trail. That trail must also be protected rather than sitting entirely under the control of the person being monitored.

## 8. Exceptions and practical constraints

### 8.1. Small teams

A small organization may lack enough staff to separate every standing role. Explicitly document conflicts rather than describing the setup as having full independent oversight.

Suitable measures can be combined, such as:

- Temporary elevated privileges instead of always-on rights.
- Approval or review by another accountable person.
- Storing evidence copies in another administrative domain.
- Restricting deletion capabilities and monitoring sensitive changes.
- Periodic reviews tailored to scope and risk.

Compensating measures must be evaluated on real capability. One person self-approving via a second account is not a compensating control that creates independence.

### 8.2. Audit system outages

If session recording or log shipping fails, privileged access behavior must follow designed policy.

Sessions requiring mandatory recording may be blocked, or an authorized emergency path applied with specific accountability, duration, and alternative evidence.

Do not simply turn off recording requirements and treat access as equivalent to normal operations. Nor assume every logging failure requires identical handling regardless of risk and operational impact.

### 8.3. Global administrators

Some platforms have very broad roles or underlying administrative layers that are hard to separate completely. Reduce holder count, restrict usage, protect identities, and monitor from a sufficiently independent source where feasible.

If a full-privilege path remains capable of altering evidence, reports must state that limit accurately. Do not name a role “read-only audit” to conceal other administrative privileges held by the same person.

## 9. Practical scenario: fixing an audit store error during a production incident

### 9.1. Context

Quan operates production services through PAM. Hanh reviews privileged activity. Dung operates the evidence platform.

The index store fails, causing the search UI to return incomplete results. Original data remains stored in a separate repository per design.

Dung requests temporary rights to rebuild the index. Simultaneously, Quan needs to continue a service-remediation session.

### 9.2. Desired permission scope

| Person/role | Rights in the scenario | Limits |
|---|---|---|
| Quan, production ops | Perform work per grant and view needed status | Cannot alter retention or delete evidence |
| Hanh, audit review | Reconcile decisions, sessions, and store-repair outcomes | Cannot administer workloads or alter original data |
| Dung, evidence ops | Repair index within approved scope | Cannot delete original data or disable collection by default |
| Designated approver | Assess impact and authorize repair task | Cannot use approvals to rewrite history |

### 9.3. Handling flow

1. Identify the failing component: UI, index, ingestion, or original data.
2. Verify collection and data retention continue functioning.
3. Assess impact on sessions requiring mandatory evidence.
4. Grant temporary permissions for the exact repair task when conditions are met.
5. Record operator, scope, configuration revision, and outcome.
6. Rebuild the index while preserving original data per design.
7. Reconcile counts, time ranges, and sample events between source and search results.
8. Revoke temporary permissions and let the reviewer verify per duty.

Matching counts do not by themselves prove all content is intact. Relationships, sources, and meaningful samples must be checked.

### 9.4. An inappropriate request

Dung proposes granting permission to delete original data “to clean up and reload”.

This should not be treated as the same scope as repairing the index. Clarify why deletion is needed, which data is affected, retention obligations, and who holds decision authority.

If conditions are not met, do not grant that permission. If a valid change process exists, it must have separate records and safeguards rather than becoming a side step of a repair task.

### 9.5. Discovering an indirect conflict

Hanh holds a read-only audit role inside the application, yet simultaneously belongs to a global administrative group of the storage account holding evidence.

In effective permissions, Hanh may be able to modify or destroy data even though the audit UI reads “read-only”. Resolve the conflict per the real permission model and check re-grant paths.

Merely removing a delete button from the UI does not resolve storage-layer permissions.

### 9.6. If a log source was disabled

Suppose investigation discovers a machine's collection source was disabled for 20 minutes.

All activity cannot be reliably reconstructed simply by re-enabling it. Cross-reference other sources such as PAM, IdP, target systems, or change events, documenting gaps and conclusion limits.

Do not record “no anomalous behavior” solely because no events appeared while the source stopped sending.

## 10. Processes for granting, reviewing, and revoking roles

### 10.1. Provisioning permissions

Provisioning records should state:

- Beneficiary and purpose.
- Specific role: operations, audit reading, evidence export, or platform administration.
- Resource, dataset, tenant, or tier scope.
- Checked conflicting permissions.
- Authentication conditions, administrative source, and duration.
- Authorized approver.

Do not assign a generic `audit-admin` group without knowing which actions it actually includes.

### 10.2. Reviewing effective permissions

Inspect direct rights, groups, inheritance, alternate accounts, and roles capable of self-granting additional rights.

Useful questions:

- At which layers can an operator erase their own trail?
- Can a reviewer modify policies or grants they are inspecting?
- Can a store administrator alter keys or retention without an independent trail?
- Does a membership change place conflicting roles under the same person?
- Have temporary support permissions become standing?

An unused permission does not automatically mean delete immediately, yet its ongoing need and scope must be verified.

### 10.3. Revocation

When duties end or personnel change roles, handle eligibility, assignments, grants, sessions, and related tokens per platform mechanisms.

Removing an application role does not guarantee old sessions or storage rights are removed. Reconcile IAM, storage, keys, and service accounts if in scope.

Do not delete audit records merely because the creator or recorded actor left the company. Evidence lifecycles must follow separate purposes and applicable requirements.

## 11. Verifying audit/admin separation

Perform using test accounts and data within authorized scope. Do not delete real evidence to test whether controls work.

| Test | Expected result |
|---|---|
| Asset admin tries deleting central session recordings | Has no permissions outside designed scope |
| PAM admin tries shortening retention | Blocked or routed through separate change authority |
| Reviewer tries opening workload admin session | Not permitted solely via audit role |
| Audit reader tries exporting entire dataset | Separate export permission and scope enforced |
| Store operator tries reading sensitive content | Does not have viewing rights by default just for running platform |
| Index fixer tries deleting original data | Outside constrained task permissions |
| Admin tries adding self to privileged audit group | Cannot bypass separation via privilege-granting rights |
| Same person uses two accounts to approve and execute | Independence checked against real principal |
| Change retention, log route, or ingestion settings | Has authority and change trail |
| Log source stops sending | Detected per design with handling workflow |
| Logs arrive late or duplicated | Events neither lost nor distorted in meaning |
| Storage/backup rights exceed application role | Surfaced in effective permissions |
| Key-disabling permission hinders data readability | Appropriate controls and detection exist |
| Session recording lost during access request | Enforces policy or emergency path properly |
| Temporary elevation expires | Cannot be used outside window |
| View or export evidence | Has protected trail linked to right person |
| Data recovery | Evidence and related keys recover per design |

Legitimate workflows must also be tested: operations can diagnose errors, reviewers can view needed scope, and platform admins can fix approved incidents.

If a product does not support a level of separation, document the limit and verify alternative measures. Do not report passing merely because roles carry different names.

## 12. Evidence to prove separation

A dossier may include:

- Role definitions and action matrices.
- Assignments, memberships, and links across identities of the same principal.
- Effective permissions across applications, hosts, storage, backups, and keys.
- Approvals and durations of temporary elevations.
- Versioned configurations for log sources, ingestion, and retention.
- Events capturing changes to sensitive configurations.
- Results of executed tests.
- Evidence read/export activities and actors.
- Logging gaps, exceptions, compensating conditions, and remediation outcomes.

When auditing past periods, it is necessary to know which configurations and roles were effective at that time. Today's permission matrix does not prove someone could not alter data last month.

Records must distinguish:

- What was technically blocked.
- What was only detected and reviewed.
- What relied on human procedure.
- Gaps lacking sufficient controls.

This framing helps readers understand actual protection levels and prevents treating every layer as equivalent.

## 13. Common mistakes

**Creating two accounts and calling them two independent people.** Examine the real principal and permissions that person controls.

**Separating inside the application while ignoring host or storage rights.** Underlying layers can alter or destroy evidence.

**Merging audit readers with store administrators.** Review rights and platform-impact rights serve different purposes.

**Assuming read-only is non-sensitive.** Session recordings and infrastructure data can disclose critical details.

**Banning admins from all logs.** They still need scoped operational data; the goal is preventing unilateral control over the entire trail.

**Relying solely on hashes.** Sources, completeness, verification anchors, and sufficiently independent administration are needed.

**Forgetting encryption keys and backups.** Data availability can be lost or data altered through these paths.

**Disabling auditing during incidents without logging exceptions.** Clear policy, authority, and limits are needed.

**Assuming no logs means no action.** Source continuity and gaps must be verified.

## 14. Self-check

1. How does separating accounts differ from separating independent reviewers?
2. Why can a read-only auditor inside an application still have conflicting permissions?
3. May a workload admin view their own diagnostic logs?
4. Which permissions over evidence must be distinguished?
5. Why do encryption-key management rights relate to auditing?
6. Does a well-protected retention store guarantee sources always generate complete logs?
7. Does repairing an index automatically permit deleting original copies?
8. If a small team cannot separate every role, how should this be described and handled?

### Answer hints

1. Separate accounts distinguish purposes and sessions; independence requires another accountable human principal per requirement.
2. They may simultaneously administer hosts, storage, backups, or role-assignment rights.
3. Yes, per need and scope; that differs from rights to edit or delete central evidence records.
4. Reading, searching, viewing sensitive contents, exporting, editing settings, changing retention, deleting, and granting permissions.
5. Disabling or destroying keys can render evidence unreadable.
6. No. Sources, transport, ingestion, and reconciliation must all be checked.
7. No. Those are distinct capabilities requiring separate authority.
8. State limits explicitly, reduce standing privileges, and use verifiable compensating controls; do not assume full independence exists.

## Conclusion

Audit/admin separation must rest on real capabilities: who executes privileged activity, who inspects it, and who can alter or destroy evidence. Role names are only a starting step; boundaries must cover IAM, PAM, log sources, storage, backups, and keys.

When combined with tiering, least privilege, JIT, approvals, and protected evidence, separation enables organizations to inspect privileged activity without placing full trust in the very person being audited. Remaining limits must be documented explicitly and managed under specific accountability.
