# Access Review Evidence in Privileged Access Management

## 1. What Must Access Review Evidence Prove?

An access review is the activity of reviewing access rights to confirm which privileges a principal still needs, which privileges must be adjusted or revoked, and which exceptions are accepted for a defined duration. In Privileged Access Management (PAM), review targets are paths that can lead to administrative privileges: personal accounts, dedicated administrative accounts, service accounts, privileged groups, cloud roles, permissions to retrieve secrets from a vault, permissions to open sessions via a gateway, and emergency access rights.

**Access review evidence** is the body of proof that enables another party to re-verify that review. Good evidence simultaneously answers the following questions:

1. At the time of review, who or which workload can perform privileged actions on which resources?
2. Where was that list obtained from, and does it fully cover the declared scope?
3. Who holds the authority to assess business need, and who actually made the decision?
4. For what reason was each privilege retained, reduced, revoked, or granted an exception?
5. Was the decision executed and verified on the target system?
6. After completion, what privileges, exceptions, or issues remain unresolved?

A screenshot showing the word "Approved" rarely answers all six questions. A closed ticket also does not prove that a privilege has ceased to be effective. The objective of evidence is to connect **effective privileges → accountable person → decision → change → verification result**.

This lesson presents how to construct that evidence chain for a PAM system. Review cycles, retention periods, and approval authorities in the examples are illustrative designs; organizations must define them based on their control scope, policies, and applicable requirements.

## 2. Distinguishing Granted Privileges from Used Privileges

In PAM, it is easy to confuse access review evidence with access session reports. Both types of information support each other but answer different questions.

| Information Type | Primary Question | Examples | Limitation When Standing Alone |
|---|---|---|---|
| Entitlement inventory | Who has the capability to access? | Admin group membership, secret read permission, role assumption rights | Does not indicate whether privileges were used or are still needed |
| Activity logs | Who used the privilege, and when? | SSH sessions, credential checkouts, JIT activations | Does not fully detect available but unused privileges |
| Review decision | Who confirmed the privilege remains appropriate? | Retain privilege with rationale and approver | Does not prove changes were executed |
| Execution evidence | How was the system changed? | Membership removal, policy reduction, eligibility revocation | Does not by itself prove all in-scope privileges were reviewed |
| Verification evidence | What are the effective privileges after the change? | Re-exported entitlements, effective permission check | Does not replace the input inventory and business decision |

For example, account `admin-lan` having no access sessions in 90 days may indicate excess privilege, or it may be a recovery account designed for infrequent use. Reviewers need to know its purpose, owner, access path, and accompanying controls before deciding.

Conversely, a valid access session yesterday does not automatically prove the user needs standing administrative privileges next month. The need might be satisfied by JIT, JEA, or a narrower role.

### 2.1. Three Privilege States to Identify Separately

- **Standing privileges:** Usable upon login or when standard conditions are met.
- **Eligible privileges:** Not immediately active administrative rights, but requestable or self-activatable under JIT policies.
- **Active privileges:** JIT privileges currently in effect for a specific time window.

An export showing only active privileges will miss people who can activate privileges in the future. An export showing only eligibility will fail to reflect active sessions or tokens. The review must declare which states it is evaluating and gather appropriate data for each.

## 3. The Unit of Review Should Be a Privilege Grant Relationship

Reviewing an account list alone is usually insufficient. A person may hold valid administrative privileges in a test environment while holding excessive privileges in production. A workload may need to read a specific secret without needing permission to manage the entire vault.

A practical unit of review is a traceable privilege grant relationship:

```text
Principal
  → account or identity used
  → grant path
  → role/privilege and resource scope
  → conditions, duration, and activation method
```

Example:

```text
Employee: person-018
Admin account: adm-018
Grant path: group-platform-ops → role-db-maintainer
Resource: specific production database cluster
Form: JIT-eligible, maximum duration per activation per policy
Related privilege: permitted to open sessions via PAM gateway
```

If the same account also belongs to a local administrators group on the database host, removing eligibility for `role-db-maintainer` does not eliminate the second administrative path. Therefore, evidence should reflect both configured relationships and effective privileges whenever determinable.

### 3.1. Identities Must Be Linked to an Owner

| Principal Type | Information to Identify | Critical Review Question |
|---|---|---|
| Internal user | Stable identity ID, employment status, department | Does the current job role still require the privilege? |
| Vendor | Sponsoring unit, contract or engagement, end date | Is the privilege still needed after the support term? |
| Service account | Workload, technical owner, business owner | Do privileges match the automated tasks currently running? |
| Shared account | Owner, authorized users, attribution mechanism | Can the individual operator be traced through PAM? |
| Break-glass account | Accountable person, usage conditions, monitoring mechanism | Are recovery privileges restricted and controlled as designed? |
| Pipeline or bot identity | Job, repository, environment, credential retrieval mechanism | Are administrative privileges granted broader than deployment scope? |

Failing to find an owner is a finding to remediate, not a reason to keep the privilege by default. For service accounts, a generic group name without a specific accountable person cannot substitute for a reviewer.

## 4. Defining Scope Before Collecting Evidence

A review may be triggered periodically, after a role change, after an incident, or prior to an audit. Regardless of trigger, a scope specification must be locked before sending lists to reviewers.

At minimum, the specification includes:

- Review ID, objective, coordinator, and execution timeframe.
- In-scope systems, environments, tenants, domains, vaults, subscriptions, or accounts.
- Privilege types and identity types included in the review.
- Snapshot timestamp and handling of changes arising after that timestamp.
- Data sources, filters, pagination mechanisms, and per-source limitations.
- Rules for selecting reviewers and exception approvers.
- Decision deadline, execution deadline, and review closure criteria.
- Exclusions, rationale, approver, and any other review covering them if applicable.

### 4.1. The PAM Boundary Is Not Just the Vault Account List

An account not yet onboarded into PAM can still hold administrative privileges. If the goal is to review privileged access on production, exporting only vault-managed accounts creates a blind spot.

You need to reconcile sources such as the directory, target system IAM, local admin groups, `sudo` mechanisms, cloud role assignments, and PAM permission lists. Depending on architecture, these sources may reveal:

- Accounts with administrative privileges not yet onboarded into PAM.
- Users allowed to check out shared account credentials.
- Users allowed to modify vault policies or alter membership of reviewed groups.
- Direct access paths bypassing the gateway.
- Secrets, SSH keys, or automation credentials that still allow workloads to perform privileged actions.

If only a subset is reviewed, the report must explicitly state that subset. Do not rename a scoped review to "full PAM review" after completion.

### 4.2. Review Cycle and Privilege Duration Are Distinct Concepts

Privileges expiring after one hour still require review if the user can repeatedly reactivate them. Conversely, a periodic review does not replace immediate revocation when notified that a user has left the organization or changed roles.

Review frequency should reflect privilege level, resource impact, identity churn, and change detection capability. In evidence, record the internal policy or decision being applied, not merely "per compliance requirement".

## 5. Proving the Input List Is Complete and Point-in-Time

This step determines the quality of access review evidence. If the input list omits privileges, decisions on the remaining list may still be valid, but conclusions about coverage will be wrong.

### 5.1. Recording Extraction Provenance

For each source, record:

| Information Group | Content to Retain |
|---|---|
| Source identity | System name, instance/tenant, environment scope |
| Timing | Start, end, time zone or UTC time |
| Method | Report/API/query used, filters, and read permission scope of the extraction account |
| Completeness | Page count, record count, query errors, inaccessible portions |
| Artifact identity | File name, version, storage location, checksum if used |
| Limitations | Source lacks snapshot support, sync latency, unresolved inherited permissions |

Do not store access tokens, passwords, private keys, or secret values in evidence. A report on secret read permissions needs to identify the secret and policy, not its secret contents.

An API returning HTTP success does not prove all data was retrieved. The last page may be missing, results may be tenant-capped, disabled accounts may be filtered out, or visibility may be limited to resources the extraction account can read. Such limitations must be checked and recorded.

### 5.2. Reconciling via Stable Identifiers

Display names can collide or change. Use stable identity IDs, account IDs, group IDs, role IDs, and resource IDs to join data. Display names are retained alongside for reviewer readability.

A normalized table may contain:

```text
grant_id
principal_id
account_id
principal_type
owner_id
resource_id
entitlement_id
assignment_type
grant_path
valid_from
valid_until
source_system
snapshot_at
```

`grant_id` must uniquely identify the reviewed relationship. If the source lacks a unique grant ID, the organization can construct an internal ID from a normalized set of attributes. When doing so, retain both source attributes and the ID generation rule; do not use a sequential row number that shifts on each export to join decisions across snapshots.

### 5.3. Resolving Nested Groups and Inherited Privileges

Reviewers need to see the ultimate beneficiary and the path leading to the privilege, not just a top-level group name.

```text
person-018
  → group-team-a
  → group-platform-ops
  → role-db-maintainer
  → database-production
```

If membership of `group-team-a` is managed in the directory while the role assignment is managed in cloud IAM, the evidence must join both sources. For privileges inherited from organization or project level, record the origin level and the scope of receiving resources.

When a grant path cannot be resolved, flag it as a limitation or open finding. Do not mark "no privilege" simply because the export tool failed to display effective privileges.

### 5.4. Non-Simultaneous Snapshots

Not all systems support consistent point-in-time snapshots at the exact same instant. For instance, a directory export finishes at 02:05 UTC while a cloud IAM export finishes at 02:20 UTC. Membership changes in between can skew the data join.

Handle this by recording the collection window, extracting change logs within that window, and re-exporting affected records. If full compensation is impossible, record the limitation and risk handling approach. Do not assign a single common `snapshot_at` as if all sources were read atomically.

### 5.5. Managing Changes During the Review Window

Separate the baseline list at the start from changes occurring afterward. One reconciliation approach is:

```text
End-of-period privilege set
  = Start-of-period privilege set
  + new grant relationships
  - removed relationships
  + attribute adjustments altering scope or privilege level
```

This is a relationship between record sets, not simple arithmetic addition when data contains duplicates or one grant splits into multiple grants. Reconcile by ID and attributes to avoid miscounting.

Newly arising privileges can enter a supplemental review batch or be covered by an approved provisioning workflow, depending on control scope. The report must specify how they were handled; do not let new privileges slip through both processes.

## 6. Designing Re-Verifiable Decision Records

Each decision must bind to the exact grant relationship and the exact data snapshot the reviewer inspected.

| Field | Meaning |
|---|---|
| `review_id`, `grant_id` | Specific review and grant relationship |
| `input_version` | Version of the input list reviewed |
| `reviewer_id` | Identity of the decision-maker |
| `reviewer_basis` | Why this person has authority to assess this privilege |
| `decision` | Retain, reduce, revoke, convert to JIT/JEA, or propose exception |
| `rationale` | Business justification and remaining scope needed |
| `decided_at` | Decision timestamp with time zone |
| `due_at` | Execution deadline if action is required |
| `action_ref` | Link to execution work item |
| `exception_ref` | Exception ID where applicable |
| `verification_ref` | Result verification evidence |

### 6.1. Reviewers Need Sufficient Context and Authority

Direct managers typically understand a user's duties, while system owners understand the impact of the privilege. For particularly sensitive privileges, both perspectives may be required. Security or PAM teams can check configuration and completeness but do not always have sufficient context to confirm business need.

If the user is also the system owner, an independent reviewer or approver is needed per a defined mechanism. A person confirming their own privileges must be identified as a conflict, not masked behind a shared approval account name.

For service accounts, the reviewer should confirm the workload still exists, privileges still match the task, and an accountable owner is assigned. "This is a technical account" is not sufficient justification to keep all privileges.

### 6.2. Retention Rationales Must Be Substantive

Rationales like "needed for work", "used previously", or "no issues" are hard to re-verify. A quality rationale connects the need to the privilege scope:

```text
Principal belongs to the production database on-call operations team.
Requires privileges to perform maintenance on cluster db-prod-a during assigned shifts.
Retain eligibility for the maintenance role; do not retain IAM modification or vault management privileges.
Activation remains subject to approval and session recording per current policy.
```

Granularity should match risk and avoid copying unnecessary sensitive details. For genuinely equivalent privileges, group review is acceptable if each grant, grouping criterion, and any exceptions remain traceable. An "Approve all" button does not replace proving the reviewer received the full list and understood what was confirmed.

### 6.3. Preserving Decision Modification History

Reviewers may alter decisions after receiving new information. The system should retain the old decision, new decision, timestamp, modifier, and reason. Do not edit a signed-off export directly while preserving the original approval date.

If input data changes materially, decisions on the old version do not automatically apply to the new version. Perform a supplemental review on the delta and link both versions.

## 7. From Decision to Effective Privilege Post-Remediation

Approving a revocation is only the starting point of execution. A complete evidence chain must distinguish at least three states:

```text
DECIDED → IMPLEMENTED → VERIFIED
```

- `DECIDED`: Reviewer determined the required action.
- `IMPLEMENTED`: Implementer or system reported the change was applied.
- `VERIFIED`: Verification results show the change achieved its objective.

Do not collapse all three into a single "Done" checkbox.

### 7.1. Revoking the Right Grant Path

For each decision, identify where privilege authority resides. For example:

| Decision | Potentially Relevant Execution Point | Appropriate Verification Evidence |
|---|---|---|
| Remove privilege via nested group | Source directory or group management system | New membership and effective entitlement on target |
| Remove credential retrieval right | Vault/PAM policy | Post-change policy, effective access rights |
| Revoke JIT eligibility | Role management system | Eligibility gone, handling of active activations if any |
| Reduce workload privileges | IAM policy and workload configuration | New policy, effective rights, approved functional test |
| Block vendor access | Directory, gateway, target, and related credentials | Status across every in-scope access path |
| Revoke SSH key access path | Key management location and relevant target hosts | Key no longer accepted per defined mechanism |

Removing someone from the gateway session allow-list may not block a direct SSH path. Removing directory membership may not terminate previously issued sessions or tokens. Clearly define the target of the action and handle active states according to the system's mechanics.

### 7.2. Credentials Already Exposed to Users

If a user previously viewed or retrieved a shared credential, removing secret read permission does not make them forget the old value. Depending on credential type and architecture, actions may need to include rotating the credential, invalidating related sessions or tokens, and verifying dependent systems switched to the new value.

Access review evidence should reference the rotation or revocation outcome, without attaching old and new credentials. For service accounts, coordinate privilege or credential changes to avoid unplanned disruption to critical tasks.

### 7.3. Verifying Using Meaningful Sources

Re-exporting from the target system is usually stronger than merely reading ticket status. However, exports must also account for synchronization and caching windows. If changes have not propagated, do not conclude revocation succeeded just because source configuration changed.

Verification results should record:

- Grant or grant path checked.
- Verification method and source.
- Post-execution timestamp and sync wait window if any.
- Actual result versus expected result.
- Person or job performing verification.
- Unverified portion and follow-up action.

Active login testing with a real account is not mandatory in every case. Policy queries, membership checks, permission simulations, or approved control checks can be used depending on system capabilities. If access testing is needed, execute within authorized scope and avoid putting credentials into test logs.

## 8. Exceptions Must Have Their Own Lifecycle

A privilege that is no longer appropriate but cannot be revoked immediately should not be relabeled as "valid retain" just to close the review. Record it as an exception, with an accountable person and residual risk.

An exception record should include:

```text
Exception ID
Affected grant and resource
Reason the standard decision cannot yet be applied
Impact and residual risk
Authorized risk approver
Compensating controls and operational evidence
Start date, expiration date, next review date
Remediation owner and exception closure plan
```

For example, a legacy service account requires broad privileges until software changes occur. The exception might require restricting where the credential is used, increasing monitoring, limiting network paths, and maintaining a privilege reduction plan. Those measures only count when implementation evidence exists; a line stating "monitored" is insufficient.

Expired exceptions must not be automatically renewed by copying the old record. If closure is not yet possible, obtain a new decision from an authorized person, update the risk, and log the overdue status if it occurred.

## 9. Organizing an Evidence Package for Reproducibility

An evidence package needs a table of contents and links among artifacts. The structure below is a logical example for operational documentation, not a mandatory structure of a specific PAM product:

```text
PAM-AR-EXAMPLE/
├── scope-and-method/
│   ├── scope
│   └── collection-method
├── source-snapshots/
│   ├── directory-entitlements
│   ├── target-entitlements
│   └── pam-policies
├── normalized-population/
│   ├── grants
│   └── reconciliation
├── decisions/
│   ├── review-records
│   └── reviewer-authority
├── remediation/
│   ├── action-records
│   └── verification-results
├── exceptions/
└── closure/
    ├── summary
    └── evidence-index
```

### 9.1. Evidence Index

Each artifact carries a stable ID, description, source, timestamp, and storage location. Decision records only need to reference that ID; avoid copying dozens of versions of the same file into individual tickets.

An illustrative YAML record might look like:

```yaml
review_id: PAM-AR-EXAMPLE
grant_id: grant-0156
input_version: population-v1
principal_id: workload-032
resource_id: vault-prod-app-a
entitlement: read-required-secret
decision: REDUCE
rationale: Retain only secret read permission for app A, removing vault-wide scope.
reviewer_id: owner-app-a
decided_at: '2026-11-20T09:00:00Z'
action:
  reference: change-0842
  state: VERIFIED
  implemented_at: '2026-11-21T03:00:00Z'
  verified_at: '2026-11-21T03:20:00Z'
  verification_reference: evidence-021
exception_reference: null
```

This example only illustrates how data links together. States, field names, and values must be defined consistently in a real workflow. Do not place this operational data into lesson metadata or use it as evidence for a review that has not taken place.

### 9.2. Integrity and Provenance

Checksums can help detect whether a file differs from a recorded version. Checksums standing alone do not prove the file came from the right system, do not prove the contents are accurate, and do not prevent someone with permissions from modifying both the file and the checksum list.

Therefore, combine versioning capability, write access controls, access logs, appropriate protection or retention locks, and traceable export provenance. Signatures or timestamps are meaningful only when reviewers understand what they guarantee and how signing keys are managed.

Avoid relying solely on the URL of a live ticket or dashboard. Contents there can change or disappear when systems are replaced. Retain exports at review closure while keeping links back to the source for traceability.

### 9.3. Security and Retention

Lists of administrative privileges, owners, and production resources are sensitive information. Auditors may need read access without needing edit rights or permission to use corresponding credentials.

Apply role-based access control to the evidence repository, limit sharing, log access, and protect backups per organizational design. Retention periods must align with approved policies and applicable requirements; do not assume a single universal duration for all industries or all reviews.

If redaction is required when sharing, preserve the relationship between the full copy and the redacted copy, the actor, timestamp, and redacted scope. The shared copy must remain sufficient to verify conclusions within permitted scope.

## 10. End-to-End Example: Production Administrative Access Review

An organization reviews 156 privileged grant relationships within a defined production scope. This is the count of grants, not people or accounts. The baseline list is pulled from the directory, target system IAM, and PAM; non-gateway access paths are also included in scope.

### 10.1. Collection and Reconciliation

The coordinating team stores three source datasets, records collection times, and confirms pagination completed. They normalize identity IDs, resolve nested groups, and link service accounts to owners.

A privilege appearing simultaneously in both the PAM report and the target report must not be counted as two grants just because there are two sources. Conversely, two independent grant paths to the same resource must be distinguished so they can be properly revoked.

After reconciliation, the official list is tagged as version `population-v1` with 156 grants. Reviewers are assigned based on system owner and business need; cases with conflicts are routed to an appropriate authorized person.

### 10.2. Decision Making

Results on the baseline list:

| Decision | Grant Count | Required Evidence |
|---|---:|---|
| Retain | 144 | Reviewer, rationale, and remaining scope needed |
| Revoke | 8 | Decision, due date, and execution work item |
| Time-bound exception | 4 | Risk acceptance, compensating controls, and expiration date |
| Total | 156 | Matches baseline list exactly |

All 156 grants have decisions, so decision coverage on the baseline list is 156/156. This does not mean all actions are complete.

### 10.3. Execution and Verification

At the initial aggregation, all eight revocation tickets reported execution complete, but only six grants had verification evidence. The remaining two grants lacked post-change exports from target systems.

At this point, the report must explicitly state:

```text
Decisions on baseline list: 156/156
Revocations reported executed: 8/8
Revocations verified: 6/8
Revocations pending verification: 2
Time-bound exceptions: 4
```

Do not report "100% revocation complete" based on ticket status. Upon checking the remaining two grants, the team found one privilege still persisted via a nested group. They fixed the source membership, waited for sync, and re-verified effective privileges.

Once all eight grants are verified, the review can meet closure criteria per the defined workflow if the four exceptions are validly approved and transitioned to a separate tracking mechanism. The closure report must still list the four active exceptions; do not turn them into eliminated privileges.

### 10.4. Handling In-Period Changes

Privileges newly granted after the baseline snapshot are tracked in a separate change list and handled per the declared mechanism. The report separates baseline results from supplemental results so readers know the denominator for each metric.

If a grant in the baseline list is deleted before the reviewer makes a decision, it can be recorded as revoked according to a verifiable change source. Do not delete the row from history to make the list look simpler.

## 11. Useful Metrics and Misleading Calculations

A dashboard should present decision progress, action progress, and risk backlog separately.

| Metric | Interpretation | What to Declare |
|---|---|---|
| Decision coverage | Grants with valid decisions / grants requiring review | Population version and delta handling |
| Verified action rate | Required actions verified / total required actions | Do not use closed tickets as the numerator |
| Overdue revocations | Revocation actions not meeting target past deadline | Separate unexecuted from unverified |
| Ownerless grants | Grant relationships lacking identified accountability | Do not exclude from denominator to improve metrics |
| Active exceptions | Count of approved grants or exception records | Clearly state counting unit and expiration dates |
| Data limitations | Uncollected or unresolved sources or scopes | Unknown must not be counted as no privilege |

Do not mix counts of people, accounts, grants, and tickets in the same fraction. One ticket can handle multiple grants; one grant may require multiple actions across different systems. Metrics must specify which unit is counted and when a unit is considered complete.

A high retention rate does not prove a poor review, nor does a high revocation rate prove a good review. Evaluate the input list, rationale quality, reviewer independence, and actual remediation results.

## 12. Common Mistakes and How to Fix the Evidence

### Keeping Only Aggregated Dashboard Snapshots

A dashboard may show 100% completion without linking individual privileges to decisions. Retain the versioned input list and decision records at sufficient granularity; summary visuals are only a supporting layer.

### Exporting Only Accounts Onboarded to PAM

This misses unmanaged administrative privileges or direct access paths. Reconcile against target systems and explicitly declare scope limitations if the review covers only PAM inventory.

### Treating a Disabled Account as Certain Proof of No Access

A disabled status in one source may not reflect tokens, active sessions, shared credentials, or other accounts belonging to the same principal. Verify across the architecture and relevant grant paths instead of inferring from a single status column.

### Reviewer Approves Without an Entitlement List

An "agreed" email not bound to a list version leaves verifiers unable to know what content was approved. Link decisions to a specific population and retain what the reviewer actually viewed.

### Approving Exceptions Without Expiration Dates

Exceptions easily become uncontrolled standing privileges. Add an owner, duration, reminder mechanism, risk approver, and compensating control evidence; track closure or renewal with a new decision.

### Closing Tickets Before Checking Effective Privileges

A configuration action may fail, be overwritten by reverse sync, or leave another grant path intact. Maintain a pending-verification state and close the action only when evidence meets defined targets.

### Using Stale Data with a Fresh Timestamp

The date a file was uploaded to the repository is not the snapshot date. Separate source time, export time, and storage time. When using older data, declare the lag and how changes were reconciled.

### Attaching Secrets to "Prove It Changed"

This creates extra credential copies and expands risk. Retain only reference IDs, versions or relevant rotation events, timestamps, and verification results; do not store secret values.

## 13. Practical Exercise

Suppose you receive an evidence package containing a table of 60 accounts, a manager's approval email, and 5 closed revocation tickets. The table lacks export timestamps, lacks grant paths, and does not distinguish personal accounts from service accounts.

Redesign the evidence package following these steps:

1. Define resource scope and unit of review. Explain why 60 accounts is not a sufficient denominator for the number of grants requiring review.
2. List sources to reconcile to find inherited privileges, nested groups, and vault credential retrieval permissions.
3. Propose minimum fields to link identity, owner, entitlement, and data snapshots.
4. Determine appropriate reviewers for service accounts and scenarios where a user self-reviews their own privileges.
5. Write one verifiable retain rationale, one conversion to JIT decision, and one time-bound exception.
6. Select evidence to verify each revocation ticket, including a case where a shared credential was already known to the user.
7. Write a closure report distinguishing completed decisions, verified actions, open findings, and exceptions.

A good result does not need more screenshots. It needs a clear enough data chain for another person to walk from scope to each grant, from grant to decision, and from decision to target system outcome.

## 14. Key Points to Remember

- Access review evidence must prove both input list coverage and individual privilege disposition outcomes.
- Accounts, users, grants, access sessions, and tickets are distinct units; do not use them interchangeably when calculating progress.
- Privilege usage logs support decisions but do not replace an inventory of access capability.
- JIT privileges require reviewing eligibility, activation conditions, and active states matching scope.
- A revocation decision is complete only when executed on the right grant path and verified against the target.
- Exceptions require an approver, expiration, compensating controls, and tracking mechanisms after the review closes.
- The evidence repository must preserve provenance, versions, and integrity, while protecting privileged access details and excluding secrets.
