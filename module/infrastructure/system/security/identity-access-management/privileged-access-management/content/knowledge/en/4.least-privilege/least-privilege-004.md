# Separating Administration and Audit Permissions

## 1. Objective and Context

In the **Least privilege** chapter, separating administration and audit permissions limits the ability of one subject to both perform privileged changes and fully control all evidence and the evaluation of those changes.

In PAM, this principle applies to administrative accounts, service accounts, vaults, access gateways, target systems, and evidence stores. If the same subject can self-grant permissions, use them, delete logs, and then confirm there were no issues, the mere existence of logs does not produce trustworthy auditability.

After this lesson, you can:

- Distinguish operational administration, log collection, evidence management, and performing audits.
- Build a task-based permission matrix rather than merely creating two differently named groups.
- Identify indirect paths that break independence, including role management, infrastructure, encryption keys, and retention policies.
- Combine separation of duties with JIT/JEA, vault, credential rotation, and session monitoring.
- Design an evidence chain sufficient to reconcile a privileged use from request to revocation.

## 2. Understanding Both Sides of Permission Separation

### 2.1. What Do Administrative Permissions Include?

**Administrative permissions** are the capability to create or change system state within an assigned scope. Examples: altering service configuration, granting roles, editing vault access policies, managing credentials, or executing sensitive operational tasks.

Administration can also affect observability mechanisms: changing log levels, stopping collection agents, redirecting event destinations, or altering alert rules. These capabilities must be inventoried separately because they affect evidence quality.

### 2.2. Audit Is Not Synonymous with Everything Related to Logs

**Audit** in this lesson refers to inspection and evaluation activities: were permissions granted properly, was usage aligned with purpose, were changes approved, and is evidence sufficient to reach a conclusion.

There are at least four related yet distinct work groups:

| Work group | Goal | Typical permissions to examine |
| --- | --- | --- |
| Operational administration | Perform assigned changes or tasks | Edit config, use privileges, manage resources |
| Collection and forwarding | Move events from sources to destinations | Read assigned sources, send events, manage needed delivery state |
| Evidence store management | Maintain storage, availability, and data lifecycle | Configure storage, protect data, enforce retention per policy |
| Audit or review | Reconcile evidence with control requirements | Read, query, generate reports, and record findings |

A log store administrator is not automatically an auditor. Someone viewing logs should not inherently be allowed to alter retention policies or edit source records.

### 2.3. Separating Permissions Does Not Mean Banning Operators from Reading All Logs

Operators may need diagnostic logs to restore services. That need should be bounded by resource, data type, and purpose, rather than forcing full read access to all organizational evidence.

What must be protected is the ability to alter or remove evidence and the ability to issue an independent confirmation of one's own activity. Granting read access for incident handling does not mean granting audit permissions or storage administration permissions.

## 3. Least Privilege and Separation of Duties Support Each Other

**Least privilege** requires granting only capabilities needed for the task. **Separation of duties** examines which capabilities should not be wholly controlled by a single subject within a process.

For example, an operator needs to restart service A. That task does not inherently carry a need to delete evidence, change retention periods, or self-approve admin permissions.

### 3.1. Two Accounts Do Not Automatically Create Two Independent Parties

If one person holds an admin account and an audit account while retaining full control over both, separating accounts may clarify usage context but does not create independent checking between two accountable individuals.

Similarly, two differently named groups are still not independent if:

- The same subject can arbitrarily add themselves to both groups.
- One group can reset authentication methods or use credentials of the other group.
- A shared service identity holds both permission sets.
- Inherited or infrastructure-layer permissions allow bypassing the drawn boundary.

Evaluate by the human or workload actually controlling permissions, not just account count and group names.

### 3.2. Separating at Grant Level and at Transaction Level

A subject can be restricted from simultaneously holding conflicting roles. Alternatively, a person eligible for multiple tasks can be prohibited from both requesting and approving the same transaction.

These two approaches solve different problems. Disallowing simultaneous activation of two roles may be insufficient if the subject can perform admin actions first, then switch roles to alter evidence afterward. Consider sequential capabilities over time and the scope of each permission.

Not every activity requires two people. The degree of separation must fit impact, organizational size, and real enforcement capabilities. Exceptions require justification, an accountable person, and appropriate review mechanisms.

## 4. Boundaries to Protect in a PAM System

### 4.1. Granting Permissions and Using Permissions

Privileged users should not by default be able to expand their own roles, alter activation conditions, or self-approve all their own requests.

If an IAM administrator can modify audit group membership, that permission must be recognized as affecting independence. Restricting only the operations group on target resources while ignoring group-membership admin leaves an indirect path.

### 4.2. Target Activity and Evidence Copies

An administrator may need high privileges on a server, but should not automatically have permission to delete log copies in an independent evidence store.

However, the emitting source can still be impacted. Someone with high server privileges may alter config or stop event generation depending on the platform. A remote copy protects data already received; it does not by itself guarantee all events that should have occurred were fully recorded.

Combine cross-check sources, collection health monitoring, and configuration change controls. Log gaps must be evaluated in audit conclusions.

### 4.3. Evidence Store Management and Content Evaluation

Store administrators need to maintain the storage service, without necessarily reading all sensitive data or altering retention periods without control.

Auditors need to query and export assigned evidence, without editing source records, changing ingestion configs, or managing operator credentials. They can record findings in separate reports or assessment systems without altering original content.

### 4.4. Evidence Store and Underlying Infrastructure

Account for admin permissions on log servers, backups, encryption keys, service accounts, and storage access policies. Blocking a delete button in the UI is insufficient if the same subject can delete data at the storage layer or render decryption impossible via improper key handling.

Achievable independence depends on architecture and platform. Identify which high-privilege subjects retain impact capability, rather than claiming evidence cannot be altered based solely on a role name.

## 5. An Illustrative Permission Matrix

The following matrix describes desired responsibilities for a hypothetical environment. Upon implementation, map to actual permissions and product limitations.

| Capability | Operator | Approver | Collection identity | Store manager | Auditor |
| --- | --- | --- | --- | --- | --- |
| Request privilege use | Per task | Not needed by default | No | Per store management task | Not needed by default |
| Approve operator request | No self-approval on same transaction | Within assigned scope | No | Not needed by default | Not needed by default |
| Execute changes at target | Per activated permissions | Not needed by default | No | No, unless target belongs to separate store task | No |
| Read diagnostic logs | Necessary scope | When needed for decision | Read assigned sources for forwarding | Per controlled operational need | Per audit scope |
| Send events to store | Via authenticated mechanism | No | Yes, within source scope | Do not arbitrarily spoof source identity | No |
| Modify or delete received evidence records | No | No | No | Only per approved lifecycle mechanism allowed by platform | No |
| Change retention policy | No | Approve if granted authority | No | Execute controlled change | Propose or evaluate only |
| Change store access permissions | No | Approve within authority | No | Execute per assigned process and scope | Cannot self-expand permissions |
| Query, generate audit reports | Does not replace independent review | When needed for task | No | Does not need full content by default | Yes, restricted by scope |
| Edit reports or evaluation notes | Via separate response role if granted | Per task | No | Not needed by default | Yes, without altering source records |

"Not needed by default" cells emphasize that one task does not automatically imply another. If dual-hatting is needed, grant explicitly with justification and conflict assessment.

Also distinguish **approved lifecycle deletion** from **arbitrary deletion to destroy evidence**. Retention policies must have an owner, a period fitting requirements, and change-control mechanisms. It is not necessary to keep all data forever to achieve permission separation.

## 6. Designing the Evidence Flow from Source to Reviewer

### 6.1. Linking Multiple Observation Layers

One privileged usage can generate events in multiple places:

```text
Request and approval
    -> PAM activates permission or opens session
    -> vault issues or uses credential
    -> target system performs action
    -> sources send events to evidence store
    -> auditor reconciles need, action, and revocation
```

Each source answers a different part. PAM knows who requested access; vault knows which credential was accessed; the target knows how the action was processed. A single source alone may be insufficient to conclude the entire chain.

### 6.2. Binding Sources and Preventing Spoofing

Log-sending identities should be bound to allowed sources. If a job can arbitrarily claim to be any server, source labeling becomes untrustworthy.

Include correlation IDs for requests, sessions, grants, or runs where appropriate. Timestamps must be consistent enough for correlation, and clock-skew limits must be understood.

### 6.3. Tracking Delivery and Ingestion

"Sent" does not necessarily mean "stored." The system must understand what receiver acknowledgments mean: received over network, buffered, or committed to the store.

Monitoring queues, forwarding errors, agent status, and gaps helps identify potentially missing data. Heartbeats show a component is reachable, but alone do not prove all actions were fully logged.

If logs are lost during an interval, retain loss-of-visibility events and cross-check other sources. Do not turn "no data" into a conclusion of "no activity."

## 7. Protecting Integrity, Completeness, and Availability

These three properties must be examined separately:

| Property | Question | Example controls to evaluate |
| --- | --- | --- |
| Integrity | Has received data been modified or replaced? | Restricted write rights, append-only mechanisms, config change protection |
| Completeness | Were expected events recorded and delivered sufficiently? | Collection monitoring, source reconciliation, gap management |
| Availability | Can authorized parties read and restore evidence when needed? | Redundancy, restore testing, key and access protection |

### 7.1. Do Not Confuse Encryption with Tamper Resistance

Encryption protects data from unauthorized reading. It does not inherently prevent an authorized user from deleting data or changing retention policies.

Similarly, hashes or signatures can help detect alterations or verify origin per design, but do not prove all events that should have occurred were generated. A compromised source can still omit sending an event.

### 7.2. Controlling Store and Key Lifecycle

If the platform supports retention locks or write-once mechanisms for a period, understand protection scope and exception rights. Also control who can alter configs, manage replicas, or affect keys required to read data.

Backups do not replace integrity. If the same subject can delete both primary data and all backups, or nobody tests restores, evidence retention remains weak.

### 7.3. Protecting Sensitive Content

Auditors often need data for evaluation, without needing all system secrets. Logs, session recordings, and command outputs can contain personal data, business data, or credentials if collected without control.

Minimize logging secrets at the source, restrict viewed content, and manage data exports. Scope-limited views can be provided for evaluation while maintaining clear links to preserved evidence. Never distort meaning or hide gaps by editing data and treating it as the complete original record.

## 8. Coordinating with Other PAM Mechanisms

### 8.1. JIT for Admin and Evidence-Read Permissions

Operational permissions can be activated per task. Permission to read a sensitive evidence set can also be granted time-bounded by audit scope.

The difference is that evidence-read permissions must not entail permissions to alter collection config or delete data. Expiration must also account for actual tokens, sessions, and connections, not just portal state.

### 8.2. JEA Limiting Operations

Someone needing only to restart a service should not by default have an arbitrary admin shell if the platform can delegate narrower functionality. Constraining operations also reduces the operator's ability to alter logging mechanisms at the source.

However, if full-host admin rights are still needed, acknowledge potential source-side impact and add appropriate cross-checking layers. A JEA profile cannot mask broad permissions still existing through another path.

### 8.3. Vault and Credentials

Credentials for operators, collection agents, and store managers should be managed separately per task. Do not share one secret across roles requiring independence.

Evidence-read permissions must not implicitly allow fetching credentials to log into target systems. Vault administrators should not automatically read all secrets if their need is only policy management and the product supports separation.

Credential rotation must be coordinated to avoid unexpectedly halting log delivery. Update failures between the credential store and target must be detected, assigned an owner, and produce evidence of any resulting gap.

### 8.4. Session Monitoring and APIs

Session recordings help understand interactive activity, yet some changes go through APIs, pipelines, or background tasks. Combine session data with action logs, workload identities, and target outcomes.

If operators can delete session recordings in the same place they administer, reconsider preservation boundaries. Turning on recording alone does not establish independence.

## 9. End-to-End Example: Restarting a Service via PAM

### 9.1. Initial Design

A shared account can open server admin sessions, manage PAM, and delete logs in the central store. The inspection team uses that very same credential to pull reports. Every change is logged merely as performed by the shared account.

Three issues arise simultaneously: hard to attribute individuals, the performer can tamper with evidence, and reviewers use the same permissions as those being reviewed.

### 9.2. Design After Separation

The legitimate task is restarting service A. A separated approach includes:

1. Engineer requests using a personal identity, linked to an incident ticket.
2. Authorized person or policy permits the exact function on service A.
3. PAM opens time-bounded access; the execution mechanism accepts only the assigned operation.
4. Task identity and target system log action, result, and correlation ID.
5. Data is forwarded to a store where the engineer cannot delete records or alter retention policies.
6. Auditor uses separate read permissions to reconcile decision, action, and revocation result.
7. Store manager performs storage tasks with separate permissions under controlled config changes.

These permission sets serve different jobs. Approvers do not automatically edit servers; auditors cannot read credential values in the vault; task identities cannot administer the evidence store.

### 9.3. Conceptual Policy Constraints

The pseudocode below illustrates boundaries, not directly executable configuration:

```text
Operator:
  may request and execute function within approved_scope
  may read diagnostic_logs necessary for task
  may not self_approve same request
  may not modify or delete preserved evidence

Collection identity:
  may read assigned sources and send events per authenticated_source
  may not modify or delete events already_received at store
  may not self_expand sources or access_permissions

Store manager:
  may operate storage within assigned_scope
  changes permissions and retention via controlled_process
  does not implicitly perform tasks on target_systems

Auditor:
  may query and export evidence_subset within scope
  may record observations in separate assessment_record
  may not alter source_records, retention_policies, or target_credentials
```

Intended policies must be verified against effective permissions and real access paths. If the same person can edit membership of all groups above, the boundary still lacks intended independence.

### 9.4. If Target Logs Are Interrupted

Suppose PAM records a successful session start, yet target action logs are missing for an interval. The auditor must note missing evidence and cross-check other sources such as session data or relevant service logs.

Do not conclude the task was proper merely because approval existed, nor conclude misconduct solely from a gap. Evaluate what is observable, what remains unverified, and the cause of the interruption.

## 10. Implementing Separation in a Shared-Permission Environment

### 10.1. Inventory Permissions and Access Paths

List humans, workloads, and credentials able to administer targets, alter collection configs, access the store, or manage group membership. Include direct permissions, inheritance, authentication-reset capabilities, and infrastructure-layer rights.

Do not inspect only daily UI consoles. APIs, automated tasks, backup accounts, and recovery mechanisms may carry the same broad permissions.

### 10.2. Define Tasks and Desired Matrix

Owners of systems, evidence stores, and review activities must confirm needs. Identify which group executes, which views, which changes policies, and where independent approval is needed.

If tools cannot separate a permission set, document the real limitation and select suitable compensating controls, such as tighter change procedures, time bounds, and independent cross-check sources.

### 10.3. Migrate Credentials and Integrations

Separate identities for agents, pipelines, administrators, and reviewers. Update credential issuers, access policies, and related integrations.

Test collection flows, operational jobs, and evidence reading before terminating old paths. Transitions must not inadvertently create an unnoticed logging gap.

### 10.4. Verify with Meaningful Operations

Test both allowed and denied actions within controlled scope: operator completes task yet cannot delete evidence copies; auditor reads exact dataset yet cannot edit configs; collection identity sends events yet cannot administer store permissions.

Check indirect permissions and permissions after expiration. Seeing a hidden button in the UI does not prove APIs or other paths are constrained.

### 10.5. Revoke Old Permissions and Review Residuals

After verifying new paths, handle shared credentials, inherited rights, and old sessions per platform mechanisms. Keep migration evidence and confirm remaining exceptions.

Re-review upon team restructuring, tool changes, log-store changes, or provisioning updates. Independence can erode over time if new permissions are granted without evaluating existing ones.

## 11. Small Teams, Exceptions, and Emergency Access

A small team may lack enough people to completely separate every role. Permanent privileges can still be reduced, credentials separated, appropriate approvals used, and review by another subject arranged for high-impact operations.

Accurately describe the level of independence achieved. Two accounts held by one person can help separate purpose, but are not equivalent to independent verification by two people.

During incidents, emergency access may be needed to restore collection mechanisms or evidence stores. This path must have purpose, authority, alternative logging, and post-use handling. Do not use an emergency label to skip reviewing executed changes.

If primary monitoring fails, preserve remaining collectible evidence sources and reconcile after recovery. Unobservable intervals must be clearly documented along with remediation and conclusion limits.

## 12. Common Mistakes

| Misconception | Proper understanding |
| --- | --- |
| Having Admin and Audit groups means separation exists | Check effective permissions, who controls them, and assignment paths |
| Two accounts of the same person are two independent parties | Only separates context; does not create independent check |
| Auditors must be able to view all data | Grant by evaluation scope and protect sensitive content |
| Log store admin is naturally an auditor | Managing storage service and evaluating evidence are distinct tasks |
| Log encryption is enough to prevent deletion | Encryption protects reading; delete permissions and key management need separate controls |
| Signatures mean logs are definitely complete | Source or tamper verification does not prove no events are missing |
| Logs in remote store mean source cannot hide anything | Store protects received parts; source can still stop or falsify log emission |
| Granting full privileges for a few minutes will not affect audit | During that window protections or evidence can still be altered if allowed |
| No logs means no activity | Check observation health and cross-check sources |
| Session recording removes need for API logs | Other access paths need corresponding evidence |

## 13. Applied Exercise

A PAM platform has three groups: operators, log managers, and auditors. The operations team lead can edit membership of all three groups. The log-forwarding agent shares a credential with a data-cleanup job. Auditors can export full session recordings and change retention policies. The log store is encrypted, yet the same account can delete data and handle encryption keys.

Analyze:

1. Which boundaries exist only in group names?
2. Which permissions exceed the needs of the agent and auditors?
3. Why has encryption not solved evidence integrity and availability?
4. How must group-membership management permissions be controlled?
5. Which verification steps prove the new model still operates and limits permissions properly?

**Guidance:** evaluate group management as a boundary-crossing capability; separate collection credentials from data-cleanup permissions; restrict auditors to assigned evidence sets and separate assessment records. Protect data, retention configs, replicas, and keys along appropriate responsibility boundaries. Verify both legitimate workflows and operations that must be denied, while checking permissions at the infrastructure layer.

## 14. Takeaways

Separating administration and audit permissions prevents a single subject from controlling actions, evidence, and conclusions about those same actions. To achieve this, separate by task and effective permissions, including indirect paths through IAM, credentials, infrastructure, and keys.

In PAM, link requests, approvals, privilege use, and revocation to appropriately protected evidence sources. Least privilege, JIT/JEA, credential management, and monitoring only reach full effectiveness when evaluators understand the quality, independence, and gaps of the evidence chain.
