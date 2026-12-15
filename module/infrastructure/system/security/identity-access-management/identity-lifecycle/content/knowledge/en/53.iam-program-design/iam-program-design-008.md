# Defining Auditing in IAM Program Design

An **Identity and Access Management (IAM)** program can genuinely control access only when the organization can answer: **who did what, on which identity or account, for what reason, under which policy, when, with what outcome, and what evidence confirms the state in target systems?** The set of requirements for recording, protecting, correlating, retaining, inspecting, and using that information is called **audit design**.

For example, HR reports an employee terminated at 18:00. IAM sends an IdP disable command at 18:01 and a SCIM command to an application at 18:02. However, the app errors out and a local account remains active until 18:20. If only a single line "Leaver processed successfully" is logged at 18:02, reports conceal **18 minutes of lingering access**. Proper auditing separates business events, decisions, commands, execution outcomes, and target readback evidence.

This lesson belongs to the **IAM Program Design** chapter of module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`. Content focuses on **Joiner–Mover–Leaver (JML)** identity lifecycle management, IdP, SSO, SCIM, RBAC/ABAC, service accounts, privileged access, and reducing residual access.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **audit log**, **audit trail**, **evidence**, **monitoring**, **access review**, and **reconciliation**.
2. Select events to record for identity lifecycles, accounts, roles, policies, approvals, login sessions, and permission changes.
3. Define audit records with actor, subject, target, action, reason, policy version, timestamps, correlation IDs, and verifiable outcomes.
4. Design the linkage chain **authoritative source → IAM decision → execution request → target outcome → reconciliation/remediation**.
5. Handle auditing for privileged accounts, break-glass, service accounts, workload identities, and multi-system provisioning.
6. Protect integrity, confidentiality, access control, availability, and retention lifecycles of audit data.
7. Design test cases and metrics to detect missing logs, out-of-order records, residual access, or events lacking completion evidence.

## 2. What Does Auditing Mean in IAM?

**Auditing** is the capability to reconstruct and evaluate security- or identity-governance-significant activities from systematically collected records and evidence. It is not merely turning on a "Enable logging" toggle.

| Concept | Purpose | Example |
|---|---|---|
| **Event log** | Record a single technical or business event. | "Connector sent disable account request." |
| **Audit trail** | Link events into a traceable chain. | HRIS Leaver → IAM policy → SCIM command → SaaS confirmed. |
| **Audit evidence** | Data proving something occurred or a state was observed. | Approver decision, API response, permissions read back at target. |
| **Monitoring / alerting** | Observe and alert on anomalous behavior or threshold breaches. | Leaver is effective yet a SaaS account remains active. |
| **Access review** | Authorized party certifies whether existing access is still needed. | Data owner selects Revoke on report export access. |
| **Reconciliation** | Compare desired access state against actual state. | IdP disabled yet local account still active. |
| **Forensic investigation** | Reconstruct timeline, blast radius, and root cause of an incident. | Who granted admin rights and from which sessions were they used. |

**Auditing does not make access decisions itself.** Policy and role models define valid permissions; approvals supply consent when needed; provisioning applies changes; auditing preserves the trail and evidence to inspect all of those steps.

**Having a log does not equal proving success.** For example, `HTTP 200` from a gateway proves the call was handled under API semantics, not necessarily that the user lost all effective permissions in SaaS. To conclude revocation, read back permissions at the target or obtain equivalent evidence explicitly defined in the control contract.

## 3. Defining Audit Questions Before Choosing Technology

Different stakeholders ask different questions:

| Audit Consumer | Key Questions |
|---|---|
| **IAM operations** | Which JML events remain unprocessed? Which connectors failed, and how many retries ran? |
| **Application / data owners** | Who received roles or data rights? Who approved them and are they still fit for purpose? |
| **Security Operations** | Which accounts were locked, who unlocked them, and what privileged sessions ran afterward? |
| **Internal audit / compliance** | What evidence proves workflows executed and exceptions were governed? |
| **Incident response** | What permissions existed during the incident window, who used them, and when were they revoked? |
| **Privacy / data governance** | What personal data does audit store, who can view it, and how long is it retained? |
| **Platform engineering** | Which integrations drop events, change schemas, or exhibit clock skew? |

From these questions, design must determine **mandatory events**, **data sources**, **accountable parties**, **timestamps**, **trustworthiness**, **acceptable latency**, **retention periods**, and **result verification methods**.

Do not design auditing by dumping full payloads from every system. Storing everything can leak secrets or personal data and inflate costs while still lacking sufficient semantics for auditing.

## 4. Audit Scope: Covering Both Decision and Execution Points

An audit boundary diagram must span the entire IAM cycle:

~~~mermaid
flowchart LR
    SRC["HRIS / VMS / Service catalog<br/>Authoritative events"] --> INGEST["Identity event ingestion<br/>Validate + correlate"]
    INGEST --> DECIDE["IAM / IGA<br/>Policy + role + approval"]
    DECIDE --> ACT["Provisioning<br/>SCIM / API / PAM / IaC"]
    ACT --> TARGET["IdP / SaaS / Cloud / DB<br/>Accounts + entitlements"]
    TARGET --> VERIFY["Target readback<br/>Reconciliation"]
    SRC --> AUDIT["Central audit pipeline"]
    INGEST --> AUDIT
    DECIDE --> AUDIT
    ACT --> AUDIT
    VERIFY --> AUDIT
    AUDIT --> PROTECT["Protect + retain<br/>Query + anomaly detection"]
    PROTECT --> REVIEW["IAM / Security / Owners<br/>Investigation + remediation"]
~~~

Domains to bring into scope:

- **Identity and relationship sources:** new hires, department transfers, contract expirations, rehires, service owner changes, workload retirements.
- **Identity registry / correlation:** identity creation, account linking, correlation fixes, duplicate or orphan handling.
- **Account lifecycle:** create, activate, lock, disable, delete, and restore accounts across IdP, directories, and targets.
- **Access governance:** access requests, approvals, rejections, delegations, role grants/revocations, reviews, exceptions, and SoD.
- **Authentication:** logins, MFA, authentication method changes, enabling/lifting security holds, notable session behaviors.
- **Authorization and entitlements:** permission, policy, and role-mapping changes, cloud privileges, direct grants, and sensitive runtime decisions where appropriate.
- **Non-human access:** service account creation, keys/certificates, workload roles, owner changes, credential rotation/revocation.
- **Administrative / configuration changes:** who modified IdP configs, connectors, approval flows, audit policies, or access to the audit system itself.
- **Remediation:** connector errors, retries, manual tickets, readback, drift, remediation evidence, and closing exceptions.

**Audit scope is not identical to the SSO application list.** Local accounts, admin accounts, API keys, or direct tokens may live outside the IdP yet still grant access. Select alternative log sources or collection methods to cover them.

## 5. Classifying Audit Events: Events, Decisions, Commands, and Target States

Establish a consistent **taxonomy** so investigators never have to guess the meaning of arbitrary log strings:

| Event Class | Example Event Type | Issuer | Meaning |
|---|---|---|---|
| **SOURCE_EVENT** | `IDENTITY_RELATIONSHIP_TERMINATED` | HRIS/VMS via ingestion | Business relationship has ended. |
| **CORRELATION_EVENT** | `ACCOUNT_LINK_ESTABLISHED` | Identity registry | Account linked to an identity/workload. |
| **POLICY_DECISION** | `ROLE_ASSIGNMENT_EVALUATED` | IGA/policy engine | Desired access calculated from policy. |
| **APPROVAL_DECISION** | `ACCESS_REQUEST_APPROVED` | Approval service | Authorized party consented to request/version. |
| **COMMAND_ISSUED** | `ACCOUNT_DISABLE_REQUESTED` | Provisioning orchestrator | Command dispatched to connector. |
| **COMMAND_RESULT** | `ACCOUNT_DISABLE_RESPONSE_RECEIVED` | Connector | Target returned a technical outcome, potentially still needing verification. |
| **TARGET_OBSERVATION** | `TARGET_ACCOUNT_OBSERVED_DISABLED` | Readback/reconciliation | Target state inspected at a point in time. |
| **DRIFT_FINDING** | `LEAVER_ACCESS_STILL_ACTIVE` | Reconciliation engine | Desired state and observed state diverge. |
| **REVIEW_DECISION** | `ACCESS_REVIEW_REVOKE_DECIDED` | Access review service | Reviewer concluded a grant is no longer valid. |
| **REMEDIATION_RESULT** | `REVOKE_CONFIRMED` | Fulfillment controller | Remediation outcome confirmed. |
| **SECURITY_EVENT** | `SECURITY_HOLD_PLACED` | SOC/IdP workflow | Access restriction decision by authorized security source. |
| **ADMIN_CHANGE** | `POLICY_VERSION_PUBLISHED` | Policy administration | Policy updated with a new version. |

A `COMMAND_ISSUED` must not automatically turn into `REMEDIATION_RESULT: CONFIRMED`. When a target has not replied or cannot be read back, record **no confirmation evidence yet**, then handle per risk.

### Auditing Failures and Denials

**Disallowed** cases also require auditing, such as:

- Privileged role request rejected due to ineligibility or SoD violation.
- User attempts to access another tenant's resource and is blocked by the PEP.
- Approver attempts to approve their own request.
- Connector fails to revoke an account whose relationship ended.
- Service account denied new access because it lacks a valid owner.

Store `DENY` or `FAILED` outcomes with appropriate reason codes; avoid leaking sensitive details in error messages returned to clients.

## 6. Designing Traceable Audit Records

A standard record must answer **who – what – when – where – why – how – outcome**, where **actor** (the person or component executing) differs from **subject** (the affected identity) and **target** (the affected account/permission/resource).

| Field | Meaning | Example |
|---|---|---|
| `auditEventId` | Unique key of the audit record | `aud-f1c7`. |
| `eventType` / `eventClass` | Event meaning | `ACCOUNT_DISABLE_REQUESTED` / `COMMAND_ISSUED`. |
| `actor.type`, `actor.id` | Person or workload executing the action | `SERVICE`, `iam-provisioner`. |
| `subject.identityId` | Affected internal identity | `idn-1042`. |
| `subject.sourceRef` | Authoritative relationship key | `HRIS/EMP-1042`. |
| `target.systemId`, `tenantId` | System and technical boundary | `crm-saas`, `corp-vn`. |
| `target.nativeAccountId` | Account ID at target | `user-8820`. |
| `target.entitlementId` | Role, group, or permission if applicable | `finance-admin`. |
| `action` | Business or technical operation | `account:disable`, `role:revoke`. |
| `decision` / `outcome` | Evaluation or execution outcome | `PERMIT`, `DENY`, `FAILED`, `CONFIRMED`. |
| `reasonCode` | Reason code without exposing sensitive data | `LIFECYCLE_LEAVER`. |
| `policyId` / `policyVersion` | Policy driving the action | `employee-leaver`, `8`. |
| `requestId` / `approvalRef` | Related request or approval | `ar-2048`. |
| `correlationId` / `causationId` | Links flow and causal chain | `corr-7b92`, `evt-leaver-23`. |
| `occurredAt` | When the action happened at source | Instant with timezone/offset. |
| `receivedAt` / `recordedAt` | When audit pipeline ingested and stored it | Used to measure lag and detect late events. |
| `effectiveAt` | When the business change takes effect | Distinct from notification timestamp. |
| `sourceEventVersion` | Source record version if present | `23`. |
| `evidenceRefs` | References to target or decision evidence | Readback ID, ticket, trusted log. |
| `schemaVersion` | Audit contract version | `1`. |

**Never use email or username as a unique cross-system key.** They can change, be reused, and collide across tenants. Store a stable `identityId`, alongside `sourceSystem + sourceRecordId` and `systemId + tenantId + nativeAccountId`.

### Example Audit Record for a Leaver Command

~~~json
{
  "auditEventId": "aud-7182",
  "schemaVersion": 1,
  "eventClass": "COMMAND_ISSUED",
  "eventType": "ACCOUNT_DISABLE_REQUESTED",
  "actor": {
    "type": "SERVICE",
    "id": "iam-provisioner"
  },
  "subject": {
    "identityId": "idn-1042",
    "identityType": "EMPLOYEE",
    "sourceRef": "HRIS/EMP-1042"
  },
  "target": {
    "systemId": "crm-saas",
    "tenantId": "corp-vn",
    "nativeAccountId": "user-8820"
  },
  "action": "account:disable",
  "reasonCode": "LIFECYCLE_LEAVER",
  "policy": {
    "policyId": "employee-leaver",
    "policyVersion": 8
  },
  "sourceEventId": "evt-leaver-23",
  "sourceEventVersion": 23,
  "correlationId": "corr-7b92",
  "causationId": "evt-leaver-23",
  "actionId": "act-disable-crm-1042",
  "occurredAt": "2026-11-23T18:02:00+07:00",
  "recordedAt": "2026-11-23T18:02:01+07:00",
  "effectiveAt": "2026-11-23T18:00:00+07:00",
  "outcome": "REQUESTED",
  "evidenceRefs": []
}
~~~

Notice `outcome: REQUESTED` rather than **`CONFIRMED`**: at this moment the system only knows it sent a command. Another record must contain the connector result and/or readback evidence confirming the SaaS account is disabled. This data is an illustrative contract, not a mandatory schema of any IAM vendor.

## 7. Correlation ID, Causation ID, and Reconstructing an Action

A single Leaver event can generate dozens of operations across the IdP, SaaS, cloud, databases, and CI/CD tools. If each system logs an independent request ID, stitching steps together by username and timestamp is **not reliable enough**.

Use at least:

- **`correlationId`:** held steady across the entire orchestrated business flow or JML transaction.
- **`sourceEventId`:** references the event from HRIS/VMS/service catalog.
- **`causationId`:** the record/action that directly produced the current record.
- **`actionId`:** identifier of a specific command for retry/idempotency and status checks.
- **`targetRef`:** exact system/tenant/native account or entitlement affected by the action.
- **`attemptId`:** identifier of each command attempt, avoiding merging three retries into one ambiguous success.
- **`evidenceId`:** identifier of post-execution readback/response evidence.

Example:

~~~text
sourceEventId: evt-leaver-23
correlationId: corr-7b92
|
+-- policyDecision: dec-12      -> desired access = DISABLED
|
+-- actionId: act-idp-1042
|   +-- attempt-1               -> connector SUCCESS
|   +-- evidence-idp-1042       -> account DISABLED (confirmed)
|
+-- actionId: act-crm-1042
|   +-- attempt-1               -> timeout
|   +-- attempt-2               -> accepted
|   +-- evidence-crm-1042       -> account still ACTIVE (drift)
|   +-- attempt-3               -> accepted
|   +-- evidence-crm-1042-b     -> account DISABLED (confirmed)
|
+-- actionId: act-cloud-1042
    +-- attempt-1               -> role revoked
    +-- evidence-cloud-1042     -> role absent (confirmed)
~~~

**Retries must not fabricate history.** Each attempt has its own outcome, while `actionId` represents the single intent. When targets support idempotency keys, pass an appropriate key; when unsupported, read state before/after retries and apply safe operations.

### Three Time Dimensions That Must Not Be Mixed

1. **Business time:** `effectiveAt`, e.g., when employment terminates.
2. **Operational time:** `occurredAt`, `sentAt`, `receivedAt` of events/commands/responses.
3. **Verification time:** `observedAt` or `verifiedAt` when the target system is read back.

Timestamps need unambiguous formatting, preferring UTC or ISO 8601 with offset; synchronize clocks properly and monitor **clock skew**. When source time differs from recording time, auditing should not assume the source is wrong; log both plus reliability flags for investigation.

## 8. Audit Evidence Across Joiner–Mover–Leaver

### 8.1. Joiner — Proving Granted Access Has a Valid Basis

A Joiner chain may require:

1. **Source:** HRIS/VMS records the relationship and effective date; identity correlated via stable key.
2. **Verification:** account creation/activation prerequisites met; no security hold.
3. **Policy:** birthright roles or valid approval requests calculated from approved RBAC/ABAC and policy version.
4. **Decision:** who approved sensitive access, for exact subject/tenant/scope, and for what timeframe.
5. **Execution:** IdP, SCIM, or APIs receive commands to create accounts and grant groups/rights.
6. **Confirmation:** actual accounts and entitlements exist; no out-of-scope access was granted.

Never log "Joiner completed" if a core account still failed or sensitive privileges were granted before the effective date. Audits must show which steps remain pending and which owner is accountable.

### 8.2. Mover — Detecting Residual Old Permissions

When an employee moves from Finance to Engineering, record:

- Role/assignment-change event and source version;
- Which policy/role catalog version computed desired access;
- Permission state **before and after** at entitlement-reference level;
- Grants to remove, new grants permitted, and provenance of each grant;
- SoD checks when old and new permissions conflict;
- Outcomes of each connector and readback status.

**Avoid logging raw sensitive payloads when IDs and snapshot references suffice.** For example, you do not need to log entire financial claim contents to prove `FINANCE_ANALYST` was revoked.

For roles with overlapping entitlements, audits must specify **which assignment was removed and resulting effective permissions**. Removing one role does not necessarily eliminate native access if another valid role still grants it.

### 8.3. Leaver — Proving Access Ended, Not Merely That Commands Were Sent

A Leaver audit table may look like:

| Milestone / Evidence | Example | Sufficient to Confirm Revocation? |
|---|---|---|
| `EMPLOYMENT_TERMINATED` from HRIS | Relationship ended at 18:00 | Not yet: confirms only business condition. |
| IAM evaluates policy | Desired state = no access | Not yet: only a decision. |
| IdP disable command sent | `REQUESTED` at 18:01 | Not yet: needs confirmation. |
| IdP readback disabled | `CONFIRMED` at 18:03 | Yes, for that specific IdP account. |
| SCIM sends SaaS disable command | `ACCEPTED` at 18:02 | Not yet: SaaS account unverified. |
| SaaS readback still active | `DRIFT` at 18:05 | No: needs remediation. |
| SaaS readback disabled | `CONFIRMED` at 18:20 | Yes, for that specific SaaS account. |
| Cloud role read back absent | `CONFIRMED` at 18:04 | Yes, for the checked role/resource. |
| Standalone tokens or credentials | No data | Cannot yet conclude all access is revoked. |

**Concluding Leaver complete must rest on defined account scope and control scope**, with evidence for each mandatory action and classification of open exceptions. You cannot prove absolutely that no access path remains if the inventory omits systems, tenants, or credentials; therefore, disclose coverage and maintain discovery/reconciliation.

### 8.4. Security Holds and Access Restoration

When SOC sets `securityHold=true`, audit logs must record:

- Who or which authorized system activated it;
- Subject, appropriate reason code, timestamp;
- Which sessions/credentials were actually blocked or revoked;
- Who is authorized to lift the lock, reason, and approval evidence;
- Actual state after reopening, avoiding auto-restoring permissions expired under JML.

A subsequent HRIS `ACTIVE` event **must not obscure lock trails** or auto-close a security incident.

## 9. Auditing Across IdP, SSO, SCIM, and Target Systems

Each component sees a slice of the access chain. Design data correlation without conflating meanings:

| Component | Valuable Logs | Limitations to Note |
|---|---|---|
| **IdP / directory** | User create/lock, group edits, credentials, MFA, security hold | Does not prove local app accounts are disabled. |
| **SSO (SAML/OIDC)** | Auth successes/failures, apps/sessions, key claims | App sessions and tokens may persist after IdP changes. |
| **SCIM / provisioning API** | Requests/responses, status codes, target native ID | Successful ACK does not prove effective permissions changed properly. |
| **IGA / role engine** | Desired access, provenance, policy/version, SoD | Desired state differs from observed state on connector errors or out-of-band grants. |
| **Application / API** | Permit/deny decisions on sensitive ops, data edits | Must log verified identity and resource, never trust client-supplied roles. |
| **Cloud / PAM** | Assume role, JIT elevation, policy edits, privileged sessions | Must tie sessions to real human or workload identities. |
| **Legacy / local systems** | Local user create, password edits, permission edits, action confirmations | May have isolated logs; needs appropriate collection and verification methods. |

### Auditing RBAC/ABAC

- **RBAC:** log role catalog changes, role → entitlement mappings, role grants/removals, assignment provenance, and inherited roles.
- **ABAC:** log policy/version, subject/resource/action, Permit/Deny rationale for critical operations, and which sources supplied decision attributes.
- **SoD:** log detected conflicts, involved permissions, block/exception decisions, and accountable parties.
- **Runtime:** log only **facts sufficient to explain decisions**; do not copy full claims, PII, or accessed documents unnecessarily.

For very high-volume systems, not every low-risk read decision requires full per-request logging. Design granularity around risk, retention capacity, and audit needs; yet **sensitive actions**, permission edits, notable denials, and security config changes must be governed so they remain investigable.

## 10. Auditing Approvals, Reviews, Exceptions, and SoD

### Approvals

An access approval decision must link:

- Request ID and **approved content version**;
- Requester, beneficiary, entitlement, tenant, scope, and effective window;
- Actual approver, authority/delegation, and timestamp;
- Approve/reject outcome, reason code, policy version, and SoD check;
- Post-approval provisioning command and target readback.

If a request changes from `REPORT_READ` to `REPORT_EXPORT` post-approval, auditing must preserve both the approved version and the new version. Never attach an old decision to a new scope without policy-compliant re-approval.

### Access Reviews

Each review item requires snapshot version, grant provenance, reviewer and authority, `KEEP` / `REVOKE` / `MODIFY` / `INVESTIGATE` decision, justification, and deadline. If the reviewer picks `REVOKE`, auditing must track remediation through to target state.

For example, `REVOKE_DECIDED` with `REMEDIATION_FAILED` is an incomplete outcome and cannot be bundled into "review success." Reports must separate **review decision completion** from **remediation confirmation**.

### Exceptions and Break-Glass

An exception needs a risk-accepting owner, scope, reason, compensating controls, and expiration date. For break-glass, specifically log:

1. Who or which mechanism activated it, and with which identity/credential.
2. Why emergency conditions applied and which systems were affected.
3. Which privileged sessions and operations occurred, with operator IDs whenever possible.
4. Session termination, privilege removal, credential rotation, and verification outcomes.
5. Post-incident review conclusions, independent reviewer, and corrective actions.

Never design "break-glass ⇒ no audit logging"; even when the network or IdP fails, emergency mechanisms need safe recording and post-recovery evidence synchronization.

## 11. Auditing Service Accounts, Workload Identities, and Credentials

Non-human identities can perform far more operations than personal accounts and typically do not follow HRIS directly. Auditing must link **workload identity → service catalog → accountable owner → resources and effective permissions**.

| Activity | Facts to Log |
|---|---|
| Create service account / workload | `serviceId`, environment, purpose, owner, initial roles, approver/policy. |
| Grant role to workload | Resource scope, action types, duration, policy, and target proof. |
| Change owner | Previous/new owner, authoritative source, approver, credential review plan. |
| Create or rotate credential | Key/certificate **identifier**, issue/revoke timestamps, and management system; **never log secrets**. |
| Issue short-lived token | Workload subject, target audience/scope, session ID, and policy if platform-supported. |
| Workload retired | Source event, accounts/entitlements/credentials to revoke, and verification results. |
| Suspected credential exposure | Security signal, quarantine/rotation command, remediation owner, and post-remediation status. |

**Never write API keys, private keys, passwords, bearer tokens, or raw secrets into audit logs.** To trace a credential, use a non-usable ID/fingerprint or a safe reference into the secrets management system.

When a technical owner engineer terminates, Leaver audits must prove **personal permissions were revoked**, while recording tasks to transfer ownership and review workload credentials. Never infer `WORKLOAD_RETIRED` from an employee's resignation; services have their own lifecycles.

## 12. Protecting Audit Trail Integrity

Auditing underpins investigations, so privileged admins on audited systems must not be able to easily delete or rewrite evidence about themselves.

### Control Layers

| Control | Purpose |
|---|---|
| **Centralized collection over trusted pipelines** | Reduce reliance on local logs that can be deleted. |
| **Separate write / read / admin privileges** | App admins cannot implicitly alter/delete audit history. |
| **Append-restricted storage or WORM where appropriate** | Restrict tampering with recorded evidence. |
| **Signatures, checksums, hash chains, or integrity verification** | Help detect unauthorized modifications to log sets. |
| **Encryption in transit and at rest** | Protect audit data from eavesdropping. |
| **Time sync and schema versioning** | Support reconstructing event order and meaning. |
| **Least-privilege access and logging of audit queries** | Prevent audit data abuse and track who viewed/exported it. |
| **Backup, recovery, and availability testing** | Ensure audit logs survive incidents. |
| **Pipeline health monitoring** | Detect agents/collectors stopping, full queues, or storage errors. |

**Hashes alone do not prove an event was emitted.** They can detect tampering in stored content, yet if a logger never emitted an event or a collector was disabled beforehand, the hash chain can still look "valid." Therefore, pair integrity protections with heartbeats, completeness checks, and source/target reconciliation.

### Special Threats

- An administrator deletes privilege-grant history before leaving.
- An application allows spoofing `actorId` in request logs.
- Late event logs overwrite newer ones due to duplicate IDs lacking versions.
- Collectors are disabled while systems keep running and generating events.
- Event storage fills up; systems keep permitting privilege changes without evidence.
- Audit data is bulk-exported due to overly broad reader roles.

Controls must match the threat model, platform capabilities, and risk tier. For privileged admin actions, if mandatory evidence cannot be recorded, policy may **block the operation or switch to a separately governed emergency mode**; fail-open/fail-closed behavior must be explicitly designed, never left to chance when collectors fail.

## 13. Personal Data Protection and Retention Policies

Audit logs can hold personal data: employee IDs, IP addresses, devices, access timestamps, resource IDs, disciplinary decisions, or security signals. Over-collection creates its own risks.

### Design Principles

1. **Data minimization:** log only fields needed to explain decisions, trace flows, and meet defined requirements.
2. **Never log secrets:** scrub passwords, tokens, cookies, SSH private keys, client secrets, and secret payloads before logging.
3. **Tiered viewing permissions:** IAM operations may need action status; security investigators may need investigation details; others do not automatically view all HR logs.
4. **Mask or encrypt sensitive attributes:** stable IDs enable correlation; additional identifying data should be retrieved from authorized systems only when truly needed.
5. **Retention by category:** routine events, privileged events, incident investigations, and legal records may have distinct retention requirements.
6. **Audit data lifecycle:** archiving, retrieval, legal holds where applicable, and secure deletion once valid retention periods expire.
7. **Log all special access to audit stores:** who searched/exported data, why, and within what scope.

Do not assert a single retention period for all organizations. Retention policies must reflect actual legal/contractual obligations, investigative needs, risk levels, costs, and applicable data protection regulations. Events under valid legal holds may require different handling than routine logs.

### Reducing Leakage Risk via Logs

Instead of:

~~~text
Login failed: user=john@example.test token=eyJ... password=******
~~~

Prefer structured records:

~~~json
{
  "eventType": "AUTHENTICATION_FAILED",
  "subjectRef": "idn-1042",
  "applicationId": "finance-portal",
  "reasonCode": "INVALID_CREDENTIAL",
  "occurredAt": "2026-11-23T09:15:20Z",
  "sessionId": "session-ref-20",
  "outcome": "DENY"
}
~~~

Even `sessionId` should use a reference value **incapable of authenticating or hijacking a session**. Example data illustrates field minimization, not a recommendation to log raw session tokens.

## 14. Ensuring Completeness and Reliability: Audit Completeness

A log store can keep every received record intact yet still miss events due to network errors, stopped collectors, or incompatible schemas. Design **visibility into missing data**.

| Risk | Detection / Mitigation Mechanism |
|---|---|
| **Event lost in transit** | Sequence gaps, source record count cross-checks, replay, and reconciliation. |
| **Collector stopped** | Heartbeats, data freshness, alerts when expected events stop arriving. |
| **Duplicate events** | Dedupe using `sourceSystem + eventId` or equivalent key. |
| **Out-of-order events** | Per-source/object version/sequence; never treat receipt time as authoritative. |
| **Schema changes** | Schema versions, required-field checks, owned error queues. |
| **Clock mismatch** | Record source time and collector time; monitor clock skew. |
| **Connector ACKs yet permissions unchanged** | Read back target state and reconcile. |
| **Out-of-band operations** | Direct permission discovery and native source logs; classify drift. |
| **Audit storage failures** | Durable queues, retries, early warnings, overload response plans. |
| **Logs altered or deleted** | Restricted permissions, immutable/tamper-evident storage, integrity alert investigations. |

Never promise end-to-end "exactly once" simply because a message broker supports some form of exactly-once within its scope. SaaS or cloud mutations are external side effects; adopt **at-least-once + idempotent actions + verification** where appropriate.

### Separating Known and Unknown States

A completion model should include at least:

~~~text
BUSINESS_EVENT_RECEIVED
DECISION_RECORDED
COMMAND_DISPATCHED
TARGET_RESPONSE_RECEIVED
TARGET_STATE_VERIFIED
REMEDIATION_CLOSED
~~~

If collectors receive no response or targets cannot be read back, conclusions must be **`UNKNOWN`, `PENDING`, or `EXCEPTION`** per convention—never default to `SUCCESS`. Missing data is itself a control signal to track, especially for Leaver and privileged access.

## 15. Implementation Architecture: Audit Ledger, Evidence Store, and SIEM

Not every event needs to live in a single database. Yet components must connect via IDs and retrieval contracts:

| Component | Responsibility |
|---|---|
| **Producer** | Emits events with defined source, semantics, and keys. |
| **Collector / ingestion** | Authenticates source, validates schema, scrubs secrets, stamps receipt time, and writes to durable queues. |
| **Audit ledger** | Stores key events with ordering/correlation, edit restrictions, and historical query support. |
| **Evidence store** | Stores or references readback proof, approvals, permission snapshots, tickets, and verification outcomes. |
| **SIEM / detection** | Analyzes alerts, anomalies, security correlations, and incidents. |
| **Reconciliation engine** | Compares desired/observed state, detects drift, and generates remediation findings. |
| **Reporting / audit export** | Produces reports with scope, timeframe, filters, data sources, and incomplete-evidence flags. |

**A SIEM is not automatically the source of truth for account state.** It is invaluable for finding event chains and alerts; actual permission states must still come from appropriate target APIs/read paths or designated authoritative sources.

### Sample Audit Control Configuration

~~~yaml
# Illustrative configuration, not a schema of a specific IAM product.
auditProgram:
  id: iam-lifecycle-audit
  ownerTeam: IdentityGovernance
  scope:
    identities: [EMPLOYEE, CONTRACTOR, SERVICE, WORKLOAD]
    targets:
      - idp-corp
      - finance-saas
      - cloud-production
    mustRecord:
      - LIFECYCLE_EVENT
      - POLICY_DECISION
      - APPROVAL_DECISION
      - PROVISIONING_ACTION
      - TARGET_READBACK
      - PRIVILEGED_ACCESS
      - POLICY_CONFIGURATION_CHANGE
  identityKeys:
    - sourceSystem
    - sourceRecordId
    - identityId
    - targetSystemId
    - tenantId
    - nativeAccountId
  correlation:
    requireCorrelationId: true
    requireActionIdForSideEffects: true
    requireSchemaVersion: true
  evidence:
    requireTargetReadbackForLeaver: true
    requireTargetReadbackForPrivilegedRevoke: true
    classifyMissingEvidenceAs: INCOMPLETE
  security:
    redactSecrets: true
    separateApplicationAdminFromAuditAdmin: true
    auditAccessToEvidence: true
  exceptionHandling:
    missingRequiredEvent: ALERT_AND_RECONCILE
    targetReadbackFailure: RETRY_AND_ESCALATE
  review:
    owner: IdentityGovernance
    cadence: P90D
~~~

The example illustrates design choices only. Log retention periods, acceptable latencies, and mandatory event lists must be further determined based on actual systems and obligations; never infer them solely from YAML key names.

## 16. Auditing Administrative Actions and Policy Changes

An IAM program may operate properly for employees yet remain exposed if an admin silently modifies a policy to grant themselves privileges. Auditing must cover **changes to IAM governance components themselves**:

- Role catalog edits, business role → technical entitlement mappings;
- RBAC/ABAC policy, SoD matrix, or eligibility condition edits;
- Changes to identity/owner sources, connector mappings, or authoritative attributes;
- Approval workflow, approver, delegation, expiry, and exception edits;
- Granting admin rights to the IdP, IGA, PAM, or audit store;
- Changes to retention, pipelines, log filters, alert rules, or data protection settings;
- Data imports or manual account/entitlement edits outside workflows.

Capture **before/after references**, policy version, actor, approver if required, deployment timestamp, and test/rollout outcomes. If a policy change expands access for many people, auditing must help identify the **affected identity cohort** and entitlement updates at targets.

### SoD for Audit Administration

IAM configurators or production cloud admins should not implicitly have permission to **delete evidence of their own actions**. Apply separation of duties across log administration, storage, querying, and deletion policies per organizational needs. In emergencies, any elevation path touching the audit store must have detection and independent post-incident review.

## 17. Using Audits to Investigate Residual Access

### Scenario: Effective Leaver Still Able to Access SaaS

Suppose:

| Timestamp | Evidence |
|---|---|
| 17:50 | HRIS emits `EMPLOYMENT_TERMINATION_SCHEDULED` with `effectiveAt=18:00`. |
| 18:00 | Relationship state becomes `TERMINATED` per authoritative source. |
| 18:01 | IAM computes desired state: zero access on IdP, SaaS, cloud. |
| 18:02 | IAM sends disable command to SaaS, `actionId=act-88`. |
| 18:03 | Connector times out, `attempt-1` outcome unknown. |
| 18:05 | Readback sees SaaS account still `ACTIVE`. |
| 18:07 | Retry dispatched, `attempt-2`. |
| 18:10 | SaaS reports accepted; readback continues. |
| 18:12 | SaaS account `DISABLED` confirmed. |

An investigator must trace:

1. Which HR relationship actually ended, source, and version?
2. When did IAM receive the event, what did it decide, and under which policy version?
3. Which SaaS account was targeted, and was it correlated to the right `nativeAccountId`?
4. Why did the first attempt fail confirmation, what retries ran, and was idempotency intact?
5. Between 18:00 and 18:12, is there evidence of successful access by that account in SaaS?
6. At 18:12, what state was read back, and were any independent tokens/credentials left to revoke?
7. Was an SLA breached, who closed remediation, and is there a recurring issue?

Accurate conclusion: **the Leaver retained residual SaaS access at least until the 18:05 readback and was confirmed disabled at 18:12**. From two observation points, you cannot know the exact millisecond access ended unless the target provides finer-grained events. Reports must state **evidence resolution** rather than falsely asserting access definitely ended at 18:10.

### Reconstructing History Does Not Mean Replaying Side Effects

When exporting logs for investigation, read audit data **without replaying provisioning commands**. Replaying business events to fix data gaps is a separate controlled operation that must handle idempotency, versions, and active policies to avoid re-granting revoked access.

## 18. Audit Metrics to Track

Audit metrics should measure **coverage, trustworthiness, and problem resolution**:

| Metric | Meaning and Usage |
|---|---|
| **Audit source coverage** | Percentage of systems/tenants in account scope with established collection pipelines and log owners. |
| **Required event completeness** | Percentage of mandatory workflows having complete event classes and correlation per definition; state denominator estimation method. |
| **Evidence confirmation rate** | Percentage of verifiable actions having appropriate target readback/evidence. |
| **Missing / late event rate** | Missing, delayed, or stale events exceeding freshness thresholds per source. |
| **Schema rejection rate** | Records rejected for missing fields, invalid versions, or unauthorized issuers. |
| **Audit pipeline availability** | Ability to ingest, store, and query data per defined requirements. |
| **Audit delivery latency** | Lag between producer and central audit storage. |
| **Clock skew / ordering anomaly** | Clock discrepancies, version gaps, or out-of-order events. |
| **Leaver confirmed revocation latency** | Latency from `effectiveAt` until required rights are verified revoked at each target. |
| **Unresolved IAM drift** | Actual permissions differing from desired state, segmented by risk tier and finding age. |
| **Privileged / exception audit coverage** | Privileged sessions and exceptions with complete actor, scope, reason, duration, and outcome. |
| **Unauthorized audit access alerts** | Unauthorized access, export, or config changes to the log store. |

### Example Distinguishing Two Time Intervals

A Leaver has `effectiveAt=18:00`; IAM receives at `18:01`; sends command at `18:02`; SaaS readback confirms disabled at `18:12`.

- **Business ingestion lag:** 1 minute.
- **Command dispatch lag** relative to effective time: 2 minutes.
- **Confirmed revocation lag:** 12 minutes.

If a dashboard reports only "2 minutes," it misleads on residual access risk. Report **timestamps and their distinct meanings**; never substitute command-dispatch time for revocation-confirmation time.

## 19. Testing Auditing Before Going Live

Testing must prove **accurate events**, **chain correlation**, and **no falsely marked evidence**.

| Test Case | Facts | Expected Outcome |
|---|---|---|
| **1. Valid Joiner** | HRIS confirms start and IAM grants baseline role. | Source event, policy/version, command, and exact account readback exist. |
| **2. Privileged approval** | Two independent approvers approve production access. | Audit records exact request version, approvers, scope, expiry, and actual action. |
| **3. Rejected approval** | User lacks eligibility or violates SoD. | Deny record with reason code exists; zero out-of-band grant commands. |
| **4. Mover keeps old rights** | Transfers Finance → Engineering; SaaS group not removed. | Audit stores desired state and drift finding; never claims revoked. |
| **5. Leaver connector failure** | SCIM times out and readback stays active. | Action in `FAILED/RETRYING`, with correlation, alert, and remediation owner. |
| **6. Leaver remediated** | Retry succeeds and readback sees disabled account. | `CONFIRMED` only after evidence; retains history of prior attempts. |
| **7. Old tokens / sessions** | IdP locks user while SaaS token stays usable. | Finding on session/token gap if in control scope; never claims all access blocked. |
| **8. Local rights outside IdP** | ERP has standalone accounts. | Dedicated log/reconciliation path, identity correlation, and revocation proof. |
| **9. Two tenants sharing username** | `alice` exists in tenants VN and SG. | Records distinguish targets by tenant/native ID without cross-linking. |
| **10. Duplicate event** | Producer resends same source event ID. | Dedupe preserves retry trace without duplicating unintended actions. |
| **11. Out-of-order event** | Source version 18 arrives before 17. | Audit preserves both event and stale handling without privilege regression. |
| **12. Missing source data** | `sourceRecordId` absent. | Event quarantined/alerted; never guesses identity and writes false audit. |
| **13. Collector stops sending** | An app stops emitting expected logs. | Heartbeat/freshness alert; coverage stats expose the gap. |
| **14. Evidence tampering** | Unauthorized user edits/deletes an old record. | Blocked or detected as integrity violation per designed control. |
| **15. Log contains secret** | API sends error with bearer token. | Filter prevents storing secret; alerts if pipeline violated rule. |
| **16. Unauthorized log query** | Operator lacks permission to export full audit. | Denied; audit store access attempt is logged. |
| **17. Break-glass** | Emergency account used during IdP outage. | Evidence capture, post-recovery sync, and independent post-review exist. |
| **18. Service owner leaves** | Robot still running; personal owner Leaver. | Logs personal rights revoked, owner-transfer ticket, and credential review. |
| **19. Review Revoke unexecuted** | Reviewer chooses Revoke; API still holds entitlement. | `REVIEW_DECIDED` separated from `REMEDIATION_PENDING/FAILED`. |
| **20. Policy changed** | Role mapping adds data-export permission. | Captures version, actor, approval, and affected cohort info. |

**Audit testing is more than counting log lines.** Trace a scenario backward from target data to source event, test correlation ID queries, inspect timestamps, completeness, log read permissions, and failure modes. These tests need not run during content authoring; they serve as design criteria for implementation.

## 20. Roadmap for Defining Auditing in an IAM Program

### Step 1 — Select Audit Questions and Assurance Levels

Clarify workflows requiring proof: eligible Joiner, Mover not keeping old roles, complete Leaver revocation in account scope, privileged access with owners/expiry, and evidenced reviews/approvals.

**Output:** list of audit questions and risk tiers, specifying which conclusions require target readback.

### Step 2 — Build an Audit Scope Matrix

For each system/tenant and account type, identify log sources, owners, mandatory event classes, correlation, latency, retention, and verification methods.

**Output:** map of systems with and without logs, plus remediation plans for blind spots.

### Step 3 — Standardize Schemas and Event Dictionary

Standardize `eventType`, `actor`, `subject`, `target`, `correlationId`, `causationId`, `outcome`, and time fields; define enums/semantics so `REQUESTED` is never confused with `CONFIRMED`.

**Output:** event catalog, schema versions, producer–collector contracts.

### Step 4 — Design Evidence Sources and Protection

Specify evidence from HRIS/VMS, IdP, SCIM, SaaS, cloud, PAM, SIEM, and manual operators. Define tamper resistance, access control, redaction, encryption, retention, and collector-loss detection.

**Output:** audit ledger/evidence store architecture and data-trust criteria.

### Step 5 — Embed Auditing into JML and Access Governance Flows

Every workflow must emit or reference the chain **event → decision → command → result → observed state → remediation**. For each activity, state completion criteria and unverified states.

**Output:** correlation map, action state model, and escalation procedures.

### Step 6 — Test with Realistic Scenarios

Rehearse future Joiner, SoD Mover, failing Leaver connector, expired contractor, direct admin grants, ownerless service accounts, and break-glass. Test both timeline reconstruction and log access controls.

**Output:** test report, coverage gaps, and remediation plan.

### Step 7 — Operate and Periodically Review

Monitor pipeline freshness, residual access, security alerts, readback outcomes, schema drift, and exceptions. Program owners periodically verify the event catalog, retention, and system changes.

**Output:** dashboards, investigation runbooks, coverage reports, and improvement plans.

## 21. Common Audit Design Mistakes

1. **Enabling only IdP logs and claiming IAM is fully audited.** Misses SaaS, cloud, local accounts, and standalone credentials.
2. **Calling a sent command "access revoked."** Lacks target readback—especially dangerous for Leaver.
3. **Failing to distinguish actor, subject, and approver.** Impossible to tell who acted, who received access, and who approved it.
4. **Lacking correlation IDs, native account IDs, and tenants.** Cannot reconstruct multi-system chains or mis-correlates identically named accounts.
5. **Logs lacking policy/role versions.** Cannot explain why a role was granted at a historical point in time.
6. **Treating the latest-received event as authoritative state.** Out-of-order events cause audit and workflow regressions.
7. **Logging full secrets, tokens, or unnecessary PII.** Increases risk of audit data abuse.
8. **System admins can delete their own audit logs.** Eliminates ability to investigate privileged access changes.
9. **Ignoring collector downtime or schema errors.** Keeps an intact log store that actually missed critical events.
10. **Not auditing policy changes or the audit system itself.** Privileged users can alter configs undetected.
11. **Deleting/collapsing failed retries.** Loses evidence needed to measure residual access duration or integration failures.
12. **Granting all IT staff full audit query access.** Lacks least privilege and access logging for sensitive data.
13. **Lumping all statuses into `SUCCESS`.** Unclear whether success means command sent, response received, or state verified.
14. **Not disclosing scope and evidence limits.** Reporting "all access blocked" while an un-onboarded tenant lacks audit coverage.

## 22. Practical Exercise: Designing an Audit Trail for a Multi-System Organization

An enterprise uses HRIS, VMS, IdP/SSO, SCIM-enabled SaaS, an ERP with local accounts, production cloud, PAM, and a CI/CD robot. This month, these events occur:

1. Employee A joins and receives baseline roles, while requesting financial report export requiring data owner approval.
2. Employee B transfers Finance → Engineering, yet `finance-read` persists in SaaS after a sync cycle.
3. Contractor C's contract ends at 18:00; IdP is disabled at 18:01, yet local ERP is confirmed disabled only at 18:25.
4. Administrator D uses PAM/JIT privileges during a production incident; access is removed afterward.
5. Engineer E terminates while a CI/CD robot formerly owned by E keeps running.
6. An IT staff member attempts to alter audit policy or export logs beyond authorized scope.

**Requirements:**

1. Build an **audit scope matrix** per system: events to collect, authoritative sources, owners, log protection methods, and readback evidence.
2. Diagram the chain **source event → IAM policy/approval → provisioning → target response → target observation → remediation** for Contractor C.
3. Design a JSON audit record for A's `ACCESS_REQUEST_APPROVED`; distinguish requester, beneficiary, approver, system/tenant, policy, and request version.
4. For B, explain how to link role mappings, grant provenance, the Mover event, and drift logs to pinpoint the cause of residual access.
5. For C, state command-dispatch lag and confirmed-revocation lag; explain why ERP cannot be concluded blocked at 18:01.
6. For D, list privileged session audit evidence and controls preventing the operator from erasing tracks.
7. For E, describe audit events for personal Leaver, service-owner transfer, credential rotation, and keeping vs. retiring the workload.
8. Design controls for stopped collectors, duplicate events, wrong versions, missing source IDs, schema edits, and signs of log tampering.
9. Propose **at least eight test cases** and **five KPIs** evaluating completeness, evidence confirmation, latency, and residual access.

### Acceptance Criteria

An IAM audit design clear enough for deployment must demonstrate:

- **Every critical flow** has an event catalog, source, owner, and in-scope systems/tenants.
- Actor, subject, target, action, policy version, and outcomes share consistent semantics.
- Keys link events, requests/approvals, actions, retries, readbacks, and remediations.
- **Leaver/Mover** is never declared complete while target permissions remain drifted or unverified.
- Auditing for **privileged access, service accounts, workloads, break-glass, and direct grants** is not omitted.
- Log stores enforce **integrity, confidentiality, least privilege, retention, and missing-data monitoring**.
- Querying, timeline reconstruction, and evidence export procedures exist for investigations/assessments.
- Metrics separate **event receipt, command dispatch, and actual state confirmation**, while exposing coverage gaps.

**Auditing is the layer of evidence and accountability running across the IAM program.** When properly designed, it answers not only "who signed in," but proves who decided to grant or revoke access, what executed, what outcomes were verified, and what access still requires remediation. That is the foundation for governing Joiner–Mover–Leaver, investigating incidents, and verifiably reducing residual access.
