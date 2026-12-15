# Admin action log in IAM Identity Lifecycle Management

## 1. What is an admin action log?

An **admin action log** is a structured record of **administrative actions** affecting identities, accounts, credentials, sessions, groups, roles, entitlements, policies, applications, or IAM infrastructure. Each event must indicate **which person or workload performed the operation, on which target object, under which permissions and approvals, when, with what result, and whether the impact can be verified at target systems**.

In **Identity and Access Management (IAM)** under the **Joiner–Mover–Leaver (JML)** model, admin logs support traceability from **identity creation and proofing, provisioning, role changes, and access reviews to revocation** when staff or service owners change.

For example, at 09:15, administrator An removes the `finance_exporter` role from Linh because Linh transferred departments. A valuable admin action log does not merely record:

```text
2026-11-23 09:15 admin removed role
```

It must enable answering:

- **Actor:** Who is An, how did An authenticate, and was An authorized?
- **Target:** Which identity and account is Linh, and in which tenant?
- **Change:** Which role (`finance_exporter`) and project/app scope were removed?
- **Reason:** Based on which Mover event, access request, or review decision?
- **Policy:** Which of An's permissions and SoD constraints were evaluated?
- **Outcome:** Did IAM save the desired state, did the connector process it, and did the target app actually remove the entitlement?
- **Evidence:** Event ID, correlation ID, timestamps, policy version, and readback results.

**Core point:** *admin action submitted* does not equal *admin action authorized*, does not equal *change applied*, and does not equal *effective access verified*.

## 2. Distinguishing admin action logs, audit logs, access logs, and debug logs

| Log type | Focus | Example | Sufficient alone as access-change proof? |
|---|---|---|---|
| **Admin action log** | Specific administrative changes or operations | Admin removes account from group | Yes if linked to decision, outcome, and readback |
| **Audit log** | Evidence of traceable activities, including admin actions | Who approved access, who edited policy | Possibly, depending on completeness/integrity |
| **Authentication log** | Authentication activity | SSO, MFA success/failure | Does not prove a role was removed |
| **Authorization/decision log** | `PERMIT`/`DENY` decisions at PDP/PEP | May user call `invoice:approve`? | Supports verifying effective access |
| **Application access log** | Requests to APIs/resources | `GET /reports`, status 200 | Does not explain why access was granted |
| **Provisioning log** | Applying changes down to targets | SCIM PATCH, connector retries | Needs pairing with approval and readback |
| **System/diagnostic log** | Technical state | Timeouts, memory, stack traces | Should not be relied upon as sole audit |
| **Security alert** | Suspicious signal | Anomalous privileged escalation | Must link back to source events for investigation |

An admin action log is **a subset or source within a broader audit system**. It must be stable enough for traceability while avoiding recording **passwords, bearer tokens, private keys, cookies, or sensitive business data** merely to add detail.

### 2.1. Do not infer from "HTTP 200"

An HTTP 200 response to a role PATCH request may reflect IAM API handling while the connector has not yet executed in SaaS. Therefore, separate **accepted**, **applied**, **verified**, and **partially failed**.

## 3. Why are admin action logs critical to IAM?

Common risks include:

1. **Privilege escalation:** an administrator self-grants admin access or elevates associates.
2. **Privilege creep:** Mover only receives new access without removing old permissions.
3. **Orphan accounts:** Leaver retains a local account or API key.
4. **Policy tampering:** someone disables MFA, modifies SoD rules, or lowers approval requirements.
5. **Credential misuse:** an admin creates a new OAuth client secret, PAT, or machine key out-of-process.
6. **Hidden delegation:** actions executed via `on_behalf_of` or expired delegated rights.
7. **Mass changes:** bulk-adding users to privileged groups or disabling numerous accounts.
8. **Audit manipulation:** deleting, altering, or disabling log sources to conceal actions.
9. **Replayed provisioning:** stale jobs re-granting roles after Leaver processing.
10. **Direct target drift:** modifying roles directly in SaaS or directories bypassing IGA.

Admin action logs help **detect, investigate, and prove** these actions, yet **do not prevent them on their own**. Combine logging with admin privilege controls, approvals, Separation of Duties (SoD), authorization enforcement, and reconciliation.

### 3.1. Logs are also an attack surface

Attackers may target the log pipeline to **flood queues, inject fake entries, delete evidence, hide activities in noise, or extract sensitive data from logs**. Protecting admin action logs is part of protecting IAM.

## 4. Which actions need to be logged?

Every organization must define an **event catalog**. Typically critical categories include:

| Category | Example admin actions | Risk |
|---|---|---|
| **Identity** | Create, link, merge, disable, delete identity | Wrong subject, lifecycle bypass |
| **Account** | Provision, suspend, unlock, reactivate, deprovision | Unauthorized access restoration |
| **Role/group** | Add/remove member, assign/revoke admin role | Privilege escalation |
| **Permission** | Grant/revoke entitlement, change resource scope | Excess permissions |
| **Policy** | Create/update RBAC/ABAC/PBAC, SoD exceptions | Altering decision rules |
| **Authentication** | Reset MFA, disable factor, change login policy | Account takeover |
| **Session/token** | Revoke refresh grants, log out devices, issue client credentials | Residual access or impersonation |
| **Directory/IdP** | Add groups, change ownership, federation trusts | Impacts SSO and apps |
| **SCIM/provisioning** | Force sync, retry, remap account, bulk update | Target state drift |
| **PAM** | Activate emergency admin, check out secrets, change approvals | Privileged access |
| **Machine/NHA** | Create service account, rotate/revoke keys, change owner | Machine-to-machine access paths |
| **Review/approval** | Approve access, certify roles, approve exceptions | Unjustified access |
| **Audit settings** | Disable source, change retention, export evidence | Loss of evidence |
| **Tenant/trust** | Add domain, change CA/JWK or federation settings | Widespread impact |

### 4.1. Log failed actions as well

An admin attempting to grant `production_admin` and getting blocked by SoD is an **event worth logging**: it may indicate user error, process misunderstanding, or probing/attack. Logs must distinguish **attempted**, **denied**, **executed**, **failed**, and **verified**, avoiding logging as if the grant succeeded.

## 5. Identifying actor, initiator, approver, and executor

In IAM, "who executed" can differ from "who requested" or "whose access changed."

| Role in event | Meaning | Example |
|---|---|---|
| **Initiator / requester** | Initiated the request | Manager asking to grant Linh access |
| **Approver** | Decided to permit the action | Data Owner confirms |
| **Actor** | Principal submitting request to admin API | Admin An or service account |
| **Executor** | System directly calling the target | `iga-scim-worker` |
| **Beneficiary / target subject** | Person/workload gaining or losing access | Identity `I-1042` |
| **Resource owner** | Owner of the role/data | Finance Controller |
| **Delegator** | Person delegating authority when valid | Team lead covering for approver |
| **Impersonated identity** | Identity emulated inside a support tool | User emulated under controlled support |

### 5.1. Never collapse everything into "system"

For example, automation executing a SCIM PATCH must record:

```text
requested_by  = I-2001 (manager)
approved_by   = I-3007 (data owner)
executed_by   = NHA-IGA-SCIM-WORKER
target_id     = I-1042 / saas-account-1042
caused_by     = ACCESS-REQUEST-8821
```

If only `actor=system` exists, accountability for the grant cannot be traced.

### 5.2. Actor IDs must be stable

Emails, display names, and directory DNs can change or be recycled. Use **immutable identity/principal IDs + issuer/tenant**, treating names/emails as point-in-time display metadata if needed.

## 6. Distinguishing acting-as, on-behalf-of, and impersonation

Administrative privileges may execute via **delegated administration**, workflow automation, or technical support.

### 6.1. Delegated administration

An administrator is delegated rights to manage users **within a specific business unit or tenant**. Audits should record:

- What authority does the actor hold?
- Delegation ID, grantor, expiration, and scope?
- Is the approval source still valid?
- Does the resource fall within delegated scope?
- Does the action violate SoD or self-approval?

### 6.2. On-behalf-of

A service calling downstream APIs **on behalf of a user** must record both the **workload principal** and the **represented user/workflow**. Never trust a client-supplied `X-User` header unless protected and authenticated.

### 6.3. Impersonation

If a support tool permits "signing in as user," audits must log the **original admin, impersonated user, reason, duration, session ID, restricted actions, and termination**. Never replace the original actor in logs with the supported user's name and lose attribution.

**Goal:** no action by an admin or privileged service becomes an **ownerless action**.

## 7. Distinguishing target identity, account, and resource

One user may hold multiple accounts across multiple targets.

| Identifier | Must distinguish |
|---|---|
| `identity_id` | Logical identity managed by IAM |
| `target_account_id` | Specific account in SaaS/LDAP/cloud |
| `tenant_id` | Tenant or organizational boundary |
| `target_system_id` | Application/connector/directory |
| `role_id` | Technical or business role |
| `group_id` | Directory/IdP/SCIM group |
| `resource_id` | Specific data/application resource |
| `scope_id` | Project, department, environment, or sub-tenant |
| `service_identity_id` | Machine/workload principal |
| `policy_id` / `policy_version` | Applied control policy |

### 7.1. Never rely on bare role names

A role named `admin` can exist across multiple systems/tenants. Pair **target + tenant + role ID + scope** to know exactly whose privileges increased.

### 7.2. Do not equate "account deleted" with "identity deleted"

Deleting a user in one SaaS does not prove all accounts or tokens for that identity were revoked. Logging must capture **the exact scope of each operation**.

## 8. Lifecycle of an admin action: from request to verification

```mermaid
flowchart TD
    REQ["Request / Lifecycle event"] --> AUTH["Authorize actor + SoD + policy"]
    AUTH -->|DENY| DENY["Action denied + audit event"]
    AUTH -->|PERMIT| APPROVAL["Approval / workflow, if required"]
    APPROVAL --> INTENT["Record command intent"]
    INTENT --> COMMIT["Commit IAM desired state"]
    COMMIT --> OUTBOX["Outbox / provisioning task"]
    OUTBOX --> TARGET["IdP / SCIM / SaaS / PAM / Directory"]
    TARGET --> READ["Readback / reconciliation"]
    READ --> RESULT{"Effective state matches?"}
    RESULT -->|Yes| VERIFIED["Verified outcome + audit"]
    RESULT -->|"No / Unknown"| EXCEPTION["Retry / exception / owner"]
    EXCEPTION --> READ
    DENY --> AUD["Central audit pipeline"]
    INTENT --> AUD
    COMMIT --> AUD
    TARGET --> AUD
    VERIFIED --> AUD
    EXCEPTION --> AUD
```

One business flow can emit **multiple audit events**: attempt, authorization decision, approval, commit, connector dispatch, target applied, and readback. Collapsing them into one "SUCCESS" record before target confirmation breaks accuracy.

## 9. State machine for an admin action

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> DENIED: Actor / policy / SoD fails
    RECEIVED --> PENDING_APPROVAL: Requires approval
    RECEIVED --> AUTHORIZED: Allowed without further approval
    PENDING_APPROVAL --> AUTHORIZED: Approved by valid reviewer
    PENDING_APPROVAL --> REJECTED: Not approved
    AUTHORIZED --> COMMITTED: IAM desired state saved
    COMMITTED --> DISPATCHED: Connector task sent
    DISPATCHED --> APPLIED: Target acknowledged
    DISPATCHED --> UNKNOWN: Timeout / no reliable result
    UNKNOWN --> VERIFYING: Readback before retry
    APPLIED --> VERIFYING: Reconciliation
    VERIFYING --> VERIFIED: Target effective state matches
    VERIFYING --> PARTIAL: Mismatch / coverage gap
    PARTIAL --> DISPATCHED: Approved correction / retry
    DENIED --> [*]
    REJECTED --> [*]
    VERIFIED --> [*]
```

### 9.1. States that must not be assumed

- `AUTHORIZED`: permitted to execute, **not yet guaranteed written to IAM**.
- `COMMITTED`: desired state saved, **not yet guaranteed changed at target**.
- `APPLIED`: target/connector reported outcome, **not yet guaranteed effective across all paths**.
- `VERIFIED`: readback or equivalent evidence exists within declared scope.
- `PARTIAL`/`UNKNOWN`: unfinished or inconclusive; never auto-promote to success.

### 9.2. Audit events and state transitions

Record **events per state transition**, rather than updating a single `status` column and overwriting operation history.

## 10. Designing a standard schema for admin action logs

A record should contain these field groups:

| Group | Suggested fields | Purpose |
|---|---|---|
| Event | `event_id`, `schema_version`, `event_type` | Identification and contract |
| Time | `occurred_at`, `recorded_at`, `ingested_at` | Ordering and latency |
| Actor | `actor.id`, `actor.type`, `actor.issuer`, `actor.tenant` | Who issued the command |
| Session | `session_ref`, `auth_method`, `mfa_context` | Session context |
| Delegation | `initiator_id`, `approver_id`, `on_behalf_of` | Accountability |
| Target | `target.identity_id`, `target.account_id`, `target.system_id` | Exact target |
| Action | `action`, `resource_type`, `resource_id`, `scope` | Which operation |
| Authorization | `decision`, `policy_id`, `policy_version` | How authority was decided |
| Approval | `request_id`, `approval_id`, `reason_code` | Business justification |
| Execution | `operation_id`, `connector_id`, `attempt` | Execution outcome |
| Outcome | `stage`, `result`, `error_category` | Exact state |
| Verification | `verified_at`, `evidence_ref`, `coverage` | What was verified |
| Correlation | `correlation_id`, `causation_id`, `source_event_id` | End-to-end tracing |
| Integrity | `producer_id`, `sequence`, `signature_ref` | Supports integrity checks |

### 10.1. Event ID differs from correlation ID

- **Event ID:** unique per **single event**.
- **Correlation ID:** groups events of **the same business workflow**.
- **Causation ID:** points to the event/command that spawned this event.
- **Operation ID:** specific operation at a connector/target.
- **Idempotency key:** prevents duplicate retries from causing unwanted side effects.

Never reuse one value for all fields and lose causal structure.

## 11. JSON example: admin revoking a role after Mover

```json
{
  "schema_version": "1.0",
  "event_id": "IAM-EVT-2026-1123-00881",
  "event_type": "ROLE_ASSIGNMENT_REVOKE_REQUESTED",
  "occurred_at": "2026-11-23T09:15:00Z",
  "recorded_at": "2026-11-23T09:15:00.100Z",
  "producer": "iam-admin-api",
  "actor": {
    "type": "HUMAN_ADMIN",
    "identity_id": "I-2001",
    "issuer": "corp-idp",
    "tenant_id": "tenant-company",
    "session_ref": "session-ref-77"
  },
  "target": {
    "identity_id": "I-1042",
    "target_system_id": "finance-saas",
    "target_account_id": "finance-user-1042",
    "tenant_id": "tenant-company"
  },
  "change": {
    "resource_type": "ROLE_ASSIGNMENT",
    "role_id": "finance_exporter",
    "scope": "tenant-company/finance",
    "operation": "REVOKE"
  },
  "authorization": {
    "decision": "PERMIT",
    "policy_id": "IAM-ADMIN-RBAC",
    "policy_version": "v8",
    "sod_check": "PASS"
  },
  "business_context": {
    "reason_code": "MOVER_OLD_ROLE",
    "request_id": "AR-8821",
    "source_event_id": "HR-MOVER-551"
  },
  "correlation_id": "CORR-1123-00881",
  "stage": "COMMAND_ACCEPTED",
  "result": "PENDING_PROVISIONING"
}
```

This is a **custom illustrative schema**, not a mandatory JSON format of any IAM product. It excludes raw tokens and passwords.

### 11.1. Final outcome must be a distinct event

When the connector removes the role in SaaS and readback passes, emit `ROLE_ASSIGNMENT_REVOKE_VERIFIED` with the **same correlation ID**, operation/evidence refs, and `verified_at`. Never edit the initial event to pretend it had already succeeded earlier.

## 12. Recording before/after without exposing secrets

An admin action log may need **before and after values** to show what actually changed.

Appropriate example:

```json
{
  "event_type": "USER_ACCOUNT_STATUS_CHANGED",
  "target_account_id": "saas-user-1042",
  "change": {
    "field": "active",
    "before": true,
    "after": false
  },
  "reason_code": "HRIS_LEAVER",
  "result": "APPLIED"
}
```

Do not log:

```text
password.before = oldPassword
password.after  = newPassword
client_secret   = actualSecret
Authorization   = Bearer eyJ...
```

### 12.1. Delta logging rules

- For roles/groups: record **added/removed role IDs or group IDs** and scope.
- For policies: record **policy ID, version, change category, and sanitized diff**.
- For email/PII: log only when genuinely necessary and properly access-controlled.
- For passwords/secrets/private keys/tokens: log only **credential reference/version and action**.
- For large configuration files: consider **hashes, versions, and secure artifact references** rather than stuffing entire configs into audits.
- For bulk updates: record controlled target ID lists or references to protected manifests.

**Password or secret hashes should not routinely appear in logs**; use IDs issued by the credential manager to identify versions.

## 13. Administrative authentication context

Sensitive privilege changes may require knowing **how strongly the actor authenticated**, without storing secret factors.

Useful fields:

| Field | Meaning |
|---|---|
| `authn_session_ref` | Reference to the administrative session |
| `authn_time` | When the actor authenticated |
| `auth_method_class` | Authentication class/method used |
| `mfa_satisfied` | Whether MFA policy passed at evaluation |
| `step_up_performed` | Whether step-up occurred for the sensitive action |
| `device_trust_state` | Trust state if used by policy |
| `source_ip_context` | IP or network zone within retention/privacy limits |
| `client_app_id` | Portal, CLI, or automation tool |
| `token_issuer` / `token_audience` | Token context, never raw tokens |

### 13.1. "MFA = true" does not explain all risk

Changing IAM policies may require **phishing-resistant methods, fresh sessions, or PAM/JIT activation**. Logs must show which policy was evaluated rather than implying "has MFA" satisfies every control.

### 13.2. Never store data beyond purpose

Source IP, user agent, and device ID can be sensitive. Collect only with clear security/audit justification, access control, and bounded retention.

## 14. Governing roles, groups, and RBAC/ABAC/PBAC

Operations to track:

- Create/update/delete business roles or technical roles.
- Assign/revoke roles for an identity.
- Add/remove direct directory/IdP/SCIM group memberships.
- Change role–permission mappings.
- Update ABAC attribute sources or policy evaluation rules.
- Modify policy precedence/deny rules.
- Grant/remove direct entitlements in applications.
- Approve time-bound SoD exceptions.
- Change role owners and reviewers.
- Bulk grant/revoke per approved manifest.

### 14.1. Role assignment vs. role definition

**User–Role assignment (UA)** assigns an identity to a role. **Role–Permission assignment (PA)** configures which permissions a role holds.

Removing Linh's role affects one grant/scope. Removing `report:export` from `finance_reader` affects **every user holding that role**. Admin action logs must capture **change type, role version, and blast radius**.

### 14.2. ABAC changes rights even without removing groups

An admin editing `department`, `region`, or policy conditions can change user permissions without altering memberships. Audits must capture **authorization-affecting attribute/policy changes**, not merely count SCIM group patches.

## 15. Logging Joiner operations

A typical Joiner flow includes:

1. HRIS confirms worker/relationship and effective date.
2. Identity proofing verifies the subject per policy.
3. IAM creates the identity/account.
4. IdP/Directory creates or links objects.
5. RBAC/ABAC calculates baseline roles and extra access requests.
6. Approvers confirm special access when required.
7. SCIM/API provisions to applications.
8. Reconciliation verifies accounts and effective entitlements.

### 15.1. What must admin action logs contain?

- Who created/approved the account, JML source, and account ID?
- Which roles came from birthright policy vs. required approval?
- Was the account pre-provisioned before the effective date?
- Were accounts/credentials activated prematurely?
- Which connectors applied or failed to apply changes?
- Are there duplicate or orphan target accounts?

### 15.2. Do not over-log identity proofing contents

Admin logs may record **proofing status and references**, but are not the place for full ID document images, national ID numbers, biometrics, or unnecessary sensitive data.

## 16. Logging Mover operations

Movers typically change **department, manager, project, employment type, tenant, or role scope**.

Example:

```text
Before:
  department=SALES
  role=sales_exporter

After:
  department=FINANCE
  desired_roles={finance_reader}

Actions:
  REVOKE sales_exporter
  GRANT finance_reader
```

Admin action logs must link **HR event → desired-state calculation → approvals → revoke old/grant new → target readback**.

### 16.1. Do not log only new grants

Seeing only `finance_reader GRANTED` leaves auditors unaware whether `sales_exporter` was removed. Track **the revocation path as well**.

### 16.2. Multiple assignments

One person may hold two valid assignments. If only one assignment ends, logs must record **which grant source/scope was removed**. Do not claim all roles vanished when another source still grants access.

### 16.3. Preventing stale events

If an old Mover retries after Leaver, events must reflect **stale/superseded actions** and current-policy checks, rather than restoring permissions and logging "retry success."

## 17. Logging Leaver and deprovisioning operations

When an authoritative source confirms Leaver, trace:

- Disabling user/account in IdP/Directory.
- Revoking direct roles, group memberships, and privileged eligibility.
- Disabling/deprovisioning SaaS accounts via SCIM/API.
- Revoking refresh grants, PATs, API keys, SSH keys, and credentials in scope.
- Terminating PAM sessions/checkouts or credential leases when needed.
- Transferring ownership of still-valid service accounts/workloads.
- Handling applications lacking connectors and exceptions.
- Reading back critical targets after revocation.

### 17.1. Example statuses to distinguish

| Event | Valid conclusion |
|---|---|
| `HR_LEAVER_CONFIRMED` | Relationship expired per source |
| `IDP_USER_DISABLED` | IdP account disabled |
| `SCIM_DEPROVISION_DISPATCHED` | Task sent |
| `SAAS_ACCOUNT_DISABLED_APPLIED` | SaaS reported processed |
| `SAAS_ACCESS_REVOKED_VERIFIED` | Target readback matches |
| `REFRESH_GRANT_REVOKED` | Cannot mint new tokens via that grant per AS |
| `SESSION_TERMINATION_PENDING` | No proof yet that sessions ended |
| `OFFBOARDING_PARTIALLY_VERIFIED` | Unverified access paths remain |

**Do not conclude Leaver is complete solely because IdP disable returned 200.** Local permissions, issued tokens, and independent sessions may persist.

## 18. IdP, SSO, OAuth/OIDC, and token admin actions

Administrative actions on identity providers and token infrastructure worth tracking:

| Action | Why it matters |
|---|---|
| Create/edit OAuth client registration | Can create apps authorized to call APIs |
| Add new client secret or public key | Can impersonate confidential clients |
| Change OIDC redirect URI/trust settings | Risk of token/code misdirection |
| Disable or weaken MFA policy | Lowers assurance |
| Change SAML signing certificate/metadata trust | Affects federation |
| Add IdP admins or superuser groups | Privilege escalation |
| Revoke refresh token families | Prevents minting new tokens via grant |
| Create/revoke app sessions | Controls session lifecycles |
| Configure token TTL/issuer/audience | Alters exposure windows or trust |
| Bulk logout or disable users | Broad availability impact |

### 18.1. Do not log bearer tokens

Log changes to **token policies, client IDs, grant/session references, and reason codes**, never storing raw access tokens, refresh tokens, or client secrets.

### 18.2. Revoking refresh tokens differs from revoking access tokens

An admin revoking a refresh grant stops new access token requests per AS policy, yet **already-issued JWT access tokens** may remain accepted by Resource APIs until expiry or current-state/denylist checks. Audits must state the verified scope.

## 19. How SCIM, directories, and provisioning logs link

SCIM typically handles **User/Group synchronization**, not approving all business permissions.

Example of a connector removing a member from a SCIM Group:

```http
PATCH /scim/v2/Groups/group-finance-report HTTP/1.1
Host: scim.example.org
Authorization: Bearer <redacted-token>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "remove",
      "path": "members[value eq \"target-user-1042\"]"
    }
  ]
}
```

This is an illustrative example assuming the provider supports `PATCH` with the corresponding filter. Admin logs **must not** store raw `Authorization` headers.

### 19.1. Events to link

```text
ACCESS_REVIEW_REVOKE_DECIDED
    -> IAM_ROLE_ASSIGNMENT_REMOVED
    -> SCIM_GROUP_MEMBER_REMOVE_DISPATCHED
    -> SCIM_GROUP_MEMBER_REMOVE_APPLIED
    -> SCIM_TARGET_MEMBERSHIP_ABSENT_VERIFIED
```

### 19.2. HTTP success does not prove effective access

Some SaaS platforms hold **local roles/direct grants** outside SCIM or lingering sessions/tokens. Logs should record `verification_scope` and unobserved rights.

### 19.3. LDAP/Directory

When an admin modifies `memberOf`, `group`, or account status, log **directory entry ID, DN at operation time, group ID, source directory/forest, and scope**. DNs can change; never rely on a display name as the sole stable ID.

## 20. PAM, break-glass, and privileged admin actions

Privileged access poses high risk and requires stricter traceability.

Actions:

- Adding or removing privileged roles.
- Placing accounts into **eligible** status.
- Activating **Just-in-Time (JIT)** privileges.
- Requesting/approving admin sessions.
- Checking out secrets or credentials from PAM/Vault.
- Opening/closing privileged sessions.
- Using break-glass accounts or emergency access.
- Disabling session recording, approvals, or alerts.
- Changing vault policies or credential rotation policies.
- Changing privileged account owners.

### 20.1. Eligibility differs from activation and sessions

| Record type | What it proves |
|---|---|
| `PRIVILEGED_ELIGIBILITY_GRANTED` | Can request activation under conditions |
| `PRIVILEGED_ROLE_ACTIVATED` | Role was activated for a bounded duration |
| `PAM_SESSION_STARTED` | An elevated session opened |
| `PAM_SESSION_ENDED` | Session closed per broker |
| `TARGET_PRIVILEGE_VERIFIED_ABSENT` | Effective privilege confirmed absent via check |

Do not mark "admin privileges revoked" just because eligibility was removed while **open sessions or checked-out credentials** remain valid.

### 20.2. Break-glass must separate emergencies from abuse

Events must capture **emergency ticket, reason, actor, notifications/alerts, scope, duration, and post-incident review**. Never leave unaudited "emergency" bypasses.

## 21. Non-human accounts, bots, and automated actions

Many IAM operations execute via **service accounts**, schedulers, CI/CD workers, or connectors rather than directly by humans.

| Machine principal | Example action | Context to record |
|---|---|---|
| `iga-provisioner` | SCIM create/update/delete | Task ID, policy version, target |
| `hris-sync-bot` | Update HR statuses | Source HR event/version |
| `cert-rotation-agent` | Issue/revoke certificates | Issuer, serial/key reference |
| `vault-rotation-bot` | Rotate passwords/API keys | Credential ref, old/new version IDs |
| `ci-deploy-service` | Register OAuth clients/roles | Pipeline, environment, approved change |
| `reconciliation-worker` | Remediate drift per policy | Desired/observed diff, auto-remediation policy |

### 21.1. Never attribute automation actions to "who created the bot"

Engineer An once created `iga-provisioner`, yet today's job runs under its own service identity. Audits must record the **executor workload** and current business/approval source rather than attributing every action back to An.

### 21.2. When a bot owner is a Leaver

IAM must log **owner handover, revocation of personal admin rights, credential rotation if needed, and confirmation the service still serves a valid purpose**. Never auto-decommission production workloads just because their human owner departed.

### 21.3. Never log raw service credentials

For API keys/client secrets/certs, log only **credential ID/ref, issuer, key version, action, and outcome**. To prove a private key changed, use references/versions and issuer evidence—never print the private key.

## 22. Separating request, decision, command, and observed effect

An IAM flow typically spans four layers:

| Layer | Content | Example event |
|---|---|---|
| **Intent/request** | Who wants what and why | `ACCESS_REQUEST_SUBMITTED` |
| **Authorization/approval** | Decision whether permitted | `ACCESS_REQUEST_APPROVED` |
| **Execution/command** | System attempts execution | `ROLE_REVOKE_DISPATCHED` |
| **Observed effect** | How target actually changed access | `ROLE_ABSENT_VERIFIED` |

### 22.1. Why separate layers?

A request denied due to SoD **must not produce a "role granted" event**. An approved request whose connector failed **must not be logged as permission changed**.

### 22.2. One decision can spawn multiple target operations

For example, revoking `finance_admin` may require removing an IdP group, SaaS local role, PAM eligibility, refresh grants, and sessions. These target operations share a correlation ID yet keep **independent event IDs and outcomes**.

## 23. End-to-end correlation for an access request

```mermaid
sequenceDiagram
    autonumber
    participant M as Manager
    participant IGA as IAM / IGA
    participant A as Approver
    participant W as Provisioning worker
    participant T as Target SaaS
    participant L as Audit pipeline
    M->>IGA: Request grant role R to user U
    IGA->>L: ACCESS_REQUEST_SUBMITTED
    IGA->>A: Request approval
    A->>IGA: Approve under policy
    IGA->>L: ACCESS_REQUEST_APPROVED
    IGA->>IGA: Save desired assignment
    IGA->>L: ASSIGNMENT_COMMITTED
    IGA->>W: Provisioning task
    W->>T: SCIM / API assignment
    W->>L: TARGET_OPERATION_DISPATCHED
    T-->>W: Applied response
    W->>L: TARGET_OPERATION_APPLIED
    W->>T: Readback assignment
    T-->>W: Role present
    W->>L: TARGET_ASSIGNMENT_VERIFIED
```

### 23.1. End-to-end correlation IDs

```text
correlation_id = CORR-2026-000711
request_id     = AR-2026-00122
approval_id    = AP-2026-00413
task_id        = TASK-2026-00885
target_op_id   = SCIM-OP-004812
```

These IDs let auditors trace from business requests to permission changes in target systems, even when each component stores its own logs.

## 24. Event time, processing time, and event ordering

Distributed IAM systems have multiple clocks and asynchronous pipelines.

### 24.1. Timestamps to distinguish

- `occurred_at`: when the producer states the action occurred.
- `recorded_at`: when the producer wrote the event.
- `ingested_at`: when the collector/SIEM received the event.
- `applied_at`: when the target reported execution.
- `verified_at`: when readback verified the state.
- `effective_at`: when the policy/HR event must take effect.

**Never use `ingested_at` to assume real events happened in arrival order.**

### 24.2. Out-of-order case

```text
09:00 HRIS: user became Leaver
09:01 IAM: revoke role initiated
09:02 SaaS: role removed
09:03 SIEM receives SaaS event
09:05 SIEM receives delayed HRIS event
```

Sorting solely by ingestion order makes it look like SaaS preemptively removed the role before Leaver. Require **source events, effective dates, correlation/causation IDs, and clear timestamps**.

### 24.3. Time synchronization and anti-spoofing

Sources must sync clocks via reliable mechanisms, log consistent timezones (e.g., UTC ISO 8601), and monitor skew. Accurate clocks **do not prove an actor is honest**; identity/authentication and integrity controls are required.

## 25. Transactional outbox and preventing lost audit events

A severe failure is **changing a role in the database and crashing before emitting the audit event**.

### 25.1. Transactional outbox pattern

```mermaid
flowchart LR
    API["Admin API"] --> DBTX["Database transaction"]
    DBTX --> STATE["IAM assignment change"]
    DBTX --> OUTBOX["Audit outbox event"]
    OUTBOX --> PUB["Outbox publisher"]
    PUB --> BUS["Durable message broker"]
    BUS --> NORM["Normalizer / validation"]
    NORM --> STORE["Protected audit store / SIEM"]
    STORE --> DET["Detection / investigation"]
```

Where supported, **saving state changes and outbox events in one transaction** reduces split-write risks. Out-of-transaction workers then forward events along retry-capable pipelines.

### 25.2. Outbox does not yield system-wide exactly-once

Publishers may resend on retries, so consumers must **deduplicate by event ID** and act idempotently. During broker/store outages, enforce lag monitoring, dead-lettering, and replay controls.

### 25.3. Fail-open vs. fail-closed when the audit sink fails

For ultra-sensitive actions, policy may mandate **blocking changes if durable auditing fails**. For routine tasks, persisting to a safe outbox for delayed delivery may be acceptable. Never silently drop logs whenever SIEM briefly disconnects.

## 26. Event ID, deduplication, and retries

A connector can retry the same task multiple times after timeouts.

### 26.1. Separating logical actions from attempts

```text
business_action_id = ACT-551
task_id            = TASK-882
attempt_1          = timeout
attempt_2          = target already updated
readback           = verified
```

Logs must show **two attempts** for **one intended business change**, avoiding reporting "two role grants" on idempotent retries.

### 26.2. Required properties

- Unique `event_id` per audit event.
- `business_action_id`/`correlation_id` per logical operation.
- `attempt_number` per retry.
- `idempotency_key` for target commands where supported.
- `source_version` and `policy_version` for state transition checks.
- Clear `result`: `APPLIED`, `ALREADY_DESIRED`, `FAILED`, `UNKNOWN`.
- Readback before retrying when targets return ambiguous timeouts.

**Never delete failed retry logs just to make reports look clean.** Those attempts are crucial for diagnostics and anomaly detection.

## 27. Append-only, WORM, and tamper/deletion resistance

Audit evidence must resist unauthorized modification.

### 27.1. Control layers

| Layer | Objective |
|---|---|
| **Append-only ingestion** | Prevent arbitrary updates/deletions via normal APIs |
| **RBAC/ABAC for audit store** | Separate write, read, export, and retention-admin rights |
| **Write Once Read Many (WORM)** | Restrict modification/deletion during configured retention |
| **Object-lock/immutable retention** | Protect evidence in supporting storage |
| **Encryption at rest/in transit** | Reduce log content exposure |
| **Integrity checking** | Detect altered or missing events |
| **Independent log sink** | Prevent admin actors from tampering with both system and evidence |
| **Backup/replication** | Recover from hardware faults or service incidents |
| **Audit of audit administration** | Log all changes to retention, exporters, policies, and deletion requests |

### 27.2. Never claim "completely unforgeable"

WORM or append-only storage reduces direct alteration/deletion, **but does not stop a producer from emitting false events, omitting events initially, or a super-admin changing configs before logs are written**. Pair with trusted sources, Separation of Duties, monitoring, and reconciliation.

### 27.3. Log admin privileges must be independent

Someone empowered to grant admin roles must not implicitly hold rights to **delete or edit role-grant trails**. Separate audit administrators from IAM policy administrators per organizational policy.

## 28. Hash chaining, signatures, and evidence integrity

When higher assurance is needed, pipelines can apply **hash chains** or digital signatures to batches of audit events.

Logical example:

```text
event_hash_n = SHA256(canonical_event_n)
chain_hash_n = SHA256(chain_hash_(n-1) || event_hash_n)
```

Each event or batch references the prior hash, helping **detect changes in existing chains** given a trusted baseline/anchor.

### 28.1. Conditions for validity

1. Stable canonical serialization; JSON key ordering must not break verification inadvertently.
2. Trusted cryptographic algorithms and implementations.
3. Protected signing/HMAC keys if used.
4. Anchoring chain heads/batch digests in an **independent system** or trust point.
5. Managing chain rotation, gaps, late events, reprocessing, and retention.
6. Recording integrity check results and who ran them.
7. Never embedding private signing keys in public applications.

### 28.2. Hash chains do not prove event truth

A compromised producer can emit a fake event **with a valid signature**. Integrity checks only verify content **was not modified after logging per the trust model**; they do not replace actor authentication, authorization, or independent reconciliation.

## 29. PII, secrets, and data minimization principles

Admin action logs can contain sensitive HR data and infrastructure details.

### 29.1. What must never be logged?

- Passwords, old/new passwords, PINs, recovery codes, OTPs.
- OAuth access/refresh tokens, authorization codes, client secrets.
- Full `Authorization` headers, session cookies, signed assertions.
- Private keys, full secret values, plaintext vault credentials.
- ID photos, biometrics, bank/salary details unless strictly needed.
- Business data payloads returned by APIs.
- Full request/response bodies that could carry sensitive data.

### 29.2. What to log instead?

| Sensitive data | Preferred metadata form |
|---|---|
| Raw token | Token/grant/session reference |
| Client secret | Credential ID or key version |
| Private key | Certificate fingerprint/serial + issuer |
| Password change | `PASSWORD_RESET_INITIATED` / `COMPLETED` |
| Full user record | Identity ID + changed field names/categories |
| Full policy body | Policy ID/version + approved diff ref |
| Request body | Normalized allowlisted event fields |
| IP/device data | Only approved fields serving security needs |

### 29.3. Early redaction

Favor **field allowlisting** right at the producer. Writing raw credentials hoping SIEM redacts later exposes secrets across **queues, storage, backups, and observability agents**.

## 30. Retention, legal holds, and privacy

Admin logs may be kept long for audits, yet no single retention period fits every enterprise.

Factors to decide:

- Purpose: investigation, compliance, audit, security detection.
- Risk/sensitivity level of the action.
- Applicable laws/regulations/contracts.
- Need to retain identity metadata after account deletion.
- Separate retention for **hot search** vs. **archive**.
- PII access/export permissions and pseudonymization.
- Legal holds, incident preservation, and applicable individual rights.
- Audited deletion at expiration with separated privileges.
- Backup/replica retention and policy enforcement capability.

### 30.1. "Immutable" does not mean "keep forever"

WORM designs need **purpose-bound, approved retention windows**. Never store all identifying data forever simply because object lock exists.

### 30.2. Deletion/retention must separate source data from evidence

Deleting a SaaS account does not mean immediately erasing the `ACCOUNT_DISABLED` audit event. Still, retained data must be minimized and governed by authorized privacy/retention policies.

## 31. Standardizing event catalogs and schema evolution

IAM systems integrate HRIS, IdP, SaaS, SCIM, and PAM with differing event names.

### 31.1. Canonical action taxonomy

One approach:

```text
IDENTITY.CREATED
IDENTITY.LINKED
ACCOUNT.PROVISION_REQUESTED
ACCOUNT.DISABLED
ROLE.ASSIGNED
ROLE.REVOKED
GROUP.MEMBER_ADDED
GROUP.MEMBER_REMOVED
POLICY.UPDATED
MFA.FACTOR_RESET
OAUTH.CLIENT_SECRET_CREATED
TOKEN.GRANT_REVOKED
PAM.SESSION_STARTED
PAM.BREAKGLASS_ACTIVATED
AUDIT.CONFIG_CHANGED
```

This is a **suggested taxonomy**, not a mandatory standard list.

### 31.2. Versioning

- `schema_version` lets consumers decode accurately.
- Never silently redefine `result=SUCCESS` across versions without notice.
- Consumers should handle unknown enum values safely.
- Maintain compatibility tests for SIEM rules, dashboards, and exports.
- Retain raw source events **only in protected storage/appropriate retention** if needed for verification, without leaking raw secrets.
- Mappings between source event codes and canonical types need versions/owners.

### 31.3. Never over-normalize away semantics

SCIM PATCH `remove member`, IdP group removal, and PAM role deactivation are all broadly "revokes," yet **their effects and scopes differ**. Keep `source_action`, `target_type`, and `verification_type` for accurate investigation.

## 32. Collecting, transporting, and storing admin logs

Reference pipeline:

```mermaid
flowchart LR
    IDP["IdP / Directory"] --> ING["Authenticated collectors"]
    IAM["IAM / IGA / Admin API"] --> ING
    PAM["PAM / Vault"] --> ING
    SAAS["SaaS / SCIM / Cloud"] --> ING
    ING --> VAL["Schema validation + redaction"]
    VAL --> Q["Durable queue / outbox"]
    Q --> IDX["Search index / SIEM"]
    Q --> IMM["Protected immutable archive"]
    IDX --> DET["Detections / dashboards"]
    IMM --> AUD["Audit & investigation"]
    DET --> IR["Incident response"]
```

### 32.1. Operational principles

1. Authenticate log sources via mTLS, workload identity, signed messages, or equivalent.
2. Encrypt in transit and restrict network access.
3. Validate schemas and reject disallowed data.
4. Support retries and replays with deduplication.
5. Monitor queue lag and dropped events.
6. Maintain a controlled archive separated from mutable search indexes.
7. Route schema/error events to dead-letter queues with owners.
8. Alert when critical log sources go abnormally silent.
9. Never give collectors write access to IAM policies unless required.
10. Audit changes to collector configurations, retention, or routes.

### 32.2. Missing data does not mean no action occurred

If a connector loses network access, SIEM misses successful target actions. Enforce **backfills, reconciliation, and coverage alerts**.

## 33. Detection rules for anomalous admin behavior

Patterns to monitor:

| Pattern | Signal | False-positive reduction |
|---|---|---|
| **Self-grant admin** | Actor grants themselves a privileged role | Check approved break-glass workflow |
| **Mass role assignment** | Many principals receive sensitive roles | Cross-check change windows/bulk approvals |
| **MFA policy disabled** | MFA policy turned off/weakened | Linked change ticket, owner, post-check |
| **Admin secret created** | New client secret/certificate added | Valid approval and client owner |
| **SoD bypass** | Same actor requests + approves + executes | Inspect delegation/service workflows |
| **Off-hours privilege change** | Rights altered outside normal schedules | Documented on-call/emergency |
| **Audit logging disabled** | Sink/filter/retention modified | High-severity alert, independent protection |
| **Bulk account reactivation** | Many disabled users re-enabled | Approved lifecycle correction |
| **Leaver access resurrected** | Role granted after Leaver effective date | Distinguish stale job vs. sanctioned rehire |
| **Unexpected direct grant** | SaaS local role appears outside IGA | Source/owner and target verification |
| **Privileged role un-expired** | JIT activation outlives TTL | Session/lease evidence |
| **Multiple denied admin actions** | Repeated policy edits blocked by SoD | Distinguish operator error from probing |

### 33.1. Never conclude a violation from a single flag

An emergency recovery can trigger unusual yet legitimate admin sequences. Detections are **signals to investigate**, not automated verdicts.

### 33.2. Response actions must rely on verified data

On high-risk alerts, policy may require MFA step-up, blocking sessions, or pausing tasks, with an assigned owner/escalation and recovery path for legitimate actions.

## 34. Illustrative SIEM analytical queries

Assume analytics holds a normalized `admin_events` table with `event_time`, `actor_id`, `target_identity_id`, `action`, `result`, `tenant_id`.

### 34.1. Detecting self-granted admin roles

```sql
SELECT event_time, actor_id, target_identity_id, tenant_id, action
FROM admin_events
WHERE action = 'ROLE.ASSIGNED'
  AND target_identity_id = actor_id
  AND role_risk_tier = 'PRIVILEGED'
  AND result IN ('APPLIED', 'VERIFIED');
```

Results are **investigative candidates** only. Some systems permit admins to self-activate JIT per PAM approvals; join `approval_id` and policies before evaluating.

### 34.2. Permission changes after Leaver

```sql
SELECT e.event_time, e.actor_id, e.target_identity_id,
       e.action, e.correlation_id
FROM admin_events e
JOIN identity_relationships r
  ON e.target_identity_id = r.identity_id
WHERE r.relationship_status = 'TERMINATED'
  AND e.event_time >= r.effective_terminated_at
  AND e.action IN ('ROLE.ASSIGNED', 'GROUP.MEMBER_ADDED');
```

**This is illustrative SQL** on a hypothetical schema. Real systems must account for **multiple assignments, rehires, tenant scopes, event delays, and source versions**, never treating every row as a violation.

### 34.3. Detecting silent admin log sources

If `iam-admin-api` shows live traffic/metrics yet emits zero audit events over an abnormal interval, SIEM should alert. Compare **heartbeats, operation counters, and audit ingest counts** instead of relying solely on "no events."

## 35. Incident investigation from admin action logs

An incident response flow may start from an alert: "production admin role granted out-of-policy."

### 35.1. Investigation steps

1. Identify event ID, correlation ID, source, and log trustworthiness.
2. Inspect actor, session, MFA, client/IP context, and delegation.
3. Check requests/approvals/tickets and policy version at operation time.
4. Identify target identity/account/tenant/role/scope.
5. Trace events `AUTHORIZED → COMMITTED → DISPATCHED → APPLIED → VERIFIED`.
6. Check **current actual state** across IdP, directories, SaaS, cloud, and PAM.
7. Search for other changes by the same actor/session before and after.
8. Inspect role grant paths, local grants, live tokens/sessions, and credentials.
9. If unauthorized, execute containment/revocation per incident playbooks.
10. Preserve evidence with chain of custody, owner, and access controls.
11. Assess missing logs, clock skew, or tampering.
12. Root cause: approval bug, SoD gap, JML bug, connector failure, or account compromise.
13. Close only once remediation is verified in scope, not merely when the alert closes.

### 35.2. Questions the evidence chain must answer

**Who decided?** **Who executed?** **Where did it take effect?** **When was access revoked?** **Do other paths remain?** Answering these usually requires data across **multiple systems**, not one record.

## 36. Spring Boot/Java: logging admin audit events at the right layer

In Java/Spring apps, admin action logs belong at the **business/command boundary** alongside authorization decisions, not solely in controller HTTP access logs.

### 36.1. Illustrative pseudocode

```java
// ILLUSTRATIVE PSEUDOCODE; interfaces are not a ready-made SDK.
public final class RoleAdminService {
    private final AuthorizationPolicy policy;
    private final RoleRepository roleRepository;
    private final AuditOutbox outbox;

    @Transactional
    public void revokeRole(RevokeRoleCommand command, ActorContext actor) {
        PolicyDecision decision = policy.evaluate(
            actor,
            "ROLE.REVOKE",
            command.targetIdentityId(),
            command.roleId(),
            command.scope()
        );

        // DENY outcomes must also be audited via an appropriately reliable flow.
        if (!decision.isPermitted()) {
            throw new AccessDeniedException("Not authorized");
        }

        roleRepository.revokeDesiredAssignment(
            command.targetIdentityId(),
            command.roleId(),
            command.scope()
        );

        AuditEvent event = AuditEvent.builder()
            .eventType("ROLE.REVOKE_COMMITTED")
            .correlationId(command.correlationId())
            .actorId(actor.identityId())
            .targetId(command.targetIdentityId())
            .resourceId(command.roleId())
            .scope(command.scope())
            .policyVersion(decision.policyVersion())
            .result("PENDING_TARGET_RECONCILIATION")
            .build();

        outbox.append(event); // Same transaction as desired-state update.
    }
}
```

### 36.2. Note on denied events and transaction rollbacks

Writing a `DENY` event inside **the same transaction and throwing an exception that triggers rollback** can wipe out the audit event too. Design `DENY` auditing using **durable independent transactions or dedicated mechanisms** suited to risk; do not treat the pseudocode above as a complete implementation.

### 36.3. Avoid relying solely on method-logging annotations

AOP helps capture **cross-cutting metadata**, yet logging only method names and HTTP 200 misses **business decisions, role changes, transaction commits, and target readbacks**. Combine domain events with service-generated context.

## 37. Managing log failures and backpressure

In practice, logging systems encounter:

- Broker unavailability.
- High consumer lag.
- Schema validation errors.
- Dead-letter backlogs.
- SIEM ingest quotas/rate limits.
- Cross-region network partitions.
- Full disks or faulty archive policies.
- Producer crashes prior to sending.
- Duplicate deliveries.
- Misconfigured timezones or tenant mappings.

### 37.1. Operational runbook

| Incident | Action required |
|---|---|
| Audit outbox backlog | Alert, inspect publisher and lag, controlled replay |
| SIEM unavailable | Buffer events in approved durable storage without losing source data |
| Invalid event schema | Quarantine + notify owner, never silently drop |
| Duplicate events | Deduplicate by event ID while keeping valid attempts |
| Missing critical admin events | Reconcile API operation counters and source state |
| Logging accidentally disabled | High-severity alert and restore under change control |
| Archive integrity failure | Preserve evidence, investigate tampering or storage corruption |
| Secret found in logs | Incident response and credential revocation/rotation |
| Ingestion delay | Record watermarks/lag, separate event vs. ingestion time |
| Retention config changed | Audit admin-of-audit and check policy approval |

### 37.2. Long queues are not merely an observability issue

If sensitive admin events lag too long, security teams **cannot detect privilege escalation in time**. Set ingest/detection SLOs by risk tier.

### 37.3. When safe auditing is impossible

For ultra-sensitive admin actions, policy may require **blocking operations** if reliable evidence recording fails. For other tasks, transactional outboxes allow processing and delayed shipping. This is an **approved architectural decision**, not a default fail-open everywhere.

## 38. KPIs/SLOs for admin action logging

| KPI | Goal |
|---|---|
| **Critical admin event coverage** | Whether key privileged action types emit events |
| **End-to-end correlation coverage** | % of actions linked across request, approval, target task, and verification |
| **Audit ingestion latency** | Delay from producer to searchable/monitored store |
| **Event loss/gap rate** | Missing events relative to counters/sources |
| **Schema validity rate** | % of events passing validation contracts |
| **Tamper-evidence verification success** | Hash/signature/archive integrity checks |
| **Sensitive-data leakage count** | Events containing tokens/secrets/excess PII |
| **Actor attribution coverage** | % of events with clear principals rather than vague "unknown/system" |
| **Privileged event alert latency** | Time from risky action to alert |
| **Target verification rate** | % of revocations/edits with readback |
| **Leaver residual-access age** | Duration access persists past Leaver |
| **Unknown target account rate** | Accounts lacking verified identity mappings |
| **Retry/duplicate rate** | Rate of technical operation retries |
| **Policy-change review coverage** | % of policy edits with owner/approval/audit |
| **Audit retention compliance** | Data retained/purged per policy |

### 38.1. Do not optimize for sheer log volume

Excess junk requests and fields inflate costs, noise, privacy risks, and bury important admin actions. **Coverage, accuracy, and investigability** outweigh raw line counts.

### 38.2. Measure permission verification, not just logged successes

A high rate of `ROLE.REVOKED` events does not prove access disappeared at targets. Track `TARGET_REVOKE_VERIFIED` and an owner-assigned list of `UNVERIFIED` cases.

## 39. End-to-end example: admin revoking access after Mover and catching stale tasks

Suppose an enterprise operates:

- HRIS emitting JML events.
- IAM/IGA managing desired roles and access reviews.
- IdP/Directory for SSO and groups.
- Accounting SaaS using SCIM, while also supporting local admin roles.
- PAM governing elevated rights.
- Audit pipeline with outbox, message broker, SIEM, and protected archive.

### 39.1. Step 1 — HRIS emits Mover

Linh moves from Sales to Finance. HR event `HR-MOVER-551` carries a stable identity ID and clear `effective_at`. IAM computes:

```text
Desired:
  employee_basic
  finance_report_reader

Observed:
  employee_basic
  finance_report_reader
  sales_exporter
```

### 39.2. Step 2 — Manager/role owner confirms

The review owner determines `sales_exporter` is no longer needed, logging `ACCESS_REVIEW_REVOKE_DECIDED` with reviewer, role/scope, reason, and policy version.

### 39.3. Step 3 — Admin command and connector

An admin executes revocation with valid approval. The API writes `ROLE.REVOKE_COMMITTED` inside the same transaction as the desired-state update. The connector picks up the task, calls SCIM, and logs `TARGET_OPERATION_APPLIED`.

### 39.4. Step 4 — Catching remaining local access

Reconciliation observes the SCIM group dropped the member yet the SaaS local role `sales_exporter` remains. Log:

```json
{
  "event_type": "ROLE_REVOKE_PARTIALLY_VERIFIED",
  "correlation_id": "CORR-MOVER-551",
  "identity_id": "I-1042",
  "target_system": "accounting-saas",
  "expected_role": "sales_exporter",
  "scim_membership": "ABSENT",
  "local_role": "PRESENT",
  "result": "REMEDIATION_REQUIRED",
  "owner": "accounting-app-owner"
}
```

**Do not mark the review complete** at effective-access level until the local role is handled or placed under a managed exception.

### 39.5. Step 5 — Stale grant job arrives after Leaver

Later, HRIS emits Leaver for another person. A prior grant task retries. Current-state checks detect the identity is `TERMINATED`, block the task, and log `STALE_GRANT_SUPERSEDED`, preventing old rights from reviving.

### 39.6. Operational takeaway

Only by linking **requests, decisions, actors, executors, target readbacks, and JML source events** does an organization know which access actually vanished and why. A single "admin success" line cannot answer those questions.

## 40. Admin action log test matrix

| Scenario | Expectation |
|---|---|
| Admin successfully grants role | Actor, target, role, scope, decision, correlation, and verified outcome exist |
| Under-privileged admin attempts role grant | `DENY` event durably saved |
| SoD blocks self-grant | Audits attempted action + denied decision |
| Admin self-approves privileged role out-of-policy | Policy block and alert |
| Expired delegation | Denied, logs delegation ref and reason |
| API called via NHA executor | Logs requester/approver and service principal separately |
| Acting-as user in support | Audits both original admin and impersonated user |
| IdP admin disables MFA | High-risk event + alert/change context |
| OAuth client secret created | Logs credential ref/version, never value |
| Password reset | Neither old nor new password saved |
| SCIM PATCH body holds token in Authorization header | Redacted prior to pipeline |
| Connector returns HTTP 200 yet target role stays | `APPLIED` does not become `VERIFIED` |
| SaaS local grant outside IGA | Reconciliation detects drift |
| Mover user keeps old role | Audits revocation gap/alert |
| Leaver user receives new grant past effective date | Stale grant detected and alerted |
| User holds two valid assignments | Does not wrongly log full-scope revocation |
| Service owner leaves yet bot remains validly active | Ownership handoff, no blind NHA deletion |
| PAM eligible revoked while session stays open | Does not conclude privileged access revoked |
| Off-hours break-glass admin usage | Logs emergency reason/alert/post-use review |
| Outbox written then producer crashes | Event republishes without loss |
| Publisher retry creates duplicate | Deduplicated by event ID |
| SCIM retries same task | Distinct attempts logged, single business action |
| Events reach SIEM out of order | Traced via occurred/causation/source versions |
| Host clock skewed | Skew alert raised, no false ordering inferred |
| Admin tries changing audit retention | High-risk event in audit-of-audit |
| SIEM down while admin API runs | Durable outbox and ingest backlog alert |
| Invalid audit schema | Quarantined and owner notified |
| Collector silent for hours | Heartbeat/coverage alert |
| Admin tries deleting logs | Blocked by permissions, immutable evidence checked |
| Object store historical data altered | Integrity check detects per trust model |
| Unanchored hash chain head | Does not claim absolute anti-rewrite assurance |
| Compromised producer signs fake logs | Source verification/independent reconciliation catches it |
| Raw refresh token logged | Security failure, incident response |
| Logs hold excessive HR data | Data minimization/redaction failure |
| Service ID uses mutable email | Stable identity mapping for reconciliation |
| Two tenants share identical role name | Resources never cross-matched |
| Retention expiry | Purged per policy with deletion audit |
| Legal hold | Data preserved per approved process |
| Audit evidence exported | Access controlled, export event and scope logged |
| Self-grant alert comes from valid break-glass | Context investigated without blind verdict |
| Signed logs omit events at producer | Coverage reconciliation spots gap |
| Role PA mapping change impacts hundreds | Policy/role version and impact analysis logged |
| Admin API returns accepted yet transaction rolls back | No fake committed event |
| Denied event written in rolled-back transaction | Test guarantees `DENY` audit is not lost |
| Target lacks readback support | `UNVERIFIED` with owner/exception |
| DR restores stale audit snapshot | Reconciles missing ranges and controlled replay |

## 41. Common mistakes when designing admin logs

| Mistake | Consequence | Fix |
|---|---|---|
| Logging only HTTP path/status | Missing actor/role/scope | Domain audit events with schema |
| Collapsing requester, approver, executor into `system` | Lost accountability | Separate principals |
| Using display name/email as ID | Mixes users on rename/rehire | Stable identity/principal IDs |
| Treating `200 OK` as access removed | Residual rights in SaaS | Target readback and reconciliation |
| Logging only successful commands | Misses probing/SoD denies | Log `DENY`/`FAILED`/`UNKNOWN` |
| Dumping full request bodies | Leaks passwords/tokens/PII | Allowlists and early redaction |
| Logging raw secrets for debugging | Credential exposure | Credential refs/versions |
| Keeping only one final status column | Loses transition history | Append event history |
| Missing correlation IDs | Cannot link JML to provisioning | Source/causation/correlation IDs |
| Ignoring clock skew | Corrupted incident timelines | UTC timestamps + source versions |
| Assuming silent SIEM means zero actions | Misses logs during connector faults | Source reconciliation/heartbeats |
| Letting same admins delete the logging sink | Evidence erased | Independent privileges + immutable archive |
| Assuming WORM guarantees every event is truthful | Misses compromised producers | Source auth/cross-checking |
| Hashing logs without protecting anchors | Attackers rewrite entire chains | External anchoring and key governance |
| Logging policy edits without versions | Unknown which rule governed action | Policy ID/version |
| Omitting role-mapping changes | Privileges expand without assignments | UA/PA and ABAC change coverage |
| Deleting bots when owner leaves | Disrupts workloads | Service owner transfer + credential review |
| Not logging automation actions | Unknown origin of changes | NHA identity + approval context |
| Skipping error/rollback path tests | Ghost events or dropped events | Transactional outbox and negative tests |
| Retaining all raw logs indefinitely | Privacy/security exposure | Retention, minimization, access controls |

## 42. Admin action log implementation checklist

Before promoting IAM admin action logging to production, verify:

- **Event scope:** are all critical admin actions across IdP, IAM/IGA, directories, SCIM, SaaS, PAM, and NHA covered?
- **Attribution:** are stable actor identities, executor services, initiators, approvers, and delegations captured where needed?
- **Target:** are identities/accounts/roles/groups/tenants/scopes clearly identified?
- **Authorization:** are policy versions, SoD, `PERMIT`/`DENY`, and privilege conditions logged?
- **Lifecycle:** are Joiner, Mover, Leaver, access requests/reviews, and service decommissions correlated?
- **Stages:** are request, approval, commit, dispatch, applied, and verified separated?
- **Correlation:** do request/approval/task/operation IDs link across systems?
- **Timestamps:** are event time, effective time, ingest time, and clock skew handled?
- **Reliability:** are outbox/queues/retries/dedup/lag monitoring present without silent drops?
- **Integrity:** are append-only, WORM/immutable archives when needed, hashes/signatures, and admin separation enforced?
- **Security:** are log transport/authentication, read access, and audit-of-audit protected?
- **Secrets:** are passwords, keys, tokens, cookies, and raw authorization headers absent?
- **Privacy:** are minimization, retention, legal holds, and export controls enforced?
- **Monitoring:** are privilege self-grants, MFA disablement, policy tampering, mass role edits, and Leaver access detected?
- **Verification:** are scoped readbacks and `UNVERIFIED` markers used when evidence is missing?
- **Operations:** are runbooks ready for producer/broker/SIEM outages, schema drift, or secret leaks?
- **QA:** are `PERMIT`, `DENY`, rollbacks, retries, partial failures, stale JML events, and compromised log sources tested?
- **Metrics:** are coverage, detection latency, event loss, verified remediation, and residual access tracked?

## 43. Principles to remember

**An admin action log is a structured chain of evidence for identity and access management changes—from initiator, approver, and executor to actual impact at target systems.** Good design serves **accountability, abuse detection, incident investigation, reconciliation, and auditing**.

Core principles:

1. **Record actor, initiator, approver, and executor separately:** never hide admin actions under a `system` account.
2. **Use stable target identifiers:** identity ID, account ID, tenant, role/group, and scope.
3. **Log `PERMIT`/`DENY`/`FAILED`:** blocked attempts carry security value.
4. **Never conflate stages:** requested, approved, committed, applied, and verified are distinct outcomes.
5. **Correlate across systems:** HRIS/JML, IAM, IdP, SCIM, SaaS, PAM, and audits require traceable event sources.
6. **Separate assigned rights from effective rights:** local roles, direct grants, sessions/tokens, and nested groups need independent checks.
7. **Protect logs as security assets:** access control, admin separation, durable storage, tamper/deletion resistance, and integrity checks.
8. **Protect credentials:** log references/versions, never passwords, access/refresh tokens, or private keys.
9. **Never equate WORM/hashes with absolute tamper-proofing:** pair with trusted producers and independent reconciliation.
10. **Manage time and retries:** event IDs, correlation, effective times, transactions, outboxes, and idempotency.
11. **Protect privacy:** collect only what is necessary, enforce retention and audited exports per policy.
12. **Prioritize high-risk actions:** policy edits, admin self-grants, MFA disablement, break-glass, secrets, and bulk grants.
13. **Connect Joiner–Mover–Leaver:** timely account creation, old-role cleanup, and prompt Leaver revocation.
14. **Remember service identities:** bots/CI/connectors need owners, principals, and independent audits.
15. **Measure final outcomes:** a `REVOKE` log is insufficient until target evidence confirms actual access is gone.

**Conclusion:** an admin action log is valuable when the organization can **accurately reconstruct who did what, why it was permitted, where the change took effect, and what residual access remains**. Combining **Identity Logging, IAM/IGA, IdP/SSO, SCIM, RBAC/ABAC/PBAC, PAM, service accounts, Joiner–Mover–Leaver lifecycle management, and reconciliation** strengthens detection, auditing, and **residual access** reduction.
