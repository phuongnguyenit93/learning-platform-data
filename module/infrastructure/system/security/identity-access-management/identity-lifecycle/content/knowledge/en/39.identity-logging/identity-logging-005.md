# Deprovisioning log in IAM: recording and proving access revocation

> **Chapter:** Identity logging  
> **Lesson:** Deprovisioning log  
> **Module:** SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE  
> **Context:** Identity lifecycle management following **Joiner–Mover–Leaver (JML)**, from verification, account creation, and provisioning to review, role changes, and revocation. Connects HRIS, IdP, SSO, SCIM, RBAC/ABAC, service accounts, and auditing to reduce **residual access**.

## 1. What is a deprovisioning log?

An employee leaves the company at 17:00. The HR system emits a Leaver event, IAM sends account disable requests to the IdP and entitlement removal requests to three SaaS applications. The IAM portal displays "Success" at 17:01. Yet at 17:04, one SaaS application still allows exporting data using a prior session.

To know what happened, one must distinguish the **business event**, **revocation decision**, **technical command**, **connector response**, **actual state**, and **verification result**.

A **deprovisioning log** is a structured, traceable, and auditable collection of records covering the entire process of **disabling identities/accounts, removing entitlements, terminating sessions/tokens/credentials, and verifying no policy-violating access paths remain**.

The log answers these questions:

- **Who or what** initiated deprovisioning?
- **Why** must access be revoked: Leaver, Mover, contract expiration, incident, or access review?
- **Which objects** must be handled: identity, account, role, group membership, local grant, session, or API key?
- **When** did the business require access to stop, when was the command sent, when did the target respond, and when did evidence appear?
- **Which systems** executed, and which are still pending or failed?
- **Which rights were actually lost**, and which still exist via other grant paths?
- **Who is responsible** for remediating residual access, and when can the workflow be closed?

### 1.1. Logs are not a single "User deleted" line

Disabling a User at the IdP is only one part. The user may still have a local SaaS account, direct database grants, OAuth refresh tokens, API keys, share links, or valid SSO/RP sessions.

**One cannot infer "all access revoked" just because an API returned HTTP 200/204 or the IAM status transitioned to DONE.** Evidence per target and access mechanism is required.

### 1.2. Lesson objectives

After this lesson, readers can:

1. Design event logs for deprovisioning across JML and other triggers.
2. Distinguish intended state, command results, and observed effective access.
3. Correlate steps across HRIS, IAM, IdP, SCIM, SSO, SaaS, PAM, and cloud IAM.
4. Properly handle retries, duplicates, out-of-order events, timeouts, and partial failures.
5. Record verification evidence and calculate residual access duration without inflating completion rates.
6. Protect logs from tampering/deletion, PII/secret leakage, and unauthorized access.
7. Build dashboards, alerts, and tests for event-chain reliability.

## 2. Deprovisioning vs. disable, delete, and revoke

| Operation | Goal | What cannot yet be concluded |
|---|---|---|
| **Disable identity** | Block identity at authority, e.g., IdP | All SaaS sessions have ended |
| **Disable target account** | Block account at target app | Other API keys/direct grants are gone |
| **Delete account** | Remove object at target per provider semantics | Business data was properly retained/preserved |
| **Remove group membership** | Remove one role-grant path | No local/direct roles or other groups remain |
| **Revoke entitlement** | Revoke a specific permission/grant | Old sessions/tokens can no longer be used |
| **Revoke refresh token** | Block obtaining new access tokens per provider contract | Already-issued access tokens have expired |
| **Terminate session** | End a specific session | All sessions at other RPs also ended |
| **Rotate credential** | Replace key/secret | Principal no longer holds rights at target |
| **Deprovision workflow** | Orchestrate steps per desired state | Complete unless verified |

**Deprovisioning** is typically a multi-object, multi-system process. The final disposition may be disabling an account, removing an entitlement, retiring a service identity, or transferring resource ownership, depending on policy.

### 2.1. One person has multiple accounts

An employee identity may map to users in IdP, CRM, source control, databases, and several local accounts. Each target has its own **targetAccountId**. Deprovision logs must record stable source identities and target mappings so that people sharing the same email/name are not mishandled.

### 2.2. Ending one permission does not always disable the whole account

Someone moving out of Finance who remains with the company: removing `finance.export` may suffice for that application; do not default to disabling the entire SSO account. Logs must record the **subject–action–resource–grant** being revoked, not just a "User disabled" event.

### 2.3. Do not arbitrarily delete business data

Leaver is not a command to delete invoices, repositories, or documents created by that person. Resources require retention, handover, and new owners. Deprovision logs must separate **access removal** from **business data preservation**.

## 3. Four layers of truth to separate in logs

A reliable design must track distinct layers:

1. **Business event:** what caused permissions to change? E.g., HRIS Leaver `effectiveAt=17:00`.
2. **Desired state:** IAM determines which accounts/grants/sessions must be disabled/revoked.
3. **Command/ack:** the connector sends the request and receives a protocol result from the target.
4. **Observed/effective state:** target readback or verification proves the access requiring removal is blocked.

Example:

~~~text
17:00:00   HRIS: Leaver effective
17:00:01   IAM: TARGET_DESIRED=DISABLED
17:00:02   Connector: PATCH sent to SaaS
17:00:03   SaaS: HTTP 204
17:00:04   IAM: readback account, observed active=false
17:02:00   Audit: old SaaS session still performs export
17:04:00   SaaS: session actually blocked
17:05:00   IAM: verified no access paths remain within scope
~~~

Calling the 17:00:03 result "all access terminated" means the enterprise **equated ACK with enforcement**.

### 3.1. Event logs differ from aggregate state logs

Event logs reflect state transitions and evidence; dashboards usually display current state **derived from the event sequence**. Do not overwrite history with a new status line without knowing the cause, timestamp, and attempt that produced the outcome.

### 3.2. Command success is not business success

HTTP 2xx may only mean the request was valid/accepted, while rights have not yet propagated through SaaS or target sessions. Conversely, a retry receiving "member not found" might match the desired state after the first operation succeeded, yet should only be treated as idempotent success when **target identity and actual state are verified**.

### 3.3. One access path removed, another may remain

Removing group A membership does not strip `resource.read` if direct ACL B remains valid. Deprovision logs must evaluate expected effective access: whether the access needing revocation is closed or still exists via another grant, and which other legitimate rights must be preserved.

## 4. Architecture for log generation, collection, and verification

~~~mermaid
flowchart TD
    HR["HRIS / Contract / Ticket / Incident"] --> ORCH["IAM / IGA Deprovision Orchestrator"]
    ORCH --> PLAN["Desired-state Plan + Audit Events"]
    PLAN --> IDP["IdP / SSO / Directory"]
    PLAN --> SCIM["SCIM / SaaS Connectors"]
    PLAN --> CLOUD["Cloud IAM / DB / PAM / API"]
    IDP --> RESULT["Operation Results"]
    SCIM --> RESULT
    CLOUD --> RESULT
    RESULT --> RECON["Target Readback / Reconciliation"]
    RECON --> EVID["Evidence Store"]
    PLAN --> PIPE["Central Log Pipeline"]
    RESULT --> PIPE
    EVID --> PIPE
    PIPE --> SIEM["SIEM / Detection / Dashboard"]
    SIEM --> ALERT["Incident / Escalation"]
    RECON --> CLOSE{"All required access paths verified?"}
    CLOSE -- Yes --> DONE["VERIFIED_CLOSED"]
    CLOSE -- No --> PARTIAL["PARTIAL / RETRY / CONTAIN"]
~~~

### 4.1. Business source and IAM orchestrator

HRIS, contract systems, project assignments, or incident tools are sources of **business causes**. IAM receives events, validates authenticity, computes desired state, and dispatches operations. Never trust a self-declared `employeeStatus=TERMINATED` webhook unless authenticated per contract/issuer.

### 4.2. Connector logs

Connectors record every attempt: request ID, target, operation type, start/end time, response class, retryability, and normalized errors. Never log raw secrets, bearer tokens, or full sensitive payloads.

### 4.3. Target logs

IdP, SaaS, databases, and cloud IAM may have native logs for account disabled, role removed, session terminated, or resource authorization. Use them as **supplementary evidence**; do not assume target audit logs have sufficient granularity or real-time delivery.

### 4.4. Evidence and audit chain

On readback, it is necessary to know who checked, which ID/grant was checked, the `observedAt` timestamp, and what state was seen. A line saying `"verified=true"` without an evidence reference or specific rule is very hard to audit.

### 4.5. SIEM is not an enforcement engine

SIEM supports collection, correlation, and alerting, but usually **does not directly block access**. Revocation must be enforced at the corresponding IdP, target, resource server, PAM, or policy enforcement point.

## 5. Event model: one workflow, multiple targets, multiple attempts

One Leaver identity may span 8 systems; each target may involve multiple operations, and each operation may retry.

Conceptual model:

~~~text
Workflow
  workflowId / correlationId
  sourceEventId
  subjectId, lifecycleVersion, effectiveAt
  reason, policyVersion
  targetPlans[]
    targetSystemId, tenantId, targetAccountId
    desiredState
    grantIds / sessionIds / credentialRefs (safe references)
    operations[]
      operationId
      attemptId
      requestAt / responseAt
      resultClass / retryability
    evidence[]
      evidenceId, observedAt, verificationMethod, outcome
~~~

### 5.1. Workflow ID

Groups all steps triggered by the same deprovisioning request. One workflow can spawn multiple target plans and operations.

### 5.2. Source event ID and causation ID

- **sourceEventId:** immutable ID of the HRIS/ticket/incident event.
- **causationId:** event/request that directly caused the current event to be generated.
- **correlationId:** ID linking events belonging to the same business journey.
- **operationId:** desired target operation.
- **attemptId:** each specific send/retry attempt.

Do not reuse a single ID for everything, because retries can create multiple attempts for **the same operation**, and one workflow contains multiple operations.

### 5.3. Stable subject ID

Store immutable subject IDs and target account IDs in their specific namespaces. Email, displayName, and username can change or be recycled, so they are only search aids, not unique keys for revocation.

### 5.4. Grant ID and resource scope

When removing a Finance group, record the exact membership/entitlement and resource/tenant. Never store just "role removed" without identity, scope, and grant source: doing so makes outcomes non-reproducible.

## 6. Deprovisioning statuses and completion criteria

A state model is proposed for interpreting logs. Status names are illustrative, not a standard enum across all IAM systems.

| Status | Meaning | Does not mean |
|---|---|---|
| **RECEIVED** | Source event received | Event is authenticated/valid |
| **VALIDATED** | Source, identity, policy valid | Targets have been processed |
| **PLANNED** | Desired-state operations exist | Commands have run |
| **DISPATCHED** | Command sent | Target has applied it |
| **ACKNOWLEDGED** | Target acknowledged receiving/processing operation | All access paths are blocked |
| **VERIFYING** | Checking actual state | Sufficient evidence exists |
| **VERIFIED_REVOKED** | Specific grant/access path verified | Entire workflow is closed |
| **VERIFIED_CLOSED** | All in-scope requirements met | Other user rights were also deleted |
| **RETRY_PENDING** | Transient error, awaiting retry | Permanently failed |
| **PARTIAL** | Some targets/grants still open or lacking evidence | Can declare complete |
| **FAILED** | Operation failed, needs handling | Other steps also failed |
| **ESCALATED** | Owner assigned for remediation/risk decision | Access automatically vanished |
| **EXCEPTION_APPROVED** | Approved policy exception exists | Residual access poses zero risk |

### 6.1. Workflow-level and target-level status

A 10-target workflow with 9 targets verified and 1 target unreachable must be **PARTIAL**, not `VERIFIED_CLOSED`. Dashboards should display both overall progress and **names of unhandled targets**.

### 6.2. Command vs. observed state

If a group removal operation returns an ACK, log `ACKNOWLEDGED` then `VERIFYING`. Only after readback proves membership is removed and required effective access checks pass should it be marked `VERIFIED_REVOKED`.

### 6.3. Exceptions must not be used to hide residual access

There may be exceptions to retain access for investigation/continuity, but they must record approval authority, reason, scope, duration, compensating controls, owner, and review date. Never "edit logs" to `VERIFIED` just to report 100% campaign completion.

## 7. Timestamps that must not be conflated

| Field | Meaning |
|---|---|
| **eventCreatedAt** | Source created the event |
| **effectiveAt** | Time access must legally/operationally lose validity |
| **receivedAt** | IAM received the event |
| **validatedAt** | Source/policy/identity validated |
| **plannedAt** | Desired state calculated |
| **dispatchedAt** | Command sent to connector/target |
| **respondedAt** | Response received from target |
| **targetObservedAt** | Readback observed actual state |
| **enforcedAt** | Target began blocking access, if provable |
| **verifiedAt** | IAM concluded revocation evidence meets criteria |
| **closedAt** | Workflow closed after handling all paths |
| **ingestedAt** | Log pipeline received the record |
| **sourceVersion** | Ordering version of event from authoritative source |

### 7.1. Event timestamp vs. log ingestion time

A target log created at 17:02 may be ingested by SIEM at 17:10. Do not assume the target revoked access only at 17:10; equally, do not rely on a self-reported client timestamp to prove earlier revocation.

### 7.2. EnforcedAt may not be measurable precisely

If it is only known that the API still permitted access at 17:01 and denied it at 17:05, the actual enforcement time lies within the observation interval. Record `observedRevokedAt=17:05` and distinguish it from an unknown `exactEnforcedAt`, rather than asserting 17:05 as the exact moment.

### 7.3. UTC time and business time zones

Store event instants in UTC (e.g., ISO 8601 format with `Z`) and retain business timezone/date basis when needed. Deadlines like "17:00 local time" must be converted to exact instants before comparison; never perform ambiguous offsets across servers in different time zones.

### 7.4. Clock synchronization

IdP, IAM, targets, gateways, Redis, and SIEM need stable clocks with monitored drift. Clock drift corrupts ordering, audits, and SLAs. Use event sequencing/source versions when timestamps alone cannot establish causality.

## 8. What does a deprovisioning log record need?

Field groups should be designed alongside privacy and audit policies:

| Group | Useful fields |
|---|---|
| **Event** | eventId, eventType, schemaVersion, emittedAt |
| **Correlation** | workflowId, correlationId, causationId, sourceEventId |
| **Identity** | subjectId, subjectType, targetAccountId, identitySource |
| **Tenant/resource** | tenantId, targetSystemId, resourceId, entitlementId |
| **Trigger** | triggerType, reasonCode, effectiveAt, sourceVersion |
| **Authorization** | requestedBy/initiatedBy, approvedBy, approvalRef, policyVersion |
| **Operation** | operationId, action, desiredState, attemptId, idempotencyKey |
| **Command result** | requestAt, responseAt, HTTP status, targetErrorCode, retryable |
| **Observed state** | targetObservedAt, observedState, verificationMethod, evidenceRef |
| **Workflow state** | status, owner, nextAction, nextRetryAt, escalationRef |
| **Security** | integrity metadata, actor/producer trust, log redaction class |
| **Audit context** | resultReason, ticketId, source/target correlation IDs |

### 8.1. Actor is not just a username

Deprovisioning can be triggered by an automated HRIS event, executed by an IAM service principal, approved by a manager, and sent by a target connector. Logs should distinguish:

- **Business initiator:** source/actor creating the reason.
- **Decision authority:** authoritative person/policy.
- **Technical executor:** workload or connector sending the operation.
- **Verifier:** system/person verifying the outcome.

Never collapse all actions under "admin" or "system," as that destroys accountability and investigative capability.

### 8.2. Do not log secrets or tokens

Never store passwords, API secrets, refresh/access tokens, raw session cookies, private keys, recovery codes, or full Authorization headers. If evidence of credential revocation is needed, store the **credential ID/reference and status**, not the secret value.

### 8.3. Privacy by design

Termination lists and sensitive permissions can constitute personal data or confidential organizational data. Enforce log viewing permissions, PII minimization, appropriate retention, and data handling per applicable policies/laws.

### 8.4. Schema version

Event schemas evolve. Every record should carry `schemaVersion` so parsers/SIEM interpret differences across versions accurately; never interpret missing fields as success.

## 9. JSON examples: workflow logs and target evidence

### 9.1. Accepted Leaver event

This is an illustrative schema, not a mandatory standard of SCIM, IdP, or SIEM.

~~~json
{
  "eventId": "evt-leaver-20261123-001",
  "eventType": "DEPROVISION_PLAN_CREATED",
  "schemaVersion": "1.0",
  "workflowId": "deprov-wf-2841",
  "sourceEventId": "hris-leaver-118",
  "correlationId": "jml-employee-1042-2841",
  "subject": {
    "subjectId": "employee-1042",
    "subjectType": "HUMAN",
    "identitySource": "hris"
  },
  "trigger": {
    "type": "LEAVER",
    "reasonCode": "EMPLOYMENT_ENDED",
    "sourceVersion": 108,
    "effectiveAt": "2026-11-23T10:00:00Z"
  },
  "authorization": {
    "policyVersion": "jml-deprovision-v7",
    "initiator": "hris-connector",
    "decisionAuthority": "approved-leaver-policy"
  },
  "desiredState": "NO_ACCESS",
  "targetsPlanned": [
    "idp-tenant-a",
    "finance-saas-tenant-a",
    "source-control-org-a"
  ],
  "status": "PLANNED",
  "emittedAt": "2026-11-23T10:00:01Z"
}
~~~

All IDs and names in the JSON are synthetic. Do not store names, emails, contracts, or HR details beyond audit needs in the event when immutable IDs and source references suffice.

### 9.2. Command sent and received at a target

~~~json
{
  "eventId": "evt-scim-attempt-002",
  "eventType": "DEPROVISION_COMMAND_RESULT",
  "schemaVersion": "1.0",
  "workflowId": "deprov-wf-2841",
  "operationId": "op-finance-disable-01",
  "attemptId": "op-finance-disable-01-attempt-1",
  "correlationId": "jml-employee-1042-2841",
  "causationId": "evt-leaver-20261123-001",
  "target": {
    "systemId": "finance-saas",
    "tenantId": "tenant-a",
    "targetAccountId": "saas-user-987"
  },
  "executor": "scim-provisioning-connector",
  "operation": "DISABLE_USER",
  "desiredState": "DISABLED",
  "dispatchedAt": "2026-11-23T10:00:04Z",
  "respondedAt": "2026-11-23T10:00:05Z",
  "transport": {
    "protocol": "HTTPS",
    "httpStatus": 204
  },
  "resultClass": "ACKNOWLEDGED",
  "verificationStatus": "PENDING",
  "retryable": false,
  "policyVersion": "jml-deprovision-v7"
}
~~~

HTTP 204 in the example represents a protocol response. It **does not by itself prove all sessions, local roles, or API keys have been blocked**.

### 9.3. Readback and verification event

~~~json
{
  "eventId": "evt-finance-readback-003",
  "eventType": "DEPROVISION_VERIFICATION",
  "schemaVersion": "1.0",
  "workflowId": "deprov-wf-2841",
  "operationId": "op-finance-disable-01",
  "correlationId": "jml-employee-1042-2841",
  "target": {
    "systemId": "finance-saas",
    "tenantId": "tenant-a",
    "targetAccountId": "saas-user-987"
  },
  "observedState": {
    "accountActive": false,
    "managedGroupGrantsPresent": false,
    "localSessionsStillActive": "UNKNOWN"
  },
  "verification": {
    "method": "TARGET_READBACK",
    "observedAt": "2026-11-23T10:00:08Z",
    "evidenceRef": "evidence/finance-check-003",
    "scope": ["account", "managed-groups"],
    "outcome": "PARTIAL"
  },
  "nextAction": "CHECK_SESSION_TERMINATION",
  "owner": "finance-saas-owner"
}
~~~

Readback proves **the account and managed groups reached the desired state** within the observed scope; sessions remain `UNKNOWN`. Neither the target nor the workflow may transition to `VERIFIED_CLOSED` yet.

### 9.4. Final closure event

Emit the closure event only when all **in-scope access paths** are verified or handled under valid exceptions with trace:

~~~json
{
  "eventId": "evt-deprov-final-010",
  "eventType": "DEPROVISION_WORKFLOW_CLOSED",
  "workflowId": "deprov-wf-2841",
  "correlationId": "jml-employee-1042-2841",
  "status": "VERIFIED_CLOSED",
  "verifiedTargets": 3,
  "requiredTargets": 3,
  "verificationSummaryRef": "evidence/deprov-wf-2841-summary",
  "closedAt": "2026-11-23T10:04:30Z",
  "policyVersion": "jml-deprovision-v7"
}
~~~

If any target remains `UNKNOWN` or `PARTIAL`, the final event **must not** carry status `VERIFIED_CLOSED` under the criteria above.

## 10. Deprovisioning logs in SCIM provisioning

SCIM is commonly used to manage User/Group resources and group memberships. It is a useful tool in JML, but does not define a single standard operation terminating every access path across every SaaS.

| Case | Possible operation | Required evidence |
|---|---|---|
| Leaver in SaaS | Update `User.active` to false if provider supports it | Account state and session behavior |
| Mover loses role | Remove corresponding membership/role | Group readback and role mapping |
| Contractor expires | Disable target account and grants per policy | Target account, token/local grants |
| Stop access only on one project | Remove group/direct grant for that scope | Project-level effective access |
| Account no longer exists | GET/search/resource lookup | Correct target account ID and no remaining access paths |

### 10.1. SCIM `User.active=false` is an account state, not "delete everything"

If SaaS supports `active=false`, the request can disable the target User. However, **browser sessions, bearer tokens, or direct grants outside SCIM** may behave independently. Check the provider contract before marking complete.

### 10.2. Group membership removal

A User removed from the Finance group may retain rights via nested groups, direct roles, object ACLs, or other groups. Logs must record `grantSource`, `entitlementId`, and `resourceScope`, then verify effective permissions after the change.

### 10.3. SCIM PATCH/DELETE success differs from verification

- HTTP 200/204 indicates the request was processed at the API layer.
- HTTP 202 (if used by the endpoint) may reflect asynchronous processing.
- HTTP 404 may mean the object does not exist, or may stem from wrong tenant/ID mapping or wrong endpoint.
- HTTP 409/412 may relate to conflict/version per contract.
- HTTP 429/5xx typically require retry/backoff if policy permits.

**Do not blindly treat every 404 as success**: confirm the exact target account and actual state; otherwise an account may remain active under a different ID.

### 10.4. SCIM does not replace all SSO/API token revocation

SCIM User/Group updates do not by default terminate IdP sessions, RP sessions, access tokens, refresh tokens, or credentials created via other APIs. Deprovisioning logs need dedicated events when policy requires revoking them.

### 10.5. The SCIM connector is a privileged principal

Logs must also track **who uses the SCIM connector's credentials** to disable others. An attacker compromising the connector could cause mass-disables or misassign groups. Record executor service identity, approval/source event, target IDs, and alert on anomalous operations.

## 11. Coordinating IdP, SSO, OAuth/OIDC, and application sessions

A user may sign in via IdP and maintain sessions at individual RPs/SaaS apps. Deprovision logs should not conflate these mechanisms.

### 11.1. IdP disable and application sessions

Disabling an identity at the IdP usually blocks certain future login/token issuance operations, but does not automatically make every target application reject already-issued sessions. Logs should reflect:

~~~text
IdP identity disabled: VERIFIED
New SSO login denied: VERIFIED
RP session terminated: PENDING
SaaS local session invalidated: UNKNOWN
API access via old token: CHECK_REQUIRED
~~~

Do not emit overall `VERIFIED_CLOSED` when policy requires terminating RP sessions and those steps remain unverified.

### 11.2. OAuth access tokens differ from refresh tokens

- **Access token:** bearer token for calling a resource server; has its own expiry/profile.
- **Refresh token:** can request new access tokens while still valid per the authorization server.
- **ID token:** in OIDC, typically confirms login to the client/RP, not an arbitrary ticket for APIs.

Revoking a refresh token can block **new issuance**, but already-issued self-contained access tokens may remain valid until `exp` if the resource server lacks online status checks, a denylist, or an appropriate revocation mechanism.

### 11.3. Sessions/Tokens require separate events

Example event types:

~~~text
IDP_ACCOUNT_DISABLED
SSO_SESSION_TERMINATION_REQUESTED
SSO_SESSION_TERMINATED
RP_SESSION_REVOKE_REQUESTED
RP_SESSION_REVOKE_VERIFIED
REFRESH_TOKEN_REVOKED
ACCESS_TOKEN_RESIDUAL_WINDOW_IDENTIFIED
RESOURCE_AUTHORIZATION_DENIED_AFTER_REVOKE
~~~

Do not assume every vendor supports immediate revocation of all tokens. If it cannot be proven that access tokens are blocked, record the **risk/exception and deadline** rather than a false `VERIFIED` marker.

### 11.4. SSO session expiry does not replace entitlement expiry

A user has a valid session, yet `finance.export` was revoked due to Mover. The resource server must still enforce RBAC/ABAC and relevant policies. Logging should record the revoked entitlement and actual authorization outcomes when needed.

## 12. Joiner, Mover, and Leaver in deprovisioning logs

Deprovisioning is not only for departing employees. It can be triggered by any event rendering existing access inappropriate.

### 12.1. Joiner: rolling back erroneous provisioning

A new employee had a SaaS account provisioned, but the request was canceled before their start date. If policy requires rollback, logs must specify **which accounts/grants were created**, the rollback reason, revocation operations, and readback. Do not label a rollback as a Leaver for someone who was never active if workflows need the business distinction.

### 12.2. Mover: removing old-role permissions

For example, an employee moves from Finance to Operations:

~~~text
Before:
    finance.report.export: ACTIVE
    finance.invoice.approve: ACTIVE

After:
    finance.report.export: REVOKED
    finance.invoice.approve: REVOKED
    operations.dashboard.view: ACTIVE
~~~

Logs must record **Finance revocation** and Operations grant as distinct operations; do not delete the global account if the user retains valid duties.

### 12.3. Leaver: handling all access paths

Leaver `effectiveAt` may require:

1. Disabling/blocking new logins at the IdP.
2. Revoking sessions and tokens as appropriate.
3. Disabling target accounts or removing direct entitlements.
4. Handling PAM/JIT roles and access activations.
5. Removing share links, delegated rights, local user accounts, and API keys if in scope.
6. Handing over ownership of retained resources.
7. Reading back each target; detecting residual access.
8. Reporting timelines, residual lag, and verified/partial status.

Deprovisioning logs must preserve trails of **both successful and failed steps**.

### 12.4. Contract end and guest/partner

Guests may lack a full HRIS record. Authoritative sources may be sponsors, contract/project systems, or identity governance workflows. Logs need reason, owner, cutoff, app-specific target list, and evidence.

### 12.5. Late source events

If HRIS emits a Leaver event with `effectiveAt` 17:00 but IAM receives it at 17:08, record both `effectiveAt` and `receivedAt`. Source/queue delay is part of residual exposure; do not shift the cutoff to 17:08 to make reports look better.

## 13. Service identities, integration accounts, and non-human deprovisioning

Workload lifecycles differ from employee lifecycles.

| Change | Human identity | Service/integration identity |
|---|---|---|
| Owner changes team | Remove old user's rights | Reassign owner/reviewer, verify grants |
| Owner Leaver | Disable login, revoke personal entitlements | Do not unconditionally delete a service serving business needs |
| Workload retired | Not necessarily HRIS-related | Revoke trust, roles, credentials, and token issuance |
| Connector decommissioned | Do not arbitrarily delete target users | Revoke dedicated API grants/secrets/consent |
| Credential rotated | Human may lose vault admin access | Principal's grants do not automatically disappear |

### 13.1. Service identity events

~~~text
SERVICE_IDENTITY_RETIRE_REQUESTED
WORKLOAD_TRUST_BINDING_REMOVED
ROLE_ASSIGNMENT_REMOVED
CLIENT_SECRET_REVOKED
CERTIFICATE_REVOKED
TOKEN_ISSUANCE_DISABLED
TARGET_PERMISSION_VERIFIED_ABSENT
SERVICE_IDENTITY_RETIRED
~~~

Log each type because rotating a secret is not the same as revoking a role; blocking new issuance does not prove all old access tokens have expired.

### 13.2. Owner Leaver is not automatically service Leaver

When an engineer leaves, a production backup job may still need to run. Logs must reflect **owner handover**, revocation of the leaver's vault/IAM privileges, checks on previously exported secrets, and adjustments to workload trust/grants if risk warrants.

### 13.3. Non-human permissions not visible in SCIM

Service principals, managed identities, cloud role bindings, certificates, and workload federation are typically managed through dedicated APIs; do not assume SCIM covers them. Inventory and deprovision logs must have corresponding target adapters.

### 13.4. Shared integration accounts

A technical user serves three connectors; when one connector retires, deleting the entire account could break the other two integrations. Logs need business dependencies, per-integration scopes, and **scoped permission revocation**, or a principal separation project.

## 14. Retries, idempotency, and out-of-order event handling

Distributed systems do not guarantee every message is processed exactly once or in strict order. Deprovisioning loggers must tolerate retries, duplicates, and delayed responses **without erasing causes or wrongly re-granting permissions**.

### 14.1. Operation ID vs. attempt ID

A `REMOVE_ROLE` operation may retry three times:

~~~text
operationId = revoke-finance-role-42
attemptId  = revoke-finance-role-42-attempt-1   -> TIMEOUT
attemptId  = revoke-finance-role-42-attempt-2   -> HTTP 204
attemptId  = revoke-finance-role-42-attempt-3   -> DUPLICATE_SKIPPED

Verified target observation: ROLE_ABSENT
~~~

Metrics must count **one operation** and multiple attempts; do not count three requests as three revoked entitlements.

### 14.2. Idempotency

Retrying removal of an already-absent grant should achieve the same desired state without severe business errors. However, logs must still retain attempts and verification methods. Never use idempotency as an excuse to convert ambiguous responses into success.

### 14.3. Preventing an old Mover from arriving after Leaver

~~~mermaid
sequenceDiagram
    participant HR as HRIS
    participant IAM as IAM Processor
    participant T as Target SaaS
    HR->>IAM: Mover version=108
    HR->>IAM: Leaver version=109
    IAM->>T: Revoke access per Leaver
    T-->>IAM: ACK
    IAM->>T: Readback + Verify
    Note over IAM: Retried Mover v108 arrives late
    IAM->>IAM: Compare sourceVersion and desired state
    IAM-->>IAM: SKIP_STALE_EVENT; do not re-grant
~~~

Logs must record that the stale event was skipped along with its version and correlation, rather than silently discarding it and hindering forensics.

### 14.4. Races between grant and revoke

A Joiner/Group sync job may be adding a group concurrently with a Leaver revoke. Desired state versions, optimistic concurrency, or proper fencing are needed. Deprovision logs should record conflict/reconciliation outcomes and alert if removed permissions reappear at the target.

### 14.5. Timeout is UNKNOWN state, not guaranteed failure

A connector sends PATCH and hits a network timeout, yet the target may have applied it. Do not immediately conclude `FAILED` or resend in a way that causes uncontrolled side effects. Check status/readback before retrying and use idempotent operations when supported by the provider.

### 14.6. Dead-letter queue

Events unprocessable after the retry policy may enter a DLQ; logs need `workflowId`, `operationId`, normalized error, `retryCount`, `nextAction`, owner, and escalation. **DLQ is not a completed state.**

## 15. Partial failure and risk-based containment

A workflow has 8 targets; 7 targets are verified, 1 target still permits API calls. Mark the overall workflow `PARTIAL`, naming the target, entitlement, and risk tier.

### 15.1. Do not use averages to declare closure

~~~text
Required targets: 8
Verified targets: 7
Pending critical target: cloud-admin
Target completion: 87.5%
Workflow closure: PARTIAL
~~~

87.5% progress does not mean 87.5% of risk is eliminated: a remaining admin permission may matter far more than the revoked viewer permissions.

### 15.2. Risk-based containment

If a target is temporarily failing, approved measures may include blocking the account at an upstream gateway, revoking sessions at another layer, restricting network paths, or enabling deny policies. Never claim that as target revocation without readback; explicitly log **compensating control**, owner, start/end, and verified effectiveness.

### 15.3. Evidence for exceptions

Exception records should include:

- Specific identity/grant/target.
- Reason for retention, risk level, and business impact.
- Authoritative approver.
- Scope and duration limits.
- Temporary risk-mitigation measures.
- Fix deadline and next review date.
- Evidence of which dangerous paths were blocked.

### 15.4. Reopening workflows

If after `VERIFIED_CLOSED`, reconciliation detects a new residual role or a recreated old grant, do not delete closure history. Emit a `REOPENED/DRIFT_DETECTED` event linked to the original workflow and trigger appropriate remediation.

## 16. Verifying access removal with target evidence

**Readback** checks actual state from the authority/target. Depending on the system, this may include account status, role bindings, group memberships, token/session state, and controlled resource authorization checks.

### 16.1. Verification by access path

| Access path | Typically useful evidence |
|---|---|
| IdP login | Identity disabled, new login blocked |
| SaaS local account | Target account disabled/deleted per semantics |
| SCIM group role | Group membership absent, role mapping accurate |
| Direct cloud role | IAM policy/binding readback absent |
| DB direct grant | Database role/GRANT removed |
| OAuth refresh token | Revocation/status at AS if supported |
| OAuth access token | Resource-side expiry/revoke/deny per profile |
| Browser/RP session | Session store invalidated or API denial |
| PAM/JIT activation | Activation/session ended |
| Service credential | Key/cert/trust binding revoked, issuance disabled |
| Share link/delegation | Share/delegation removed or expired |
| Derived grants | Secondary principals/keys/roles reviewed in scope |

### 16.2. Negative tests are evidence, not unauthorized probing

In authorized environments, tests can verify that a revoked test principal can no longer perform an action on a test resource. Never use real employee accounts or production API keys to "check if access still works" outside approved testing scope.

### 16.3. A single HTTP 403 does not prove the entire system

A 403 on endpoint A does not guarantee endpoint B, local login, share links, or refresh tokens are blocked. Verification must define scope, access paths, test methods, and coverage commensurate with risk.

### 16.4. Access remaining via another legitimate grant

If a user still holds `report.read` via valid baseline group B after revoking temporary grant A, read actions may continue to be permitted. Know whether **the revocation target is grant A or all read capability**. Do not report `FAIL` solely because another valid right remains; equally, do not report `SUCCESS` if the goal was blocking all access and another path remains.

### 16.5. Missing evidence is UNKNOWN

A readback API returning 5xx, timing out, or returning an incomplete list does not prove the grant does not exist. Record `UNKNOWN/PENDING_VERIFICATION` and a retry/escalation plan, avoiding turning "not seen" into "does not exist."

## 17. Integrity, tamper resistance, and chain of custody

Deprovisioning logs can serve as audit/investigative evidence. If an admin or connector can both revoke rights and delete its own logs without a trace, the evidence is weak.

### 17.1. Append-only and immutable audit trail

Design **append-only** write flows for critical events. When an operation fails and later succeeds, append a new event; never overwrite the historical error line to say success.

Options include:

- Audit stores with write-once/immutable retention where supported by the platform.
- Separation of write, read, retention-modification, and deletion permissions.
- Properly designed tamper-evident hashing/signing or hash chains.
- Replication to a log store independent of the IAM/connector systems.
- Backups and restore testing to prevent evidence loss.
- Alerts when the log pipeline stops or audit configuration changes.
- Clock synchronization, sequencing, log provenance, and source traceability.

### 17.2. Tamper-evident vs. tamper-proof

Hashes, digital signatures, or object locks can **help detect modification** and increase assurance, but do not automatically protect against all actions by privileged administrators or compromised signing keys. Trust separation, key custody, retention locks, external verification, and access controls determine effectiveness.

### 17.3. Event corrections do not delete original events

If `targetAccountId` in an event was mapped incorrectly, emit a `CORRECTION` event with before/after references and approver; never silently overwrite history. Preserve evidence of detecting the error and the corresponding remediation.

### 17.4. Chain of custody for incidents

When incident response collects logs, record the source, tool, collection time, checksum/signature when applicable, handler, and every transfer. Never post raw access tokens or unnecessary PII into public tickets.

### 17.5. Idempotent writers must not erase attempt history

An operation retried three times should have one `operationId` and **three attempt records**; deduplication may prevent writing duplicate identical `eventId` entries, but must not make distinct attempts vanish.

## 18. Log access control, data security, and retention

Identity logs can reveal who left the company, who holds production privileges, and which sensitive systems still have revocation gaps. Therefore, the **log pipeline itself** must be protected under least privilege.

### 18.1. Data minimization

Avoid recording full names, ID numbers, personal emails, tokens, or HR details when immutable `subjectId` and source references suffice for controlled investigation.

If contacting a real person is needed for compliance handling, keep the mapping in a more tightly restricted store rather than replicating PII across all collectors.

### 18.2. Encryption and access control

- Encrypt in transit and at rest per organizational requirements.
- RBAC/ABAC: reviewers view only objects within their approved scope.
- Tenant isolation: prevent tenant A dashboards from exposing tenant B identities.
- Separate connector operational privileges from log deletion/retention-change privileges.
- Audit log access, searches/exports, and configuration changes.
- Restrict bulk exports of identity data.
- Protect evidence references against path traversal or IDOR.

### 18.3. Appropriate retention, without inventing a universal period

Log retention durations depend on applicable laws/regulations, internal policies, risk levels, evidence types, and legal holds. There is no single retention figure applicable to all IAM systems.

When deleting per policy, handle metadata, replicas, backups, and external SIEM appropriately; do not retain PII indefinitely solely for "audit."

### 18.4. Searchability and least privilege

An auditor may need to read evidence and decisions without seeing raw secrets. An on-call engineer may need to see operation errors without seeing full sensitive HRIS reasons. Design views/log projections by audience.

### 18.5. Masking without losing correlation

Use immutable surrogate IDs, correlation IDs, and references so event chains remain joinable after stripping PII. If hashing person identifiers, evaluate re-identification/dictionary attack risks and manage keys/salts.

## 19. Log pipeline: normalization and data loss detection

A deprovision event may traverse HRIS, message bus, IAM, connectors, and SIEM. Individual logs often differ in format/time/semantics; the ingestion layer needs a **canonical event model** and validation.

### 19.1. Event envelope

Common attributes should include:

~~~text
eventId
eventType
schemaVersion
eventTime / ingestedAt
producerId / producerType
trustDomain / tenant
workflowId / correlationId / causationId
subjectId / targetSystemId
operationId / attemptId
status / reason
policyVersion
integrityMetadata
~~~

Fields are meaningful only if producers are authenticated and validation rules exist, not merely because JSON contains the keys.

### 19.2. Producer authentication

A forged webhook from the Internet must not generate a "trusted" Leaver log causing IAM to arbitrarily revoke accounts. Message producers must be authenticated, requests must have anti-replay/idempotency controls, and policy determines which source events are authoritative.

### 19.3. Schema validation

When an event lacks `subjectId` or `targetSystemId`, do not auto-complete the workflow. Route to quarantine/dead-letter with a reason, alert the owner, and verify mapping before proceeding.

### 19.4. Missing event detection

If IAM has a `DISPATCHED` command without an ACK or `VERIFICATION` after an SLA window, trigger an alert. If HRIS has 10 Leaver events but IAM receives only 9, perform **source-to-sink reconciliation**; do not trust "no logs" as meaning no HR changes occurred.

### 19.5. Duplicate/out-of-order ingestion

SIEM may receive ACK before PLAN due to network latency. Correlate using `workflowId`, `eventId`, and `sourceVersion` to reconstruct causality; never use ingestion order to conclude the ACK occurred before the command.

### 19.6. Incomplete target logs

Some SaaS platforms do not emit session-level logs or do not support native revocation. Explicitly record **evidence capability and gaps**, switch to appropriate compensating controls/verification, and never invent events from non-existent data.

## 20. KPIs, SLI/SLO, and latency definitions

Progress can be measured in multiple ways, but **numerator, denominator, timestamps, and scope** must be specified clearly.

| Metric | Suggested definition | Do not confuse with |
|---|---|---|
| Event processing coverage | Source events received/validated by IAM ÷ in-scope events | Access already revoked |
| Plan completeness | Required access paths identified | Target already applied |
| Command dispatch rate | Operations sent ÷ planned operations | ACK rate |
| Acknowledgement rate | Operations ACKed ÷ operations sent | Verified rate |
| Verified target rate | Verified target plans ÷ required target plans | Overall workflow closure |
| Verified workflow rate | Workflows completing all paths ÷ due workflows | Risk-tier breakdown |
| Retry/backlog count | Open attempts and operations | Counting each retry as a grant |
| Partial/unknown rate | Workflows still missing evidence | Success |
| Time-to-ack | `respondedAt − dispatchedAt` | Measuring revoke enforcement |
| Time-to-verified | `verifiedAt − effectiveAt` | Upper bound on verification time, not always exact enforce |
| Residual access observed | Access permitted against policy after `effectiveAt` | Requires target access evidence |
| High-risk pending age | Age of open privileged rights | A single admin right can be critical |

### 20.1. Formula for verification rate

~~~text
Verified Workflow Rate (%) =
    count(workflows reaching VERIFIED_CLOSED in cohort)
    / count(workflows requiring deprovision in cohort)
    * 100
~~~

Define the cohort (occurrence date or `effectiveAt`), reporting cutoff, approved exclusions, and N/A when the denominator is 0.

### 20.2. Time-to-verified does not equal exact enforced latency

If a target blocked access at 17:03 and IAM readback verified it at 17:05, **time-to-verified** from 17:00 is 5 minutes. Do not assert residual access lasted exactly 5 minutes. Only with resource-side evidence of the block timestamp can **time-to-enforced** be measured more closely.

### 20.3. Breaking down latency components

~~~text
Source lag          = receivedAt - effectiveAt
Planning lag        = plannedAt - receivedAt
Dispatch lag        = dispatchedAt - plannedAt
Target ACK lag      = respondedAt - dispatchedAt
Verification lag    = verifiedAt - respondedAt
Total verified lag  = verifiedAt - effectiveAt
~~~

Note future `effectiveAt` cases: pre-cutoff lag may be negative; in those cases, metrics must explicitly define planned/scheduled processing rather than flagging SLA violations.

### 20.4. SLOs by risk tier

Revocation targets for `cloud-admin` may be stricter than for `viewer`. Do not impose one fixed number on every organization; policy owners must define SLOs, risk tiers, exception paths, escalations, and pass/fail criteria.

### 20.5. Do not let high percentages mask critical failures

~~~text
99 viewer rights revoked and verified
1 organization-admin right still ACTIVE
Workflow target progress: 99%
Security objective: INCOMPLETE
~~~

Track counts of open critical/high privileges, owners, overdue hours, and containment measures in addition to percentages.

### 20.6. Metrics should be segmented by JML trigger

Joiner rollbacks, Mover role cleanups, Leaver full deprovisioning, access request expirations, and incident revocations have different scopes/SLOs. Segment them so success in simple tasks does not mask difficulties in Leavers.

## 21. SQL for analyzing deprovisioning logs

Illustrative examples use PostgreSQL with two logical tables:

- **deprov_workflows:** one summary row per workflow per desired state verified from the event log.
- **deprov_targets:** one row per required target plan, holding verified/partial status and timestamps.

These tables are a **read model/materialized projection** from audit events, not a replacement for the original immutable log.

### 21.1. Verified workflow rate by reason

~~~sql
SELECT
    reason_code,
    COUNT(*) AS total_workflows,
    COUNT(*) FILTER (
        WHERE status = 'VERIFIED_CLOSED'
    ) AS verified_workflows,
    COUNT(*) FILTER (
        WHERE status IN ('PARTIAL', 'FAILED', 'ESCALATED')
    ) AS unresolved_workflows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE status = 'VERIFIED_CLOSED'
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS verified_pct
FROM deprov_workflows
WHERE effective_at >= :windowStart
  AND effective_at < :windowEnd
  AND tenant_id = :authorizedTenantId
GROUP BY reason_code;
~~~

The query is accurate only if the read model applies policy exclusions and verified statuses consistently. The tenant field comes from server-side authorization, never trusting an unverified query parameter.

### 21.2. Finding unverified targets

~~~sql
SELECT
    workflow_id,
    target_system_id,
    target_account_id,
    operation_type,
    status,
    effective_at,
    last_attempt_at,
    next_retry_at,
    escalation_owner
FROM deprov_targets
WHERE status NOT IN ('VERIFIED_REVOKED', 'VERIFIED_CLOSED')
  AND effective_at <= :trustedNow
  AND tenant_id = :authorizedTenantId
ORDER BY risk_rank DESC, effective_at ASC;
~~~

In real systems, terminal status lists depend on expected states. A target verified to retain valid baseline permissions may have a disposition other than `VERIFIED_REVOKED`; standardize policies to avoid false alerts.

### 21.3. Calculating time-to-verified

~~~sql
SELECT
    risk_tier,
    COUNT(*) AS verified_count,
    AVG(
        EXTRACT(EPOCH FROM (verified_at - effective_at))
    ) AS avg_seconds_to_verified,
    MAX(
        EXTRACT(EPOCH FROM (verified_at - effective_at))
    ) AS max_seconds_to_verified
FROM deprov_workflows
WHERE status = 'VERIFIED_CLOSED'
  AND verified_at IS NOT NULL
  AND effective_at <= verified_at
  AND tenant_id = :authorizedTenantId
GROUP BY risk_tier;
~~~

This metric measures **time to verified evidence**, not the exact timestamp the target enforced revocation. Unverified workflows must be reported alongside the backlog to avoid survivorship bias.

### 21.4. Detecting improperly closed workflows

~~~sql
SELECT workflow_id, closed_at, verified_targets, required_targets
FROM deprov_workflows
WHERE status = 'VERIFIED_CLOSED'
  AND verified_targets < required_targets;
~~~

This is only a simplified invariant. Also verify **every required access path** has valid evidence, not just matching target counts.

### 21.5. Avoiding double counting due to retries

Never JOIN one workflow directly to multiple attempts and `COUNT(*)` to infer workflow counts. Select unique `workflowId`/`operationId` or aggregate per operation first; attempts are a separate metric.

## 22. Java and pseudocode: logging does not equal enforcement

### 22.1. Java: normalized event data

~~~java
import java.time.Instant;

record DeprovisionAuditEvent(
        String eventId,
        String workflowId,
        String operationId,
        String subjectId,
        String targetSystemId,
        String eventType,
        String outcome,
        Instant occurredAt,
        String correlationId,
        String policyVersion
) {
    DeprovisionAuditEvent {
        if (eventId == null || workflowId == null
                || subjectId == null || eventType == null
                || occurredAt == null) {
            throw new IllegalArgumentException("Missing audit fields");
        }
    }
}
~~~

The record defines only a minimal structure; production requires full schema validation, unique event IDs, tenant/risk metadata, and a secure logging sink free of raw credentials.

### 22.2. Pseudocode: handling commands and verification

~~~text
function deprovisionTarget(plan):
    assert plan.sourceEventTrusted
    assert plan.lifecycleVersion >= currentAcceptedVersion
    assert plan.authorizationValid

    operation = getOrCreateIdempotentOperation(
        plan.workflowId, plan.targetId, plan.desiredState
    )
    audit.append(PLANNED, operation)

    try:
        result = targetAdapter.apply(operation)
        audit.append(COMMAND_RESULT, safeSummary(result))

    catch Timeout:
        audit.append(OUTCOME_UNKNOWN, retryContext(operation))
        scheduleReadbackBeforeRetry(operation)
        return PENDING_VERIFICATION

    observation = targetAdapter.readActualState(operation)
    audit.append(VERIFICATION_OBSERVED, safeSummary(observation))

    if observation.isUnavailable:
        assignOwnerAndRetry(operation)
        return PARTIAL

    if not evidencePolicy.satisfied(plan, observation):
        escalateOrRetryWithContainment(operation)
        return PARTIAL

    markTargetVerified(operation, observation.evidenceRef)
    audit.append(TARGET_VERIFIED, referenceOnly(observation))
    return VERIFIED_REVOKED
~~~

This is guiding pseudocode and does not guarantee atomicity between the target API and the audit sink. Real systems need outbox/inbox or equivalent reliability patterns to avoid changing rights without logging or logging success when the target has not applied the change.

### 22.3. Transactional outbox and log loss

In distributed systems, one cannot simply commit an IAM database update and a SaaS API call in one ordinary transaction. Instead:

1. Write the desired-state operation and audit/outbox record in the same transaction in IAM.
2. Workers read the outbox and send commands with idempotency/correlation.
3. Record attempt results under separate event IDs.
4. Reconcile actual target state regardless of success/timeout responses.
5. Close the target and workflow only when the evidence policy is satisfied.
6. If the event pipeline fails, retain outbox entries for retry and alert.

### 22.4. Do not log raw request bodies

If a SCIM PATCH contains HR attributes, do not send the raw payload into the audit stream unnecessarily. Store operation type, auditable field names, target references, and a digest/secure evidence reference if policy permits. Credentials in HTTP Authorization headers must never be logged.

### 22.5. State transitions must be versioned

If worker A writes `PARTIAL` while worker B writes `VERIFIED_CLOSED` based on stale data, optimistic versioning/compare-and-swap or transactions are needed to prevent erroneous closure. All events remain stored, while the read model reflects only valid transitions.

## 23. SIEM detection and actionable alerts

Useful rules:

| Rule | Illustrative condition | Action |
|---|---|---|
| **Leaver past cutoff** | `effectiveAt` passed, workflow not verified | Escalate to owner per risk/SLO |
| **Critical entitlement remaining** | Cloud/PAM admin still active past cutoff | Urgent containment per policy |
| **Repeated connector failures** | Retries exceed threshold, same target | Incident/connector health |
| **No verification evidence** | ACK without readback within SLA | Trigger readback/alert |
| **Post-deprovision access** | Resource log shows PERMIT after `effectiveAt` | Investigate residual access |
| **Stale grant reappeared** | Reconciliation sees revoked role returned | Reopen + check event ordering |
| **Mass disable anomaly** | Connector disables unusually many principals | Check compromise/change plan |
| **Untrusted event producer** | Leaver event has invalid signature/issuer | Quarantine and alert |
| **Audit gap** | Source events > IAM workflows | Pipeline/source reconciliation |
| **Logging config changed** | Retention/ingest disabled without approval | Security alert |
| **Service token after retirement** | Token issuance past trust revoke deadline | Audit remaining trusts/credentials |
| **Cross-tenant operation** | Target tenant does not match plan | Block operation and investigate |

### 23.1. Alerts must have context

A useful alert includes workflow ID, target, subject reference, risk tier, cutoff, current state, error class, owner, link to evidence, and next action. Never embed session IDs or full HR data.

### 23.2. False positives and other legitimate access

If a user still holds read via a permitted baseline role after a Mover, a resource `PERMIT` may not be a residual grant. Rules must specify the **action/resource/grant path** slated for removal; avoid baseless alerts or missing indirect access paths.

### 23.3. Circuit breakers and containment

Widespread connector errors may require pausing dangerous operations, yet critical Leaver queues must never go unhandled. Alert routing, fallback runbooks, and owners should be prepared beforehand.

### 23.4. Health of the log pipeline itself

If collectors stop receiving events, an empty dashboard may look like "zero deprovision failures." Heartbeats, queue lag, dropped event counts, source-to-sink reconciliation, and pipeline outage alerts are required.

## 24. Case study: Leaver, three targets, and a live session

### 24.1. Context

Employee An leaves the organization at **17:00 on 23/11/2026, Vietnam time (UTC+07:00)**. HRIS is the authoritative source; IAM runs workflows for:

- **IdP:** block new sign-ins and handle IdP sessions per policy.
- **Finance SaaS:** disable account, remove groups, handle local sessions and tokens if supported.
- **Source control:** remove organization membership and direct repository grants.

This is a synthetic case study. No real names, accounts, or events are used.

### 24.2. Timeline and status

| Time (UTC+07:00) | System | Event | Proves all access ended? |
|---|---|---|---|
| 17:00:00 | HRIS | Leaver `effectiveAt` | Not yet |
| 17:00:01 | IAM | Source event validated, 3 targets planned | Not yet |
| 17:00:02 | IdP connector | DISABLE dispatched | Not yet |
| 17:00:03 | IdP | ACK, new login disabled | Not yet |
| 17:00:05 | Finance connector | SCIM PATCH `active=false`, HTTP 204 | Not yet |
| 17:00:08 | Finance SaaS | Account inactive; session status UNKNOWN | Not yet |
| 17:00:12 | Source control | Membership removal ACK | Not yet |
| 17:01:00 | IAM | IdP/SSO evidence verified within scope | Not yet |
| 17:02:00 | Finance API audit | Old session still able to export | **No; residual access** |
| 17:03:00 | Source control | Role membership absent and verified | Not yet |
| 17:04:00 | Finance | Session terminated, export denied | Not sufficient alone if other paths exist |
| 17:05:00 | IAM | Target reconciliation covers scope, workflow closed | **Sufficient within defined scope** |

### 24.3. What to log when an export is detected past cutoff?

Emit relevant events:

~~~text
DEPROVISION_COMMAND_RESULT (Finance: ACKNOWLEDGED)
DEPROVISION_VERIFICATION (Finance account: DISABLED)
RESIDUAL_ACCESS_OBSERVED (Finance export: PERMIT at 17:02)
SESSION_REVOKE_REQUESTED
SESSION_REVOKE_VERIFIED
TARGET_VERIFICATION_COMPLETED
DEPROVISION_WORKFLOW_CLOSED
~~~

`RESIDUAL_ACCESS_OBSERVED` must include resource/action, policy, protected session/grant reference, time, owner, and `evidenceRef`. It matters more than a portal merely displaying `finance-account=DISABLED`.

### 24.4. Metrics that can be concluded

- **Time-to-ACK Finance:** from 17:00:05 dispatch to the corresponding response; not access-blocking time.
- **Time-to-verified workflow:** 5 minutes from Leaver `effectiveAt` to 17:05:00.
- **Observed residual access:** one export command permitted at 17:02:00, past cutoff.
- **Exact enforcement time:** unknown if only `PERMIT` at 17:02 and `DENY` at 17:04 are seen. Can describe **enforcement occurred within the observation interval**, without assuming an exact point.
- **Audit gap:** if Finance API lacked request logs, it would be difficult to affirm whether residual access occurred.

### 24.5. If the account holds another direct role

Even after local session revocation, the user might hold a direct API grant bypassing SCIM. The workflow must stay `PARTIAL` while that role is in scope for revocation. Logs must specify the separate access path and target evidence.

### 24.6. Lessons learned

**Connector ACKs do not replace proof that access is gone.** A good deprovisioning log preserves cause, execution times, residual access windows, errors, and final verification; never alter timelines to mask delays.

## 25. Deprovisioning log test matrix

| Scenario | Expected log/system outcome |
|---|---|
| Valid Leaver event from HRIS | `VALIDATED` with `sourceEventId`, `effectiveAt` |
| Event from unauthenticated producer | Quarantine/`REJECTED`, no automatic revocation |
| Missing `subjectId` | Validation failure, not treated as success |
| Email changed before Leaver | Mapping via immutable ID |
| Two tenants with same local account ID | Correct target tenant namespace |
| Mover loses one role | Logs exact entitlement, does not disable whole account |
| Joiner rolls back one grant | Separate reason and evidence |
| SCIM 204 after disable | ACK, not auto-`VERIFIED` |
| SCIM 202 async processing | `PENDING`, polling/readback |
| SCIM 404 due to wrong ID | Do not auto-mark verified |
| SCIM 404 because object is genuinely absent | Verify mapping/state before concluding |
| SCIM timeout after command | `UNKNOWN`, readback before retry |
| HTTP 429 from SaaS | Retry/backoff, keep status open |
| HTTP 5xx from target | `PARTIAL`/`RETRY_PENDING`, alert if overdue |
| Duplicate `sourceEventId` | Idempotent processing, audit duplicate |
| Retried same operation three times | One operation, three attempts |
| Old Mover version arrives after Leaver | `SKIP_STALE_EVENT`, no re-grant |
| Concurrent Joiner and Leaver | Latest desired state wins per policy |
| Temporary SIEM outage | Outbox/buffer retries, audit gap detected |
| Skewed target log timestamp | Mark clock skew/freshness |
| Target only verifies account inactive | Sessions/tokens remain `UNKNOWN` if unchecked |
| IdP disabled, RP session active | Workflow stays open per session scope |
| Refresh token revoked, access token valid | Log separate paths and residual window |
| Group removed but direct role remains | `PARTIAL` when total access must end |
| Revoke grant A, legitimate grant B remains | Do not mistakenly delete grant B |
| One critical target unverified | Whole workflow `PARTIAL` |
| Service owner leaves, workload still needed | Handover and revoke human grants, do not delete service |
| Service retired yet STS still issues tokens | Alert on remaining open trust/issuance |
| Target readback returns stale data | `PENDING`, check freshness |
| Target has no audit API | Record capability gap/compensating evidence |
| Log contains raw bearer token | Test fails and data exposure handled |
| Approver deletes audit logs themselves | Blocked or tamper alert triggered |
| Unapproved exclusion | Do not remove from denominator |
| Dashboard shows zero workflows because pipeline down | Health alert, do not report 100% |
| Report from historical snapshot | Do not use events after `as-of` |
| Target evidence confirms state then drifts | Reopen workflow and log drift |
| Deprovision verified, log correction needed | Append correction event, do not overwrite |
| Tenant A actor queries Tenant B logs | Authorization `DENY` |
| Target retries create duplicate operations | Same `operationId`, no double-counting |
| Deadline passes without owner action | Overdue/escalation per policy |
| Event lacks `schemaVersion` | Quarantine or explicit version fallback |
| Dispatched without ACK past SLA | Missing-ACK alert |
| ACK without verification | Missing-evidence alert |
| Action allowed after `effectiveAt` | `RESIDUAL_ACCESS_OBSERVED` + investigation |

### 25.1. Tests must not rely on dashboards alone

Reconcile the audit event log, operation store, target readback, and resource access outcome. A dashboard showing `VERIFIED_CLOSED` might only be rendering a faulty or stale read model.

### 25.2. Temporal boundary tests

Test access before `effectiveAt`, at `effectiveAt`, and afterward; separately log `eventCreatedAt`, `receivedAt`, `dispatchedAt`, and `observedAt`. Never "shift" the cutoff timestamp to when the job ran.

### 25.3. Fail-safe tests

When the evidence service, target API, or SIEM is unavailable, the system must not auto-conclude access is gone. Keep state unverified and trigger risk-based escalation.

### 25.4. Privacy and integrity tests

Use synthetic test principals/tenants, never real employee data or raw tokens. Verify historical log alteration is detected, out-of-scope access is blocked, and retention deletion is controlled.

## 26. Common misconceptions

**"IAM sent the command, so the account is revoked."** `DISPATCHED` is only a sent command.

**"SCIM returned 204 so all access is gone."** Does not prove local sessions, direct grants, or API keys are gone.

**"Logs say success means the user cannot access anything."** One must know whether success means ACK, observed account state, or effective-access verification.

**"Deleting the IdP account deletes all SaaS accounts."** SSO, SCIM, and local SaaS accounts have separate lifecycles.

**"Revoking the refresh token immediately blocks already-issued access tokens."** Not by default; depends on the token/resource server profile.

**"No more access logs means no access remains."** Telemetry may be missing, the pipeline failing, or jobs inactive.

**"I know the email so I don't need an identity ID."** Emails can change or be recycled; immutable IDs and target mappings are needed.

**"Every HTTP 404 on revocation is a success."** The `targetId` may be wrong or the account may live elsewhere.

**"Use log ingest time as Leaver effective time."** Ingest time is not business `effectiveAt`.

**"Three retries means three permissions were revoked."** That is three attempts for one operation.

**"One admin target remains, yet 99% completion still passes."** Critical workflow objectives are incomplete.

**"SSO session expired means database roles are gone."** Database grants can be independent.

**"Rotating a secret means the service identity is deprovisioned."** Principals, trusts, and roles require separate governance.

**"Owner leaves so delete all service accounts."** Distinguish human JML from workload lifecycles.

**"A single 403 request proves the entire system blocked access."** That is evidence only for one endpoint/scope.

**"UNKNOWN can count as success when SLA expires."** Lack of evidence is not evidence of success.

**"Updating a status in the database is complete auditing."** Event history, actor, time, operation, and evidence are needed.

**"Logs stored in a database cannot be altered."** Access control, tamper evidence, and retention controls are required.

**"Logging more PII and tokens makes investigation easier."** Creates severe data exposure risks; use references and minimal logging.

**"No need to check the log pipeline because SIEM always receives everything."** Pipelines also experience outages, lag, and dropped messages.

## 27. Self-assessment exercises

### Exercise A — SCIM PATCH success, session still active

The connector calls disable User and gets HTTP 204. Five minutes later, the user still uses a SaaS cookie to export data.

**Analysis:** Command ACK is not enforcement. Deprovision logs must include target account result, session state, residual access event, escalation, and post-remediation readback. Check provider-specific session/token behavior.

### Exercise B — Mover processed after Leaver

IAM removed access per Leaver version 110. A Mover event version 109 is retried and adds the user back into the Finance group.

**Analysis:** Missing version guard/desired-state check. Log the stale event, block re-grant, reconcile the group, and open an incident if residual access existed at the target.

### Exercise C — Workflow with one high-risk target remaining

An employee has 9 targets; 8 are verified, while an `organization-admin` cloud role is unrevoked due to a target outage.

**Analysis:** Do not close the entire workflow. Log `PARTIAL`, critical target owner, cutoff, containment, next retry, and high-risk escalation.

### Exercise D — Service account owner engineer leaves

An engineer managing a backup workload leaves the company, yet the job is still needed for business operations.

**Analysis:** Log revocation of personal rights, owner handover, and secret export/trust assessment. Do not reflexively delete a valid workload; route the service principal to a separate review.

### Exercise E — Log edited to Success after retry

The first revoke timed out. The next attempt was verified; the system deleted the old timeout row and kept only success.

**Analysis:** Audit history is lost. Keep the initial and subsequent attempts along with readback evidence, appending correction events when needed; dashboards can aggregate the latest state.

### Exercise F — SIEM missing an event

HRIS emits 20 Leaver events; IAM creates only 19 workflows due to a dropped message. SIEM shows 19/19 completed.

**Analysis:** Completion does not reflect coverage. Source-to-sink reconciliation, missing-event alerts, queue/DLQ monitoring, and HR source reconciliation are required.

### Exercise G — Other legitimate permissions remain

A Mover employee loses the Finance `report.export` grant via group A, but retains a baseline viewer grant B to read public reports.

**Analysis:** Precisely log that target A is revoked; do not mistakenly delete B if valid. If policy forbids all Finance access, re-evaluate scope and revoke other paths.

### Exercise H — Old token still valid

IAM removes a production role at 09:00; the access token has `exp` 10:00, and the API checks only signature and expiry.

**Analysis:** Grant revoked and token valid are two distinct states. Design entitlement freshness/revocation/containment, record the risk window, and do not claim all data-plane access is gone.

### Exercise I — Account deleted, yet audit holds unnecessary PII

Logs retain full HRIS records, passport numbers, and raw session tokens for "future audits."

**Analysis:** Excessive data creating leakage risks. Store immutable identity references, `reasonCode`, `policyVersion`, and `evidenceRef`; minimize PII, encrypt, and apply appropriate retention/legal holds.

## 28. Deprovisioning log design checklist

1. **Source:** do events come from trusted HRIS, contract, ticket, or incident systems?
2. **Reason:** are `triggerType` and `reasonCode` explicit rather than just "delete user"?
3. **EffectiveAt:** are business cutoff and timezone defined?
4. **Identity:** are immutable `subjectId`, `subjectType`, and `sourceVersion` accurate?
5. **Mapping:** are `targetAccountId`, tenant, environment, and principal ID exact?
6. **Scope:** are accounts, groups, direct grants, sessions, tokens, and credentials enumerated?
7. **Owner:** are business owner, technical executor, and verifier identified?
8. **Approval:** is there a trail for authority/`policyVersion` and exceptions?
9. **Correlation:** are `workflowId`, `operationId`, `attemptId`, `eventId`, and `causationId` present?
10. **Desired state:** what state should each target and entitlement reach?
11. **Command:** are action, `requestAt`, transport result, and normalized error recorded?
12. **ACK:** is it kept distinct from effective access?
13. **Readback:** are `observedAt`, method, scope, and `evidenceRef` complete?
14. **Partial:** which targets remain `UNKNOWN`/`PARTIAL`, and what is the next action?
15. **Retries:** are idempotency, `retryCount`, DLQ, and backoff present?
16. **Version:** are old Movers blocked from re-granting access after Leaver?
17. **Concurrency:** are Joiner/Mover/Revoke processed against desired-state versions?
18. **SCIM:** are `active=false`, Group PATCH, DELETE, and capabilities properly understood?
19. **SSO:** does IdP disable handle RP sessions when required?
20. **OAuth:** are access/refresh token lifecycles logged separately?
21. **RBAC/ABAC:** are action/resource/tenant and grant sources verified?
22. **NHI:** are service principals, integration accounts, trusts, keys, and certificates inventoried?
23. **Human JML:** does owner Leaver avoid deleting still-needed workloads?
24. **Credential hygiene:** are raw tokens, secrets, cookies, and passwords excluded from logs?
25. **Audit integrity:** are append-only, tamper evidence, and privileged access controls present?
26. **Privacy:** are PII minimization, RBAC/ABAC for log viewers, and tenant isolation enforced?
27. **Retention:** are logs retained per law/policy, handling legal holds and deletion?
28. **Clock:** are `eventTime`, `effectiveAt`, `observedAt`, and `ingestedAt` kept distinct?
29. **Metrics:** is time-to-ack distinct from time-to-verified and actual enforced?
30. **SLO:** are risk tiers, cutoffs, and retry/escalation ownership published?
31. **SIEM:** are alerts configured for residual PERMIT, logging gaps, and unverified critical targets?
32. **Pipeline health:** are heartbeats, queue lag, missing events, and dropped logs monitored?
33. **Coverage:** are both source-to-sink and target inventories reconciled?
34. **Verification:** are tests/readbacks executed across all in-scope access paths?
35. **Drift:** does a grant reappearing after revocation reopen the workflow?
36. **Dashboard:** does it avoid treating 99% progress as all-access-removed?
37. **Reporting:** are numerator/denominator, `as-of`, `schemaVersion`, and reason defined?
38. **Testing:** are 404, timeout, 429, concurrency, clock skew, stale sessions, and failures tested?
39. **Incident:** are runbooks, risk containment, and audit trails in place?
40. **Technical closure:** is `VERIFIED_CLOSED` issued only when evidence suffices for policy scope?

## 29. Summary

A **deprovisioning log** is the chain of evidence demonstrating that an access revocation decision traveled from the **business source** through **IAM orchestration** and **connector/target commands** to **observed state** and **actual access verification**.

A sound design must separate:

- **Business event and effectiveAt:** basis and deadline for revocation.
- **Desired state:** which entitlements/accounts/sessions must end.
- **Command/ACK:** task sent and protocol response.
- **Target evidence:** how rights at the target system actually changed.
- **Verified closure:** all in-scope access paths met verification criteria.
- **Audit integrity and privacy:** reliable, traceable logs without leaking secrets or excessive PII.

In **Joiner–Mover–Leaver**, systems must track IdP, SSO, SCIM, RBAC/ABAC, local grants, sessions/tokens, cloud IAM, PAM, and service accounts according to **each object's true lifecycle**. Retries, delays, duplicates, target outages, or log pipeline drops must produce investigable states rather than being masked under a "Success" label.

**Remember:** **A log saying "revocation command sent" is not proof of "no remaining access."** Only with **target readback or appropriate enforcement evidence, complete within scope and backed by an audit trail**, can deprovisioning be declared verified, thereby reducing **residual access**.
