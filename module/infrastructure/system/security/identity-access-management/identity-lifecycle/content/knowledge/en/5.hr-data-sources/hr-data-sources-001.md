# HR system in IAM HR data sources

## 1. What is an HR system and why does IAM need it?

An **HR system (human resources system)** is a system used to manage data and processes related to workers: recruitment, personnel records, employment relationships, organizational structure, role changes, leaves of absence, terminations, or contract endings. In many organizations, a **Human Resources Information System (HRIS)** or **Human Capital Management (HCM)** is an *authoritative source* for these personnel events.

In **Identity and Access Management (IAM)**, the HR system helps determine **who has a valid relationship with the organization, when that relationship starts or changes, and when it ends**. This is a critical input to the **Joiner–Mover–Leaver (JML)** identity lifecycle:

- **Joiner:** personnel are hired or a contract takes effect, triggering identity creation, account preparation, and provisioning of appropriate initial access.
- **Mover:** personnel change department, role, manager, location, contract type, or scope of work, triggering access evaluation and updates.
- **Leaver:** the working relationship ends, triggering access disabling and revocation of permissions that are no longer valid.

**An HR system is not an IdP.** The HRIS primarily provides facts about employment relationships; the **Identity Provider (IdP)** manages authentication, sign-in state, and related access policies. **SSO** allows users to access multiple applications via federated sign-in; **SCIM** or provisioning APIs can synchronize accounts and groups to target systems. These mechanisms work together but address different responsibilities.

For example: the HR department records an employee's official termination date. This record **does not automatically cause** that person's active login sessions to be revoked. IAM must ingest the event, apply policy according to the effective timestamp, lock the identity at the IdP, handle live sessions/tokens and revoke permissions in target systems, and then reconcile the results.

## 2. Distinguishing HRIS, IdP, directories, and IGA

| System | Primary data or function | Role in the identity lifecycle |
|---|---|---|
| **HRIS/HCM** | Personnel records, worker ID, employment status, organization, manager, effective time | Trigger source for many Joiner–Mover–Leaver events |
| **ATS — Applicant Tracking System** | Candidates, recruiting, and onboarding workflow | Can generate signals to prepare accounts before HRIS confirms an official employee |
| **Directory / identity directory** | Technical identifiers, usernames, groups, account attributes | Stores and supplies identity information for systems to consume |
| **IdP** | Authentication, MFA, federated sign-in, session policy | Controls whether an identity can sign in |
| **IGA — Identity Governance and Administration** | Access request workflows, approvals, roles, access reviews, evidence | Orchestrates access rights and lifecycle governance |
| **SCIM / provisioning connector** | Creates, updates, disables accounts and groups per target system capabilities | Enforces part of lifecycle changes in applications |
| **Business applications** | Resources, data, local sessions, internal roles or permissions | Enforces actual access rights |

It is necessary to distinguish an **authoritative data source per attribute** from the notion of "a single database that is true for everything." An HRIS can be the canonical source for **employment status**, but it is not the place that decides whether a person is allowed to view confidential documents, approve transactions, or use production APIs.

Sensitive permissions often also depend on data owners, security policies, approval requirements, and **RBAC/ABAC** rules. HR data is an input to decisions; it **does not replace** the entire authorization decision.

## 3. Architecture for integrating an HR system with IAM

A typical design separates the HR system, data synchronization layer, lifecycle orchestrator, and access enforcement systems.

```mermaid
flowchart TD
    A["HRIS / HCM: personnel records and events"] -->|"API, webhook, batch, CDC if supported"| B["Integration and normalization layer"]
    X["Other authoritative sources: partners, contractors"] -->|"Events and statuses"| B
    B -->|"Schema validation, identity keys, effective time"| C["Identity store / JML orchestrator"]
    C -->|"Create, lock identities and attributes"| D["IdP / directory"]
    C -->|"Requests, approvals, SoD"| E["IGA / access governance"]
    E -->|"Approved entitlements and policies"| C
    C -->|"SCIM / provisioning API"| F["Target applications and services"]
    D -->|"SSO / federation"| F
    C -->|"Events and outcomes"| G["Audit / monitoring"]
    F -->|"Reconcile actual state"| G
    G -->|"Discrepancies and exceptions"| C
```

Processing steps may include:

1. **Ingestion:** read HRIS records or receive change events. The source must be authenticated and the transport channel protected.
2. **Normalization:** map HRIS business fields to a shared identity model; identify source, relationship type, version, and effective time.
3. **Resolution:** map the event to the right IAM identity using a durable key; detect duplicates, missing data, or conflicts.
4. **Policy evaluation:** determine whether to create, update, suspend, or terminate the identity; compute entitlements to grant and revoke.
5. **Execution:** update the IdP, groups, and target applications; require approvals before granting sensitive access.
6. **Reconciliation:** verify actual state, record errors, retry according to policy, and create exception handling tasks if needed.

**An event being "processed" does not mean an access change is "completed."** Only when target systems confirm or the reconciliation process verifies the desired state does IAM have sufficient basis to mark the outcome complete.

## 4. Which HR data does IAM need?

IAM should only retrieve **the fields necessary** for identity resolution, policy application, and access management. Do not synchronize all HR data just because the system can access it.

| Logical field | Illustrative example | Purpose in IAM | Notes |
|---|---|---|---|
| `person_id` or `worker_id` | `W-10284` | Durable identifier key across the lifecycle | Do not use name or email as the unique key |
| `employment_id` / `assignment_id` | `A-891` | Distinguish multiple contracts or positions for the same person | One individual may have multiple working relationships |
| `worker_type` | `EMPLOYEE`, `CONTRACTOR` | Select policies for employees vs. partners | May require non-HRIS sources for contractors |
| `employment_status` | `PRE_HIRE`, `ACTIVE`, `TERMINATED` | Detect working relationship states | Must understand the exact meaning of source system status codes |
| `effective_from`, `effective_to` | UTC timestamp or date in policy time zone | Determine when access needs to change | Distinguish recorded time from effective time |
| `department_id`, `org_unit_id` | `FIN-02` | Map groups and baseline access | Stable codes are better than display department names |
| `job_code` / `position_id` | `FIN-ANALYST` | Input for determining business roles | Job title alone is not automatically sufficient to grant privileges |
| `manager_worker_id` | `W-10007` | Find manager for verification and approvals | Verify manager is still active and avoid relationship cycles |
| `cost_center` / `location_id` | `CC-42`, `HCM-01` | Attributes for ABAC when policies exist | Do not infer sensitive access from a single field |
| `source_system`, `record_version` | `HRIS-A`, `126` | Source traceability and protection against stale events | Versioning rules are needed per identifier |
| `event_type`, `event_id` | `WORKER_TRANSFERRED` | Identify change type and prevent duplicate processing | Event ID does not replace final state verification |

Data such as salary, medical records, national ID numbers, family information, or home addresses are usually **not needed** for routine account provisioning workflows. If required for a special case, there must be a clear purpose, processing basis, access restrictions, and appropriate retention period.

### 4.1. Identity keys and mutable contracts

A person can change their full name, email, department, or be rehired. Therefore, a **durable HR ID** must be distinguished from a **username** and **display email**. However, not every HRIS guarantees that `worker_id` is preserved upon rehire or legal entity merger. IAM must verify this through the data contract and have procedures to handle duplicate or reused identifiers.

For organizations that support concurrent contracts, the data model should separate:

- **Person:** the human subject with a shared identifier when valid evidence exists.
- **Employment/engagement:** each employment or collaboration relationship, with start and end dates.
- **Assignment:** position, project, organizational unit, or scope of responsibility per period.
- **Digital identity/account:** the technical account managed by IAM in the IdP and applications.

For example, a worker has two active assignments: if one assignment ends while the other remains valid, the workflow may revoke only the access of the ended assignment; it should not automatically delete the entire identity. Decisions must follow organizational policy and actual employment relationship data.

### 4.2. Data contract between HR and IAM

Both operations teams need to agree on a **data contract** that clearly defines:

- Which fields are mandatory, data types, allowed values, and the authoritative system.
- Reconciliation keys and matching rules for a person with multiple contracts or rehires.
- Which events mean **join**, **role change**, **suspension**, **leave of absence**, and **termination**.
- **Effective time** of events, time zones, early update policies, and retroactive changes.
- Delivery frequency, acceptable latency, lost-event recovery capabilities, and error-handling SLAs.
- How corrective updates, termination cancellations, or leave schedule changes are sent.
- Access permissions to HR data and the evidence retained in IAM.

If the same `status=INACTIVE` field can mean "on leave" or "contract terminated" depending on the HRIS, IAM **must not guess**. Meanings must be standardized before triggering the corresponding revocation action.

## 5. Ways to receive data from an HR system

Depending on the product and operational requirements, an HRIS may offer different integration mechanisms:

| Mechanism | Characteristics | Design considerations |
|---|---|---|
| **API polling** | IAM periodically calls the HRIS API to fetch changes | Rate limiting, pagination, checkpoints, API permissions |
| **Webhook / event** | HRIS sends notifications when data changes | Source authentication, replay protection, retries, duplicate delivery |
| **Batch / file export** | HRIS exports lists on a schedule for IAM import | File protection, encryption, completeness checks, latency |
| **Change Data Capture (CDC)** | Receive changes from a data stream if the platform supports it | Consistency, access permissions, and schema contracts |
| **Combined event + reconciliation** | Events processed fast, periodic state scans to detect drift | Balances speed and recovery when events are lost |

No mechanism guarantees absolute "exactly once" delivery across every network layer and target system. In practice, you usually need **idempotent processing**, retry capability, stale-event detection, state reconciliation, and error recovery mechanisms.

**Illustrative** HR event example containing only the fields IAM needs:

```json
{
  "event_id": "hr-event-000245",
  "event_type": "WORKER_TRANSFERRED",
  "source_system": "hris-primary",
  "record_version": 127,
  "occurred_at": "2026-11-20T08:30:00Z",
  "effective_at": "2026-12-01T00:00:00+07:00",
  "subject": {
    "worker_id": "W-10284",
    "employment_id": "EMP-8841",
    "worker_type": "EMPLOYEE",
    "employment_status": "ACTIVE",
    "department_id": "FIN-02",
    "job_code": "FIN-ANALYST",
    "manager_worker_id": "W-10007"
  }
}
```

In the example, **`occurred_at`** is when the system recorded the event; **`effective_at`** is when the role change takes effect. IAM must use the effective timestamp per policy to avoid granting new access too early or revoking old access at the wrong time.

If a webhook only notifies that "the object changed" without sufficient data, IAM can use the key provided by the webhook to call the **authoritative HRIS API**, fetch the latest snapshot, and recompute the desired state.

## 6. Joiner: from personnel record to valid account

When an employee is about to start work, the HRIS may emit a hire record or a `HIRED` / `ONBOARDING_APPROVED` event. A Joiner workflow should:

1. **Verify conditions:** the contract is approved, start date and relationship type are clear; ensure the record has not been canceled and there is no duplicate identity.
2. **Create or link identity:** map the person/worker ID to a stable identity ID in IAM. If a prior record exists, handle it according to rehire or contract-change rules.
3. **Prepare accounts:** create the IdP account, apply MFA, device policies, and manager info; it may be placed in a non-login state during preparation.
4. **Compute baseline access:** use role, department, location, and contract to compute initial access under RBAC or ABAC attributes.
5. **Approve special access:** sensitive financial access, system administration, or confidential data must go through a resource owner workflow.
6. **Activate at the right time:** grant access when the relationship and start conditions take effect; do not grant all permissions by default as soon as HR opens a record.
7. **Reconcile:** confirm account, group, and permission states in applications, logging errors and remaining exceptions.

An important decision is **pre-provisioning**: creating accounts ahead of the start date to prepare devices and applications while still blocking login until the valid time. When access is granted must depend on policy, without assuming the HR record entry date is the start of work.

**Example:** HRIS records employee B starting on 01/12. IAM can create the account on 28/11 in an inactive state, assign initial configurations, and only allow login on schedule. If HR cancels the hire before the start date, the workflow must cancel or lock the prepared account and clean up assigned permissions.

## 7. Mover: updating organization, manager, and existing access

Mover is not just a "title change." HR events that can change access needs include:

- Changing department, reporting unit, or project.
- Taking on a new role, changing responsibilities, or getting promoted.
- Changing location, contract type, or legal entity.
- Changing manager, affecting approval chains and access ownership.
- Temporary secondment to another unit and then returning.

IAM must compute the **desired access set** from the new state and compare it against currently effective access:

```text
desired = base_access(new_role, new_org, current_policy)
          + valid_approved_exceptions

grant   = desired - actual_effective_access
revoke  = actual_effective_access - desired

for entitlement in grant:
    require_approval_if_sensitive(entitlement)
    provision(entitlement)

for entitlement in revoke:
    deprovision(entitlement)

reconcile_with_target_systems()
```

This is **pseudocode**. Effective access may come from IdP groups, internal roles, direct grants, ABAC, privileged accounts, or standalone credentials. Detecting residual access requires checking all relevant access sources.

**Role change example:** an employee moves from Sales to Finance. HRIS updates `department_id` and `job_code` with an effective timestamp. IAM revokes sales groups, evaluates new financial reporting access, and checks **Separation of Duties (SoD)**. If the employee needs access to both groups for handover, overlapping access must have time-bound approval and automatically expire.

**Only adding new groups without revoking old groups** is a common mistake leading to privilege accumulation across transfers.

## 8. Leaver: termination source and access revocation

Termination events carry high security impact, so they require an authorized event source, effective time, termination classification, and clear processing SLAs.

Typical workflow:

1. **Confirm Leaver event:** receive `termination_date` / `effective_at` and official status; handle cancellation or adjustment of the decision.
2. **Enforce at the right time:** for cases requiring urgent termination of access, security policy may require immediate locking upon receiving an authoritative event, without waiting for the next batch.
3. **Lock login paths:** disable the account at the IdP, handle SSO, VPN, and related sign-in methods.
4. **Revoke sessions and credentials:** terminate sessions where supported, handle live refresh/access tokens, API keys, SSH keys, certificates, and local accounts.
5. **Revoke entitlements:** remove groups, roles, and direct permissions; deprovision in SaaS via SCIM/API where supported.
6. **Transfer resources:** handle data, tasks, project ownership, calendars, and mailboxes per company policy.
7. **Verify:** reconcile accounts and permissions at each target; record failed tasks for manual remediation.
8. **Retain and delete per policy:** do not equate immediate locking with complete record deletion, as record retention and audit trail requirements may still apply.

| Layer | Residual access scenario | Control |
|---|---|---|
| IdP | Account not disabled due to missing event | Fast JML sync, retries, and error alerts |
| SSO / application | Cookie session remains after IdP login is locked | Session revocation, timeouts, and target app checks |
| SCIM / provisioning | Connector returns error or app lacks support | Reconciliation and manual deprovision workflow |
| API / engineering tools | Personal access tokens, SSH keys, or separate credentials remain active | Inventory, credential revocation/rotation |
| Internal permissions | Group removed but directly assigned role not revoked | Compare effective permissions in each application |

**HRIS confirming termination of employment is the trigger condition, not proof that access has been terminated.** Final proof must come from execution workflows and actual state verification.

## 9. Events beyond the three basic JML groups

Not every HRIS change reduces cleanly to "add, move, leave."

### 9.1. Long-term leave or suspension

A person may retain an employment relationship while requiring access restrictions during long-term leave or suspension. **`SUSPENDED`**, **`ON_LEAVE`**, and **`TERMINATED`** must be distinguished with semantics agreed upon by HR and security. Reactivation must verify the new status, policies, and required approvals.

### 9.2. Rehire

A former worker may return under a new contract. IAM must verify whether it is the same person, whether the identity ID may be reused, and **not automatically restore old permissions** that are no longer needed. By default, compute access for the current role; retain linkage/audit information only per policy.

### 9.3. Retroactive effective changes

HR may correct an event after its effective date (for example, a department transfer effective from the start of last month). IAM must compute the current state from authoritative snapshots or valid events, avoiding misinterpretation based on message arrival order. Any impact on permissions that existed during the prior window should be logged for review.

### 9.4. Workers with multiple contracts or units

An individual may hold multiple positions, contracts, or roles concurrently. Closing one contract record does not necessarily mean the identity is no longer valid. IAM needs a policy defining **when all authoritative relationships have ended** and which permissions belong to each relationship.

### 9.5. Contractors not managed by HRIS

Some organizations manage contractors via a **Vendor Management System (VMS)** or partner management platform. If the HRIS does not cover this group, IAM needs to add an authoritative source, an internal sponsor, and an expiration date. "Not present in HRIS" must not be treated as the sole evidence to delete an account when ownership belongs to another system.

## 10. Data reliability: ordering, duplicates, and timing

Integration systems frequently encounter missing, delayed, duplicate, or out-of-order data. IAM must therefore design workflows resilient to these scenarios.

### 10.1. Idempotent processing and stale events

For example, HRIS sends `event_id=hr-event-000245` twice. Processing the second delivery must not create duplicate accounts or grant duplicate entitlements. Processed event keys should be stored, and HR data versions tracked per subject.

If version 127 has already been applied, and a message for version 126 arrives late, IAM must not overwrite the current state with stale information. **Do not compare timestamps blindly**, because multiple sources or objects may emit timestamps differently.

### 10.2. Timing and effective time

Clearly distinguish:

- **Event occurred at:** when the change action was recorded at the source.
- **Event received at:** when IAM received the message.
- **Effective at:** when the relationship or position actually takes effect per policy.
- **Provisioned at / revoked at:** when the target system executed the change.
- **Verified at:** when the outcome was successfully verified.

Each timestamp type serves a different purpose. Record them in UTC or with offsets, and apply consistent local calendar rules when required.

### 10.3. Retries, dead-letter queues, and reconciliation

When a target API is unavailable, the workflow must retry with backoff, manage rate limits, and avoid creating inconsistent states. After a configured number of failures, route to an error queue or manual remediation task with an assigned owner. Specifically, **Leavers and sensitive access** must be prioritized by risk level.

**Reconciliation** inspects actual state across HRIS, IAM, IdP, and applications rather than trusting individual webhook outcomes alone. For instance, an HR record marked `TERMINATED` while an application still shows `ACTIVE` must become a discrepancy requiring remediation.

```mermaid
sequenceDiagram
    participant HR as HRIS
    participant IN as IAM ingestion
    participant IAM as IAM / IGA
    participant APP as Target application
    participant AUD as Audit / reconciliation
    HR->>IN: WORKER_TERMINATED (event_id, version, effective_at)
    IN->>IN: Authenticate source, deduplicate, normalize
    IN->>IAM: Confirmed HR status
    IAM->>APP: Disable account / revoke access
    alt Success
        APP-->>IAM: Execution result
        IAM->>APP: Read back state
        APP-->>IAM: No effective access remains
        IAM->>AUD: Record VERIFIED
    else Error or unverified
        APP-->>IAM: Error / timeout
        IAM->>AUD: Record PENDING or FAILED, alert
        IAM->>APP: Controlled retry / exception handling
    end
```

## 11. Data quality and operational controls

An HRIS with the right business role but inaccurate or severely delayed data can still cause IAM to grant wrong permissions. The following metrics should be tracked:

| Metric | Control question | Action on anomaly |
|---|---|---|
| **Required-field completeness** | Are worker ID, status, effective date, or manager missing? | Block or route incomplete events to review |
| **Identity duplication rate** | Does one person have multiple unlinked records, or do multiple people share an ID? | Investigate reconciliation and fix source data |
| **JML event latency** | How long from HR effective time until IAM receives it? | Identify integration bottlenecks, escalate alerts for high-risk events |
| **Revocation latency** | How long from Leaver until all targets are verified? | Prioritize highly sensitive access, address slow targets |
| **Verified provisioning rate** | How many changes have been verified at the target? | Fix connectors, retry, or inspect manually |
| **Orphan accounts** | Are there local accounts without a valid identity or contract? | Verify owner and revoke if no basis remains |
| **Residual access** | Do actual entitlements exceed desired access? | Revoke, require exception approval, or fix policy |
| **HR/IAM record mismatches** | Are there terminated workers still active in the IdP? | Investigate immediately based on risk level |

Review frequency, SLAs, or alert thresholds should match the organization's scale, sensitivity, and policies. No single fixed SLA fits every system and relationship type.

## 12. Privacy and security of HR data

HR data is often sensitive and may be protected by legal or internal requirements. IAM integrations must adhere to **data minimization**:

1. **Fetch only attributes IAM truly needs:** use durable IDs, status, position, role, and effective timestamps rather than copying entire personnel files.
2. **Restrict integration accounts:** the HRIS reader account may only read approved datasets; credentials must be protected and rotated.
3. **Protect data in transit and at rest:** use TLS and appropriate encryption/access controls.
4. **Keep sensitive data out of logs:** logs should record event IDs, technical identifiers, processing status, and necessary errors; avoid logging full records or authentication secrets.
5. **Control access to audit data:** not every technical support staff member needs to read HR information or a worker's change history.
6. **Retain and delete appropriately:** establish retention schedules for data and audit evidence per applicable regulations and business needs.
7. **Monitor sources and versions:** detect abnormal mapping changes, integration API permissions, and HRIS schema changes.

If IAM operations need to inspect a failed event, prioritize **event ID, error codes, before/after state, and trace ID** rather than copying PII from the HRIS payload.

## 13. Relationship between the HR system and service accounts

**Service accounts, workload identities, bots, and CI/CD runners** do not have employment relationships in the HR sense, so they must not be managed by trying to assign an `employment_status` to each machine.

However, the HRIS can relate **indirectly**: a service account has a human employee owner. When the owner changes roles or leaves, IAM must identify the service accounts and credentials they are responsible for and execute workflows for **ownership transfer, access review, and secret rotation** as needed.

For example, the service account `finance-report-exporter` is owned by an employee on the Finance team. When that person leaves the company, the workload may still need to operate. Therefore, the right solution is usually **approved ownership transfer and access review**, not blindly deleting a workload serving critical business functions.

For machine identities, the authoritative source may be a **service catalog, CMDB, workload platform, or machine identity issuance system**. Each identity type should have its own source of truth and lifecycle workflow, linked to the HRIS where human ownership responsibilities exist.

## 14. Practical scenario: an employee transfers departments and then leaves

Suppose employee **Minh** works in the Sales department. HRIS records:

- `worker_id = W-4102`, status `ACTIVE`.
- `department_id = SALES`, `job_code = SALES-ANALYST`.
- `manager_worker_id = W-3001`.

IAM uses this data to create an identity in the IdP, assign the employee portal access group, and grant read access to sales reports. Access to view sensitive customer lists requires data owner approval.

### Phase 1: Mover

HRIS records Minh transferring to Finance effective 01/12. IAM receives the event before the effective date and plans:

| Access | While in Sales | After transfer to Finance | Action |
|---|---|---|---|
| Internal portal sign-in | Yes | Yes | Retain baseline access |
| Read sales reports | Yes | No longer needed | Revoke when role change takes effect |
| Read financial reports | Not yet | Allowed upon approval | Grant after approval |
| Export customer data | Time-bound exception | No | Revoke permission and related credentials |

IAM simultaneously checks **SoD** to prevent conflicting permission combinations during the transition. After execution, IAM reconciles actual permissions in applications, especially permissions assigned directly outside IdP groups.

### Phase 2: Leaver

Early the next month, HRIS receives a termination decision effective on a specified date. IAM computes the lock time per policy, and then:

- Disables the identity and sign-in paths at the IdP.
- Revokes groups/roles and internal access rights.
- Revokes sessions, tokens, API keys, or other credentials within its control.
- Checks both SCIM-integrated applications and applications with local accounts.
- Transfers service account ownership if Minh is an owner.
- Stores evidence and alerts if any target still reports an active account.

This case shows that **HRIS is responsible for providing facts about the employment relationship**, while **IAM is responsible for turning those facts into a valid access state**. Residual access is only caught when actual state reconciliation is performed.

## 15. Common implementation mistakes

| Mistake | Impact | Remediation |
|---|---|---|
| Using email as the primary sync key | Email changes or reuse cause wrong account linking | Use durable keys, linking rules, and duplicate checks |
| Equating `created_at` with `effective_at` | Premature provisioning or mistimed revocation | Design explicit timestamp semantics |
| Handling only Joiner and Leaver, skipping Mover | Old permissions accumulate across role changes | Compute desired access and revoke the difference |
| Treating every `INACTIVE` status as termination | Leave or suspension handled incorrectly | Standardize status dictionary between HR and IAM |
| Granting sensitive roles directly from `job_title` | Excessive privilege or Segregation of Duties conflicts | RBAC/ABAC, approvals, and SoD |
| Relying solely on webhooks | Lost events cause prolonged state drift | Periodic reconciliation with sources and targets |
| Processing duplicate events non-idempotently | Duplicate accounts created, duplicate tasks triggered | Event IDs, versions, safe retries |
| Treating IdP disable as complete offboarding | Sessions, tokens, and app accounts remain | Revoke at every layer and verify actual state |
| Not managing contractors outside HRIS | Accounts lack owners or end dates | Add VMS/sponsor as authoritative source |
| Synchronizing full personnel files | Increases privacy risk and attack surface | Data minimization and data access controls |

## 16. Design principles to remember

An effective HR system–IAM integration must answer: **Which source confirms this person has a valid relationship? Which change takes effect when? Which technical identity corresponds to them? Which permissions must be granted or revoked? How do we verify applications executed it?**

Key principles:

1. **HRIS is an authoritative personnel event source within its scope**, not the decision-maker for all access rights.
2. **Separate human identity, employment relationship, assignment, and technical account** to handle role changes, multiple contracts, leaves, and rehires.
3. **Use stable keys and clear data contracts**, distinguishing recorded, received, and effective timestamps.
4. **Tie JML to both granting and revoking access:** Joiner sets up timely access; Mover reduces old access; Leaver terminates all invalid access paths.
5. **Orchestrate across IAM/IGA, IdP, SSO, SCIM, and target applications**, verifying effective access rather than just confirming commands were sent.
6. **Ensure fault-tolerant operations:** idempotency, retries, ordering handling, reconciliation, and risk-based alerting.
7. **Minimize HR data exposure:** minimal collection, integration protection, audit controls, and purposeful retention.
8. **Cover non-HRIS sources:** contractors and service accounts require their own sources of truth, sponsors/owners, and lifecycles.

**Conclusion:** The HR system is a critical starting point for identity lifecycle management, but **IAM only truly reduces residual access when personnel events are translated into grant/modify/revoke actions and verified at target systems**.
