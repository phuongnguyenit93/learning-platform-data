# Joiner–Mover–Leaver Flows in IAM

> **Chapter:** IAM Lifecycle Summary  
> **Scope:** Operational identity workflows across **Joiner** (onboarding), **Mover** (role change), and **Leaver** (offboarding) events. This lesson connects subject verification, account creation and updates, and access granting and revocation with IdP, SSO, SCIM, RBAC/ABAC, service identities, reconciliation, and auditing.

## 1. Learning Outcomes

After this lesson, learners can:

1. Present **input → validation → access decision → execution → verification → evidence storage** for all three JML events.
2. Identify the timing and authoritative system issuing personnel events; distinguish **identity state** from **per-application account state**.
3. Write completion criteria for Joiner, Mover, and Leaver, including cases where an application does not support SCIM or has residual tokens.
4. Design a Mover flow that revokes old permissions before or alongside granting new ones per policy, avoiding privilege accumulation and Segregation of Duties conflicts.
5. Handle duplicate, late, out-of-order, and partially failed events, and reconcile drift between desired and actual state.
6. Apply similar principles to service accounts/workload identities without confusing machine lifecycles with HR records.

**Core principle:** A JML workflow finishes only when the **actual** state and permissions across in-scope systems match the target or are recorded as a controlled exception. A sent event, a closed ticket, or an API call returning success is not sufficient proof that a user has the right access.

## 2. Defining Inputs Before Running JML

A reliable JML flow starts from identity data with a clear origin. The HRIS is typically the authoritative source for employees; a contractor management system or contract owner may be the source for external partners. For machine identities, the source of truth may be a workload management system or cloud platform. The **IdP** can store login profiles, but personnel/contract relationship details generally need verification from a separate authoritative system.

| Input Field | Role in Workflow | Critical Checks |
| --- | --- | --- |
| `subjectId` | Stable identifier for the same subject | Do not rely on display name/email as an immutable key |
| `eventId` | Trace and safely reprocess an event | Deduplication, tied to source record |
| `eventType` | `JOINER`, `MOVER`, `LEAVER` | Belongs to supported event set |
| `effectiveAt` | Business timestamp when change takes effect | Timezone-aware; separate detection time from effective time |
| `sourceVersion` | Version/sequence of source state | Detect stale, duplicate, or out-of-order updates |
| `employmentStatus` | Status of relationship with the organization | Must be compatible with event type |
| `department`, `position`, `managerId` | Compute groups/roles and approvers | Do not let empty fields accidentally grant broad access |
| `startAt`, `endAt` | Time-bound access limits | Enforce expiration checks for contractors if policy requires |
| `sponsorId` | Business owner of contractor/partner | Valid and active accountable person |

**Example event envelope (illustrative):**

```json
{
  "eventId": "HR-2026-00987",
  "subjectId": "EMP-0421",
  "eventType": "MOVER",
  "effectiveAt": "2026-11-23T09:00:00+07:00",
  "sourceVersion": 31,
  "employmentStatus": "active",
  "attributes": {
    "department": "Finance",
    "position": "Analyst",
    "managerId": "EMP-0120"
  }
}
```

This is an illustrative structure for learning, not a standard SCIM schema or a specific product format. Real implementations also need source integrity verification, allowed data transmission scope, event replay handling, and personal data protection policies. A system should not trust an external event just because the payload contains `eventType: "LEAVER"`.

### 2.1. Distinguishing Three Timestamps

- **`occurredAt`**: when the source recorded the change.
- **`effectiveAt`**: when the change takes effect in business terms.
- **`completedAt`**: when the workflow satisfies all verification criteria.

For example, HR enters a planned departure for the end of the month in advance: systems can prepare handover immediately, but the account lock schedule must follow `effectiveAt`. For urgent terminations, the required lock time may be determined by an authorized response procedure. Avoid using webhook arrival time as the lock time when the source provides a trustworthy effective time.

## 3. Shared Processing Framework for All Three Flows

```mermaid
flowchart TD
    S["Authoritative Source<br/>HRIS / Contractor Registry"] --> E["JML Event + subjectId + effectiveAt"]
    E --> V{"Valid, complete attributes,<br/>not superseded by newer event?"}
    V -->|No| H["Quarantine / reconcile source / notify owner"]
    V -->|Yes| P["Compute desired state and permissions"]
    P --> A{"Sensitive permissions,<br/>exceptions, or SoD?"}
    A -->|Yes| G["Approve / reject / time-bound"]
    A -->|No| D["Compute diff per target system"]
    G --> D
    D --> I["IdP: user, status, groups, MFA"]
    D --> C["Applications: SCIM / API / manual tasks"]
    D --> K["Credentials, sessions, keys, tokens, ACLs"]
    I --> R["Read back actual entitlements and state"]
    C --> R
    K --> R
    R --> M{"Matches desired state?"}
    M -->|Yes| O["Store evidence, close event"]
    M -->|No| F["Bounded retry / alert / remediate"]
    F --> R
```

This framework has six stages with distinct responsibilities:

1. **Detection:** the source system publishes a change with a clear identity and timestamp.
2. **Validation:** IAM authenticates the source, verifies subject/account linkage, and checks event version and required data.
3. **Decision:** the policy engine or IGA computes state and required permissions; approvers/owners handle privileged access and exceptions.
4. **Execution:** the IdP, SCIM sync engine, per-app APIs, or manual operations modify accounts, groups, credentials, tokens, and permissions.
5. **Verification:** read back **effective access** from target systems; compare against target permissions rather than relying only on update request responses.
6. **Recording:** store evidence of who requested, who approved, what changed, where, and when; track remaining discrepancies.

### 3.1. Responsibility Assignment

| Responsibility | Typical Focal Point | Verifiable Output |
| --- | --- | --- |
| Confirm onboarding, role change, offboarding | HR / contract owner | Source record and effective timestamp |
| Confirm business need | Direct manager | Job-appropriate roles/groups |
| Approve privileged, sensitive access, and SoD | Data owner, system owner, control function | Audited and time-bound approval |
| Operate identity and provisioning flows | IAM / Platform | Jobs, connectors, IdP/app state |
| Execute and verify at target application | Application owner / app admin | Actual permission list and account state |
| Audit and verify periodic reviews | IAM governance / internal controls | Review records, exceptions, remediation reports |

Roles may be combined depending on the organization, but it must be clear who decides and who verifies each permission. Having no app owner to pick up failed SCIM tasks creates a gap even when automation runs properly.

## 4. Joiner — Onboarding and Provisioning Flow

**Purpose:** Create an accurate identity for a new person, ensuring they have work tools on time with approved least-privilege access.

```mermaid
sequenceDiagram
    participant HR as HRIS / Sponsor
    participant IAM as IAM Workflow
    participant GOV as Policy / Approver
    participant IDP as IdP
    participant APP as Target Application
    HR->>IAM: JOINER(subjectId, startAt, role)
    IAM->>HR: Authenticate source and identifier
    IAM->>GOV: Compute baseline access and privilege requests
    GOV-->>IAM: Policy + approval results
    IAM->>IDP: Create identity / set state
    IAM->>APP: Provision account and permissions (SCIM/API)
    APP-->>IAM: ACK and target account ID
    IAM->>IDP: Configure / require MFA enrollment
    IAM->>APP: Read back role, group, account state
    APP-->>IAM: Actual permissions
    IAM-->>HR: Completion or exception list
```

### 4.1. Operational Sequence

**Step 1 — Intake and verification.** Receive the event from an authoritative source. Verify the real person/contract, stable subject ID, start time, and manager/sponsor. Prevent duplicate identities when someone returns to work or HR corrects details.

**Step 2 — Policy evaluation.** From department, title, engagement type, location, or other valid factors, compute `desiredEntitlements`. Baseline permissions can be automated; administrative privileges, sensitive data, and payment operations require separate approval. The role catalog must state what each role actually grants.

**Step 3 — Identity and account creation.** Register the subject in the IdP; link `subjectId` to user IDs in SaaS/CRM, repositories, cloud, and systems with separate accounts. Provision applications via SCIM/API if supported, or create an owned, evidenced ticket for manual operations. **Creating accounts before the start date** must use an appropriate status so data access is not accidentally opened before allowed.

**Step 4 — Authentication activation.** Apply MFA policy and suitable authentication factors, and guide the user through self-enrollment via a secure flow. Do not send shared passwords or ask colleagues to share accounts.

**Step 5 — Confirmation.** Re-query accounts, permissions, and groups at target systems; reconcile against approved permissions. Report completion or clearly list unready systems, assignees, priority, and remediation plans.

### 4.2. Joiner Example

An starts as a customer support specialist on December 1. HR confirms `EMP-0421`, in the Support department, with manager `EMP-0150`. IAM assigns role `Support-Agent` to read and update tickets, creates a CRM account, and requires MFA. A request for bulk customer data export is held for data owner approval. The **correct outcome** is that CRM reflects only the two basic work permissions, has no unapproved export privilege, and access is effective only from the designated time.

### 4.3. Joiner Completion Criteria

- One identity is tied to the exact `subjectId`, with no orphaned duplicate accounts.
- Only justified and actively approved permissions are created; sensitive permissions follow policy.
- IdP and critical applications reflect a state appropriate for the start date; authentication/MFA is ready as required.
- Confirmation from target systems, account IDs, and execution timestamps exist; provisioning errors are managed until closed.

## 5. Mover — Updating Access When Roles Change

**Purpose:** Ensure new permissions fit the new role while **removing permissions that no longer have a business justification**. This is where privilege accumulation commonly occurs if workflows only add roles.

### 5.1. Computing the Permission Diff

Let `A` be the **actual** permission set in target systems and `D` be the **desired** permission set for the new state:

```text
revoke = A - D       # old permissions no longer valid
grant  = D - A       # missing new permissions
keep   = A ∩ D       # permissions still justified
```

In practice, effective access can come from **multiple paths**: IdP groups, in-app roles, nested groups, direct grants, cloud permissions, document shares, and standalone tokens. Therefore, `A` must be built from actual state. Subtracting only IdP group names can miss direct grants inside SaaS apps.

```mermaid
flowchart LR
    EV["MOVER: new role/attributes"] --> NEW["Compute target access via RBAC/ABAC"]
    NEW --> SO{"SoD conflict or privileged access?"}
    SO -->|Yes| APPROVE["Approve / deny / time-bound grant"]
    SO -->|No| DIFF["Compare actual access with target access"]
    APPROVE --> DIFF
    DIFF --> REVOKE["Revoke invalid old access"]
    DIFF --> GRANT["Grant approved new access"]
    REVOKE --> CHECK["Read back effective access per system"]
    GRANT --> CHECK
    CHECK --> CLOSE["Conclude and audit"]
```

### 5.2. Operational Sequence for Mover

1. **Receive change event:** HR/sponsor announces new role, department, manager, and effective time. Verify it is not a stale event arriving late after a Leaver.
2. **Recalculate all permissions:** New role, ABAC attributes, location/data scope, direct grants, and time-bound exceptions.
3. **Check SoD:** for instance, one person being able to both create and self-approve payment orders. If violated, require permission changes or approval of compensating controls per policy; do not silently create dual privileges.
4. **Build transition plan:** record permissions to revoke, permissions to grant, and execution order. For sensitive permissions, revoking old access before enabling new access is often preferred; if a handover period is required, manage an exception with an owner and `expiresAt`.
5. **Apply changes:** update IdP groups, SaaS roles, ACLs, cloud grants, repo memberships, and tokens/certificates tied to old roles. Account for open sessions or cached permissions that require refreshing.
6. **Reconcile:** query effective entitlements; store evidence of revoked permissions, newly granted permissions, and remaining exceptions. If the new manager does not approve keeping old permissions, actual revocation must follow.

**Mover example:** An moves from Support to Finance. Target role `Finance-Analyst` allows reading billing reports but not approving payments. If the system only adds `Finance-Analyst` while leaving `Support-Agent` and a `customers:export` grant from a prior project, Mover is **not complete**, even if the Finance account can log in. Ticket and export permissions must be removed, sessions/tokens checked, and both CRM and billing reconciled.

### 5.3. Variants to Handle

| Variant | Control Points |
| --- | --- |
| Role change within same department | Old role may be replaced; do not assume permissions stay unchanged |
| Transfer across departments or legal entities | Review data boundaries and access policies for the new unit |
| Promotion to privileged access | Independent approval, strong MFA, and SoD check |
| Conversion to contractor or vice versa | Update relationship type, sponsor, duration, and access per policy; avoid creating a second unlinked identity |
| Leave of absence / temporary suspension | May require `Suspended` state and separate policy rather than mechanically applying permanent Leaver |
| Temporary handover holding two roles | Business justification, owner, expiration, and automated exception revocation alerts |

### 5.4. Mover Completion Criteria

**Invalid old permissions are revoked**, justified new permissions are granted, no unresolved SoD conflicts remain, relevant sessions and tokens are inspected, and every exception has an owner and expiration. This state must be read back from applications and logged as evidence.

## 6. Leaver — Access Termination and Handover Flow

**Purpose:** Block access right at the risk-appropriate effective time; revoke still-valid accounts, permissions, and credentials; and retain needed assets/data per policy.

### 6.1. Two Trigger Modes

| Mode | Characteristics | Handling |
| --- | --- | --- |
| **Planned** | Confirmed contract end date or departure date | Schedule precisely at `effectiveAt`, prepare handover, ensure no premature lock against policy |
| **Urgent** | Authorized decision requiring immediate access block | Prioritize disabling login and independent access paths; manage errors, coordinate with system owners, log timestamp evidence |

A **timezone-aware effective timestamp** must be established for both modes. If an urgent termination occurs while a SaaS app is unreachable, the workflow needs alerts and risk-appropriate intervention paths. Never declare success while it remains unknown whether SaaS accounts or independent tokens were blocked.

```mermaid
sequenceDiagram
    participant SRC as HR / Sponsor
    participant IAM as IAM Workflow
    participant IDP as IdP
    participant SAAS as SaaS / App
    participant SEC as Token / Secret / Remote Access
    participant OWN as App Owner / Audit
    SRC->>IAM: LEAVER(subjectId, effectiveAt, reason class)
    IAM->>IAM: Validate + block old events that could re-grant access
    IAM->>IDP: Disable / block new logins
    IAM->>IDP: Revoke sessions / refresh tokens if supported
    IAM->>SAAS: Disable account / revoke role via SCIM/API
    IAM->>SEC: Revoke API keys, PATs, SSH keys, VPN / relevant credentials
    SAAS-->>IAM: Update response
    IAM->>SAAS: Read back still-valid users, roles, tokens
    IAM->>SEC: Verify independent access paths
    IAM->>OWN: Hand over ownership of assets and data
    OWN-->>IAM: Confirmation / owned exception
    IAM->>IAM: Store evidence and reconciliation results
```

### 6.2. Items to Address in Leaver

| Access Group | Actions to Evaluate/Execute | Verification Method |
| --- | --- | --- |
| **IdP/SSO** | Disable identity, block new sessions, revoke sessions/refresh tokens within platform capabilities | User inactive; new logins rejected; session state appropriate |
| **SaaS with SCIM** | Update account status and groups per connector contract | Query actual `active`/roles at target; understand each app's semantics |
| **SaaS without SCIM** | Dedicated API or manual step with assigned owner | Account inactive and actual permissions removed |
| **Non-SSO group permissions** | Remove ACLs, repository grants, cloud roles, internal shares | Effective access no longer holds invalid permissions |
| **Independent credentials** | Revoke PATs, API keys, SSH keys, certificates, device credentials; rotate shared secrets if needed | Verify keys/tokens invalidated, rotation and appropriate test results |
| **Devices/access channels** | Revoke VPN, remote access, and device trust per policy | Corresponding sessions and certificates/access objects invalidated |
| **Digital assets and data** | Transfer ownership of dashboards, workflows, repos, and data needed continuously | New owner confirms and does not rely on Leaver's personal tokens |
| **Data retention/deletion** | Preserve records per policy and applicable laws, and schedule deletion | Retention status, approval, and disposal evidence when due |

**Why is locking the IdP not enough?** SSO such as SAML/OIDC primarily serves federated authentication. An application may have created its **own session**, retained **access tokens/API keys**, allowed **local login**, or kept accounts/roles even when the IdP source is disabled. The Leaver flow must inventory each system's access paths and verify state at the target.

**SCIM does not automatically guarantee complete revocation either.** SCIM manages resources like User/Group; some apps interpret `active: false` as disabling the account, yet handling of sessions, tokens, data, and groups can differ. Connector behavior must be verified in practice. Permanent account deletion should not be the default if handover needs or retention obligations exist.

### 6.3. Leaver and Residual Access

Commonly overlooked scenarios:

1. Employee has a local account created before SSO was deployed.
2. Access via a personal token still used by automation even though the IdP account is locked.
3. Cloud permissions granted directly via another identity or nested group.
4. Sessions or credentials existing outside centralized logout mechanisms.
5. Application account out of sync, failing to receive deprovisioning commands.
6. Direct file, dashboard, repository, or data sharing permissions not inventoried.
7. Employee owned a service account, and no one replaced the owner upon departure.

Therefore, Leaver needs both **revocation commands** and **reverse reconciliation queries**: whether remaining accounts, groups, keys, and entitlements actually belong to a valid subject and valid business need.

### 6.4. Leaver Completion Criteria

Per organizational policy, prove that in-scope systems have blocked invalid access; accounts/roles/sessions/tokens/credentials requiring action have been revoked or disabled; resource owners have been handed over; data is retained/deleted per rules; and all failures are logged with owners and remediation measures. **An unremediated exception must never be misreported as fully complete.**

## 7. Where Do IdP, SSO, SCIM, RBAC, and ABAC Sit in Each Flow?

These mechanisms address **different questions** within the same workflow:

| Mechanism | Joiner | Mover | Leaver |
| --- | --- | --- | --- |
| **IdP** | Create/prepare identity, groups, MFA | Sync attributes, groups, and status | Disable login, revoke IdP-controlled sessions |
| **SSO (OIDC/SAML)** | Allow policy-compliant login at apps | New sessions reflect changes if app applies updated policies/claims | Block new SSO sessions; evaluate existing app sessions and tokens |
| **SCIM / connector API** | Provision user, app groups/accounts | Modify memberships, permissions, attributes | Disable/deprovision user and confirm result at app |
| **RBAC** | Compute baseline access by role | Remove old roles, assign new roles | Remove roles/groups or disable account |
| **ABAC** | Evaluate subject, resource, context attributes | Update attributes and recalculate access | `active`/status conditions must be updated and enforced |
| **IGA / review** | Approve privileged access | Check conflicts, certify changed access | Full reconciliation, exception review, and evidence |

### 7.1. Difference Between Authentication and Provisioning

An application may support OIDC SSO without supporting SCIM: the IdP handles login, while accounts and roles may be created manually by an app admin. Conversely, an app may accept SCIM to create users yet still use a different authentication method. Thus, for **each application**, the workflow must independently answer:

- By which method does login/authentication happen?
- Through which channel are accounts created and disabled?
- Where are roles/entitlements modified?
- How are sessions, refresh tokens, API keys, and local permissions revoked?
- Via which API, report, or action is actual state confirmed at the target system?

### 7.2. Illustrative SCIM Example

A connector may update a User's status with a PATCH operation equivalent to the following (illustrative JSON Patch syntax for SCIM PatchOp):

```http
PATCH /scim/v2/Users/8e41bc HTTP/1.1
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    { "op": "replace", "path": "active", "value": false }
  ]
}
```

In practice, the endpoint, connection authentication, and actual target account ID depend on the application. The PATCH call may return success while the app processes asynchronously. IAM needs **GET/readback and permission verification**, rather than inferring all sessions/tokens are invalidated from updating the `active` field.

### 7.3. RBAC/ABAC and Time-Bound Exceptions

For example, role `Support-Agent` grants `tickets:read` and `tickets:update`. An ABAC policy might require `department=Support` and `employmentStatus=active`. When Mover shifts to Finance, IAM must ensure attributes synced, role `Support-Agent` was removed, and the target system truly evaluates the ABAC condition. A direct grant `customers:export` could remain if only looking at roles.

Temporary exceptions should have at least an **owner**, **reason**, **approver**, **scope**, **expiration timestamp**, and an automatic revocation/review mechanism upon expiry. Do not let temporary access turn into permanent access across Mover events.

## 8. JML Flows for Service Identities

**Service accounts, service principals, workload identities, bots, and CI/CD identities** do not go through human HRIS Joiner–Mover–Leaver processes, yet they require equivalent controls:

| Corresponding Stage | Workload Example | What Must Be Controlled |
| --- | --- | --- |
| **Joiner** | Creating a service deployment pipeline | Declare workload, owner, environment, scope, duration; grant least privilege |
| **Mover** | Pipeline switches from project A to B | Recalculate needed access, remove cloud role A, update trust/credentials |
| **Leaver** | Retiring pipeline or deleting service | Revoke roles, keys/secrets, federation trust, and credentials no longer needed |

In particular, when **a workload's owner leaves**, do not arbitrarily delete a production service principal and disrupt business operations. The workflow must transfer ownership, replace any personal tokens in use, review roles, rotate at-risk shared secrets, and log handover evidence. Where possible, prefer short-lived workload identities or federation over long-lived static secrets.

Emergency (**break-glass**) accounts must have dedicated procedures for ownership, access, monitoring, and usage review. They cannot become residual access paths for departed personnel accounts.

## 9. End-to-End Scenario Across Three Events

Suppose An works at an organization with an HRIS, an IdP, a CRM using OIDC login and SCIM, a billing system with a dedicated API, and a group-managed source repository.

| Time | Source Event | Desired Permission Set | Execution and Verification |
| --- | --- | --- | --- |
| **Dec 1 — Joiner** | HR confirms An in Support | `Support-Agent`, MFA; no billing access | Create IdP/CRM, SCIM provision, read back ticket permissions |
| **Jun 1 next year — Mover** | An moves to Finance | `Finance-Analyst`; drop `Support-Agent`, old `customers:export` | Remove CRM group/ACL, grant approved billing role, check SoD, read back both apps |
| **Nov 30 next year — Leaver** | HR confirms relationship end | No valid access left; resources have new owner | Disable IdP, revoke relevant sessions/keys, deprovision CRM, disable billing, remove repo, verify and hand over |

Key observations: the same `subjectId` goes through multiple transitions; do not create a second user when An changes departments. The Mover event must clarify **both new grants and permissions to revoke**. Once Leaver takes effect, late-arriving Joiner or Mover commands **must not accidentally re-enable** the account.

### 9.1. Example State of a Mover Workflow

```json
{
  "eventId": "HR-2027-02291",
  "subjectId": "EMP-0421",
  "type": "MOVER",
  "desired": {
    "crm": [],
    "billing": ["reports:read"]
  },
  "actualBefore": {
    "crm": ["tickets:update", "customers:export"],
    "billing": []
  },
  "actions": [
    "revoke crm:tickets:update",
    "revoke crm:customers:export",
    "grant billing:reports:read"
  ],
  "verification": {
    "crm": "matched",
    "billing": "pending"
  },
  "workflowStatus": "PARTIAL"
}
```

From this example, Mover cannot be marked `COMPLETED` while billing has not verified actual permissions. Keep status as `PARTIAL`, retry or alert the owner, and track until resolved. The schema above is an illustrative business model, not a mandatory format.

## 10. Handling Errors, Duplicates, and Out-of-Order Updates

JML workflows are typically **distributed** across multiple systems, so duplicate events, late webhooks, API rate limits, network outages, slow synchronization, or manual out-of-band grants will occur.

### 10.1. Minimum Technical Principles

1. **Idempotency:** receiving the same `eventId` multiple times does not create duplicate accounts or append duplicate roles. Operations should converge toward desired state, e.g., "ensure `Finance-Analyst` is present" rather than "add role on every retry".
2. **Ordering checks:** compare `sourceVersion`, `effectiveAt`, and the latest source state. If a Leaver is already effective, an older Mover event must not reactivate the identity.
3. **No lost events:** maintain a durable queue or replay and reconciliation mechanism instead of relying solely on fire-once webhooks.
4. **Safe retries:** bounded retries with backoff, distinguishing retryable errors (e.g., timeouts/429) from errors requiring investigation (e.g., bad account mapping, missing API permissions).
5. **Verify outcomes at each target:** a successful HTTP response does not mean actual entitlements changed, especially with asynchronous processing.
6. **Step-by-step state tracking:** success in one app must not mask failure in another; track `PENDING`, `PARTIAL`, `FAILED`, `COMPLETED` states and dependency logs.
7. **Periodic reconciliation:** compare identity sources and target entitlements against actual data to catch manual grants, orphan accounts, expired permissions, and drift.
8. **Minimize automation privileges:** connectors have only necessary permissions, secrets are protected, and logs avoid leaking credentials/PII.

### 10.2. Critical Race Condition Scenario

```text
09:00  HR confirms MOVER: Support -> Finance, sourceVersion=21
09:02  HR confirms urgent LEAVER, sourceVersion=22
09:03  LEAVER workflow locks account and starts revoking access
09:04  A MOVER v21 job retries after an earlier timeout
```

If the Mover job merely "turns on the new role", it can accidentally re-grant access after Leaver. The solution is **checking source version and state before acting**, blocking grants when the identity is terminated, and reconciling after parallel commands. Per-subject locking or sequential orchestration reduces contention, yet state freshness checks remain necessary for retried jobs.

### 10.3. What to Do When a Connector Fails?

| Issue | Workflow Response | Evidence to Store |
| --- | --- | --- |
| SCIM returns 429/5xx | Bounded retry per policy; do not spawn infinite new provisioning requests | Error code, attempts, timestamps, final state |
| User not found in app | Verify account mapping and expectation: possibly unprovisioned or already deleted | SubjectId ↔ appUserId, handling decision |
| Access persists after revoke | Investigate multiple grant paths, cached sessions/tokens, connector semantics | Actual entitlement list before/after |
| Urgent Leaver, app offline | Alert owner/response team, apply available blocking measures, keep incident open | Owner, priority, measures applied |
| Unassigned manual task | Escalate, update app owner inventory | Ticket, deadline, responsible person |

Error workflows must define **risk-based priority thresholds**. No single SLA in minutes fits every company or every system type.

## 11. Auditing and Measuring Flow Quality

To prove a workflow executed properly, link evidence along **subject → source event → access decision → dispatched command → target outcome → reconciliation**.

A minimal audit record may contain:

- `subjectId`, `eventId`, `sourceVersion`, `eventType`, `effectiveAt`.
- Event origin, verifying person/software, policy version, privileged access approver.
- `desiredEntitlements` list, changed permissions, and business justification.
- Application list, target account IDs, request/correlation IDs, and operation outcomes.
- Readback results for **actualEntitlements**, session/key status if relevant, `completedAt`.
- Error/exception list, owner, priority, deadline, remediation time.

Do not log passwords, access tokens, private keys, or unnecessary personal data. Restrict audit record read access and retain per organizational policy.

| Metric | Measurement Suggestion |
| --- | --- |
| **Joiner readiness** | Percentage of new hires with full valid access before/at target start time |
| **Provisioning correctness** | Percentage of actual accounts and entitlements matching approved policy |
| **Mover stale entitlement** | Count of old permissions remaining past the Mover processing window |
| **Leaver revocation latency** | Time from required lock timestamp until **all critical target systems** confirm revocation |
| **Residual access** | Count of accounts/keys/grants without a valid subject or justification |
| **Failure/partial rate** | Percentage of workflows with target errors, drift, or unconfirmed manual tasks |
| **Exception overdue** | Count of overdue exceptions or expired temporary grants not yet revoked |
| **Reconciliation coverage** | Scope of apps capable of reading back and reconciling actual accounts/permissions |

Define consistent measurement milestones so a Leaver is not reported as "fast" just because the IdP was locked while SaaS apps remain unverified. System-level and end-to-end workflow metrics can differ.

## 12. Decision Table and Operational Exercises

### 12.1. When Receiving an Event, Answer These Questions

| Question | Joiner | Mover | Leaver |
| --- | --- | --- | --- |
| Who confirms the event? | HR/sponsor verifies new person | HR/sponsor confirms change | HR/sponsor or valid emergency decision |
| Effective time? | Start date and pre-hire rules | Role change date, handover window | End date or emergency lock time |
| Which access is needed? | Baseline and approved special access | Target set **after dropping old access** | No invalid access remaining |
| Which systems must change? | IdP, SaaS, needed apps | IdP, app roles/ACLs/tokens | IdP, apps, sessions, tokens, keys, devices, resources |
| Who approves? | Manager/data owner | New manager/data owner/SoD | Authorized party, handover owner |
| What does done look like? | Right user, right access, MFA, readback | Old access removed, new justified, readback | Access paths blocked, assets handed over, readback |

### 12.2. Exercise 1 — Joiner Without SCIM

An accounting software package only supports local accounts and SSO. A new employee is HR-approved, but there is no API to create users.

**Task:** design an account creation workflow with an owner, time-bound ticket, access approval, MFA/SSO where appropriate, and an account/role verification step. Explain why Provisioning cannot be marked complete solely from the HR event or the user's successful SSO login.

**Suggested answer:** create a manual task for the app owner, record the `subjectId ↔ localUserId` mapping, require evidence of actual roles, test login per policy, store completion time, and escalate if overdue. A local deprovisioning process is also required for Leaver.

### 12.3. Exercise 2 — Mover With Remaining Old Access

A user moves from `Sales` to `Finance`; the Sales role was removed in the IdP, yet CRM still holds a direct grant `leads:export`.

**Task:** determine whether Mover is complete; where to check; and remediation steps.

**Suggested answer:** incomplete. Inspect actual entitlements in CRM, grant sources, nested groups, and related tokens/sessions; revoke the direct grant, read back permissions, and store evidence. If handover access is needed, create an approved exception with an expiration rather than keeping it indefinitely.

### 12.4. Exercise 3 — Leaver and Pipeline Token

A departed employee is disabled in the IdP, yet a pipeline still runs using a personal PAT created by that person.

**Task:** state the risk and how to resolve it without disrupting the service.

**Suggested answer:** the PAT is an independent access path that can persist. Migrate the pipeline to an owned workload identity or service account, grant exact scopes, test deployment safely, revoke the personal PAT, verify the job, and log ownership handover. In urgent cases, prioritize cutting the risky access path and coordinate functional recovery according to criticality.

### 12.5. Exercise 4 — Out-of-Order Event Arrival

The source sends Mover version 16, which is delayed by the network. Later, Leaver version 17 is processed first, and finally Mover v16 arrives.

**Task:** write the condition so the workflow does not re-grant permissions.

**Suggested answer:** compare against the source's latest version/state, reject or skip the stale event, block new grants when the identity already has an effective terminated status, log the skip decision, and run reconciliation after in-flight jobs.

## 13. Checklist for Onboarding an Application into JML

Before bringing an application into IAM lifecycle scope, have answers for:

1. **Identity source:** where do events come from, what is the immutable ID, and who owns data accuracy?
2. **Ownership:** who manages policy, who approves special access, and who handles failed connectors?
3. **Entitlement table:** which roles/ABAC/direct grants correspond to each position, project, and duration?
4. **Login:** SSO or local accounts; how do sessions/tokens operate and expire?
5. **Provisioning:** SCIM, API, or manual task; are create/update/disable/readback supported?
6. **Mover:** are permissions to revoke computed, and are SoD and expired exceptions checked?
7. **Leaver:** are apps, tokens, keys, VPN, secondary accounts, and digital assets covered?
8. **Reconciliation:** can actual accounts and permissions be queried to detect drift/orphans?
9. **Errors:** how are retries, escalation, risk-appropriate SLAs, and emergency blocks handled?
10. **Evidence:** how are events, approvals, actions, confirmations, and audits stored?

If state cannot be read back from an application, design **human-confirmed alternative evidence** and clearly document the verification limitation. Even when an application supports both SSO and SCIM, you must still check other access paths outside those two mechanisms.

## 14. Key Takeaways

- **Joiner:** verify the right subject, provision accounts and approved least-privilege access, activate authentication at the right time, and verify at target systems.
- **Mover:** use new job state to recalculate permissions, **revoke outdated permissions**, grant new ones, handle SoD and temporary access, and reconcile.
- **Leaver:** block all invalid access paths at the required time, handle sessions/keys/tokens and local accounts, transfer owners, retain data, and store evidence.

Every JML branch follows the same control loop: **Authoritative event → Policy and approval → Actual change → State readback → Reconciliation and audit**. Residual access typically appears precisely in the gap between "request sent" and "verified access has disappeared".
