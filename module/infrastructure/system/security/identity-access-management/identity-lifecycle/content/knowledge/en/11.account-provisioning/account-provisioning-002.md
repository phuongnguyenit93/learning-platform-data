# Automated Account Provisioning in IAM

**Automated account provisioning** is the process by which an IAM system receives a valid event or request, identifies the subject requiring an account, verifies conditions, creates account profiles across target systems, and records the results without requiring administrators to manually operate each application. The process can simultaneously assign baseline permissions, register the account in the Identity Provider (**IdP**), and synchronize data to applications via the **SCIM** protocol or custom APIs.

This lesson belongs to the **Account provisioning** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. Within the **Joiner–Mover–Leaver (JML)** identity lifecycle, automated account provisioning ensures new employees receive access on time; when changing roles, existing accounts are updated within the proper scope; and when leaving the organization, permissions and accounts must be revoked. The topic connects **identity proofing**, IdP/SSO, SCIM, **RBAC/ABAC**, service accounts, auditing, and reducing **residual access**.

**Running example:** The HR system records that Lan is hired into the Finance department, starting December 1. IAM receives the Joiner event, creates an internal identity, prepares an IdP account, synchronizes the account to the finance application, assigns the invoice-reader role per approval, and only activates login/permissions at the valid effective time. If a target system fails, IAM must track and reconcile; it cannot report "onboarding completed" merely because the first creation command succeeded.

## 1. Distinguishing Account Creation, Identity Registration, and Access Granting

Terms in provisioning are often used interchangeably, yet they serve distinct purposes:

| Task | Question to Resolve | Example Output |
| --- | --- | --- |
| **Identity proofing** | Is this person genuinely bound to the claimed identity? | Verification result of HR/applicant records. |
| **Identity registration** | Which identity is the canonical profile in IAM? | A stable `subjectId`, linked to the HR record. |
| **Account creation** | Does an account exist at the IdP/target application yet? | User record with an application-specific ID. |
| **Authentication enrollment** | Has the user enrolled an appropriate authentication method? | Passkey, security key, or valid MFA method. |
| **Entitlement provisioning** | Which groups, roles, scopes, or ACLs need to be granted? | Approved `FINANCE_INVOICE_READER` role. |
| **Account activation** | When is the account permitted to sign in/be used? | Transitioning to active status on the effective date. |
| **Authorization** | Which resources is a specific request permitted to act upon? | API allows reading invoices of the authorized tenant. |

**Successful creation does not equate to permitted access.** An account may be created in an inactive state to prepare for the start date; an account may exist without MFA enrolled; and a user may sign in successfully without having permission to call sensitive APIs. The system needs to store these states separately to avoid granting access too early.

Conversely, granting a role in an IAM table does not prove that the target system has created the account or accepted that role. Provisioning requires **evidence from the target system**.

## 2. Actors in an Automated Account Provisioning Architecture

~~~mermaid
flowchart TD
    HR["HRIS / authoritative HR source"] --> EVENT["Joiner / Mover / Leaver event"]
    SP["Sponsor / contract source"] --> EVENT
    EVENT --> IAM["IAM/IGA: verification, policies, approvals"]
    IAM --> REG["Identity registry: stable subject ID"]
    IAM --> ORCH["Provisioning orchestrator"]
    ORCH --> IDP["IdP: account, groups, MFA/SSO"]
    ORCH --> SCIM["SCIM connector"]
    ORCH --> API["Custom API/connector"]
    SCIM --> SAAS["SaaS / target applications"]
    API --> LEGACY["Internal / legacy systems"]
    IDP --> LOGIN["SSO: OIDC / SAML"]
    LOGIN --> APP["Applications and APIs"]
    SAAS --> CHECK["Readback / reconciliation"]
    LEGACY --> CHECK
    IDP --> CHECK
    CHECK --> IAM
    IAM --> AUDIT["Audit / alert / review"]
~~~

Components carry different responsibilities:

- **HRIS/authoritative source** determines existence, relationship type, status, effective date, department, and HR attributes. For contractors, the source may be a contract system and sponsor.
- **IAM/IGA (Identity Governance and Administration)** determines whether a request is valid, what approvals are needed, which entitlements are permitted, and when access must end.
- **Identity registry** manages the subject's stable identifier, links multiple application accounts, and prevents duplicate creation.
- **IdP** manages accounts and authentication for SSO. The IdP may be a source managing certain groups/roles, but is not necessarily the sole place storing permissions.
- **Provisioning orchestrator/connector** translates desired state into commands to each system, handles errors, retries, dependency ordering, and stores mappings between internal IDs and target system IDs.
- **SCIM 2.0** provides a standard model/API to manage objects such as `Users` and `Groups`; **SCIM is not a sign-in protocol or MFA verification mechanism**.
- **Target application/API** enforces authorization on actions and resources. Actual permissions may originate from internal roles, ACLs, or attributes outside the IdP.

Not every system supports SCIM. A realistic IAM architecture needs **adapters** for custom APIs, LDAP/AD, cloud systems, and legacy applications, with corresponding state readback capabilities.

## 3. Before Creation: Identifying the Source of Truth and Identity Keys

The starting point is not a `POST /Users` command, but the question of **who is authorized to request account creation and which data is trustworthy**.

Example sources:

| Attribute | Source Typically Authorized to Decide | Risk When Using the Wrong Source |
| --- | --- | --- |
| Employment relationship, start/end dates | HRIS or approved contract workflow. | Creating access for someone who has not started or has left. |
| Employee ID/internal identifier | Identity registry tied to the HR source. | One person gets multiple accounts or two people are mistakenly merged. |
| Department, position, manager | HRIS/official organizational source. | Roles assigned based on user self-reported information. |
| Tenant, project, data scope | Business system/resource owner. | Cross-tenant access or data outside assigned duties. |
| Role/entitlement | IAM/IGA based on policies and approvals. | Automatically granting admin rights solely from a job title. |
| Target application User ID | The target system itself when creating/linking the account. | Sending updates/revocations to the wrong person by assuming matching IDs. |

**Do not use email as the sole unique identifier.** Email can change when an employee changes their name, domain, or department, or it can be recycled after a period of time. Maintain a stable `subjectId` across the entire lifecycle and a mapping table to target IDs.

Example:

~~~text
Canonical IAM subject: person-4821
HR employee ref:      hr-92811
IdP user ID:          idp-u-38710
CRM SCIM User.id:     4dc0b44f-8ad3-42d0-aa7f-c3796c67c801
Finance app user ID:  fin-u-45091
Email at present:     lan@company.example
~~~

An `externalId` in SCIM can serve as a client-managed reference. However, **do not assume every SCIM server guarantees uniqueness or supports filtering by `externalId` as expected**; connectors must verify target system capabilities and persist the returned `User.id`.

### Do Not Automatically Merge Accounts by Name

Two employees may share the same full name, while one person may change their email. If multiple similar matches are found, route the case to **identity resolution/manual review** per policy. Creating an account and linking it to the wrong subject can give one person another person's permissions or data.

## 4. Automated Activation Conditions: Right Person, Right Time

An automated system must check **eligibility** before every operation that affects access.

Example baseline access condition for an employee:

~~~text
eligibleForBaselineAccess =
    trustedIdentitySource
    AND proofingRequirementSatisfied
    AND employmentStatus == ACTIVE
    AND effectiveDateReached
    AND onboardingApproval == APPROVED
    AND accountNotSuspended
~~~

The model above is an illustrative business expression; an organization may create a **pre-hire account** before the start date in a disabled state to prepare devices and controlled MFA enrollment. If done this way, the account is only activated and granted business permissions when policy conditions are met.

Separate two milestones:

1. **Provisioning time:** when the account record is created to prepare infrastructure.
2. **Access effective time:** when the account and entitlements are permitted to be used.

Do not use a single `created=true` flag to imply `active=true`. If the effective date is postponed or the hire is cancelled, the process must cancel/revoke what was prepared and leave no orphaned accounts.

### Request States to Manage

| State | Meaning | Is Access Open Yet? |
| --- | --- | --- |
| `REQUESTED` | Request received from business source. | No. |
| `VALIDATED` | Source, identity, data, and effective date are valid. | Not automatically. |
| `APPROVED` | Policy-required approvals are complete. | Per effective date/other conditions. |
| `PROVISIONING` | Creating/linking accounts and groups across systems. | Not by default. |
| `PROVISIONED_INACTIVE` | Account exists but sign-in is not yet permitted. | No. |
| `ACTIVE` | Account meets conditions to operate per policy. | Only granted and verified permissions. |
| `PARTIAL_FAILURE` | One or more target systems failed or are unconfirmed. | Only permitted parts; do not report complete. |
| `BLOCKED_FOR_REVIEW` | Duplicate identity, missing approval, or conflict exists. | Do not grant access dependent on unmet conditions. |

State names are workflow design examples, not a mandatory structure of a specific IAM product.

## 5. Automated Account Creation Flow for a Joiner

A standard flow can follow this order:

1. **Receive Joiner event** from HRIS or authenticated contract source; check `eventId`, `subjectId`, revision, and `effectiveAt`.
2. **Resolve identity:** locate existing subject in the registry; prevent duplicate creation or mislinked accounts.
3. **Check proofing and eligibility:** verify the person is accurately bound to the profile, relationship status, and approval requirements.
4. **Compute desired state:** which accounts must exist, which attributes must sync, which roles/groups are permitted, activation date, and temporary permissions if any.
5. **Create/link IdP account:** persist target ID; enroll authentication methods via protected workflow, e.g., passkey/MFA.
6. **Create/link application accounts:** use SCIM/APIs or other mechanisms; only dispatch commands to targets the user actually needs.
7. **Assign entitlements after mandatory prerequisites:** baseline groups and approved roles; do not assign all permissions merely because an account exists.
8. **Activate at the exact effective date/time:** re-verify HR source, status, and security conditions before opening access.
9. **Readback and reconciliation:** verify account, attributes, roles, active status, and actual permissions at each target.
10. **Audit logging, notifications, and exception handling:** alert on errors, open tickets/escalations with target owners, and confirm onboarding complete once sufficient evidence exists.

~~~mermaid
sequenceDiagram
    participant HR as HRIS
    participant IAM as IAM / IGA
    participant IDP as IdP
    participant SAAS as SCIM / SaaS
    participant AUD as Audit / Reconciliation
    HR->>IAM: Joiner event (subjectId, effectiveAt)
    IAM->>IAM: Verify source, proofing, approval
    IAM->>IAM: Compute desired accounts and entitlements
    IAM->>IDP: Create or link account (inactive if needed)
    IDP-->>IAM: IdP account ID + state
    IAM->>SAAS: Create or link SCIM User
    SAAS-->>IAM: SCIM User.id + state
    IAM->>IAM: Wait for activation time and conditions
    IAM->>IDP: Activate account / approved permissions
    IAM->>SAAS: Assign approved groups and attributes
    IAM->>AUD: Read back target states
    AUD-->>IAM: Reconciled or discrepancy detected
~~~

Some systems require the IdP account to be created first; some applications only create a local account when the user signs in for the first time. The orchestrator must know **each connector's dependencies**, handle already-existing accounts, and avoid applying an identical operation sequence to every application.

## 6. SCIM 2.0 Example: Creating a User

SCIM is commonly used to provision user accounts to SaaS. A user creation request is sent by an **authorized connector**, using a trusted access token or integration credential.

~~~http
POST /scim/v2/Users HTTP/1.1
Host: saas.example.org
Authorization: Bearer <connector-access-token>
Content-Type: application/scim+json
Accept: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
  "externalId": "person-4821",
  "userName": "lan@company.example",
  "name": {
    "givenName": "Lan",
    "familyName": "Nguyen"
  },
  "emails": [
    {
      "value": "lan@company.example",
      "primary": true,
      "type": "work"
    }
  ],
  "active": false
}
~~~

**Explanation:**

- `schemas` declares the resource type per SCIM.
- `externalId` is the provisioning side's reference, usable to link with the internal `subjectId`.
- `userName` is the login name per target system rules; it is not necessarily an immutable lifelong key.
- `name` and `emails` synchronize only required attributes per integration contract and data policy.
- `active: false` illustrates pre-provisioning; how the target system enforces this state **must be verified**, as not all products support access states identically.

A successful SCIM server typically returns **HTTP 201 Created**, with a User body containing the server-assigned `id` and potentially `Location` and `meta`. The connector must persist the **internal subject ID → SCIM User.id** mapping and inspect the returned data.

Do not place real passwords, real access tokens, or unnecessary personal data in sample documentation. Connectors must handle secrets via a credential vault and must not log the `Authorization` header.

### Creating a User Does Not Grant Access to Every Application

A new account may exist without group memberships. When baseline groups are needed, the connector then executes operations to add members or roles per the approved mapping. Illustrative SCIM PATCH Group example:

~~~http
PATCH /scim/v2/Groups/finance-invoice-readers HTTP/1.1
Host: saas.example.org
Authorization: Bearer <connector-access-token>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "add",
      "path": "members",
      "value": [
        { "value": "4dc0b44f-8ad3-42d0-aa7f-c3796c67c801" }
      ]
    }
  ]
}
~~~

`value` in the example is the **User ID in the target application**, not the IAM `subjectId` or email if the server does not use the same value. `finance-invoice-readers` is also only an illustrative group ID. The exact `Group.id` must be looked up and group mappings verified before writing. Some SCIM servers only support a subset of PATCH or have custom role rules: connectors must be configured, tested, and have error-handling branches.

After adding the group, **read back memberships and permissions at the target application**, because SCIM group success does not guarantee the API enforces permissions properly.

## 7. Account Already Exists: Link, Update, or Reject?

In real systems, a creation request may encounter an already-existing account because:

- The user previously worked at the organization and returned.
- An application created the account via **Just-In-Time (JIT)** provisioning on first SSO sign-in.
- An administrator created it manually in advance.
- The connector retried after a timeout when the previous request had already succeeded.
- The account exists from data migration or synchronization from another IdP.

**Not everything can be solved with "if duplicate email, ignore".** Match `subjectId`/external references against trusted mappings, account state, and linkage evidence. If it has not been proven that both profiles belong to the same person, route to `BLOCKED_FOR_REVIEW`; do not arbitrarily claim an existing account or overwrite data.

| Case | Appropriate Handling |
| --- | --- |
| Trusted mapping exists and data matches | **Update/ensure desired state**; do not re-create. |
| No mapping, but one reliably matching account is found | Perform **account linking** per approved process, recording evidence. |
| Multiple similar accounts or conflicting mappings | Block, perform identity resolution review, avoid erroneous merges. |
| POST timeout, unknown whether creation succeeded | Readback/lookup by supported reference before retrying; avoid duplicates. |
| Old account disabled due to Leaver | Evaluate rehire and reactivation policy; do not auto-restore old permissions. |
| Manual account has privileges beyond baseline | Do not delete/overwrite blindly; reconcile permissions and owner to determine action. |

### SCIM POST Is Not Automatically Idempotent Across All Systems

For resource-creation APIs, resending `POST` may create a second record if the server does not detect duplicates. The orchestrator needs a local **idempotency ledger** or target-supported idempotency mechanism, using a stable key per **subject + target + operation type**, persisting request/result and verifying state when outcomes are uncertain.

Example:

~~~text
idempotencyKey: provision:user:person-4821:finance-saas
desiredVersion: 17
operation: ENSURE_USER_EXISTS
target: finance-saas
status: APPLIED_AND_VERIFIED
targetUserId: 4dc0b44f-8ad3-42d0-aa7f-c3796c67c801
~~~

This is an illustrative logical orchestrator format, **not a mandatory standard SCIM idempotency header**. On retry, also distinguish a record created by the **same request** from an account with a similar email belonging to someone else.

## 8. Desired-State Provisioning and RBAC/ABAC

Secure account provisioning should derive from **desired state**:

\[
\text{Desired Access} = f(\text{identity},\ \text{role},\ \text{attributes},\ \text{approvals},\ \text{resource policy})
\]

Comparing against current state:

\[
\text{Grant} = \text{Desired} \setminus \text{Actual}, \quad
\text{Revoke} = \text{Actual} \setminus \text{Desired}
\]

In practice, **permission sources and effective access** must be analyzed because the same permission can have multiple grant paths: IdP groups, SaaS roles, direct ACLs, nested groups, ABAC policies, or inherited permissions.

**RBAC** helps define entitlements by function, such as `FINANCE_INVOICE_READER`. **ABAC** adds constraints on attributes and context, such as only accessing invoices with a matching `tenantId`, status `APPROVED`, and appropriate classification level. The two mechanisms often complement each other.

### Example Account and Permission Matrix

| Subject | Accounts Required | Automatically Granted Permissions | Permissions Not Granted by Default |
| --- | --- | --- | --- |
| New Finance employee | IdP, portal, finance app | Basic sign-in; read invoices within approved scope | Payment approval, full data export |
| New Sales employee | IdP, portal, CRM | Read customers in assigned region | Read customers across all regions or CRM administration |
| Infrastructure administrator | IdP, operations systems | Baseline permissions; privileged access via separate workflow | Permanent global admin merely upon having an account |
| Contractor with expiration date | IdP and apps per contract | Time-bound permissions, valid sponsor | Unbounded permissions past contract end date |
| Data sync workload | Service identity/connector scoped to workload | Narrow API scopes for integration | Employee account permissions or tenant-wide admin |

Having a created Finance account does not implicitly grant permission to view **all** Finance records. Backend/APIs must still enforce resource-level authorization: subject, action, tenant, object, timestamp, and policy conditions. Hiding UI elements does not replace this check.

### Separation of Duties (SoD)

When automatically provisioning accounts and roles, policies should detect conflicting permission pairs: one person **creating payment requests** and **self-approving them**, or **granting permissions to themselves** and **approving those permissions**. If a new role conflicts with old permissions, block or remove invalid permissions per the Mover workflow before enabling the new role.

## 9. Just-In-Time (JIT) Provisioning vs. Pre-Provisioning

Two common models:

| Model | When Is the Application Account Created? | Advantages | Controls Needed |
| --- | --- | --- | --- |
| **Pre-provisioning** | Before first sign-in, via SCIM/API/connector. | Proactively prepares accounts, groups, attributes, and controls effective dates. | Do not activate early; handle accounts prepared but never used. |
| **Just-In-Time (JIT)** | Upon user's first SSO sign-in; application creates local account from trusted assertion/token. | Reduces unused accounts; fast for supporting apps. | Only create when subject/tenant/claims are trustworthy; do not auto-grant broad access; govern offboarding fully. |

**JIT provisioning is not identity proofing.** A valid SSO assertion proves authentication results under a trust relationship, but the application must understand the identity source, token audience, account state, and authorization policy. If group/role claims are uncontrolled or stale, JIT can grant incorrect access.

**JIT also does not replace deprovisioning.** An application creating accounts on first login can retain local sessions/roles long after a user leaves; separate revocation and reconciliation channels are required.

Model selection depends on application capability, advance preparation needs, data sensitivity, and SLAs. **SCIM can be used to create/disable** alongside SSO for login; the two flows complement each other.

## 10. Account States and Activation Ordering

An account typically transitions through multiple states:

~~~mermaid
flowchart LR
    REQ["REQUESTED"] --> PRE["PREPROVISIONED / DISABLED"]
    PRE --> READY["READY_FOR_ENROLLMENT"]
    READY --> ACT["ACTIVE"]
    ACT --> SUSP["SUSPENDED"]
    SUSP --> ACT
    ACT --> REV["DEPROVISIONING"]
    SUSP --> REV
    REV --> RET["RETIRED / REVOKED"]
~~~

The model above is illustrative, not mandatory IdP/SCIM state names. In real deployments:

- **Account existing** differs from **account permitted to sign in**.
- **Account able to sign in** differs from **having business entitlements**.
- **Entitlement existing in IAM** differs from **target application enforcing the permission**.
- **Account disabled** differs from **sessions/tokens/API keys invalidated**.

For sensitive data, ensure prerequisites are completed before the account can access resources: policy-compliant identity proofing, effective date, MFA/authenticator enrollment, approvals, and device posture when required.

Each target system may interpret `active` or `enabled` flags differently; connectors must not assume SCIM `active=false` automatically clears all local sessions or out-of-band permissions.

## 11. Error Handling, Retries, and Multi-System Consistency

Provisioning rarely has a **single ACID transaction** spanning HRIS, IdP, SaaS applications, databases, and secret management systems. One step can succeed while another fails.

Example:

1. IAM successfully creates Lan's IdP account.
2. Connector successfully creates the SCIM User at Finance SaaS.
3. The command to add the `InvoiceReader` group times out.
4. It is unclear whether SaaS received the PATCH.
5. Resending without checking state can cause duplicate errors or corrupt state metrics.

Safe handling:

- **Persist per-target-operation state**: `PENDING`, `IN_PROGRESS`, `APPLIED`, `VERIFIED`, `RETRYABLE_FAILURE`, `BLOCKED`.
- **Retry with backoff, attempt limits, and jitter** for timeouts, HTTP 429, or transient errors; respect `Retry-After` when present.
- **Readback before retrying uncertain requests**, especially account creation POSTs or membership PATCHes.
- **Do not retry infinitely** on missing connector permissions, identity collisions, conflicting mappings, or missing approvals; escalate instead.
- **Protect event ordering**: use revisions/effectiveAt from the authoritative source so stale events do not recreate revoked access.
- **Do not auto-restore properly removed permissions** merely because a new target failed to grant access.
- **Ensure business-level idempotency**, preventing duplicate event processing and duplicate operations under concurrency.
- **Persist and reconcile actual state** to recover after worker/orchestrator restarts.

### Per-Target-System State Matrix Sample

| Target | Operation | State | Completion Condition |
| --- | --- | --- | --- |
| IdP | Ensure user exists, inactive | `VERIFIED` | Read back exact account ID and state. |
| Finance SaaS | Ensure SCIM user exists | `VERIFIED` | `subjectId` ↔ `User.id` mapping exists, attributes match. |
| Finance SaaS | Add approved group | `RETRYABLE_FAILURE` | Incomplete until membership and permissions readback. |
| Portal | Create baseline account | `VERIFIED` | Data and state read back. |
| IdP | Activate at effective time | `PENDING` | Awaiting activation date and conditions. |

The overall workflow should reflect **PARTIAL_FAILURE** until mandatory operations reach completion. Define which permissions are allowed to be used before other applications complete; no "onboarding complete" flag should bypass critical dependencies.

## 12. Reconciliation: Detecting Missing, Duplicate, and Out-of-Band Accounts

**Reconciliation** compares the **desired state** computed by IAM against the **actual state** read from each target system. It catches errors that event-driven operations miss:

- Account was never created even though the workflow reported the request sent.
- User has two records in the same SaaS due to POST retries.
- Role was manually granted by an admin outside IAM without approval.
- Account was locally deleted/edited, causing attribute drift or lost mapping.
- User went through Mover/Leaver yet retains permissions from old groups.
- Orphaned account lacking a valid subject/owner.
- Service account or personal token still active after the owner left the role.

~~~text
Desired:  subject person-4821
          finance-saas User.id = X
          active = true (after effective date)
          roles = {InvoiceReader}

Actual:   finance-saas User.id = X
          active = true
          roles = {InvoiceReader, FinanceAdmin}

Drift:    FinanceAdmin is an entitlement outside approved state
Action:   Block/escalate per policy, revoke excess permission, and re-verify
~~~

Do not blindly **overwrite the entire target account** upon encountering drift: legitimately owned target-side permissions or concurrent changes may exist. Maintain an **ownership matrix** specifying which attributes and entitlements IAM manages; actions on out-of-scope permissions must follow an approved process.

**Successful readback is not just HTTP 200.** Confirm account, attributes, roles, login state, and actual permissions match the target goal. For critical access paths, controlled authorization tests can supplement verification to confirm role/ACL enforcement.

## 13. Connecting Joiner–Mover–Leaver and the Account Lifecycle

Automated account creation is only the initial phase of **lifecycle governance**. Every created account must have defined **conditions for future updates and revocation**.

| Event | Impact on Account | Impact on Permissions | Critical Checks |
| --- | --- | --- | --- |
| **Joiner** | Create/link account, activate per conditions and effective date. | Grant baseline per role, approval, and MFA policy. | No mistaken accounts or premature permissions. |
| **Mover** | Keep stable ID, update attributes/groups and needed apps. | Remove old permissions, grant new ones, check SoD, expire exceptions. | Prevent privilege creep or sessions retaining old rights. |
| **Leaver** | Lock/disable then deprovision per policy at each system. | Remove groups/roles/ACLs, handle refresh tokens/sessions/API keys. | No residual access paths; preserve evidence. |
| **Rehire** | Reconcile old profile and create/link/reactivation policy. | Only grant permissions for the new relationship/position. | Do not auto-restore all old permissions. |
| **Rescinded hire** | Cancel prepared accounts, revoke bootstrap credentials. | No business entitlements activated. | Pre-hire accounts do not persist. |

### When Changing Roles

Creating an account in a new application can be part of a Mover event, but the system must **revoke old application permissions**. Adding Finance SaaS while keeping Sales CRM permissions causes privilege accumulation and SoD risks. Execution should prioritize resolving risky old permissions before opening conflicting new ones.

### When Leaving the Organization

Leaver workflows must disable created accounts; **SCIM `active=false` does not implicitly terminate all application sessions**. If a SaaS allows local logins or independent API tokens, additional handling is required. Retention policies may require preserving business data and audit trails without continuing to allow the former subject to sign in.

## 14. Provisioning Service Identities and Connectors

Automated account creation is not limited to employees. **Service accounts**, **service principals**, **managed identities**, or **workload identities** also require registration, authorization, and revocation workflows.

For example, an invoice synchronization service needs:

1. **Owner:** engineering team, business owner, application, and environment using the identity.
2. **Request/approval:** purpose, target systems, API scopes, data, and expected duration.
3. **Identity:** dedicated workload identity or trust boundary; never use an employee password.
4. **Authentication:** prefer managed identity/workload federation, short-lived tokens, or mTLS when appropriate; avoid shared long-lived secrets.
5. **Authorization:** least-privilege scopes, tenants, resources, and actions.
6. **Lifecycle:** rotation, reviews, compromise handling, and decommissioning when the workload stops running.

The **provisioning connector** itself is typically a service identity with privileges to create/delete accounts and assign groups across multiple applications. Therefore, a connector needs:

- Credentials protected in a vault or platform identity mechanism, never hardcoded in source/logs.
- Scopes restricted to the exact tenants, applications, and operations needed.
- Secret/credential rotation, anomalous access alerts, and audit logs.
- Separation of duties between mapping configurators, role approvers, and credential managers.
- Environment isolation: staging connectors must not arbitrarily receive production admin rights.
- Fast mechanism to revoke/disable the connector upon compromise, with a plan for in-flight work.

**Do not enforce interactive MFA on every request of an automated job** as done for human users. MFA is appropriate to protect human **administrators** of connectors/vaults; workloads need machine-to-machine authentication via appropriate mechanisms.

## 15. Data Model and Event-Driven Provisioning

The orchestrator should consume events with stable identifiers and sufficient governance metadata:

~~~json
{
  "eventId": "joiner-2026-2045",
  "eventType": "workforce.joiner.effective",
  "subjectId": "person-4821",
  "source": "trusted-hris",
  "revision": 7,
  "effectiveAt": "2026-12-01T00:00:00Z",
  "employmentStatus": "ACTIVE",
  "department": "FINANCE",
  "approvalRef": "approve-onboard-551"
}
~~~

**Illustrative data**, not a real event. Timestamps use UTC to avoid ambiguity; policies must convert HR effective timezones/dates accurately. `eventId` helps detect duplicates, while **revision and current state** prevent stale events from overwriting newer outcomes.

A desired-state record:

~~~yaml
subjectId: person-4821
sourceRef: trusted-hris
desiredRevision: 7
accountType: HUMAN
accessEffectiveAt: "2026-12-01T00:00:00Z"
targets:
  - application: workforce-idp
    accountState: ENABLED_AFTER_EFFECTIVE_AT
    roles:
      - EMPLOYEE_BASIC
  - application: finance-saas
    accountState: ENABLED_AFTER_EFFECTIVE_AT
    roles:
      - INVOICE_READER
    tenantScope: finance-vn
approvalRef: approve-onboard-551
policyVersion: joiner-policy-v4
~~~

The schema above **illustrates how to structure requirements**, not an actual SCIM/IdP configuration. Persist **source, revision, policy version, approval, and target mappings** so an automated action can be explained and reproduced.

### Attributes Needed in a Task Ledger

| Field | Reason |
| --- | --- |
| `subjectId`, `targetSystem`, `operation` | Uniquely identifies the work to perform. |
| `desiredRevision`, `policyVersion` | Avoids processing stale state by mistake. |
| `requestId`, `idempotencyKey` | Prevents duplicates and supports retries. |
| `targetAccountId` | Binds the actual ID assigned by the target system. |
| `status`, `attemptCount`, `lastError` | Tracks progress and orchestrates error handling. |
| `requestedAt`, `appliedAt`, `verifiedAt` | Measures latency and proves final impact. |
| `approvalRef`, `actor`, `correlationId` | Supports auditing and traceability. |

## 16. Java Pseudocode: Ensure Account Exists and Matches State

This snippet describes the **business contract**, not production-ready Java. Every adapter must validate data sources, API security, network failures, and concurrency according to target system characteristics.

~~~java
// Pseudocode: only accept authenticated events from authoritative sources.
ProvisioningResult handleJoiner(TrustedJoinerEvent event) {
    if (event.revision() <= eventLedger.latestAppliedRevision(event.subjectId())) {
        return ProvisioningResult.ignoredStaleOrDuplicate();
    }

    Identity identity = identityRegistry.resolveWithoutGuessing(event.subjectId());
    WorkforceState workforce = hrRepository.currentState(identity.id());
    Approval approval = approvalRepository.currentApproval(identity.id());

    if (!eligibilityPolicy.canProvision(identity, workforce, approval)) {
        return ProvisioningResult.blocked("not_eligible_or_approved");
    }

    DesiredState desired = provisioningPolicy.calculateDesiredState(
        identity, workforce, approval
    );

    for (TargetAccountRequest target : desired.targetsInDependencyOrder()) {
        // The ledger stores idempotency, state, and actual target IDs.
        ProvisioningTask task = taskLedger.ensureTask(
            identity.id(), target.system(), desired.revision()
        );

        try {
            // Never blindly POST if an older request timed out or account exists.
            TargetAccount actual = targetConnector(target.system())
                .findByTrustedMappingOrReconcile(identity.id(), task.targetAccountId());

            if (actual == null) {
                actual = targetConnector(target.system()).createPreprovisioned(
                    target, task.idempotencyContext()
                );
            }

            taskLedger.saveTargetAccountId(task, actual.id());
            targetConnector(target.system()).applyApprovedAttributesAndRoles(
                actual.id(), target, desired.accessEffectiveAt()
            );

            TargetAccount readback = targetConnector(target.system()).readById(
                actual.id()
            );
            if (!reconciliation.matchesExpectedState(readback, target)) {
                taskLedger.markNeedsReconciliation(task);
                continue;
            }

            taskLedger.markVerified(task);
        } catch (RetryableProvisioningException ex) {
            taskLedger.markRetryableFailure(task, ex.safeCode());
        } catch (AmbiguousIdentityOrPolicyException ex) {
            taskLedger.markBlockedForReview(task, ex.safeCode());
        }
    }

    // Re-check current state before activation, because HR may
    // change the start date or rescind the decision during sync.
    activationScheduler.activateWhenEligible(identity.id(), desired.revision());
    return provisioningReport.fromTaskLedger(identity.id(), desired.revision());
}
~~~

Properties required in real implementation:

- **Synchronize by revision and subject/target lock** so two workers do not create the account simultaneously.
- **Do not auto-modify another account** based solely on similar email or name.
- **Do not put unapproved permissions on an active account**; when an adapter does not support safe pre-provisioning, defer creation/granting until the effective time.
- **Do not catch generic exceptions and mark success**; uncertain failures require controlled readback/retries.
- **Separate permission granting from activation**, checking eligibility at actual execution time.
- **Do not treat a successful `POST` as completion:** read back the exact account/roles and report coverage gaps if the app lacks verification support.
- **Do not store real credentials in ledgers/logs**; adapters retrieve credentials via a secret manager or workload identity.

## 17. Audit and Operations: How Do We Know Provisioning Truly Succeeded?

A report stating only "created 10 accounts" does not reflect IAM quality. An evidence chain from **request source to target system** must be preserved:

| Evidence Group | Key Data | Audit Question |
| --- | --- | --- |
| Joiner source | Event ID, subject ID, HR source, effectiveAt, revision. | Who requested and since when is it effective? |
| Proofing/approval | Verification result, policy, approver, timestamp. | Why was creation and activation permitted? |
| Identity resolution | Canonical subject ID, HR/IdP/target account links. | Was there any mismatch or duplicate creation? |
| Desired entitlement | Roles, scope, policy version, tenant, expiration. | Which permissions should the account hold? |
| Provisioning request | Target, operation, request ID, attempt, state. | Which commands were sent where? |
| Target readback | Target user ID, active state, membership/roles, verifiedAt. | Did the application enforce it accurately? |
| Failure/retry | Safe error code, owner, deadline, remediation action. | Which steps remain incomplete? |
| Lifecycle changes | Mover/Leaver, revoke session, remove group, disable app. | Were permissions properly revoked later? |

Do not log **passwords, API keys, access tokens, refresh tokens, private keys, or unnecessary personal data**. IDs, HR attributes, and audit logs must have appropriate access controls, retention, encryption, and tamper-detection mechanisms.

### Metrics to Track

- **Provisioning lead time:** from when the request becomes eligible until each target reaches desired state.
- **First-day readiness:** percentage of Joiners having required accounts/permissions on their start date.
- **Partial failure rate:** percentage of events with incomplete or unreadback targets.
- **Duplicate/orphan account count:** number of duplicate accounts or accounts lacking a valid subject/owner.
- **Entitlement drift:** actual permissions differing from desired state.
- **Approval bypass incidents:** grants lacking approval or violating effective dates.
- **Reconciliation coverage:** percentage of applications/accounts reconciled with evidence.
- **Residual access after Mover/Leaver:** old permissions not yet finished revoking at target systems.

Separate **requestedAt**, **acceptedAt**, **appliedAt**, and **verifiedAt**. HTTP 200/201 codes on an API may only prove the operation was accepted, not that effective access is accurate.

## 18. Common Design Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Creating accounts directly from a self-submitted email. | Fake account or wrong person linkage. | Verify authoritative source, proofing, and approval. |
| Using email as the sole unique ID. | Duplicates, erroneous merges, or account re-creation on email change. | Canonical subject ID and stable target mappings. |
| Giving every Joiner admin rights by default. | Over-privileged access, SoD violations. | Baseline RBAC/ABAC and approvals for sensitive rights. |
| Treating account creation as active. | Access before start date. | Inactive pre-provisioning and conditional activation. |
| Retrying POST after timeout without readback. | Duplicate accounts or corrupted mappings. | Idempotency ledger and lookup reconciliation. |
| Trusting `externalId` is always a unique constraint. | Mismatched/overwritten accounts when SCIM server does not enforce it. | Verify server capabilities, store target ID, and check duplicates. |
| Creating accounts only at the IdP. | Target apps lack accounts or right roles. | Per-target orchestration and readback. |
| Evaluating roles only at the IdP. | Out-of-band ACLs, SaaS roles, DB permissions persist. | Entitlement source inventory and reconciliation. |
| Ignoring stale events arriving late. | Restoring access after Mover/Leaver. | Revisions, event ordering, and computing desired state from current source. |
| Connector using secrets in source code. | Exposure of mass account-provisioning privileges. | Vault/managed identity, rotation, and scoped access. |
| SaaS failure while reporting onboarding complete. | User lacks tools or holds skewed permissions. | Partial failure state, owner, retries, and verification. |
| JIT creates accounts without deprovisioning. | Accounts and sessions persist after termination. | Bind JIT to lifecycle; disable/revoke at application. |

## 19. Practical Scenario: Joiner in Finance

**Context:** Lan is hired into Finance, with an HR-approved start date. Mandatory applications are IdP, internal portal, and Finance SaaS. She only needs read access to approved invoices, not payment approval.

### Step 1 – Receive and Normalize the Event

IAM receives `subjectId=person-4821`, `effectiveAt=2026-12-01T00:00:00Z` along with source, revision, and approval. The registry checks that no account belonging to another person has conflicting links. Proofing and effective date are verified per policy.

### Step 2 – Compute Desired State

~~~text
IdP user                       CREATE / LINK, then ACTIVATE when eligible
Portal account                 CREATE / LINK with employee baseline
Finance SaaS user              CREATE / LINK
Finance INVOICE_READER         GRANT after approval/effective time
Finance PAYMENT_APPROVER       DO NOT GRANT
Sales CRM account              DO NOT CREATE
Privileged cloud administrator DO NOT GRANT
~~~

### Step 3 – Pre-Provision and Persist Mapping

The orchestrator creates the IdP account in a state without business access, persisting `IdP user ID`. The SCIM connector creates the Finance User with `active=false` if supported by the app, records `User.id`, and verifies the result. If an account already exists, the workflow only links it after proving the same subject.

### Step 4 – Activate and Grant Permissions

At the valid time, the system re-checks HR status, approvals, and MFA conditions. IAM activates the required accounts, adds the `InvoiceReader` group, and confirms the app received it. The Finance API still restricts Lan to reading invoices within her permitted tenant and status.

### Step 5 – Handle Errors

If SCIM times out while adding `InvoiceReader`, the task becomes `RETRYABLE_FAILURE`; IAM checks actual membership, retries safely, and does not report the Finance step complete until readback succeeds. If another Finance account is found with the same email but a mismatching `externalId`, stop to investigate, avoiding assigning rights to the wrong person.

### Step 6 – Verify and Monitor Lifecycle

The onboarding record is closed only when all mandatory targets are verified, entitlements match approvals, and no blockers remain. When Lan transfers departments or leaves, the same mappings and desired-state engine support removing rights, disabling accounts, handling sessions/tokens, and reconciling.

## 20. Minimum Test Suite

| Scenario | Expected Result |
| --- | --- |
| HR sends valid Joiner, proofing and approval complete, effective date reached. | Create/link account for right subject, grant only approved roles, and read back. |
| HR records profile before start date. | Only pre-provision inactive or hold per policy; no early business access. |
| User self-submits `department=Finance` in an untrusted request. | Do not self-grant access; use attributes only from authoritative sources. |
| Email collides with another person's account in SaaS. | Block linking/provisioning until verified; do not overwrite. |
| SCIM POST times out but user was created. | Lookup/readback by trusted mapping before retrying; no duplicates. |
| Same Joiner event arrives twice. | Idempotent, only one valid account and one desired entitlement set. |
| Joiner is rescinded after pre-provisioning. | Revoke prepared state, bootstrap credentials, and any generated access. |
| IdP account created successfully, Finance SaaS fails. | Workflow partial failure, with retry/escalation; do not report full completion. |
| SCIM user exists without groups. | Separate account creation from entitlements; do not infer permissions. |
| Out-of-band `FinanceAdmin` group granted outside IAM. | Detect entitlement drift; remediate via policy and owner. |
| New role conflicts with old permissions during Mover. | Prevent SoD window; revoke necessary old permissions before opening new ones. |
| Stale Joiner/Mover event arrives after new Leaver. | Do not reactivate account; use revision and current source. |
| User signs in via SSO but lacks permission to read another tenant's invoices. | Backend denies request despite valid account and session. |
| Provisioning connector token is compromised. | Ability to revoke/rotate, audit, and scope-limit to contain blast radius. |
| Terminated employee retains local session on JIT-created account. | Leaver workflow identifies and handles sessions/rights at target application. |
| Service account is no longer used. | Check dependencies, revoke credentials/roles, and close owner per policy. |

## 21. Knowledge Check

**Question 1.** Why can successful SCIM User creation not be treated as complete account provisioning?

**Answer:** Because activation state, identity mapping, groups/roles/ACLs, authentication enrollment, effective date, and actual permission readback remain. An account may exist yet be incomplete or hold wrong permissions.

**Question 2.** Are `email` and `externalId` always sufficient to uniquely locate an account in SaaS?

**Answer:** No. Email can change or be recycled; uniqueness and filtering support for `externalId` depend on the target system. A canonical subject ID, mapping to target account ID, and link verification are required.

**Question 3.** When an account creation request times out, why should `POST` not be resent immediately?

**Answer:** The first request may have been applied even though the response was lost. Readback, target ID matching, or reliable idempotency mechanisms are needed to avoid duplicates.

**Question 4.** Should automated account creation automatically grant administrator rights to all IT staff?

**Answer:** No. Entitlements must be based on specific roles, scopes, approvals, ABAC conditions, and segregation of duties; high privileges typically require separate workflows.

**Question 5.** Does JIT provisioning during SSO login replace SCIM and Leaver handling?

**Answer:** No. JIT can create a local account on first login, but revocation workflows, session handling, and entitlement updates still need to be designed. SCIM is a complementary synchronization mechanism.

**Question 6.** An HR event indicates an employee changed roles, yet the old IdP group has not been removed. What should IAM do?

**Answer:** Recalculate desired state, remove invalid entitlements, handle related sessions/tokens, reconcile at target systems, and record errors if revocation did not actually occur.

**Question 7.** Why must the HR source be re-checked at activation time even if the account was pre-provisioned?

**Answer:** Start dates, hiring decisions, or relationship statuses may change after the account was prepared. Activation must rely on current status and approvals, not just data from creation time.

---

**Takeaway:** Automated account provisioning is a **desired-state governance process**, starting from **trusted identity sources and approved access**, passing through **account creation/linking, entitlement assignment, and timely activation**, and ending with **readback and reconciliation across every target system**. A sound design handles duplicate events, network failures, role changes, credentials, and out-of-band permissions. Only then does account provisioning serve the full **Joiner–Mover–Leaver** lifecycle, maintain **least privilege**, and reduce residual access.
