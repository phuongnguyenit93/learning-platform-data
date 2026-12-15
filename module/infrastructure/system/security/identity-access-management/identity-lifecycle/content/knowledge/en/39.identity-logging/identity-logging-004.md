# Provisioning logs in IAM: recording, tracing, and verifying the grant–revoke access lifecycle

An employee transfers from Purchasing to Finance. The IAM system records "Provisioning SUCCESS" after sending a SCIM request to remove the Purchasing group. Yet three days later, the employee can still approve purchase orders in the SaaS application because a **directly assigned role** was not part of the removed SCIM group. Compliance reports show only a single "success" line; nobody knows which entitlements were requested for removal, which API the connector called, how the target responded, or whether effective access remains or is gone.

Another scenario: a **Leaver** employee was locked at the IdP, yet a secondary admin account, an API key, and local database privileges remain active. If logs record only "user disabled," the organization may assume offboarding is complete while **residual access** remains unaddressed.

A **provisioning log** is a structured set of records reflecting the **decisions, requests, commands, processing outcomes, and verification evidence** of account, entitlement, and identity changes during **provisioning/deprovisioning**. It provides traceability for: **who or which source triggered the change, why the change was approved, what the system intended to do, what the connector did, what the target recorded, and whether final effective access matches the desired state**.

This lesson belongs to the **Identity logging** chapter of the **Identity Lifecycle** module in **Identity and Access Management (IAM)**. Its focus is designing and leveraging **Provisioning logs** across the entire **Joiner–Mover–Leaver (JML)** lifecycle—connecting **HRIS, IdP, SSO, SCIM, RBAC/ABAC, PAM/PIM, service accounts, auditing, and reconciliation**—to turn access provisioning and revocation into an **evidenced, measurable process that reduces residual access**.

> **Must remember:** A record of `HTTP 200`, `SCIM success`, or `connector job completed` **does not by itself prove the user gained or lost effective permissions**. Provisioning logs must distinguish **intent → command → response → observed state → verified effective access**.

## 1. What is a provisioning log?

In IAM, **provisioning** typically covers creating/reactivating accounts, synchronizing attributes, assigning groups/roles, granting entitlements, applying scope changes, issuing credentials, or configuring policies per approved need. **Deprovisioning** covers disabling, removing groups/permissions, revoking keys/tokens/sessions, or deleting accounts per policy and target capabilities.

Provisioning logs describe **the change process**, not merely a snapshot of the current user.

For example, a Joiner workflow may emit these events:

```text
HRIS_EMPLOYEE_ACTIVATED
  -> IDENTITY_LINKED
  -> ENTITLEMENT_DESIRED
  -> ACCESS_REQUEST_APPROVED
  -> PROVISIONING_JOB_CREATED
  -> CONNECTOR_COMMAND_SENT
  -> TARGET_COMMAND_ACCEPTED
  -> TARGET_STATE_OBSERVED
  -> EFFECTIVE_ACCESS_VERIFIED
```

These are **illustrative event names**, not a universal standard across SCIM or IAM vendors.

### 1.1. Why are logs needed?

- **Operations:** know whether changes are pending, succeeded, failed, or require retries.
- **Security:** detect mis-provisioned, duplicated, or unrevoked access.
- **Investigation:** reconstruct the sequence of operations and the person/source causing the change.
- **Auditing:** prove approvals, enforcement, and control verification.
- **Reconciliation:** compare desired state against actual state.
- **JML:** detect residual accounts on Mover/Leaver or contractor expiration.
- **SLAs:** measure latency from HRIS events until targets actually enforce changes.
- **Connector quality:** identify API failures, bad mappings, and partial failures.
- **Governance:** provide evidence for Access Reviews, SoD, and privileged access.

### 1.2. Logs are not absolute proof

A log may be wrong or incomplete because:

- The source emitted the event late.
- Events arrived duplicated or out of order.
- The connector timed out while the target still applied the command.
- The target returned an ACK before asynchronous processing.
- Direct grants exist outside connector scope.
- Sessions/tokens persist after an account is disabled.
- The log pipeline dropped or altered entries.
- Entitlement mapping rules are incorrect.

Therefore, **provenance, correlation, target readback, and marking `UNKNOWN`** when data is insufficient are essential.

## 2. Distinguishing provisioning logs from other log types

| Log type | Primary question | Example |
|---|---|---|
| **Provisioning log** | How did IAM intend to change and apply accounts/permissions? | SCIM PATCH, assign role, retry, target readback. |
| **Authentication log** | Who logged in / how did they authenticate? | SSO success, MFA denied, token issued. |
| **Authorization log** | Under which policy was a request ALLOWED/DENIED? | `report.export` blocked due to missing role. |
| **Application audit log** | Who operated on business data? | Created invoice, approved payment. |
| **HRIS lifecycle log** | What HR status changed? | Start date, department, termination. |
| **Access request/approval log** | Who requested and approved the access? | Manager approved Finance role. |
| **PAM/session log** | Which privileges were activated, which sessions opened? | JIT activation, SSH session closed. |
| **Reconciliation log** | Do desired/observed/effective states match? | Direct SaaS role discrepancy. |
| **SIEM detection log** | Which signals were aggregated into alerts? | Leaver still privileged after SLA. |

Provisioning logs can **reference** these logs via correlation IDs, but should not mix all event types into one ambiguous record.

### 2.1. Do not confuse "account exists" with "account can access"

An account may be:

- Created yet `disabled`.
- `enabled` yet lacking required entitlements.
- Removed from an IdP group yet retaining a local SaaS role.
- Blocked from SSO login yet still holding an active API key.
- Holding a role yet blocked by conditional access/ABAC due to a noncompliant device.
- Disabled yet holding unterminated active sessions.

Provisioning logs should state **verification scope**: whether the account, role assignment, policy, or effective action was observed at the target.

## 3. Five state layers to store and reconcile

An IAM change can pass through five layers:

1. **Intent / decision:** policy or an authorized person determines the required change.
2. **Command / attempt:** IAM generates the command and the connector sends it to the target.
3. **Transport/API result:** the target/gateway accepts or returns an error for the request.
4. **Observed state:** reading back the target shows the account/role/entitlement changed.
5. **Verified effective access:** evidence the target/PEP actually ALLOWS or DENIES required actions per the new permissions.

```mermaid
flowchart LR
    A["HRIS / approved decision"] --> B["Desired entitlement"]
    B --> C["Provisioning command"]
    C --> D["Connector/API ACK"]
    D --> E["Target state readback"]
    E --> F["Effective access verification"]
    C -. "retry/failure" .-> C
    E -. "mismatch" .-> G["Reconciliation finding"]
    F -. "residual access" .-> G
    G --> H["Remediation / re-verify"]
    H --> E
```

### 3.1. Evidence matrix

| Level | Evidence example | What can be concluded? |
|---|---|---|
| **Intent recorded** | Request was approved. | Authority exists to change per evaluated policy. |
| **Command queued** | Job was created. | Does not prove it was sent. |
| **Command dispatched** | Connector called endpoint. | Does not prove the target applied it. |
| **Target accepted** | API 2xx, operation ID. | Target received the request; semantics depend on API. |
| **Target observed** | GET/query sees new role/account state. | Target currently reports expected state within read scope. |
| **Effective verified** | Valid test access path returns DENY/ALLOW per policy. | Evidence of effective rights on the tested path. |
| **Coverage unknown** | No API to read roles/tokens/sessions. | **Insufficient evidence** to declare complete. |

No single readback/effective-access test API fits every target. What matters is clearly stating **what was observed and the limits of the evidence**.

### 3.2. Avoid using a single boolean `success`

A record:

```json
{
  "action": "REMOVE_ROLE",
  "success": true
}
```

fails to answer:

- Which role, on which account?
- Which target/tenant?
- Was the command sent or applied by the target?
- Who requested it?
- Does access exist via another path?
- Were sessions/tokens revoked?
- Were there retries or rollbacks?
- When was readback performed?

Use **semantically clear states and evidence references**.

## 4. Objects and identifier keys required

### 4.1. Core entities

- **Human identity:** stable person/employee identity ID, not email alone.
- **Account:** specific account in IdP/directory/SaaS/cloud.
- **Workload/service identity:** non-human principal with owner team/purpose.
- **Entitlement:** group, role, permission, scope, resource ACL.
- **Target:** connector destination, tenant, subscription, environment.
- **Request:** grant/remove request with revision and approval.
- **Policy:** role model/RBAC/ABAC/SoD and policy version.
- **Job:** unit orchestrating a desired-state change.
- **Attempt:** each dispatch of a command/operation to a target.
- **Result/observation:** response and readback state.
- **Actor:** person/system performing the change.
- **Beneficiary:** identity receiving or losing access.
- **Reviewer/approver:** authorized person confirming.
- **Reconciliation finding:** open issue when results fall short.

### 4.2. Why stable identity is needed

One person may have:

```text
personId:       person-1045
IdP account:    lan@example.invalid
Finance:        fin-lan
Admin account:  adm-lan
Legacy account: ln1045
```

Upon Leaver, accounts must link to the **same underlying human identity**. Logging only email risks missing secondary accounts or confusing two people with similar names/emails.

Never auto-merge accounts without an authoritative source. If identity correlation is untrusted, log `UNRESOLVED_IDENTITY_MAPPING` and route to triage.

### 4.3. Separating roles in logs

| Field | Meaning |
|---|---|
| `initiatorId` | Person/source initiating the request. |
| `requesterId` | Requesting person, possibly distinct from technical initiator. |
| `beneficiaryIdentityId` | Subject gaining or losing access. |
| `approverIdentityIds` | Authoritative approving subjects. |
| `executorWorkloadId` | Connector/service account calling the API. |
| `targetAccountId` | Specific account operated on at target. |
| `targetPrincipalId` | Principal understood by the target API. |
| `ownerTeam` | Team responsible for operations/reconciliation. |
| `sourceSystem` | HRIS/IAM/IGA/IdP or other source system. |

A command executed under service principal `scim-sync-prod` **does not mean the bot decided to grant access**. Preserve links from executor back to decision/request/approval.

## 5. Normalized provisioning event catalog

Event names vary by organization and product. They can be grouped as:

### 5.1. Identity and Account group

- `IDENTITY_REGISTERED`: identity registered.
- `IDENTITY_LINKED`: account linked to subject.
- `ACCOUNT_CREATE_REQUESTED`.
- `ACCOUNT_CREATED_OBSERVED`.
- `ACCOUNT_ENABLE_REQUESTED`.
- `ACCOUNT_DISABLE_REQUESTED`.
- `ACCOUNT_DISABLED_OBSERVED`.
- `ACCOUNT_DELETE_REQUESTED`.
- `ACCOUNT_DELETED_OBSERVED`.
- `ACCOUNT_ATTRIBUTE_UPDATE_REQUESTED`.
- `ACCOUNT_ATTRIBUTE_UPDATED_OBSERVED`.

### 5.2. Entitlement group

- `ENTITLEMENT_GRANT_REQUESTED`.
- `ENTITLEMENT_GRANT_APPROVED`.
- `ENTITLEMENT_GRANT_DISPATCHED`.
- `ENTITLEMENT_GRANTED_OBSERVED`.
- `ENTITLEMENT_REVOKE_REQUESTED`.
- `ENTITLEMENT_REVOKE_DISPATCHED`.
- `ENTITLEMENT_REVOKED_OBSERVED`.
- `ENTITLEMENT_SCOPE_CHANGED_OBSERVED`.
- `ENTITLEMENT_UNKNOWN_COVERAGE`.

### 5.3. Connector/Integration group

- `PROVISIONING_JOB_CREATED`.
- `PROVISIONING_ATTEMPT_STARTED`.
- `PROVISIONING_COMMAND_SENT`.
- `PROVISIONING_TARGET_ACKNOWLEDGED`.
- `PROVISIONING_RETRY_SCHEDULED`.
- `PROVISIONING_ATTEMPT_FAILED`.
- `PROVISIONING_PARTIAL_SUCCESS`.
- `PROVISIONING_RATE_LIMITED`.
- `PROVISIONING_CONFLICT_DETECTED`.
- `PROVISIONING_JOB_CANCELLED`.
- `PROVISIONING_JOB_VERIFYING`.
- `PROVISIONING_JOB_VERIFIED`.

### 5.4. Security and Reconciliation group

- `JML_EVENT_APPLIED`.
- `JML_STALE_EVENT_REJECTED`.
- `SOD_CONFLICT_DETECTED`.
- `PAM_PRIVILEGE_REVOKE_REQUESTED`.
- `SESSION_REVOCATION_REQUESTED`.
- `RECONCILIATION_MISMATCH_FOUND`.
- `RESIDUAL_ACCESS_CONFIRMED`.
- `EFFECTIVE_ACCESS_DENIED_VERIFIED`.
- `PROVISIONING_COVERAGE_UNKNOWN`.
- `MANUAL_OVERRIDE_APPLIED`.
- `EXCEPTION_APPROVED_UNTIL`.

### 5.5. Avoid an overarching "DONE" event

An operation can simultaneously be:

```text
IdP account disabled = VERIFIED
SaaS group removal   = VERIFIED
SaaS direct role     = STILL_EFFECTIVE
API token revoke     = UNKNOWN
PAM active role      = REVOKE_PENDING
```

Overall status should be `PARTIAL`/`OPEN`, not `SUCCESS`, until mandatory criteria are met.

## 6. Event schema: minimal data and evidence sources

An event should use a **consistent envelope** with payloads tailored by change type.

| Field group | Examples | Purpose |
|---|---|---|
| Event identity | `eventId`, `eventType`, `schemaVersion`. | Deduplication, parsing, audit schema evolution. |
| Correlation | `correlationId`, `causationId`, `requestId`. | Connects decisions to targets and child jobs. |
| Job/attempt | `jobId`, `operationId`, `attemptNumber`. | Retries/replays, partial status. |
| Identity | `subjectId`, `targetAccountId`, `identityType`. | Links people/workloads to accounts. |
| Actor/authority | `initiatorId`, `approvedBy`, `sourceAuthority`. | Accountability and approvals. |
| Target | `systemId`, `tenantId`, `environment`. | Prevents wrong tenant/env. |
| Change | `operation`, `entitlementId`, `scope`. | Identifies the exact change. |
| Temporal | `occurredAt`, `observedAt`, `effectiveAt`. | Distinguishes occurrence, observation, and effective time. |
| State | `phase`, `outcome`, `reasonCode`. | Shows which processing layer was reached. |
| Version | `sourceVersion`, `policyVersion`, `targetRevision`. | Prevents stale events. |
| Evidence | `targetOperationRef`, `readbackRef`, `traceId`. | Looks up supporting logs. |
| Quality | `coverage`, `freshness`. | Avoids reporting clean when data is missing. |

### 6.1. Example event from Mover

```json
{
  "schemaVersion": 3,
  "eventId": "evt-20261201-01042",
  "eventType": "ENTITLEMENT_REVOKE_DISPATCHED",
  "correlationId": "jml-mover-person-1045-v42",
  "causationId": "evt-20261201-01041",
  "jobId": "job-7841",
  "attemptId": "attempt-7841-02",
  "attemptNumber": 2,
  "sourceSystem": "iam-orchestrator",
  "sourceAuthority": "hris",
  "subjectId": "person-1045",
  "identityType": "HUMAN",
  "targetSystemId": "procurement-saas",
  "targetTenantId": "corp-vn",
  "targetAccountId": "supplier-user-1045",
  "operation": "REMOVE_ENTITLEMENT",
  "entitlementId": "supplier-maintainer",
  "entitlementScope": { "legalEntityId": "VN01" },
  "sourceVersion": 42,
  "policyVersion": "mover-policy-v5",
  "effectiveAt": "2026-12-01T09:00:00+07:00",
  "occurredAt": "2026-12-01T09:00:12+07:00",
  "observedAt": "2026-12-01T09:00:13+07:00",
  "phase": "DISPATCHED",
  "outcome": "PENDING_TARGET_CONFIRMATION",
  "evidenceRef": "audit/provisioning/job-7841/attempt-02"
}
```

This is an **illustrative schema**, not a SCIM payload or official protocol specification. It excludes passwords, tokens, and sensitive response bodies.

### 6.2. Time logging must be semantically accurate

- `occurredAt`: when the source states the event occurred.
- `observedAt`: when the log system/consumer recorded it.
- `effectiveAt`: when the HR/permission change must take effect.
- `sentAt`: when the command actually left the connector.
- `acknowledgedAt`: when the API response arrived.
- `verifiedAt`: when readback/effective access was verified.

Do not equate `acknowledgedAt` with `verifiedAt`. Use standardized timestamps (typically UTC with offset/Instant), store business time zones when needed, and synchronize clocks across systems. When source timestamps are untrusted, log provenance and clock uncertainty.

### 6.3. Multiple objects in one change

One Mover may require changing 20 entitlements across 5 targets. Structure it as:

```text
Correlation:  person-1045 / MOVER / sourceVersion=42
  Job A: revoke procurement groups
    Op A1: REMOVE group "purchasing-editor"
    Op A2: REMOVE direct role "supplier-maintainer"
  Job B: grant finance role
    Op B1: ADD role "invoice-reviewer"
  Job C: revoke old sessions
    Op C1: APP_SESSION_REVOKE
    Op C2: PAM_ROLE_REVOKE
```

If only a single "Mover completed" line is logged, locating residual access per application becomes nearly impossible.

## 7. Correlation ID, causation ID, and idempotency key

### 7.1. Three distinct identifiers

- **Correlation ID:** links events belonging to the same business flow.
- **Causation ID:** references the event that directly caused the current event.
- **Idempotency key:** handles retries of **the same semantically identical operation** without unintended duplicate execution.

Example:

```text
correlationId  = leaver-person-1045-version-75
causationId    = hris-event-version-75
jobId          = revoke-finance-erp-person-1045
operationId    = disable-target-account-finance-erp
attemptId      = attempt-3
idempotencyKey = target+account+operation+desiredVersion+scope
```

The idempotency key formula is **conceptual**; production must avoid leaking PII/secrets in keys, canonicalize inputs, and verify TTLs and endpoint semantics. Never reuse the same key for **different operations** or different desired-state versions.

### 7.2. Correlation alone is insufficient if causal data is wrong

A trace of "success" events does not prove the target removed access from the right account. Verify:

- `targetAccountId` matches the right identity.
- `tenantId` is right.
- `operation` and entitlement are right.
- `sourceVersion` is not stale.
- `targetRevision`/ETag (if any) matches.
- Readback proves **desired state**.
- No other direct/inherited paths still grant the same capability.

### 7.3. Request/attempt hierarchy

A request may retry:

```text
requestId=req-100
jobId=job-100
operationId=op-100
  attempt 1 -> NETWORK_TIMEOUT (target outcome UNKNOWN)
  attempt 2 -> HTTP 409 (already exists / conflict to inspect)
  attempt 3 -> GET readback: desired state observed
```

If attempt 1 times out, one cannot conclude the target **did not** process it. Depending on the operation, connectors need **read-before-retry** or idempotency support to avoid duplicate accounts/grants.

## 8. Workflow from policy to target

### 8.1. Provisioning flow

```mermaid
sequenceDiagram
    participant HR as HRIS / JML
    participant IGA as IAM / IGA
    participant AP as Approval / SoD
    participant C as Provisioning Connector
    participant T as Target SaaS / Directory
    participant V as Verifier / Reconciliation
    participant L as Audit Log / SIEM

    HR->>IGA: Joiner / Mover / Leaver event + sourceVersion
    IGA->>IGA: Resolve subject + desired entitlements
    IGA->>AP: Policy, approval, SoD checks
    AP-->>IGA: Approved or denied + evidence
    IGA->>L: Decision / desired-state event
    IGA->>C: Idempotent change command
    C->>L: Attempt started / dispatched
    C->>T: SCIM/API/Directory operation
    T-->>C: API response / operation reference
    C->>L: Target ACK / error / unknown outcome
    C->>V: Verification request
    V->>T: Readback account and entitlements
    T-->>V: Observed target state
    V->>L: Observed / mismatch / unknown coverage
    opt High-risk effective-access check supported
        V->>T: Controlled ALLOW/DENY verification
        T-->>V: Observed authorization outcome
        V->>L: Effective access evidence
    end
```

### 8.2. Clear separation of responsibilities

| Component | Decision/execution authority | Evidence |
|---|---|---|
| HRIS | Authoritative HR data. | Lifecycle event + version/`effectiveAt`. |
| IAM/IGA | Desired accounts/entitlements per policy. | Decisions, role calculations. |
| Approval/SoD | Authoritative approve/deny/exception. | Approver/decision/rule version. |
| Connector | Translates desired change into target APIs. | Command, operation, attempt. |
| Target | Applies account/permission state. | Target response, change event/state. |
| Verifier | Compares desired vs. observed/effective. | Snapshot, result, coverage. |
| SIEM/Audit | Records and detects risks. | Immutable/referenceable evidence. |
| Target owner | Remediates/investigates direct grants or API gaps. | Remediation ticket + re-verification. |

### 8.3. "Log sent" is not "log received"

An event may be written to a local buffer yet fail to reach SIEM due to a network outage. Systems must distinguish:

- Event generated.
- Event persisted at source.
- Event published to transport.
- Event ingested by central log store.
- Event indexed/searchable.
- Alert delivered/acknowledged.

When audits require centralized evidence, source-side `log.info(...)` alone does not prove the chain of custody completed.

## 9. Joiner: logging identity creation and initial provisioning

### 9.1. Joiner scenario

A new employee joins Finance:

1. HRIS reports identity, start date, and manager.
2. IAM validates identity mapping.
3. Computes birthright roles by role, department, location, and status.
4. Checks SoD and manager/data owner approvals where needed.
5. Creates accounts in IdP, SaaS, and directories.
6. Assigns groups/roles within proper scope.
7. Verifies target accounts and entitlements.
8. Opens access only when effective date and policy criteria are met.
9. Logs full jobs/attempts, target readbacks, and exceptions.

### 9.2. Mandatory events

```text
JOINER_RECEIVED
IDENTITY_PROOFED_OR_LINKED
ACCESS_POLICY_EVALUATED
ACCOUNT_CREATE_REQUESTED
ACCOUNT_CREATE_TARGET_ACK
ACCOUNT_CREATED_OBSERVED
GROUP_ASSIGN_REQUESTED
GROUP_ASSIGN_OBSERVED
PROVISIONING_VERIFIED
```

Exact names vary by system; what matters is **separating checkpoints and evidence**.

### 9.3. Pre-provisioned accounts before start date

An enterprise may pre-create accounts to set up laptops. Logs must show:

- Account was created at target.
- Whether the account is disabled or merely lacks entitlements.
- Expected activation timestamp.
- Who is permitted pre-start access (if any exception exists).
- Policy source ID and HRIS status.
- Verification that no policy-violating business access exists.

Never infer from `ACCOUNT_CREATED` that the Joiner is ready to use all applications.

### 9.4. SoD starting at Joiner

If default role A and requestable role B conflict, logs must record:

- `SOD_RULE_ID`, rule version.
- Conflicting capabilities.
- Affected scope/tenant.
- Decision: `BLOCK`/`EXCEPTION`/`REASSIGNMENT`.
- Exception approver and expiration.
- No sensitive data logged beyond necessity.

If provisioning is `BLOCK`ed, never log "provisioning failed" as a technical connector error; this is a **policy-denied outcome**, distinct from an API outage.

## 10. Mover: logging role changes and residual old rights

### 10.1. Mover is a dual change

Mover typically requires **removing old rights** and **granting new rights**. If systems log only new grants without logging old revocations, privilege creep becomes hard to detect.

```text
Before Mover:
  supplier-maintainer (Procurement SaaS)
  purchasing-reviewer (ERP)

After Mover desired:
  supplier-maintainer -> REVOKED
  purchasing-reviewer -> REVOKED
  invoice-reviewer   -> GRANTED
```

### 10.2. Transition logs must state exact ordering

In workflows with SoD conflicts, **grant-before-revoke** can create a window where the user holds both permissions. For high-risk rights, policy may require revoke-first then grant; if handover requires overlap, an approved exception is needed.

Logs should store:

- Source Mover event/version/`effectiveAt`.
- Desired state before/after by version.
- Planned operations and dependencies.
- Operation start/finish/verify times.
- SoD evaluation of the transition state.
- Any observed direct/inherited permissions remaining.
- Session/token revocation or authz refreshes.
- Overlap exception with owner, scope, and TTL.

### 10.3. Lessons from partial success

Example:

| Operation | Connector | Target observation | Conclusion |
|---|---|---|---|
| Remove Procurement group from IdP | 2xx | Group gone. | Verified at IdP. |
| Remove SaaS direct role | Not managed by connector. | Role remains. | Residual risk. |
| Grant Finance ERP role | 2xx | Role present. | Verified at ERP. |
| Revoke old SaaS session | No API supported. | Undetermined. | `UNKNOWN`/expiry bound. |

An overall `MOVER_COMPLETE` log is misleading without addressing unfinished rows.

### 10.4. Delayed Mover events

```text
Version 40: department=PROCUREMENT, state=ACTIVE
Version 41: department=FINANCE, state=ACTIVE
Version 42: state=TERMINATED

Connector receives version 42 first, then version 41 replays.
```

If version 41 grants the Finance role after Leaver, access could reopen. Logs must record `STALE_EVENT_REJECTED`, version, and reason, rather than silently dropping it and hindering forensics.

## 11. Leaver: logging deprovisioning and revocation verification

### 11.1. Leaver requires multiple independent outcomes

When an employee leaves:

- Disable IdP login and accounts needing disabling.
- Remove groups/roles in directories, SaaS, cloud, and databases.
- Revoke the individual's PAM/PIM active and eligible privileges.
- Invalidate supported sessions/application sessions.
- Revoke refresh tokens/API keys/SSH keys belonging to the subject per policy.
- Handle delegated approvals/third-party access.
- Review service credentials the person previously knew.
- Read back targets, reconcile direct grants and local accounts.
- Record execution times and bounded residual access.

### 11.2. Leaver logs must not say only `disable user`

A useful record:

```text
personId=person-1045
lifecycleEvent=LEAVER
effectiveAt=2026-12-01T09:00:00+07:00
sourceVersion=42

IdP:
  loginDisabled=VERIFIED
  sessionRevoke=REQUESTED / VERIFIED_ON_SUPPORTED_PATHS

Finance SaaS:
  accountDisabled=OBSERVED
  directRoleRemoval=VERIFIED
  refreshTokenStatus=UNKNOWN

PAM:
  eligibleRoleRemoved=VERIFIED
  activeSessionTerminated=VERIFIED

Legacy Database:
  localAccount=STILL_ACTIVE
  remediationOwner=database-access-team

Overall:
  PARTIAL, SECURITY_FINDING_OPEN
```

This log leaks no tokens, passwords, or unnecessary personal data.

### 11.3. Distinguish SLAs

Deadlines may vary for:

- Login lock deadline after `Leaver effectiveAt`.
- Privileged access revocation deadline.
- Direct grant removal deadline.
- Target readback deadline.
- Verification deadline that sessions/tokens are no longer usable.
- Finding/exception closure deadline.

Never use a single `completedAt` to stand in for all SLAs. Risk rises when systems mark completed upon sending commands without verification.

### 11.4. Rehire and account reactivation

If a former employee is rehired, log:

- Valid identity correlation and proofing.
- New contract/employment version.
- New desired roles, never copying old role snapshots.
- Whether the account was reactivated or newly created, and why.
- Mandatory re-review of privileged roles and exceptions.
- Old sessions/tokens must never auto-recover.
- Target readback proving no historical entitlements were inherited.

SCIM `active=true` does not authorize restoring all past permissions.

## 12. IdP, SSO, SCIM, and evidence boundaries

### 12.1. IdP and SSO

IdP/SSO authenticates users and manages certain claims/groups. Provisioning logs can capture IdP account/group changes, yet:

- SAML/OIDC login success **is not** confirmation that provisioning completed.
- Local SaaS roles can exist independently of the IdP.
- App sessions can outlive IdP disablement.
- OAuth tokens can retain remaining TTL.
- Emails/usernames can change or be reused.
- Apps may allow local logins outside SSO depending on config.

Logs must explicitly denote **IdP-level observed change** rather than inferring all applications applied changes.

### 12.2. What evidence does SCIM typically provide?

SCIM manipulates User/Group resources per endpoints and schemas supported by targets, e.g.:

- `POST /Users` creates a user.
- `PATCH /Users/{id}` updates attributes like `active` if implemented by the target.
- `PATCH /Groups/{id}` updates membership.
- `GET /Users/{id}` or `GET /Groups/{id}` reads back state.

Exercise caution:

- Response statuses and bodies depend on operations/implementations.
- `204 No Content` indicates success without a body; it does not equal readback.
- Responses may reflect asynchronous processing states.
- SCIM group membership does not necessarily map 1:1 to SaaS app roles.
- Connectors may not manage direct grants.
- SCIM APIs do not inherently revoke all user sessions/tokens.
- ETag/versioning, when supported, helps avoid lost updates.

### 12.3. Logging SCIM PATCH

Illustrative record, without storing raw bearer tokens:

```json
{
  "eventType": "PROVISIONING_TARGET_ACKNOWLEDGED",
  "operation": "SCIM_USER_DISABLE",
  "targetSystem": "example-saas",
  "targetAccountRef": "user-0192",
  "apiMethod": "PATCH",
  "apiRouteTemplate": "/scim/v2/Users/{id}",
  "httpStatus": 204,
  "targetRequestId": "target-req-4432",
  "requestPayloadRef": "redacted/request-job-781",
  "responsePayloadRef": "redacted/response-job-781",
  "phase": "TARGET_ACK",
  "verificationStatus": "PENDING_READBACK",
  "occurredAt": "2026-12-01T09:01:00+07:00"
}
```

Depending on sensitivity, **do not always store raw requests/responses**. If needed for investigation, use an isolated protected vault with retention and access controls.

### 12.4. Missing coverage must be named

If a SCIM connector manages only groups while SaaS has direct app roles, coverage may be:

```text
coverage:
  accountState: SUPPORTED_AND_OBSERVED
  groupMembership: SUPPORTED_AND_OBSERVED
  directAppRoles: NOT_MANAGED_BY_CONNECTOR
  oauthRefreshTokens: UNKNOWN
  existingSessions: UNKNOWN
```

Never log `FULLY_DEPROVISIONED` while the last two paths remain unknown.

## 13. RBAC/ABAC and SoD in provisioning logs

### 13.1. RBAC role assignment

A `ROLE_ASSIGNED` event must clarify:

- Actual Role ID, not just display name.
- Resource/tenant/project/legal entity scope.
- Role source: direct, group, inherited, eligible, active.
- Grantor/approver and policy version.
- Validity window if temporary.
- Target response and readback.
- Role-to-business-capability mapping if SoD is used.

A role named `FinanceAdmin` in two systems may carry different rights. Logs must save **target-specific entitlement IDs** and capability mapping references.

### 13.2. ABAC policies and attribute changes

ABAC may involve no direct role grant; effective entitlement changes can stem from:

- Department changes.
- Manager/owner changes.
- Security classification changes.
- Device posture changes.
- Tenant or project association changes.
- Resource policy updates.
- Expiration of time-based eligibility.

Logs must pinpoint the **source attribute authority** and policy decision. Avoid dumping all unrelated attributes/PII; record **hashes/versions/references** for traceability and data protection.

### 13.3. SoD prevention vs. detected conflicts

An access request may be blocked by policy due to a conflict:

```json
{
  "eventType": "ACCESS_REQUEST_DENIED_BY_POLICY",
  "requestId": "req-1088",
  "beneficiaryId": "person-1045",
  "requestedCapability": "payment.approve",
  "resourceScope": { "legalEntityId": "VN01" },
  "policyType": "SOD",
  "ruleId": "SOD-PROCURE-PAY-001",
  "ruleVersion": "v4",
  "decision": "DENY",
  "reason": "CONFLICT_WITH_EXISTING_CAPABILITY"
}
```

This is a **policy decision**, not a technical connector failure. If an exception is approved, record **risk owner, scope, TTL, and compensating controls**, never turning the finding into "no conflict."

### 13.4. Distinguishing approval from provisioning

A manager approving a request is a governance event. The connector may fail after approval. Conversely, an admin may assign a direct role outside workflow, creating an **out-of-band grant**.

Provisioning logs must support reconciling both patterns:

- **Approved yet not provisioned** → missing access, operational impact.
- **Provisioned without approved request** → unauthorized access, security risk.

Both are discrepancies, yet their severities usually differ.

## 14. PAM/PIM, sessions, credentials, and privileged provisioning

### 14.1. Privileges have multiple states

| Layer | Example | When considered verified? |
|---|---|---|
| Eligible role | User permitted to request activation. | Current eligibility at PAM/PIM. |
| Active JIT role | Elevated role activated. | Target active grant within scope/TTL. |
| PAM broker session | SSH/RDP/console through broker. | Session actually opened/closed. |
| Target-local admin | Local/cloud privilege. | Target role/account state. |
| Credential | Password/key/API token. | Credential validity/revocation per target. |
| Resource action | Admin API action. | Authorization outcome from target/PEP. |

A `PAM_ROLE_EXPIRED` log does not prove an old SSH session closed or a cloud API token is no longer usable.

### 14.2. Event chain for JIT privilege

```text
PAM_ACTIVATION_REQUESTED
  -> APPROVED_WITH_TTL
  -> JIT_GRANT_DISPATCHED
  -> TARGET_ROLE_ACTIVE_OBSERVED
  -> SESSION_STARTED
  -> SESSION_ENDED
  -> JIT_REVOKE_DISPATCHED
  -> TARGET_ROLE_REMOVED_OBSERVED
  -> EFFECTIVE_PRIVILEGE_DENIED
```

For break-glass/emergency access, add incident ID, trigger, custody, independent observer, rotation/reseal, and post-use review. Never store recovery secrets in logs.

### 14.3. Alerting on residual privileges

A Leaver job records:

```text
IdP disabled: TRUE
PAM eligible removed: TRUE
PAM active role: UNKNOWN
Target admin account: ACTIVE
```

Emit `LEAVER_PRIVILEGED_RESIDUAL_ACCESS`, never reporting a green job because the first two steps succeeded.

## 15. Service accounts and machine identities in provisioning logs

### 15.1. Why do they differ from user lifecycles?

A service account can have:

- Service/workload ID, owner team, and purpose.
- Token/certificate/key lifecycles.
- IAM roles/cloud policies, audiences, and tenant scopes.
- Deployment pipelines and runtime environments.
- Last-used, expiration, rotation, and decommission events.
- Delegated human authorization in certain workflows.

It does not inherently have an HRIS manager or employment status like a `HUMAN` identity.

### 15.2. Events to record

- `WORKLOAD_IDENTITY_REGISTERED`.
- `SERVICE_PRINCIPAL_CREATED`.
- `SERVICE_PRINCIPAL_ROLE_GRANTED`.
- `CREDENTIAL_ISSUED_REFERENCE`.
- `CREDENTIAL_ROTATION_REQUESTED`.
- `CREDENTIAL_ROTATED_VERIFIED`.
- `WORKLOAD_OWNER_CHANGED`.
- `WORKLOAD_ACCESS_RECONCILED`.
- `SERVICE_PRINCIPAL_DISABLED`.
- `WORKLOAD_DECOMMISSION_VERIFIED`.

### 15.3. Never log secrets

Values that must never be logged:

- Current or new passwords/secrets.
- Raw OAuth access/refresh tokens.
- Raw JWTs containing bearer credentials.
- Private keys, secret SSH keys, API keys.
- Session cookies.
- Recovery codes.
- Database connection strings with credentials.
- SCIM `Authorization` headers.
- Material sufficient to reconstruct signatures/authentication.

Safe items to record include **reference IDs, public key IDs/fingerprints, issuers/audiences, rotation events, and protected hashed lookup references** per policy.

### 15.4. Owner Leaver while service remains valid

When the engineer who created a workload leaves the company:

1. Log `HUMAN_LEAVER` and revoke personal roles/credentials.
2. Locate workloads/service identities they owned/managed.
3. Open a task to hand over owner/team custody.
4. Inspect prior secret-read access; evaluate rotation/revocation.
5. Never auto-delete still-needed workloads without a migration plan.
6. Reconcile service principal roles, audiences, and environments.
7. Close the finding once zero personal residual paths remain.

Provisioning logs must separate **human Leaver** from **service decommission** to avoid disrupting legitimate services.

## 16. Operation state and overall job state

A provisioning job can contain many independent operations. Therefore, separate **attempt state, operation state, and aggregate job state**.

### 16.1. Suggested state machine for an operation

```mermaid
stateDiagram-v2
    [*] --> PLANNED
    PLANNED --> POLICY_BLOCKED: Denied by policy
    PLANNED --> QUEUED: Approved and eligible
    QUEUED --> DISPATCHING
    DISPATCHING --> ACKNOWLEDGED: Target accepted request
    DISPATCHING --> RETRY_PENDING: Retryable failure
    DISPATCHING --> UNKNOWN_OUTCOME: Ambiguous timeout
    RETRY_PENDING --> DISPATCHING
    UNKNOWN_OUTCOME --> VERIFYING: Read target
    ACKNOWLEDGED --> VERIFYING
    VERIFYING --> VERIFIED: Desired state observed
    VERIFYING --> MISMATCH: State differs
    VERIFYING --> UNKNOWN_COVERAGE: Unable to observe
    MISMATCH --> REMEDIATION_PENDING
    REMEDIATION_PENDING --> QUEUED
    VERIFIED --> [*]
    POLICY_BLOCKED --> [*]
```

State names are illustrative. Systems may use other labels, **but must never use the same `SUCCESS` for "sent" and "target verified."**

### 16.2. Separating outcome and phase

A clearer design records two axes:

- **Phase:** `PLANNED`, `DISPATCHED`, `ACKNOWLEDGED`, `VERIFYING`, `CLOSED`.
- **Outcome:** `PENDING`, `APPLIED_VERIFIED`, `POLICY_DENIED`, `FAILED_PERMANENT`, `RETRYABLE`, `MISMATCH`, `UNKNOWN`.

For instance, an operation can sit in phase `ACKNOWLEDGED` with outcome `PENDING`, meaning the API accepted the request **while permission state remains unverified**.

### 16.3. Conditions to conclude an overall job

A job should only be marked `VERIFIED_COMPLETED` when:

1. All **mandatory operations** reached policy-accepted outcomes.
2. Targets requiring readback were read with sufficiently fresh data.
3. Required SoD/security checks passed.
4. In-scope sessions/credentials/privileged grants were handled.
5. No high-risk findings remain open that policy forbids closing with.
6. Evidence and correlations are complete.
7. No targets are missing/untracked within mandatory **inventory coverage**.

If a target lacks readback support, use `APPLIED_UNVERIFIED` or `CLOSED_WITH_APPROVED_EXCEPTION` per policy, never calling it fully verified.

### 16.4. Using desired-state versions to prevent stale state

Every job should know which **desired-state version** it is applying. When HRIS/IGA issues a newer version, older jobs must never overwrite newer access:

```text
desiredVersion 10: user in Procurement
desiredVersion 11: user in Finance
desiredVersion 12: user TERMINATED

Job version 10 retries late:
  -> check current desiredVersion == 12
  -> do not re-grant Procurement role
  -> log STALE_OPERATION_REJECTED
```

If targets lack conditional writes, connectors must check state before changing and reconcile afterward, acknowledging potential races and applying suitable controls.

## 17. Retries, timeouts, duplicate events, and indeterminate outcomes

### 17.1. HTTP timeout does not prove an operation failed

Suppose a connector sends `POST create user`; the target creates the account, yet the response drops. The connector gets `NETWORK_TIMEOUT`.

There are at least three possibilities:

1. Request never reached target.
2. Target received it, has not processed it yet.
3. Target succeeded, only the response dropped.

Thus `TIMEOUT` must be logged as `UNKNOWN_OUTCOME` absent other evidence, never hastily logged as target failed.

### 17.2. Controlled retries

Before retrying:

- If the target supports idempotency keys, use a stable key for the same operation.
- Otherwise, GET/read back the account/grant via **stable target identifier**.
- Verify tenant/account mapping.
- Distinguish transient network faults from authorization/validation errors.
- Respect `Retry-After` and rate limits when present.
- Apply backoff/jitter and retry budgets.
- Avoid creating endless duplicate accounts or doubly adding entitlements.
- Log each attempt, error class, and retry decision.

### 17.3. Error classification

| Category | Example | Action |
|---|---|---|
| **Transient transport** | Timeout, connection reset. | Readback/idempotent retry, bounded attempts. |
| **Rate limiting** | HTTP 429. | Backoff per policy/`Retry-After`, do not spin. |
| **Service unavailable** | HTTP 503. | Bounded retry, alert if SLA impacted. |
| **Authentication failure** | Connector credential expired/invalid. | Rotate/fix connector, do not loop infinitely with same credential. |
| **Authorization failure** | Connector lacks target permissions. | Escalate to connector owner. |
| **Validation error** | Bad attribute, schema, target ID. | Fix mapping/data, do not retry verbatim payload. |
| **Conflict/concurrency** | ETag mismatch/HTTP 409 or 412 per endpoint. | Read current state, reconcile, and re-decide. |
| **Target unknown** | Endpoint returns unreadable state. | `UNKNOWN_COVERAGE`, triage. |
| **Policy denied** | SoD/approval/lifecycle not met. | Do not call API, log decision. |
| **Target accepted asynchronously** | Job reference returned yet unfinished. | Poll/callback then readback. |

Note that HTTP status semantics vary across targets; classifiers must obey **specific API contracts**, not force one rigid table onto every vendor.

### 17.4. At-least-once delivery and idempotent consumers

Many message brokers provide or are configured for **at-least-once delivery** in certain scenarios. Consumers can receive duplicates; an event ID deduplicates **log processing**, while operation idempotency protects **target changes**.

Never equate event deduplication with guaranteed API safety. Two sources can emit two different event IDs for **the same business change**.

### 17.5. Ordering across change types

Examples:

```text
Account create -> Group grant -> App role mapping
Account disable -> Token revoke -> Account delete
```

Ordering can be an important dependency, though "delete before revoke" may be handled differently by specific targets. Job orchestration requires **API-appropriate dependency graphs**, logging when prerequisites are unmet rather than firing all operations blindly in parallel.

For JML events, **current state** matters more than message arrival order.

## 18. Designing a resilient log pipeline

### 18.1. Business state changes and logs must stay consistent

A common bug:

```text
1. IAM writes "requested role grant" to database.
2. Process crashes before publishing audit event.
3. Connector runs job yet SIEM has no record of the request.
```

A common solution is the **transactional outbox**: write business changes and outbox events **in the same database transaction**; a publisher forwards events to the broker/log pipeline afterward.

### 18.2. Transactional outbox

```mermaid
flowchart LR
    API["IAM Workflow"] --> DB["Transaction: business change + outbox"]
    DB --> PUB["Outbox publisher"]
    PUB --> BUS["Event bus"]
    BUS --> CON["Provisioning connector"]
    BUS --> LOG["Immutable audit ingestion"]
    CON --> T["Target"]
    T --> CON
    CON --> BUS
    LOG --> SIEM["SIEM / Search / Alerts"]
```

Outbox reduces the risk of **commit succeeding while events drop**; it does not automatically guarantee end-to-end exactly-once delivery or correct target operations. Publishers/consumers still need idempotency, ordering logic, and gap-checking audits.

### 18.3. Append-only and record corrections

Provisioning audits must avoid silently rewriting history:

```text
Event 101: REMOVE_ROLE command sent.
Event 102: Target ACK.
Event 103: Readback found role still present.
Event 104: Remediation command sent.
Event 105: Target readback role removed.
```

Never rewrite event 102 to `FAILED` to erase that the API returned an ACK; emit new events updating **knowledge state**. Materialized views can present the **latest state**, while history remains queryable.

### 18.4. Schema evolution

When adding `targetTenantId` or `effectiveAccessVerification`, ensure:

- `schemaVersion`.
- Backward-compatible parsing where feasible.
- Clear distinction of required vs. optional fields.
- Migrations for collectors/consumers.
- Tests covering old and new events.
- Never interpreting an unknown field as "success."
- Data contracts with connector-owning teams.

### 18.5. Detecting log ingestion gaps

A log pipeline should detect:

- Missing source event sequences.
- Consumer lag.
- Outbox backlogs.
- Failed publishes/retries.
- Stale dead-letter queues.
- Late SIEM log arrivals.
- Rising duplicate counts.
- Unparseable schemas.
- Abnormal clock skew.
- Mismatches between completed job counts and ingested event counts.

**Seeing no logs** may indicate a **logging outage**, not proof that zero permission changes occurred.

## 19. Protecting sensitive data in provisioning logs

### 19.1. Data minimization principles

Logs should keep only information needed to:

- Prove authority and timing of changes.
- Link identity/target/operation.
- Reconstruct state and failures.
- Conduct security investigations.
- Measure SLAs/reconciliation.

Never store excessive HRIS/PII attributes or secrets merely because an API payload includes them.

### 19.2. Fields requiring caution

| Data | Recommendation |
|---|---|
| Internal Person ID | Use stable opaque references, restrict viewing permissions. |
| Email/username | Log only when truly needed; avoid as sole identity key. |
| Full HR attributes | Do not dump; log only necessary deltas and source/version. |
| Bank account/national ID | Never log plaintext unless essential; use references. |
| Password/OTP/secret | Never log values. |
| OAuth access/refresh token | Never log raw bearer material. |
| API Authorization header | Strip/truncate safely before ingestion. |
| Private key/SSH secret | Never write into request/response logs. |
| SCIM response body | Select needed fields, redact sensitive attributes. |
| Full stack trace | Verify free of payloads/credentials; store under access control. |
| IP/device/session metadata | Collect strictly per policy and investigative requirements. |
| Reason/approval comment | May hold PII; enforce redaction and retention. |

### 19.3. Log injection and untrusted input

A username, display name, or target attribute may contain newlines, escape characters, or strings mimicking another record. When logging text:

- Use structured JSON serialization.
- Properly escape control characters.
- Never concatenate raw user input directly into log lines.
- Enforce field length limits and encodings.
- Avoid exposing raw stack traces/errors to clients.
- Protect parsing and SIEM ingestion.

A spoofed "ADMIN APPROVED" string injected via a display name **must never be treated as an authoritative event**.

### 19.4. Multi-layer redaction

Apply at:

1. **Source:** avoid creating logs containing secrets whenever possible.
2. **Connector adapter:** scrub requests/responses before logging.
3. **Transport/ingestion:** enforce DLP/masking policies for residual leaks.
4. **Storage:** encryption, access control, classification.
5. **Display/export:** mask fields by role and purpose.

Redacting only in the SIEM UI is insufficient if raw copies sit exposed or flow to unprotected log aggregators.

### 19.5. Payload evidence during investigation

Retaining full payloads may be needed to prove a mapping bug. A sound pattern uses:

- **References to a separate evidence vault** with strict encryption and ACLs.
- Only essential fields in the primary event stream.
- Explicit retention/legal holds.
- Audited access to the vault.
- Encryption checks and secret scanning.

Never routinely store raw SCIM `password`, private attributes, or bearer tokens just for debugging.

## 20. Integrity, tamper resistance, and chain of custody

### 20.1. Append-only and separation of duties

Provisioning administrators must not arbitrarily delete or alter audits of their own provisioning actions. Enforce:

- Restricted write/delete permissions on the audit store.
- Separation of operational IAM admins from log-retention admins where policy requires.
- Secure centralized collection.
- Backups/recovery and retention.
- Detection of disabled logging or interrupted agents.
- Alerts on log permission edits or policy changes.
- Tracking reads/exports of sensitive audits.

### 20.2. WORM, hash chains, and signatures

Depending on risk and regulation, apply:

- **Write Once Read Many (WORM)** or immutable retention storage.
- Controlled object/version locking policies.
- Hash chaining across sequenced events.
- Digital signatures/batch attestations.
- Timestamping or trusted time sources.
- Checksum/integrity verification during restores.
- Replications and backups with separated privileges.

However, **hash chains alone do not prove logs are complete** if sources omitted events prior to logging; log integrity must pair with **coverage, source attestation, and reconciliation**.

### 20.3. Non-repudiation considerations

An event `executor=connector-bot` shows a service principal called an API, not **which human ordered it**. Preserve request/approval/JML causality, identity proofing, and corresponding authorizations. Claiming "non-repudiation" is a strong assertion about **authentication, cryptographic evidence, trust, and processes**, not something claimed from text logs alone.

### 20.4. Evidence access and legal considerations

Retention and investigative rules vary by organization. Data governance policies must define:

- Categories of data retained.
- Permitted purposes and access rights.
- Retention/deletion schedules.
- Authorized legal holds.
- Audit export capabilities without leaking out-of-scope data.
- Privacy impact assessments.
- Incident forensic procedures.

There is no single universal log retention period across all enterprises and jurisdictions.

## 21. Reconciliation: from operation logs to existing rights

### 21.1. Desired vs. observed vs. effective

```text
Desired state (IAM/IGA policy):
  Which accounts/roles should the user have?

Provisioning events:
  Which operations did the system request and dispatch?

Observed target state:
  Which roles/groups/accounts does the target currently report?

Effective authorization:
  Which actions can the principal actually perform now?

Audit evidence:
  Can we prove the change, outcome, and coverage limits?
```

If `Desired=NO_ROLE` yet `Observed=ROLE_EXISTS`, that is a mismatch. If the observed role is gone yet **APIs still ALLOW via cached sessions or other grants**, actual access remediation is not finished.

### 21.2. Reconciliation finding

```json
{
  "findingId": "iam-recon-0088",
  "subjectId": "person-1045",
  "targetSystem": "procurement-saas",
  "targetAccountRef": "supplier-user-1045",
  "entitlement": "supplier-maintainer",
  "desired": "ABSENT",
  "observed": "PRESENT",
  "findingType": "RESIDUAL_ENTITLEMENT",
  "relatedOperationId": "op-7841",
  "relatedCorrelationId": "jml-mover-person-1045-v42",
  "severity": "HIGH",
  "firstObservedAt": "2026-12-01T09:05:00+07:00",
  "status": "OPEN",
  "remediationOwner": "procurement-access-team"
}
```

Synthetic example. Findings should link to **decision logs, connector attempts, target reads, and closure verification**, rather than relying on dashboard screenshots.

### 21.3. Result categories

| Result | Meaning |
|---|---|
| **MATCH** | Desired/observed align within inspected scope and timestamp. |
| **MISMATCH** | Target differs from desired. |
| **RESIDUAL_ACCESS** | Access path remains after revocation request. |
| **DRIFT_OUT_OF_BAND** | Access changed outside controlled workflows. |
| **PENDING_CONVERGENCE** | Change ACKed, target syncing within SLA. |
| **UNKNOWN_COVERAGE** | Cannot sufficiently observe target/sessions/direct grants. |
| **APPROVED_EXCEPTION** | Discrepancy conditionally approved with scope/TTL. |

If a target cannot inspect tokens/sessions, the result must not claim `MATCH` for **all access**. Reports must specify what was observed.

### 21.4. Reconciliation is not batch-only

Run reconciliation:

- After high-risk provisioning operations.
- When Mover/Leaver takes effect.
- After connector retries/timeouts.
- After Access Review `REMOVE` decisions.
- On periodic schedules to catch drift.
- After direct admin changes or detected privilege escalation.
- When SCIM/target mappings are updated.
- After token/secret rotations.

Event-driven scans cut latency, batch scans catch missed drift, and runtime authorization checks provide complementary evidence. **All three reinforce each other; none replaces the others.**

## 22. Detection and alerting from provisioning logs

### 22.1. Signals worth alerting on

- Leaver still holds privileged entitlements past SLA.
- Repeated connector failures on sensitive targets.
- Job retries exceed budget or unhandled dead-letter entries.
- Mover creates an SoD conflict during transition.
- Direct grant lacks an approved request.
- New account enabled before start date.
- Service principal gains a new admin role without a clear owner.
- Target modifies groups/roles without `correlationId`/authorization.
- Sessions/tokens remain usable after account disablement.
- SCIM API returns success yet target readback mismatches.
- Stale JML events attempt to re-grant access after Leaver.
- Logging pipeline stops or logging is disabled.
- Operator modifies policy and deletes audits in the same flow.
- Reconciliation coverage drops suddenly.

### 22.2. Alert rules should be semantic

Illustrative examples:

```text
WHEN subject.lifecycleState = TERMINATED
 AND now > leaverEffectiveAt + privilegedRevocationSla
 AND observedEffectivePrivilege = ALLOW
THEN raise HIGH "LEAVER_PRIVILEGED_ACCESS_RESIDUAL"

WHEN provisioningOperation.phase = ACKNOWLEDGED
 AND verificationDeadline < now
 AND verificationOutcome != VERIFIED
THEN raise "TARGET_VERIFICATION_OVERDUE"
```

These expressions are pseudocode; SLAs and severities follow organizational policy rather than fixed universal numbers. For privileged actions, **immediate blocking** may be needed rather than waiting for overdue alerts.

### 22.3. Avoiding alert fatigue

A single change can produce 100 attempts/reruns and hundreds of events. Alerting on every individual `HTTP 503` floods operators.

Aggregate by:

- Job/operation/target.
- Attempt count and retry budget.
- Risk tier.
- Time-to-remediate.
- Presence of residual effective access.
- JML Leaver or SoD conflict involvement.
- Last alert time and escalation state.

Never completely suppress repeated failures if residual privilege remains.

### 22.4. Security vs. operational incidents

- **Operational failure:** Joiner delayed in receiving document-read account.
- **Security risk:** Leaver retains payment approval or cloud admin rights.
- **Policy violation:** access provisioned without approval.
- **Logging integrity incident:** actor has permissions to delete evidence.
- **Compliance gap:** inability to prove target access state due to `UNKNOWN` coverage.

Triage must reflect **impact**, not just error volume.

## 23. Connecting Access Reviews and approval workflows

### 23.1. From REVIEW decision to revocation outcome

A review campaign may conclude:

```text
Reviewer decision = REVOKE role invoice-approver
DecisionAt = 10:00
RemediationRequestedAt = 10:02
TargetAckAt = 10:03
TargetReadbackAt = 10:04
Session/role effectiveDeniedAt = 10:06
FindingClosedAt = 10:10
```

Seeing `Decision=REVOKE` alone does not prove access was removed. Provisioning logs must link **review item → remediation job → operation → target evidence → verification**.

### 23.2. Approval binding

To prevent "approve one permission, grant another":

- Store request revision/version.
- Bind beneficiary, entitlement, target, scope, and TTL in the decision.
- If the request mutates after approval, revalidate/re-approve per policy.
- Connectors must not consume mutable payloads without re-verification.
- Log policy version and decision references.
- Log manual overrides with authority/justification.

An approval never implicitly covers every tenant or privilege tier.

### 23.3. Independent verification

If someone holding a privileged role can self-mark "remediation verified," enforce SoD or independent verification per policy. Logs must distinguish **action executor** from **verifier**, not merely one `updatedBy` field.

## 24. Retention, data lifecycle, and queryability

### 24.1. Multi-tier storage model

Separate:

- **Operational store:** job/attempt state supporting retries and dashboards.
- **Audit event store:** append-only events for point-in-time traceability.
- **Central SIEM/search:** correlation, alerts, investigations.
- **Evidence archive:** selected artifacts with longer retention when authorized.
- **Metrics store:** aggregated counts without needing full payloads.

Systems may combine some tiers, provided **integrity and access controls** are defined per purpose.

### 24.2. Useful indexes

- `correlationId`.
- `jobId`, `operationId`.
- `subjectId` or stable reference.
- `targetSystemId + targetTenantId`.
- `entitlementId`.
- `eventType + outcome`.
- `occurredAt`/`observedAt`.
- `sourceVersion`, `policyVersion`.
- `findingId`.
- `targetRequestId`.

Indexing by email is helpful for search, yet **email is insufficient as an authoritative key**.

### 24.3. Retention and privacy

Retention depends on:

- Privilege/source risk.
- Applicable laws, obligations, and internal policies.
- Investigative/audit needs.
- Storage costs and necessity.
- Employee privacy.
- Data minimization/deletion requirements.
- Approved legal holds.

Never invent a fixed month/year rule without legal and business policy backing.

### 24.4. Incident queries

A vital question:

> "From the moment the employee's Leaver took effect until every target denied access, which operations, retries, and policy decisions occurred, and which resources still returned `ALLOW` or `UNKNOWN`?"

Answering this requires **cross-source correlation**, not isolated "success" lines in individual connectors.

## 25. Illustrative SQL for analyzing provisioning logs

Example using a hypothetical schema:

```text
provisioning_operations(
    operation_id,
    correlation_id,
    subject_id,
    target_system_id,
    target_account_id,
    entitlement_id,
    desired_state,
    desired_version,
    event_time
)

provisioning_observations(
    observation_id,
    operation_id,
    observation_time,
    observed_state,
    coverage,
    verification_method
)
```

### 25.1. Finding operations lacking readback

```sql
SELECT p.operation_id,
       p.subject_id,
       p.target_system_id,
       p.entitlement_id,
       p.desired_state,
       p.event_time
FROM provisioning_operations p
LEFT JOIN provisioning_observations o
  ON o.operation_id = p.operation_id
WHERE o.observation_id IS NULL;
```

This query finds only **missing observations** in the sample schema without checking SLAs or distinguishing legitimately pending jobs. Production queries must filter by time, operation type, status, and indicators of targets lacking readback support.

### 25.2. Finding entitlements requested REMOVED yet still PRESENT

```sql
SELECT p.subject_id,
       p.target_system_id,
       p.target_account_id,
       p.entitlement_id,
       o.observation_time
FROM provisioning_operations p
JOIN provisioning_observations o
  ON o.operation_id = p.operation_id
WHERE p.desired_state = 'ABSENT'
  AND o.observed_state = 'PRESENT'
  AND o.coverage = 'OBSERVED';
```

Because one operation can collect multiple observations over time, this simple query **can return an old mismatch even after remediation**. Latest-status dashboards must pick the newest readback per operation or desired-state version and check freshness rather than using this query for final conclusions.

### 25.3. Selecting the latest readback per operation

```sql
WITH ranked AS (
    SELECT o.*,
           ROW_NUMBER() OVER (
               PARTITION BY o.operation_id
               ORDER BY o.observation_time DESC, o.observation_id DESC
           ) AS rn
    FROM provisioning_observations o
)
SELECT p.operation_id,
       p.subject_id,
       p.entitlement_id,
       p.desired_state,
       r.observed_state,
       r.coverage,
       r.observation_time
FROM provisioning_operations p
LEFT JOIN ranked r
  ON r.operation_id = p.operation_id
 AND r.rn = 1
WHERE p.desired_state = 'ABSENT'
  AND (r.observed_state = 'PRESENT'
       OR r.observation_id IS NULL
       OR r.coverage <> 'OBSERVED');
```

This remains **illustrative SQL**. It does not handle multiple operations on the same entitlement with newer desired versions, resource scope hierarchies, direct/inherited permissions, or sessions/tokens. SQL `NULL` inequalities require explicit handling in production schemas.

### 25.4. Do not infer effective authorization solely from log SQL

Even if SaaS reports `role=PRESENT`, user status, group inheritance, token audience, policy overrides, and app permissions determine `ALLOW`/`DENY`. Querying logs reveals **events and observations**, never replacing authorization evaluation.

## 26. Java: designing safe event envelopes and logging

The Java examples below prioritize **structured events**, stable references, and clear states. They are illustrative code, not a full SCIM/HRIS/SIEM SDK.

### 26.1. Event record

```java
import java.time.Instant;

public record ProvisioningEvent(
    int schemaVersion,
    String eventId,
    String correlationId,
    String causationId,
    String operationId,
    String subjectRef,
    String targetSystemId,
    String targetAccountRef,
    String entitlementId,
    String operationType,
    String phase,
    String outcome,
    int attemptNumber,
    Instant occurredAt,
    Instant observedAt,
    String evidenceRef
) {}
```

In production, nullable/non-null choices, schema validation, identity types, tenants/scopes, and policy versions must be enforced per event type.

### 26.2. Emitting events separating transport from verification

```java
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;

public final class ProvisioningEventFactory {
    private final Clock clock;

    public ProvisioningEventFactory(Clock clock) {
        this.clock = clock;
    }

    public ProvisioningEvent targetAcknowledged(
            String correlationId,
            String operationId,
            String subjectRef,
            String targetSystemId,
            String targetAccountRef,
            String entitlementId,
            int attemptNumber,
            String evidenceRef
    ) {
        Instant now = clock.instant();
        return new ProvisioningEvent(
            1,
            UUID.randomUUID().toString(),
            correlationId,
            null,
            operationId,
            subjectRef,
            targetSystemId,
            targetAccountRef,
            entitlementId,
            "REMOVE_ENTITLEMENT",
            "TARGET_ACK",
            "PENDING_READBACK",
            attemptNumber,
            now,
            now,
            evidenceRef
        );
    }
}
```

This method **only creates a `TARGET_ACK` event**; it calls no APIs and never claims the entitlement is gone. `UUID.randomUUID()` suits an example event ID; business/operation idempotency keys must be deterministically designed rather than generating a fresh random UUID per retry.

### 26.3. Illustrative API result classification

```java
enum ProvisioningOutcome {
    TARGET_ACK_PENDING_VERIFICATION,
    TRANSIENT_FAILURE,
    RATE_LIMITED,
    AUTHENTICATION_FAILURE,
    AUTHORIZATION_FAILURE,
    VALIDATION_FAILURE,
    UNKNOWN_OUTCOME,
    VERIFIED_APPLIED,
    VERIFIED_MISMATCH
}

final class ResponseClassifier {
    ProvisioningOutcome classify(int httpStatus) {
        if (httpStatus == 429) {
            return ProvisioningOutcome.RATE_LIMITED;
        }
        if (httpStatus == 401) {
            return ProvisioningOutcome.AUTHENTICATION_FAILURE;
        }
        if (httpStatus == 403) {
            return ProvisioningOutcome.AUTHORIZATION_FAILURE;
        }
        if (httpStatus >= 500) {
            return ProvisioningOutcome.TRANSIENT_FAILURE;
        }
        if (httpStatus >= 400) {
            return ProvisioningOutcome.VALIDATION_FAILURE;
        }
        return ProvisioningOutcome.TARGET_ACK_PENDING_VERIFICATION;
    }
}
```

This is minimal. A `2xx` response can reflect asynchronous status or fail to guarantee resource state; `409`/`412` require concurrency/ETag handling per API contract rather than plain validation classification. Timeouts lacking HTTP status must become `UNKNOWN_OUTCOME` and trigger readback before retrying where needed.

### 26.4. Controlled execution pseudocode

```text
handleProvisioning(job):
    current = loadAuthoritativeDesiredState(job.subjectId)

    if job.desiredVersion < current.version:
        appendAuditEvent(STALE_JOB_REJECTED)
        return

    require(job.authorizationDecisionIsCurrent)

    appendOutboxEvent(OPERATION_PLANNED)

    for operation in dependencyOrder(job.operations):
        if operation.currentStateAlreadySatisfiesDesired:
            appendAuditEvent(ALREADY_IN_DESIRED_STATE)
            continue

        persistAttemptStart(operation)
        result = sendIdempotentTargetCommand(operation)

        if result.transportUnknown:
            appendAuditEvent(UNKNOWN_OUTCOME)
            scheduleReadbackBeforeRetry()
            continue

        if result.retryable:
            appendAuditEvent(RETRY_SCHEDULED)
            scheduleBackoff()
            continue

        if result.policyOrPermanentError:
            appendAuditEvent(FAILED_WITH_REASON)
            openFindingIfRequired()
            continue

        appendAuditEvent(TARGET_ACKNOWLEDGED)
        scheduleTargetReadback(operation)

    reconcileRequiredOperations()
    emitOverallStatusWithCoverage()
```

The crucial point is **never calling targets based on stale events** once current lifecycle state has changed. Moreover, audit/outbox and job state must commit reliably per architecture; during log pipeline outages, never silently drop evidence.

### 26.5. Testing with `Clock` and synthetic identities

Use:

- `Clock.fixed(...)` or clock injection to verify time/SLAs.
- Synthetic stable user/workload IDs.
- Fake connectors returning 202/204/409/429/500/timeouts.
- Stateful target stubs to test readback.
- Event bus tests with duplicates/out-of-order delivery.
- Fake SIEM sinks verifying redaction.
- Concurrency tests for races between retries and Leaver revocations.

Never use real passwords, tokens, or production accounts in test fixtures.

## 27. KPIs and SLAs for logging/provisioning effectiveness

| KPI | Meaning | What to avoid |
|---|---|---|
| **Event completeness** | % of operations with end-to-end events and correlation. | Counting raw log volume. |
| **Target readback coverage** | Operations with verified target state. | Equating ACK with verification. |
| **Effective-access verification coverage** | Sensitive permissions with DENY/ALLOW evidence. | Assuming all targets support identical tests. |
| **Provisioning lead time** | Approval/`effectiveAt` to ready access. | Ignoring waiting/partial successes. |
| **Deprovisioning completion latency** | Revoke `effectiveAt` to target blocked. | Using connector response time instead of reality. |
| **Leaver residual privilege duration** | Duration access remains `ALLOW` past termination. | Relying only on IdP disable. |
| **Mover overlap time** | Window where old and new permissions coexist. | Ignoring SoD scope. |
| **Retry/unknown rate** | Target attempts with unclear outcomes. | Treating timeouts as definite failures. |
| **Idempotency duplicate prevention** | Duplicate deliveries safely neutralized. | Assuming event dedup suffices for target calls. |
| **Outbox/broker lag** | Time for events to reach audit/SIEM. | Assuming source logs appear instantaneously in SIEM. |
| **Unknown coverage rate** | Targets/access paths lacking evidence. | Hiding `UNKNOWN` to keep dashboards green. |
| **Direct-grant drift** | Target rights created outside workflows. | Comparing only IdP groups. |
| **SoD conflicts after provisioning** | Conflicts detected post-grant/transition. | Counting only denied requests. |
| **Approval-binding errors** | Grants differing from approved request scope/revision. | Checking only manager approval flag. |
| **Secret leakage in logs** | Credentials/PII logged outside policy. | Assuming UI masking suffices. |
| **Tamper/ingestion alerts** | Append failures, log gaps, disabled logging. | Treating zero alerts as zero incidents. |

SLAs like "lock Leavers within N minutes" must come from organizational policy and risk tiers; this lesson does not impose a fixed number.

## 28. Provisioning log test matrix

### 28.1. Event schema, correlation, and auditing

| ID | Scenario | Expected |
|---|---|---|
| `PL-01` | Joiner account creation operation. | Includes `eventId`, request, target, subject, phase. |
| `PL-02` | One Mover spawns 10 operations. | All share `correlationId` with distinct causation/job refs. |
| `PL-03` | Connector bot executes on manager's behalf. | Actor/approver/executor distinguished in logs. |
| `PL-04` | API returns success without readback. | Outcome = pending verification. |
| `PL-05` | Event duplicated by broker retry. | Deduplicates event without losing audit history. |
| `PL-06` | Connector retries same operation. | Attempt number increments; operation identity preserved. |
| `PL-07` | Missing `targetTenantId` for multi-tenant change. | Validation/error, no blind provisioning. |
| `PL-08` | Role display name changes. | Stable entitlement ID preserves correlation. |
| `PL-09` | Source clock lags by 3 minutes. | Separate `occurredAt`/`observedAt` and provenance. |
| `PL-10` | Old event schema version arrives. | Backward-compatible parse or clear quarantine. |
| `PL-11` | Event contains newline in display name. | Structured log prevents injection. |
| `PL-12` | Target response contains secret/token. | Redacted prior to logging/ingestion. |

### 28.2. Errors, retries, consistency

| ID | Scenario | Expected |
|---|---|---|
| `PL-13` | POST create succeeds yet response times out. | `UNKNOWN_OUTCOME`, readback before retry when needed. |
| `PL-14` | HTTP 429 and `Retry-After`. | Backoff, log rate-limit/retry budget. |
| `PL-15` | HTTP 401 from expired connector credential. | Credential issue alert, no infinite retries. |
| `PL-16` | HTTP 403 due to missing scope. | Escalate to owner, distinguish authz failure. |
| `PL-17` | SCIM PATCH returns 204. | ACK pending target readback, not auto-`VERIFIED`. |
| `PL-18` | ETag/version conflict on update. | Reconcile current state, no blind overwrite. |
| `PL-19` | Crash after DB commit before event publish. | Outbox still publishes upon recovery. |
| `PL-20` | Duplicate event published. | Idempotent consumer. |
| `PL-21` | Request rolled back/compensated. | Audit records original, compensation, and outcome. |
| `PL-22` | One operation fails while others succeed. | Job `PARTIAL`, not overall `SUCCESS`. |
| `PL-23` | Job version 41 arrives after Leaver version 42. | Stale operation rejected, no reopen. |
| `PL-24` | Target not yet synced after ACK. | `PENDING_CONVERGENCE` and verification deadline. |
| `PL-25` | SIEM ingestion outage. | Source/outbox preserved, lag alert, backfill/dedup. |
| `PL-26` | Job has role-after-account dependency. | Do not send role grant before account is valid. |

### 28.3. JML and effective access

| ID | Scenario | Expected |
|---|---|---|
| `PL-27` | Joiner account pre-created before start date. | Log account state, verify no policy-violating access. |
| `PL-28` | Mover grants new role, old revoke fails. | Residual/SoD finding, job `PARTIAL`. |
| `PL-29` | Leaver disabled at IdP yet SaaS direct grant remains. | Finding open, not overall verified. |
| `PL-30` | Leaver retains API refresh token. | Explicit residual token/access coverage. |
| `PL-31` | PAM eligible removed, active role remains. | Privileged residual alert. |
| `PL-32` | Local SaaS session still ALLOWS after disable. | `EFFECTIVE_ACCESS_STILL_ALLOWED`. |
| `PL-33` | Target lacks session query API. | `UNKNOWN_COVERAGE`, expiry/risk bound. |
| `PL-34` | Secondary admin account unlinked from HR person. | Mapping gap, do not mark Leaver complete. |
| `PL-35` | Contractor contract expired yet target ALLOWS. | Access finding anchored on `effectiveAt`. |
| `PL-36` | Rehire with same email after termination. | New identity/lifecycle decision, no old restore. |
| `PL-37` | Old Mover event arrives after Leaver. | Log stale reject, no re-grant. |
| `PL-38` | Access Review picks REMOVE while connector pending. | Decision and execution tracked separately. |
| `PL-39` | SoD policy DENIES new role. | Policy-denied event, not technical failure. |
| `PL-40` | Manual direct grant without approved request. | Out-of-band drift finding. |

### 28.4. Workloads, privacy, audit integrity

| ID | Scenario | Expected |
|---|---|---|
| `PL-41` | Engineer leaves while CI bot must continue. | Owner handoff, no blind workload deletion. |
| `PL-42` | Workload key rotated, old key still usable. | Rotation unverified. |
| `PL-43` | SCIM Authorization header inside exception. | Redaction and leakage alert. |
| `PL-44` | Admin alters access then tries deleting audits. | Tamper control/alert per policy. |
| `PL-45` | Service principal lacks owner. | Inventory governance finding. |
| `PL-46` | Logger writes data to wrong tenant. | Cross-tenant exposure blocked. |
| `PL-47` | Retention deletion occurs during active legal hold. | Hold/access policy properly enforced. |
| `PL-48` | Audit events hashed yet source omitted events. | Completeness gap still detected. |
| `PL-49` | Materialized view says `VERIFIED`, event append failed. | Audit chain not considered complete. |
| `PL-50` | Connector returns no target readback. | `UNKNOWN`, never auto-`MATCH`. |

### 28.5. Test PASS criteria

**A test does not PASS merely because "a log line was generated."** Verify:

- Correct event type and phase.
- Accurate identity/account/target/tenant/scope.
- Actor, approval, causation, and policy version.
- Timestamps and source provenance.
- Retry/idempotency semantics.
- Secret/PII redaction.
- Durable event ingestion.
- Target readback/effective-access evidence or explicit `UNKNOWN`.
- Alerts aligned with SLA/risk tier.
- No stale JML operations resurrecting permissions.

## 29. Case study: Leaver with direct role and residual token

### 29.1. Hypothetical infrastructure

The company uses:

- HRIS as authoritative employment-state source.
- IdP/SSO managing logins.
- IGA deciding desired accounts/entitlements.
- SCIM connecting an accounting SaaS.
- SaaS with direct app roles and separate OAuth tokens.
- PAM managing cloud admin rights.
- SIEM ingesting IAM/target logs.

Employee **Ha** in Finance leaves, effective 09:00 on 01/12/2026.

### 29.2. Timeline and logs

```text
09:00:00  HRIS LEAVER effective (version=75)
09:00:05  IAM identity state=TERMINATED
09:00:07  IdP disable request dispatched
09:00:08  IdP account disabled observed
09:00:10  SCIM PATCH active=false dispatched
09:00:11  SaaS HTTP 204 accepted
09:00:13  PAM revoke eligible role dispatched
09:00:17  PAM eligible role absent observed
09:01:00  SaaS account state disabled observed
09:02:00  SaaS direct app role still PRESENT
09:02:10  Refresh token state UNKNOWN
09:02:12  Residual access finding created
09:05:00  Target owner removes direct role
09:05:30  SaaS direct role ABSENT observed
09:07:00  Session/token test supported path DENY
09:10:00  Independent verifier confirms evidence
```

If IGA saw `SCIM 204` at 09:00:11 and marked the entire Leaver complete, reports would be wrong between 09:02 and when the role/token were actually remediated.

### 29.3. Final evidence

| Location | Desired | Target observed | Effective | Conclusion |
|---|---|---|---|---|
| IdP | Disabled | Disabled | New login `DENY`. | Verified on login path. |
| SaaS account | Disabled | Disabled | App policy requires verification. | Observed. |
| SaaS direct role | Absent | Absent after remediation. | Role path `DENY` per test. | Verified within test scope. |
| SaaS refresh token | Revoked | Handled via supported mechanism. | Cannot exchange new tokens on tested path. | Verified if evidence suffices. |
| PAM eligible | Absent | Absent | Cannot activate per test. | Verified. |
| Other target lacking API | Unknown | Unknown | Unknown. | Coverage gap, not marked green. |

### 29.4. Root cause

The connector supported only account `active` and group membership, not direct SaaS app roles. The gap was **deprovisioning process coverage**, not necessarily a SCIM bug.

Long-term remediation:

- Add direct role inventory/connectors or compensating processes.
- Link target owners and SLAs.
- Run reconciliation scans for all Leavers.
- Measure residual duration per privilege tier.
- Verify token/session revocation support.
- Block direct admin grants bypassing approval policy.

### 29.5. Lesson

Provisioning logs are valuable when they store **every outcome layer** and the `source → decision → target → verification` chain. A "success" event must never obscure access paths outside the connector.

## 30. Case study: Mover causing SoD conflict by granting before revoking

### 30.1. Context

Employee **Nam** transfers from Procurement to Finance. SoD policy forbids the same human identity holding:

```text
vendor.update-bank
payment.approve
within the same legal entity VN01
```

The current workflow grants `payment.approve` before removing `vendor.update-bank`.

### 30.2. Provisioning logs

```text
10:00  MOVER event version=41
10:01  SoD evaluated desired end state: NO_CONFLICT
10:02  Finance role grant dispatched
10:02  Finance role observed ACTIVE
10:03  Procurement role revoke dispatched
10:03  Connector timeout -> UNKNOWN_OUTCOME
10:04  Reconciliation: Procurement role still ACTIVE
10:04  SoD runtime scan: CONFLICT
10:05  Payment approval restricted pending remediation
10:08  Procurement role removal verified
10:09  SoD conflict no longer present on verified paths
```

Core bug: the SoD engine evaluated only **desired end state**, ignoring **transition states and actual role state**.

### 30.3. Fields to add to logs

- `transitionPlanVersion`.
- Dependency order of grants/revokes.
- Planned before/after capabilities.
- SoD rule version and scope.
- Observed timestamps for target grant/revoke.
- Overlap duration.
- Exception approval if business requires overlap.
- Target access `DENY`/`ALLOW` evidence during the conflict window.
- Remediation owner and closure verifier.

### 30.4. New design

When risk is high and business permits:

1. Compute desired/transition SoD prior to execution.
2. Revoke the old Procurement entitlement.
3. Read back target confirming removal.
4. Block tokens/sessions carrying old rights when needed.
5. Grant the Finance role.
6. Re-evaluate SoD on actual state.
7. Log timestamps and correlation for the whole transition.
8. If revocation cannot be verified, block or escalate the Finance grant per policy.

If temporary coexistence is required for handover, enforce a **time-bound SoD exception with compensating controls**; never turn logs to `SUCCESS` to mask risk.

## 31. Playbook for handling anomalous provisioning logs

### 31.1. Step 1 — Locate the exact business flow and identity

Search by:

- Subject stable ID, identity type.
- Target account/system/tenant.
- `CorrelationId` and HRIS `sourceVersion`.
- Job/operation ID.
- Entitlement, scope.
- `EffectiveAt` and detection time.

Never search solely by email or display name.

### 31.2. Step 2 — Verify authority

- Is there a valid approval/request?
- Which policy version made the decision?
- Is the user still `ACTIVE`/in the right department/contract?
- Is the operation processing a stale desired version?
- Is there an SoD conflict or exception?
- Who is the actual executor and target owner?

### 31.3. Step 3 — Pinpoint the failure layer

```text
DECISION_ERROR:
  wrong policy/approval/identity mapping.

DISPATCH_ERROR:
  connector did not send or sent wrongly.

TRANSPORT_UNKNOWN:
  uncertain whether target processed.

TARGET_ERROR:
  API/auth/schema/permission error.

READBACK_MISMATCH:
  target state differs from desired.

EFFECTIVE_ACCESS_RESIDUAL:
  action still permitted after revocation.

LOGGING_GAP:
  missing required events/evidence.
```

### 31.4. Step 4 — Remediate safely

- For Leaver/privileged residual: prioritize blocking effective access per policy.
- For timeouts: read back before retrying if the target may have applied the command.
- For wrong tenant/account: halt automation and assess impact.
- For duplicate grants: clean up and fix idempotency.
- For stale events: do not replay grants; update consumer logic.
- For missing coverage: open manual owner tasks and alternate evidence methods.
- For secrets leaked in logs: handle credential compromise and data exposure per incident policy.

### 31.5. Step 5 — Close on evidence

A finding reaches `VERIFIED_RESOLVED` only within the scope backed by:

- Valid remediation decision.
- Operation/audit evidence.
- Target readback matching desired state.
- Effective access check when required by policy.
- Zero remaining known alternate session/credential paths in scope.
- Independent verifier if required by SoD/risk.
- Open `UNKNOWN` gaps documented and tracked separately.

## 32. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Logging only `success=true`. | Cannot distinguish ACK from applied access. | Clear phase/outcome/evidence. |
| Logging connectors without approvals. | Unknown who authorized the grant. | Correlate with workflow decisions. |
| Logging only IdP groups. | Misses SaaS direct roles/secondary accounts. | Cross-target inventory and readback. |
| Treating SCIM 2xx as session revocation. | Residual access stays active. | Target-specific session/token checks. |
| Using email as sole identity key. | Confuses accounts, misses Leavers. | Stable subject IDs and mapping provenance. |
| Retrying timeouts with new POSTs blindly. | Duplicate accounts/grants. | Idempotency/read-before-retry. |
| Treating HTTP 500 as target definitely skipped. | Re-execution can corrupt state. | `UNKNOWN` outcome and reconciliation. |
| Omitting `sourceVersion`/`effectiveAt`. | Old events re-grant after Leaver. | Version/current-state checks. |
| Logging raw request bodies. | Leaks PII/tokens/secrets. | Structured allowlisted logs + redaction. |
| Masking only in dashboards. | Raw SIEM/stores still hold secrets. | Source-side minimization. |
| Allowing IAM admins to delete audits. | Covers up privileged changes. | SoD/append-only/tamper alerts. |
| Ignoring ingest confirmation. | Silent log loss during broker/SIEM outages. | Outbox, lag/gap monitoring. |
| Marking job `SUCCESS` when one target fails. | Inaccurate compliance reporting. | Aggregate across required operations. |
| Calling `UNKNOWN` status a `MATCH`. | False assurance. | Explicit coverage reporting. |
| Revoking old roles after granting new without SoD check. | Toxic overlap. | Transition policy, revoke-first when needed. |
| Skipping effective-access checks. | Active grants/tokens persist at target. | Reconciliation/effective tests. |
| Closing Access Review on `REMOVE` decision. | Revocation unconfirmed. | Track remediation/verification. |
| Omitting exception expiry. | Temporary privileges become permanent. | Time-box, owner, audit. |
| Assigning human HRIS managers to bots. | Wrong ownership/lifecycle. | Workload owner/team. |
| Using log volume as sole KPI. | Fails to measure completeness/effectiveness. | Coverage and latency KPIs. |
| Logging async target ACKs as completed. | Wrong effective-access timestamps. | Poll/readback and clear phases. |
| Ignoring direct external admin changes. | Undetected out-of-band grants. | Target drift scans. |
| Conflating grants, credentials, and sessions. | Tokens work despite removed groups. | Measure each access path. |
| Overwriting old logs with "fixed." | Breaks forensic chain. | Append corrections/new evidence. |
| Assuming hashed logs alone suffice. | Source omissions go undetected. | Completeness checks/outbox reconciliation. |

## 33. Scenario exercises

### Scenario A — HTTP 204 yet role remains active

The connector sends SCIM `PATCH active=false` and gets HTTP 204. SaaS retains a directly assigned `pay-approver` role.

**Question:** What status should the provisioning log record?

**Hint:** `ACK` for the SCIM operation, followed by account/role readback recording mismatch/residual access; do not declare fully deprovisioned.

### Scenario B — Request timed out, account already created

A user creation call to SaaS times out. IAM retries `POST` with a new random ID and creates two accounts.

**Question:** What mechanism is missing?

**Hint:** `UNKNOWN` outcome, deterministic idempotency keys, and read-before-retry using stable target identities where possible.

### Scenario C — Mover arrives after Leaver

IAM receives event version 52 (Leaver), then receives version 51 (Mover). The connector grants the Finance role from the old version.

**Question:** What must be fixed in logs and the engine?

**Hint:** Authoritative lifecycle current version, stale-event rejection, and desired-state checks before granting.

### Scenario D — SIEM lacks evidence

The IAM database marks a job completed; the server crashes before publishing the event. Auditors find no change log.

**Question:** How can dual-write risk be reduced?

**Hint:** Transactional outbox and publisher/backlog monitoring; idempotent consumers are still needed.

### Scenario E — Bot manages its own roles

Service principal `iam-sync-prod` can grant itself Global Admin and delete logging policies.

**Question:** Is this solely a logging flaw?

**Hint:** It is also a privilege escalation/SoD risk. Enforce least privilege, separate policy/audit rights, and monitor direct changes.

### Scenario F — User changed department, stale token role

IAM removes the Support group and logs `VERIFIED` at IdP. An API still accepts a JWT carrying the Support role until expiration.

**Question:** Can the whole system be called successfully deprovisioned?

**Hint:** No. Separate IdP state from resource server authorization and residual token lifetimes.

### Scenario G — Two employees share a historical email

An old email is recycled, causing audits to merge two users into one trail because email was used as the key.

**Question:** What keys are needed?

**Hint:** Stable immutable identity/account IDs with issuer/tenant context and provenance, properly handling rehires and recycled identities.

### Scenario H — Workload owner leaves

The employee who built a CI/CD bot leaves the company. The automation is still required for production deployments.

**Question:** What should deprovisioning logs record?

**Hint:** Revocation of human rights, identification of a new workload owner, secret exposure/rotation review, and role checks; do not blindly delete valid bots.

### Scenario I — Target lacks a readback API

A legacy app accepts only disable commands and cannot be queried for user/session state.

**Question:** Should it be labeled `VERIFIED`?

**Hint:** Not when lacking sufficient evidence; use `APPLIED_UNVERIFIED`/`UNKNOWN_COVERAGE`, manual evidence, TTL/compensating controls, and owners.

### Scenario J — Access Review chose REVOKE

The reviewer approved revocation on Monday, yet by Friday the role persists at the target due to connector errors. The dashboard displays "Review completed."

**Question:** Which KPIs must be separated?

**Hint:** Decision completion, remediation dispatch, target readback, effective-access revocation, and overdue SLA.

## 34. Provisioning log implementation checklist

1. Is **Provisioning log** clearly defined as account/entitlement change history rather than confused with authentication logs?
2. Are **intent/decision/command/API ACK/observed/effective** separated?
3. Does every event have an ID, schema version, event type, and timestamp?
4. Are `correlationId`, `causationId`, and job/operation/attempt references present?
5. Is there a stable underlying human identity ID or workload ID?
6. Are admin/legacy accounts linked to the right human/workload source?
7. Are actor, requester, approver, beneficiary, and executor distinguished?
8. Are target system, tenant, environment, account, entitlement, and scope captured?
9. Are desired-state `sourceVersion`, `policyVersion`, and `effectiveAt` recorded?
10. Are source `occurredAt`, logged/`observedAt`, and `verifiedAt` separated?
11. Do event names/statuses carry clear semantics instead of just `success=true`?
12. Are requests **DENIED by policy/SoD** logged prior to connectors?
13. Are access request revisions, approval bindings, and exception expiries logged?
14. Are all operations within multi-target JML jobs logged?
15. Are partial successes surfaced instead of false completions?
16. Are retries/backoff/rate-limits and `UNKNOWN` timeout outcomes handled?
17. Are idempotency keys and read-before-retry used where appropriate?
18. Are JML desired versions checked to block stale Movers after Leaver?
19. Are target accounts/roles checked via readback?
20. Is effective access verification performed for high-risk paths where feasible?
21. Is `UNKNOWN_COVERAGE` distinguished from `MATCH`/`VERIFIED`?
22. Are direct/inherited roles and app-local grants outside IdP reconciled?
23. Are SCIM ACKs distinguished from session/token revocations?
24. Are user sessions, refresh tokens, PAM JIT, and API keys handled per policy?
25. Are pre-start Joiners and permission activations traceable?
26. Are Mover overlaps and SoD conflicts measurable?
27. Can Leaver privileged revocation be proven within SLA?
28. Are contractor expirations and rehires handled without restoring old permissions?
29. Do service/workload principals have distinct lifecycles and owners?
30. Are credential issuances/rotations logged **without secrets**?
31. Is structured logging protected against log injection?
32. Are passwords, tokens, private keys, and SCIM Authorization headers redacted?
33. Are data minimization, encryption, and RBAC/SoD applied to audit logs?
34. Are tamper protection and retention/access policies explicit?
35. Is a transactional outbox or equivalent mechanism preventing post-commit event loss?
36. Are broker lag, ingestion gaps, dead letters, and schema errors monitored?
37. Can timelines be reconstructed across HRIS → IAM → connector → target → verifier?
38. Are SIEM alerts configured for Leaver residuals, unauthorized grants, and tampering?
39. Do findings and unknown coverage have owners, priorities, and SLAs?
40. Are manual overrides and direct target admin grants audited separately?
41. Are event completeness and target readback coverage tracked as metrics?
42. Is revoke-to-effective-deny latency measured rather than API response time alone?
43. Are duplicates, out-of-order arrivals, retry timeouts, and partial failures tested?
44. Are SCIM 2xx responses with mismatching target states tested?
45. Are tenant mismatches, identity reuse, and false account correlations tested?
46. Are missing log events and durable ingestion outages tested?
47. Are exceptions/stack traces tested for raw secret leakage?
48. Are lingering direct SaaS grants and sessions post-JML tested?
49. Is independent verification applied when sensitive roles or SoD require it?
50. Can it be proven that **every granted/revoked permission traces back to a valid decision and verified outcome within declared scope**?

## Conclusion

**Provisioning logs** are critical evidentiary infrastructure in **Identity Logging**, telling organizations **why an account/entitlement changed, who decided it, what the connector did, how the target responded, and whether actual access matches the desired state**. A sound logging system must separate **decisions, commands, API acknowledgments, target readbacks, and effective access verification**, leveraging **correlation, idempotency, versioned lifecycle events, and append-only audits** to handle retries, duplicates, partial failures, out-of-order delivery, and cross-system drift.

In **Identity Lifecycle**, **Joiner** requires logs from identity verification to account/role readiness, **Mover** must trace both new grants and old revocations, and **Leaver** requires revocation evidence across every target, session, token, and privileged account—never relying on a single SCIM success or IdP disable line. **RBAC/ABAC/SoD** provide permission and policy semantics, **SSO/SCIM** cover supported authentication/provisioning segments, **PAM/PIM** govern privileges, and **service/workload identities** carry dedicated owners and credential lifecycles.

When provisioning logs are protected from secret leakage and unauthorized tampering, integrated with **SIEM/reconciliation**, transparent about `UNKNOWN_COVERAGE` gaps, and closed only upon **target readback/effective-access evidence**, enterprises can measure true revocation latency, catch entitlement drift, and verifiably reduce **residual access**.
