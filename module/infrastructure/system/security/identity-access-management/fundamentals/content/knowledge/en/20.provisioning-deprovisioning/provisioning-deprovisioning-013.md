# Provisioning audit — Auditing access provisioning and deprovisioning

## 1. What does provisioning audit answer?

**Provisioning audit** is the systematic examination of account and access-right changes—from business justification, approval, and execution through outcome verification. Scope spans initial grants, updates, suspensions, and revocations, not merely successful account creations.

In IAM, a log entry saying "sent permission removal request" does not prove the user lost access. A successful API response may only mean the target queued work for later processing. Auditing must clearly distinguish intent, action, and actual outcome.

For example, an employee leaves at 17:00. The directory locks the account, yet a CRM app retains a local account and an open session. If reports inspect only directory status, they may conclude revocation finished while an access path remains open.

A thorough audit must answer:

- Who or which system requested the change, for which identity, and in which tenant?
- Why was the change needed, who held authority to approve, and which policy applied?
- Which specific accounts, roles, groups, permissions, and scopes were added or removed?
- Which component executed it, when, and on which target systems?
- To what extent were outcomes verified, and which errors or exceptions remain unresolved?

The goal is verifying that access has valid bases, aligns with least privilege, changes within required timeframes, and maintains traceability during incidents.

## 2. Distinguishing logging, reconciliation, and auditing

| Activity | Primary question | Typical output |
|---|---|---|
| Audit logging | What was recorded as having occurred? | Request, approval, execution, and verification events |
| Provisioning reconciliation | Does target state match desired state? | Discrepancies in accounts, memberships, and entitlements |
| Periodic access review | Does this person still need these permissions? | Decisions to retain, modify, or revoke permissions |
| Provisioning audit | Do processes and evidence prove provisioning/revocation worked properly? | Findings, impact, remediation actions, and re-test outcomes |

These activities complement rather than replace each other. Complete logs may still reveal a permission granted under faulty approval. Reconciliation showing clean current state does not prove excess access did not exist last week. Reviewing a revocation decision also does not prove the connector actually removed that permission.

Provisioning audits must combine change history, current state, and business justification. For sensitive access, add evidence from authorization enforcement points or suitable verification checks.

## 3. Defining scope and control objectives

### 3.1. Scope by identity and target system

Audit scope should include all identity types and grant paths actually in use: employees, collaborators, admin accounts, and service accounts or workloads where managed. For non-human identities, know owners, purposes, and retention bases rather than searching for HR records.

System scope does not stop at the IdP. It can span directories, SaaS apps, databases, privileged access management systems, and apps with local accounts. Explicitly document which targets are automated, which are manual, and which remain unintegrated.

A "100% revocation success" report is meaningful only when you know the denominator: how many accounts, permissions, and targets required revocation, and whether that inventory is complete.

### 3.2. Control objectives

| Objective | Example audit question |
|---|---|
| Authorized | Were admin privileges approved by the appropriate owner? |
| Accurate | Did connectors update the right identity, tenant, and scope? |
| Complete | Were all mandatory targets processed for an exit event? |
| Timely | Did old permissions lose effectiveness within required deadlines? |
| Least privilege | Do direct or inherited permissions exceed approved state? |
| Separation of duties | Did a requester self-approve a conflicting permission? |
| Traceable | Can requests trace through operations to per-target outcomes? |
| Evidence integrity | Can change executors delete their own audit trails? |

Specific criteria must follow organization-approved policies. Never impose one arbitrary revocation deadline across all permissions or assume automated logs satisfy every audit obligation.

## 4. Building an end-to-end evidence chain

```mermaid
flowchart LR
    A[Business basis] --> B[Change request]
    B --> C[Approval or policy decision]
    C --> D[Desired state]
    D --> E[Per-target operations]
    E --> F[Readback and verification]
    F --> G[Reconciliation and closure]
    E --> H[Errors and exceptions]
    H --> F
```

Every link needs identifiers connecting it rather than relying solely on proximate timestamps. One request can spawn multiple jobs across multiple targets, and one job can have multiple attempts.

### 4.1. Identifiers to distinguish

- **Change ID:** identifier of the business change, such as a department transfer.
- **Request ID:** identifier of the grant or revocation request in the workflow.
- **Target task ID:** identifier of the request's work at a single target system.
- **Attempt ID:** identifier of a single execution attempt for a task.
- **Event ID:** identifier of a specific log event.

Systems may use different names or combine concepts, yet must still distinguish requests, attempts, and events. Counting successful events does not equal counting completed requests.

### 4.2. Initiator, grantee, and executor

These three actors are often distinct. A manager requests a role for an employee, the app owner approves, and a connector service account executes. Logging only the connector loses "who requested and approved." Logging only the employee hides who modified the account.

Preserve links between initiators and executing services, while distinguishing human actions from policy-driven automation. Use stable identifiers and tenants to avoid confusion when emails or display names change.

### 4.3. Minimum data per event

| Data category | Fields to consider |
|---|---|
| Correlation | Event ID, change ID, request ID, task ID, attempt ID |
| Identity | Stable subject ID, tenant, target account, and corresponding mapping |
| Actors | Initiator, approver, executing service |
| Action | Account creation, group add, role removal, account lock, or other specific operation |
| Permission object | Managed role, entitlement, scope, and duration |
| Basis | Request ID, approval decision, policy, or related exception |
| Versioning | Desired-state, policy, and permission-mapping versions as needed |
| Timing | Occurrence time, log ingestion time, required effective time |
| Outcome | Accepted, applied, verified, failed, or undetermined |
| Evidence | Readback reference, target confirmation, and verification limitations |

Not every event carries every field. Automated events may point to a policy decision instead of manual approval. What must be verified is whether that basis is valid for the granted permission type.

Example role-removal verification event with purely illustrative data:

```json
{
  "eventId": "evt-9107",
  "eventType": "provisioning.verification.completed",
  "changeId": "chg-841",
  "requestId": "req-204",
  "targetTaskId": "task-crm-204",
  "attemptId": "attempt-2",
  "subjectId": "person-1842",
  "tenantId": "company-a",
  "targetSystem": "crm",
  "targetAccountId": "crm-user-778",
  "action": "REMOVE_ROLE",
  "role": "customer_exporter",
  "scope": "business-unit-south",
  "desiredVersion": 41,
  "occurredAt": "2030-04-12T10:05:00Z",
  "recordedAt": "2030-04-12T10:05:02Z",
  "outcome": "VERIFIED_STATE",
  "evidence": {
    "method": "target_membership_readback",
    "reference": "evidence-581",
    "rolePresent": false,
    "sessionAccessChecked": false
  }
}
```

This event proves the membership readback result under the recorded method. It does not prove old sessions lost data-export capability: `sessionAccessChecked` shows that limitation. When controls require session blocking, obtain corresponding evidence before concluding full completion.

## 5. Distinguishing levels of evidence

| Level | Example evidence | What can be concluded |
|---|---|---|
| Intent | Revocation request approved | Basis exists to execute revocation |
| Attempt | Connector dispatched command | An operation was attempted |
| Acceptance | Target returned job ID | Target accepted request per its contract |
| State | Readback shows role absent | Observed permission state at target changed |
| Enforcement | Appropriate check shows old action denied | Tested access path enforces revocation |

Required evidence depth depends on control objectives. Not every routine read permission requires live session testing after each edit. However, never relabel "accepted" as "verified" to make reports appear more complete.

Enforcement checks should use non-disruptive mechanisms such as policy evaluation or controlled test identities. Never execute real financial disbursements just to prove an approval role vanished. Testing one specific access path also does not prove all other paths are blocked.

## 6. Auditing across identity lifecycle events

### 6.1. Joiner — Initial provisioning

Verify account-creation basis, accurate identity mapping, baseline permissions, and permitted start timing. Default permissions must derive from valid policy; sensitive permissions require approvals if policy mandates.

Red flags needing investigation include accounts active before start dates without justification, privileges granted outside approved packages, wrong-tenant grants, or target accounts lacking an identifiable human or workload owner.

### 6.2. Mover — Job or scope changes

Check added, removed, and retained permissions. Role-changers accumulate old access easily if workflows only add new roles. Check scopes too: keeping the same role name while switching business units may still require revoking old scope.

When a permission comes from multiple roles, removing one role does not necessarily remove that permission. Audits must inspect remaining grant bases rather than searching only for a "remove role" event. Retained exception permissions need justification, owners, and expirations if temporary.

### 6.3. Leaver — Access termination

Check mandatory target lists, effective timestamps, and revocation evidence per target. A locked directory account does not prove local accounts, app sessions, API keys, or standalone paths were handled.

Processes may lock or suspend first while deleting accounts later per data and operational policies. Thus, "account still exists" is not automatically a defect if properly disabled; conversely, "deleted one account" does not prove all related credentials lost validity.

Data or job ownership transfers must be traceable if part of offboarding. Keeping a login account active solely to preserve data usually indicates a better handover mechanism is needed.

### 6.4. Temporary access, privileges, and service accounts

For temporary access, verify actual expiration timing and revocation outcomes, not solely the `expiresAt` field on requests. For privileges, examine approvals, scope, and separation of requester from approver per policy.

Service accounts require active owners, clear purposes, and right-sized permissions. When an owner leaves, never mechanically disable every workload they managed; run ownership transfers, credential reviews, and permission updates matching operational reality.

## 7. Conducting an audit

### 7.1. Lock questions and dataset scope

Define the time window, change types, target systems, and required evidence depth. Example: "Did customer-export revocations this month carry proper approvals and finish within required deadlines?"

Build expected changes from business sources or approved requests, then compare against provisioning jobs and target states. Sampling only existing success records in connector logs misses requests that never reached connectors.

### 7.2. Verify log collection completeness

Reconcile request and job counts at sources against ingested counts, watching for silent sources, ingestion lag, and data gaps. A running service does not guarantee the logging pipeline is healthy.

Heartbeats or event counts help detect collection drops without proving every operation logged accurately. Supplement with independent target-state comparisons and administrative paths capable of bypassing main workflows.

### 7.3. Trace requests to outcomes

For each request, determine the mandatory target set defined at change time. Track outcomes per target and desired version, avoiding using stale events from one request as evidence for a newer one.

A conceptual check can be expressed as:

```text
for each approved_revocation_request:
    mandatory_targets = effective_scope_of_request

    for each target in mandatory_targets:
        evidence = find_outcome_matching_request_identity_target_and_version

        if evidence missing:
            record UNVERIFIED
        if only acceptance_confirmation exists:
            hold AWAITING_VERIFICATION
        if outcome satisfies control_objective:
            compare effective_time against completion_deadline
```

This pseudocode illustrates logic, not a complete audit tool. Since current state may have evolved afterward, inspect version history and context: current access might have been re-granted via a valid new request rather than an old revocation failing.

### 7.4. Check discrepancies against target systems

Reconcile desired state against observed accounts, roles, groups, and entitlements. Record snapshot timestamps and scopes, since wide gaps between snapshots create transient skew.

Prioritize investigating excess permissions, ownerless accounts, overdue expired access, and direct out-of-band edits. Missing permissions also matter due to work disruption, yet under-provisioning metrics must not mask excess-permission risks.

### 7.5. Write findings and verify remediation

Each finding should state observed condition, violated criterion, blast radius, evidence, owner, and remediation deadline. Separate real control failures from evidence limits: missing logs do not prove unauthorized access happened, yet fail traceability goals.

Close findings only after remediation evidence and suitable re-testing. A status of "ticket created" merely starts remediation, not finishes it.

## 8. Situations easily causing false conclusions

### 8.1. Timeout after target applied

A connector may send a command successfully yet lose the response. Logged timeouts reflect what the connector knew, not that the target stayed unchanged. Audits must link attempts, readbacks, and final outcomes rather than counting each retry as a separate change.

### 8.2. Duplicate or out-of-order events

Pipelines may receive the same event twice or ingest an older version's outcome after a newer one. Use event IDs to spot duplicates; use versions and job states to reconstruct business timelines.

Never simply pick the row with the largest timestamp as current truth. Clocks skew, ingestion time differs from occurrence time, and late-arriving events can describe old operations. Keeping both source and ingestion timestamps clarifies these cases.

### 8.3. Partially succeeded requests

If four of five targets verified, reports must keep the fifth incomplete. Never use system-wide averages or a request-level `success` flag to obscure per-target statuses.

### 8.4. Manual changes and emergency access

Direct in-app actions still require detection and linkage to bases. Emergency access may be valid under policy, yet requires actor, justification, duration, and corresponding post-use audit. Exceptions never excuse skipping logs or holding indefinite permissions.

### 8.5. Readback reading stale data

If "verification" merely re-reads the newly updated central database, it proves nothing about target changes. Even target read APIs might query lagging replicas; understand consistency characteristics and document limitations.

## 9. Protecting and maintaining evidence quality

### 9.1. Separate mutation rights from log-deletion rights

Authorize evidence stores by job need. Connector accounts need event-write rights, yet should not implicitly alter or delete history. Admin rights over log stores, collection configs, and report exports also require monitoring.

Append-only stores, configured retention immutability, and integrity checks reduce tampering risk, though they do not prove source events were accurate or complete. Hashes provide valid verification only when comparison anchors are protected; anyone able to alter both data and hashes can produce matching pairs.

When erroneous events are discovered, append corrective events linked to originals rather than silently rewriting history. Specific mechanics must match system data-governance policies.

### 9.2. Minimize sensitive data

Never log passwords, access tokens, refresh tokens, private keys, or connector secrets in audit logs. Personal data and business justifications should also be recorded only to the depth needed for audit objectives.

References to detailed evidence may fit better than copying full sensitive payloads into every event. However, references must remain reachable throughout retention periods, enforce read access controls, and support integrity checks when needed.

### 9.3. Retention and retrievability

Retention periods follow policy, investigative needs, and organizational obligations; no single number fits every system. Account for raw evidence, search indices, identity mapping data, and readability of legacy formats.

Periodically test evidence retrieval or restoration. Existing reports that cannot trace back to original events and bases limit audit explainability.

## 10. Example investigation of a permission revocation

Minh's customer-data export duty ends at 17:00. An approved request must remove `customer_exporter` in CRM within the internal deadline and handle sessions per that permission's policy.

| Milestone | Observed evidence | Interpretation |
|---|---|---|
| 17:00 | Desired state drops role; valid request exists | Basis and revocation timestamp established |
| 17:01 | Connector sends command; target returns pending job | Does not yet prove access is gone |
| 17:03 | CRM readback shows role absent | Membership state evidence exists |
| 17:04 | Old session discovered still using role copy | Revocation has not met set enforcement goal |
| 17:06 | Session handled; appropriate check returns deny | Tested access path enforces revocation |

Audits must not record 17:01 as completion time if criteria require access loss on active paths. Compare the timestamp meeting criteria against the committed deadline and explicitly document check scope.

If session-handling logs are absent, an appropriate conclusion is "insufficient evidence to confirm full revocation completion time," while seeking additional evidence. Never assume sessions are safe solely because membership vanished, nor assert data export occurred without usage evidence.

## 11. Metrics and self-check questions

Metrics should pinpoint unmet controls rather than merely counting activity:

- Percentage of due requests verified across all mandatory targets.
- Overdue revocations broken down by sensitivity and target system.
- Latency from required effective time to evidence satisfying criteria.
- Excess permissions, ownerless accounts, and overdue exceptions via reconciliation.
- Requests lacking approval bases, identity mappings, or evidence chains.
- Disconnected log sources, collection gaps, and tasks with undetermined outcomes.

Specify denominators, time windows, and coverage scope. Legitimately cancelled or future-dated requests must be categorized cleanly without arbitrarily excluding hard cases from reports.

When evaluating a design, test whether you can answer: can it spot requests never dispatched to connectors; can current permissions trace back to grant bases; can it prove old permissions vanished within deadlines; and if an admin edits permissions directly, what independent trail reveals it?

Provisioning audit delivers value when it connects **valid bases**, **accurately scoped changes**, and **verified outcomes**, while honestly surfacing remaining errors or evidence gaps.
