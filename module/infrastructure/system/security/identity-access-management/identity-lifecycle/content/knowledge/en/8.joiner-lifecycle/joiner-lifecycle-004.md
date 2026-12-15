# Account Creation in the Joiner Lifecycle: From Verified Identity to Ready-to-Use Accounts

**Account creation / provisioning** is the step of establishing accounts for a **subject with a valid basis** inside the identity management system, Identity Provider (IdP), and the applications the subject needs to use. It is a vital link in the **Joiner lifecycle**: translating identity data and organizational onboarding conditions into manageable accounts, then associating them with role-appropriate, timely access.

In **Identity and Access Management (IAM)**, "successful account creation" is not just inserting a database row. The process must also determine the **right person**, **right employment relationship**, **unique identifier**, **right target systems**, **right activation state**, **appropriate permissions**, and **evidence that accounts were created where needed**.

This lesson belongs to the **Joiner lifecycle** chapter in the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, where onboarding sits inside the full **Joiner–Mover–Leaver** lifecycle: verifying identity, creating and activating accounts, granting permissions, reviewing during role changes, and revoking access when the valid relationship ends. Mechanisms including **IdP, SSO, SCIM, RBAC/ABAC**, auditing, and machine identity governance connect to account creation to prevent orphan accounts and residual access.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **identity**, **account**, **authenticator**, **role/entitlement**, and **access session**.
2. Identify prerequisites before creating accounts for employees, contractors, and partners.
3. Design an account creation workflow driven by authoritative data sources, stable identifiers, effective states, and clear ownership.
4. Explain the roles of **IdP/SSO**, **SCIM/API**, **RBAC/ABAC**, and target applications in onboarding.
5. Prevent duplicate account creation, misbinding to the wrong person, premature activation, overly broad default grants, and partial provisioning failures.
6. Verify that **accounts exist, have the right state, and are ready for valid duties**; preserve trails supporting Mover/Leaver.

## 2. Account Is Not Synonymous with Identity

One person may have a single **identity profile** yet multiple **accounts** across systems. For instance, employee Minh has profile `personId=P-1024`, an IdP account, a CRM account, a source-control account, and a training portal account.

| Component | Role | Example |
|---|---|---|
| **Identity** | Represents the subject and attributes identifying that subject | `personId=P-1024`, employee type, active status |
| **Engagement** | Basis of work and access timeframe | Sales department employee starting 01/03 |
| **Account** | Record managed by IdP or application for the subject to use services | `idpUserId=ID-88`, `crmUserId=CRM-503` |
| **Authenticator** | Evidence the user controls the account during login | Passkey, security key, MFA app |
| **Role/entitlement** | Permitted actions and resource scope | `crm.customer.read.region_south` |
| **Session/token** | State and credentials used across access requests | SSO session, application access token |

Key distinctions to remember:

- **Verified identity** does not mean accounts have been created in all applications.
- **Created account** does not mean the account is permitted to operate immediately.
- **Successful SSO login** does not mean the right business permissions are present.
- **Assigned permissions** do not guarantee the application received the change or old sessions updated.
- **Disabled IdP account** does not guarantee all local application accounts, sessions, and tokens have expired.

Therefore, IAM must manage the full **identity → account → entitlement** chain to know who owns each account, on what basis, and how to handle it when that person becomes a Mover or Leaver.

## 3. When Is Account Creation Permitted?

Account provisioning prerequisites must originate from an **authoritative source** and organizational policy, rather than an unverified email request.

Examples of sources:

| Subject Group | Common Data Source | Conditions to Confirm |
|---|---|---|
| **Employee** | HR system and official onboarding workflow | Approved record, start date, status, department/position |
| **Contractor** | Contractor/vendor management system (VMS), sponsor | Right individual, approved engagement, sponsor, duration, project |
| **Partner user** | Partner workflow and sponsor | Collaboration relationship, target recipient, sharing scope |
| **Service account** | Service catalog, technical request, and owner | Application, environment, technical owner, purpose, and duration |

**Identity proofing** builds trust about the human individual before binding an identity to accounts. **HR/contract data** determines whether that person is permitted to participate and what permissions they need. These two bases relate to each other but are not interchangeable.

Two milestones must be separated:

1. **Pre-provisioning milestone:** The system may create account records or prepare configurations before the start date if policy allows.
2. **Effective access milestone:** Only once eligible may the user log in or access work resources within the defined scope.

For example, HR supplies data one week before the start date. IAM can stage the account in an **inactive** state to prevent day-one delays, without accidentally opening login paths or granting production permissions ahead of schedule.

## 4. Input Data Required for Account Creation

The workflow must know **who**, **why**, **where**, **when**, and **who is accountable**. It is not necessary to copy every HR detail into every application.

| Attribute | Illustrative Example | Usage |
|---|---|---|
| Stable personal identifier | `personId=P-1024` | Links accounts belonging to the same person |
| Subject type | `employee`, `contractor` | Applies appropriate workflows/controls |
| Engagement status | `approved`, `active`, `ended` | Determines whether accounts may be activated |
| Effective timestamps | `startAt`, `endAt` (if applicable) | Timely activation and revocation |
| Display name | Nguyen Minh | Displayed to users, aids search |
| Login identifier | `userName` or assigned username | Unique within IdP/application scope |
| Valid contact email | Verified or organization-issued address | Notifications and workflow communications |
| Department, role, project | Sales; project A | Input to RBAC/ABAC permission calculation |
| Manager or sponsor | `managerId=M-17` | Approvals, reviews, and exception handling |
| Required applications | CRM, email, repository | Identifies provisioning targets |
| Event source and version | HR event and timestamp/version | Handles late updates and traceability |

**Minimal collection and sharing:** CRM may need employee ID, display name, role, and department; it does not need ID document photos or the entire HR dossier. IAM must restrict access to input data and limit exporting sensitive details to other applications.

### 4.1. Stable Identifiers Matter More Than Email

Email, display name, and department **can change**. Email should not be the unique person identifier across the entire lifecycle, because emails can be renamed, recycled per policy, or exist with multiple aliases.

Distinguish:

- **Internal identity ID:** Stable key representing the subject.
- **IdP account ID:** Identifier issued by the IdP for the account record.
- **Application account ID:** Local identifier returned by the application.
- **Username/email:** Mutable attribute with its own uniqueness rules.
- **External correlation ID:** Field used to map identity and accounts across systems, such as `externalId` if supported by SCIM.

Example mapping diagram:

~~~text
personId=P-1024
    |
    +-- IdP:  idpAccountId=ID-88
    |
    +-- CRM:  scimId=CRM-503
    |
    +-- Git:  appAccountId=GIT-209

Accounts may change email or display name,
while mappings are managed via stable identifiers.
~~~

Do not automatically bind an account sharing the same name or email to an onboarding identity without trustworthy grounds. If collisions or conflicts arise, run a **reconciliation and verification** process to prevent granting access to someone else's account.

## 5. Account Creation Flow in the Joiner Lifecycle

A controlled provisioning workflow involves multiple decision points, not just a single "create user" API call.

~~~mermaid
flowchart TD
    H["HR / VMS / authoritative source<br/>Approved Joiner event"] --> V{"Identity and engagement<br/>eligible?"}
    V -->|No| X["Hold / handle discrepancy<br/>do not activate access"]
    V -->|Yes| I["Create or link<br/>stable internal identity"]
    I --> C{"Suitable account exists?"}
    C -->|Yes, verified link| U["Update right account<br/>to desired state"]
    C -->|No| N["Create account in IdP"]
    C -->|Conflict/uncertain| Q["Halt auto-provisioning<br/>route to reconciliation"]
    N --> A["Configure state,<br/>auth, and baseline groups"]
    U --> A
    A --> P["Provision to apps<br/>SCIM / API / alternate workflow"]
    P --> R["Readback each target<br/>account + status + entitlement"]
    R --> S{"Result matches state<br/>and effective time?"}
    S -->|Yes| D["Mark readiness<br/>and notify user"]
    S -->|No| E["Log error, handle & reconcile<br/>do not report complete"]
    E --> P
    D --> L["Review, Mover, and Leaver<br/>in subsequent lifecycle"]
~~~

### Step 1 — Receive and Validate the Joiner Event

For example, HR sends an approved employee event with a start date. IAM verifies:

- Whether the event genuinely came from a trusted source.
- Whether the record meets identity proofing conditions and has no conflicts.
- Whether start date, status, and activation policy align.
- Whether mandatory fields for account creation are complete and consistent.
- If a contractor, whether sponsor and end date are valid.

Missing required data should lead to **pending/exception**, rather than guessing roles, emails, or expiration dates.

### Step 2 — Resolve Identity and Avoid Duplicate Accounts

Before issuing CREATE, the system must check whether the identity already exists or was previously active:

- Is there an identity record with the corresponding stable ID?
- Are there target accounts reliably linked to this identity?
- Is this person a former Leaver rejoining (**rejoiner**) or a completely new person?
- Is the existing account active, disabled, locked, or owned by another subject?
- Are there conflicts from duplicate emails/usernames or out-of-sync mappings?

**Do not create duplicates** simply because a Joiner event was resent. **Do not reactivate old permissions** just because a prior account was found: evaluate current conditions and recalculate the desired access package.

### Step 3 — Create or Update the IdP Account

The IdP typically manages authentication accounts, MFA policies, groups, and links to trusting applications. Depending on architecture, accounts may be created via API, HR connectors, IAM engines, or controlled admin actions.

Items to handle:

- Unique username, naming conventions, and collisions.
- `disabled` or `staged` status before eligibility for activation.
- Baseline groups/attributes used for SSO or access policies.
- How to enroll secure authentication methods when the user starts.
- Recording the **real account ID** returned by the IdP.

Do not log initial passwords in plaintext in logs, tickets, or emails. Prefer secure activation flows, proper authenticator enrollment, and never require sharing OTP codes.

### Step 4 — Provision Accounts to Target Applications

Some applications receive accounts via **SCIM**; others use proprietary APIs, directory connectors, or tracked manual workflows. Classify each application's capabilities:

| Application Type | How Account Is Established | What to Verify |
|---|---|---|
| SCIM-enabled app | Sync users/groups from IAM or IdP | Account created properly, `active` accurate, supported groups/roles right |
| App with custom admin API | Call API to create/modify users and permissions | Target ID, status, role, and error responses |
| App supporting only **JIT provisioning** | Creates account on first SSO login, if configured | Creation rule conditions, mapping, default permissions, and blocking early access |
| Legacy/manual app | Created by admins via tracked ticket/log workflow | Executor, effective date, permissions, and reconciliation result |
| App needing no local account | Uses federated identity claims as designed | Verify enforced permissions and access sessions/state |

**SSO is not an automatic account creation tool for every application.** SSO handles federated authentication; provisioning is a separate duty. JIT provisioning may delay account existence until first login, yet still requires controlling who may create, when, and with what default permissions.

### Step 5 — Verify Before Declaring Readiness

After creation commands succeed, IAM should **read back** application state. Verify:

1. The account exists and is linked to the right identity.
2. The account has the right active/inactive status for the current milestone.
3. Effective groups/roles and entitlements match duty scope.
4. No overly broad default groups or permissions exist relative to policy.
5. If the app requires first-time login or activation, that status is distinguished from account creation outcome.
6. Mandatory systems are complete, or errors are logged and routed to the right owner.

User notifications must distinguish **account created**, **pending permissions**, and **ready to use**. A successfully sent command only proves the request was accepted at one step, not end-to-end readiness.

## 6. How Does SCIM Support Account Creation?

**System for Cross-domain Identity Management (SCIM)** is a standard suite for representing and managing users/groups across systems. For supporting applications, the provisioning engine can create or update users and groups via API according to the app's specific capabilities.

Illustrative example payload for a SCIM User. Values below are dummy data; field handling and provisioning behavior must be verified against the target product.

~~~json
{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User"
  ],
  "externalId": "P-1024",
  "userName": "minh.nguyen@example.test",
  "name": {
    "givenName": "Minh",
    "familyName": "Nguyen"
  },
  "displayName": "Nguyen Minh",
  "emails": [
    {
      "value": "minh.nguyen@example.test",
      "type": "work",
      "primary": true
    }
  ],
  "active": false
}
~~~

In the example, `externalId` helps the sending system maintain mapping per agreed convention, while **the resource's `id` is assigned by the receiving system** upon creation. The `active=false` field expresses intent to keep the account inactive, though enforcement semantics, status mutability, group handling, and session revocation **depend on the application and configuration**.

A technical cycle may include:

1. Identify existing accounts via reliable mapping or supported lookup mechanisms.
2. Send CREATE request only if genuinely needing a new account.
3. Store the returned account ID and identity–target account relation.
4. Synchronize attributes and groups/roles within supported scope.
5. Read back the object to confirm status, linkage, and essential attributes.
6. Monitor errors, bounded retries, reconcile changes, and resolve conflicts safely.

**Do not assume all SCIM implementations behave identically.** Some apps do not fully support group updates, disabling, or deletion; some retain independent sessions/tokens. Verify **each target's provisioning and deprovisioning capabilities** during integration.

## 7. Role of RBAC and ABAC After Account Creation

A new account usually lacks sufficient business permissions. IAM must compute the **desired permission set** from confirmed data:

- **RBAC (Role-Based Access Control):** Assigns permissions via job roles, e.g., `sales_rep` or `finance_analyst`.
- **ABAC (Attribute-Based Access Control):** Applies conditions such as department, project, data region, environment, employment status, effective time, and access context.
- **SoD (Separation of Duties):** Prevents conflicting permission combinations such as both creating and self-approving a transaction.
- **JIT/temporary privileges:** Grants sensitive permissions only within approved windows and conditions when appropriate.

| Scenario | Can Account Exist? | Appropriate Permissions |
|---|---|---|
| Approved Joiner before start date | Can be staged per policy | Do not allow work access before milestone |
| Sales employee on day one | Yes | Basic access and CRM scoped to assigned region/duties |
| Employee not approved for company-wide export | Yes | No automatic broad data export permissions |
| Contractor on project A through contract end | Yes within valid term | Project A resource permissions, with clear expiry |
| Employee moving to a new role | Account may remain | Recompute new permissions and revoke old ones |
| Departed employee | Record may be retained per policy | Access paths requiring revocation must be invalidated |

**Account creation** and **entitlement provisioning** may be steps in the same workflow, yet must have separate statuses and evidence. Putting someone into an `all-users` group is not enough to verify that every effective permission of that group fits the individual.

### Example of Computing Desired Access

~~~python
# Illustrative pseudocode, not a production-ready policy.
def desired_access(identity, engagement, now):
    if identity.proofing_status != "approved":
        return set()

    if engagement.status != "active":
        return set()

    if now < engagement.start_at:
        return set()

    if engagement.end_at is not None and now >= engagement.end_at:
        return set()

    if engagement.role == "sales_rep":
        return {
            ("crm", "customer.read", engagement.region),
            ("crm", "customer.update", engagement.region)
        }

    if engagement.role == "finance_analyst":
        return {
            ("finance", "invoice.read", engagement.approved_scope)
        }

    return set()
~~~

This is **pseudocode illustrating permission calculation principles**. Real systems must handle multiple valid engagements, add-on access packages, SoD, data classification, state discrepancies, inherited permissions, and suspensions. **Authorization decisions at API/app layers** must still evaluate current conditions; merely hiding UI buttons is insufficient control.

## 8. Avoiding Duplicate Accounts and Misbinding

A common error is an onboarding event running twice, resulting in two accounts representing one person with inconsistent permissions. More dangerous is **misbinding someone else's old account** to a new identity due to a matching email or name.

### 8.1. Idempotency

A workflow should guarantee that reprocessing the same valid event **creates no extra accounts or permissions**. This can rely on source IDs, identity–target correlation records, idempotency keys, or application-supported account lookups.

~~~text
Joiner event E-1001, personId=P-1024

Run 1:
  identity P-1024 -> create IdP account ID-88
  identity P-1024 -> create CRM account CRM-503
  save mappings and readback

Run 2 (event redelivered):
  sees E-1001 already processed or mappings still valid
  verify/update desired state if needed
  DO NOT create ID-89 or CRM-504 just because event arrived again
~~~

If an API returns a conflict, do not assume an account with the same username belongs to the right person. Reconcile authoritative sources and reliable mappings before proceeding.

### 8.2. Late or Out-of-Order Updates

For example, a **Leaver** event is emitted later yet arrives at IAM before a queued **Joiner** event. If IAM processes unconditionally, a stale event can reactivate a revoked account.

Maintain **current state at the authoritative source**, reliable event versions or timestamps, and reconciliation rules before activating. When data conflicts, workflows should halt or route to exception handling rather than making arbitrary choices.

### 8.3. Rejoiner

Someone who left and returns may still have a disabled identity record and old accounts. Restoring an account may be possible if policy and systems support it, provided you:

- Re-verify the employment relationship basis and confirm the identity matches the right person.
- Check whether the old account still belongs to the same subject and can be safely reused.
- Recompute new permissions; never restore all old groups/roles by default.
- Evaluate authentication methods, recovery options, tokens, and contact info.
- Read back application state after activation.

## 9. Account States and Activation Model

Separate **business relationship state** from **technical account state**. Design example:

| State | Meaning | Transition Condition |
|---|---|---|
| `PENDING_SOURCE` | Missing approved data/basis | Source confirms validity |
| `STAGED` | Account prepared, access not yet opened | Activation milestone and security conditions met |
| `PROVISIONING` | Provisioning to IdP/applications | Readback result or error recorded |
| `READY` | Mandatory targets have proper accounts/permissions | Activate usage per policy |
| `ACTIVE` | Permitted for use and still meets conditions | Mover, suspend, Leaver, or expiration |
| `SUSPENDED` | Suspended per business/security request | Resolve basis for reopening or revocation |
| `DEPROVISIONING` | Revoking permissions/accounts | Reconcile per-system outcomes |
| `DISABLED` | Account disabled within applicable scope | Reopenable only via valid workflow |
| `ERROR` | One or more targets failed | Controlled retry/remediation |

This is a **reference business model**, not a standard SCIM or IdP state set. Applications may only support enabled/disabled or active/inactive; IAM must map states across systems and clearly describe composite states.

### Important Rules

**READY does not necessarily mean ACTIVE.** An account may be provisioned and verified before the start date yet still barred from login. Conversely, the IdP account may be active while a mandatory application lacks an account, leaving onboarding **incomplete**.

Nor should a `disabled` account be equated with "all permissions deleted." Upon transitioning to Leaver, individually inspect applications, groups, direct permissions, sessions, and tokens.

## 10. Error Handling, Retries, Rollback, and Partial State

Joiner workflows span multiple systems, so **there is no atomic transaction guarantee across the IdP and all applications**. Example:

~~~text
HR Joiner:         APPROVED
Identity record:   CREATED
IdP account:       CREATED
Email application: CREATED
CRM account:       FAILED (SCIM timeout)
Repository:        PENDING

Overall result: PARTIALLY_PROVISIONED
Must NOT report "Onboarding completed".
~~~

### 10.1. Controlled Error Handling

- Distinguish **transient errors** (timeouts, temporary service outages) from **data/conflict errors** (missing fields, duplicate username, conflicting mapping).
- Log **event ID, identity, target app, correlation ID, processing step, and current state**, avoiding credentials or sensitive documents.
- Retry only via idempotent mechanisms; check whether the prior request already created the account despite a response timeout.
- For errors that cannot self-heal, route to the app owner/IAM team and surface accurate status to helpdesk.
- After remediation, **read back account and permissions** instead of relying solely on the HTTP status of the submission.

### 10.2. Should Every Account Be Rolled Back If One Target Fails?

There is no universal answer. Rolling back or keeping accounts inactive depends on:

- Safety policies for partial onboarding.
- Dependencies among applications and eligibility for work.
- Account revocation/deletion capabilities on each target.
- Risk of deleting a valid pre-existing account.
- Audit retention and evidence requirements.

**Do not blindly delete an account just to "reset the system."** If the account was previously linked to the identity or serves another engagement, deletion can corrupt data. Define compensating actions based on **ownership and executed events**, then verify separately.

## 11. Security and Personal Data During Account Creation

Account creation is a sensitive point because one wrong mapping can open access to the wrong person. Practical controls include:

| Risk | Example | Control Approach |
|---|---|---|
| Creating accounts for ineligible people | Unverified or lacking onboarding decision | Proofing and authoritative-source gates |
| Duplicate or mislinked accounts | Two people with the same name share an account | Stable identifiers, conflict reconciliation, no pure-email matching |
| Early activation | Contractor enters production before contract date | `startAt`, inactive states, effective controls in apps |
| Overly broad grants | Every Joiner defaults into admin group | RBAC/ABAC, minimal baseline roles, exception reviews |
| Initial credential exposure | Password sent over email/ticket | Protected activation, appropriate authenticators and MFA |
| Provisioning channel attack | Privileged SCIM/API token leaked | Protect secrets, least privilege, rotation, and logging |
| Lack of traceability | Unknown who approved or when account was created | Audit by identity, event, policy, and target |
| Post-provisioning drift | IAM reports success while app never created account | Regular readback and reconciliation |
| Over-scoped data | Copying ID photos into every app | Attribute minimization, authorization, and retention limits |

For account creation endpoints, restrict the **provisioning service's** permissions on each application, secure connections and credentials, and control high-privilege operations. Operators should not use untraceable shared accounts to resolve every error.

## 12. Differences When Creating Service Accounts

A **service account / workload identity** is a machine identity with a different lifecycle than employee accounts, yet still bound by IAM principles: valid basis, owner, least privilege, duration, and revocability.

| Aspect | Human Account | Service Account |
|---|---|---|
| Subject | Verified individual | Application, workload, automated task |
| Authoritative source | HR, contract, sponsor | Service catalog, deployment system, technical owner |
| Auth mechanism | SSO, passkey, MFA per policy | Workload identity, certificate, machine token, or platform mechanism |
| Lifecycle | Individual Joiner–Mover–Leaver | Service creation, deployment, ownership change, decommission |
| Permissions | By human role and duty | By API, resource, environment, and task scope |
| Revocation | When relationship or duty ends | When workload stops, architecture changes, or credential is compromised |

For instance, a new DevOps engineer needs permissions to operate a CI/CD system. That **does not mean the engineer should directly use the service account's secret**. Machine identities should have dedicated owners and credential management workflows. If a contractor knew a secret during a project, Leaver may require rotating or revoking related credentials.

Service account creation should also avoid default cloud admin rights, non-expiring tokens when unnecessary, and ownerless accounts left behind after project teams disband.

## 13. Practical Scenario: Onboarding a Sales Employee

**Context:** Lan starts working in Sales on 01/06. HR has approved the record and identity proofing is valid. Lan needs email and CRM with read/update access to Southern-region customers, without needing to export all customers.

### 13.1. Expected Flow

1. HR emits a Joiner event containing a stable identifier, effective timestamp, department, and manager.
2. IAM validates data, resolves potential existing identities/accounts, and creates or links the record appropriately.
3. The IdP provisions an account for Lan. If prepared before 01/06, status must ensure work access remains closed until due.
4. IAM applies role `sales_rep` and scope `region=south`, without defaulting to `sales_admin`.
5. Email and CRM apps receive SCIM/API requests or approved integration flows.
6. IAM reads back accounts, statuses, and permissions on both targets; records any errors.
7. At the effective milestone, Lan enrolls a secure login method, accesses via SSO, and applications enforce permissions upon operations.
8. If CRM provisioning failed, the system surfaces a **pending/error** state for that specific app and provides a support path; never claim onboarding is complete.
9. When Lan moves to Finance, IAM recalculates Sales and Finance permissions; when Lan leaves, all accounts/permissions must be revoked and reconciled under Leaver.

### 13.2. Faulty Cases and Consequences

| Mistake | Possible Consequence | Remedy |
|---|---|---|
| Using email as unique key and finding an old account with the same email | Wrong person linked or unauthorized access transfer | Verify identity/account IDs and source |
| Defaulting all employees to CRM admin | Excessive privileges beyond need | Minimal baseline roles, controlled expansion |
| CRM creation fails yet IAM marks DONE | Newcomer cannot work, support struggles to diagnose | Track per-target status and readback |
| Activating before start date | Premature access opened | Separate pre-provisioning and effective milestone |
| Retry creates a second CRM account | Duplicate accounts, hard offboarding | Correlation mapping and idempotency |
| Only adding permissions on department transfer | Accumulation of old access | Full entitlement reconciliation |

## 14. Auditing and Measuring Account Creation Quality

For each Joiner event, you may need to record:

- Event ID, timestamp, event type, and emitting source.
- Stable identity, engagement, and policy confirming eligibility.
- Decision to create new or link an existing account, rationale, and who approved exceptions.
- List of targets, returned account IDs, statuses, and desired permissions.
- API/SCIM call outcomes and **readback results**.
- Completion time, errors, retries, handler, and final state.
- Subsequent linkage to Mover/Leaver events to audit residual access.

**Log security note:** This data must be protected; do not store passwords, secrets, session tokens, raw ID document data, or unnecessary sensitive details in logs.

Some metrics:

| Metric | Meaning | Measurement Trap |
|---|---|---|
| **Day-one readiness** | Ratio of Joiners with all mandatory apps ready at start | Counting only IdP accounts created is insufficient |
| **Time to provision** | Time from eligible milestone to target completion | Separate approval wait, sync wait, user activation wait |
| **Provisioning success rate** | Ratio of targets created/updated with accurate readback | HTTP 2xx does not always mean end-to-end success |
| **Partial failure rate** | Ratio of workflows with at least one failed target | Do not lump into "onboarding succeeded" |
| **Duplicate/conflict rate** | Ratio of events encountering mapping/account collisions | Analyze root causes; avoid fixing via auto-merge |
| **Least-privilege conformance** | Ratio of effective permissions matching approved permissions | Must inspect inherited groups/direct grants |
| **Orphan-account discovery** | Accounts lacking valid owner/identity/engagement | Must combine with Mover/Leaver review cycles |

No single SLA suits every enterprise. Internal targets should weigh risk, mandatory apps, automation level, and operational ownership. The key is to **measure actual usable permission outcomes**, not just count CREATE calls.

## 15. Technical Questions to Answer Before Implementation

**Q1: Should accounts be created the moment HR enters a new hire?**

*Pre-provisioning* is possible if the source is authoritative and policy permits, but **effective time** must be controlled. Creating a record early and opening access early are two distinct actions.

**Q2: If a user already has an application account, should it be reused?**

Only once that account is reliably linked to the right person's identity and policy permits. Review permissions, status, authenticators, and current engagement; do not identify solely by matching name/email.

**Q3: Do IdP and SSO automatically create every application account?**

No. Depending on the app, it uses SCIM/API, JIT provisioning, or manual operations. SSO primarily handles federated authentication; provisioning must be designed and verified separately.

**Q4: If one target fails, can IAM display "Completed"?**

Not if that target is a mandatory part of onboarding. Status must reflect partial failure with an owner and remediation step. You can distinguish ready apps from pending apps.

**Q5: Does a created account automatically receive the right permissions?**

No. Permissions must be calculated and applied via RBAC/ABAC, duty scope, time, SoD, and approved exceptions. Applications must still enforce authorization at the business layer.

**Q6: How does account creation affect Leaver?**

If Joiner fails to record **identity–account–target** mappings, Leaver easily misses local accounts, groups, and tokens. Design from day one must allow listing and revoking all access tied to an identity/engagement.

## 16. Self-Check Exercises

### Scenario A — Duplicate Joiner Event Delivery

HR sends the same account-creation event for An twice. On the first run, IdP created the account, but the response to IAM timed out. On the second run, IAM is about to call CREATE again.

**What should you do?**

Hint: Check mapping and actual state at the IdP, using event ID and stable identifiers to ensure idempotency. If account ownership is unclear, halt and reconcile; do not immediately create a second account just because of a timeout.

### Scenario B — Has IdP Account, Missing CRM Account

Binh logs in via SSO successfully, yet CRM says "User not found." Helpdesk tells Binh to reset their password.

**Where might the problem be?**

Hint: Distinguish IdP authentication from CRM provisioning. Check SCIM/API outcomes, account mapping, status, and JIT provisioning requirements if applicable; changing passwords usually will not fix a missing-account error.

### Scenario C — Contractor Account Prepared Early

Contractor C has an account prepared seven days before the contract begins. The account holds a group granting access to project documents immediately upon creation.

**What needs to change?**

Hint: Separate technical account readiness from effective permissions. Keep the account/policy in a non-access state until the valid milestone, and check actual in-app permissions and direct-share access.

### Scenario D — Rejoiner and Old Permissions

A former employee returns after one year. Their account still exists in a disabled state, containing groups from their old department.

**Should everything be reactivated?**

Hint: Do not auto-restore all permissions. Verify the right individual, new engagement, reactivation conditions, evaluate authenticators, recompute permissions for the new role, and re-verify targets.

## 17. Joiner Account Creation Implementation Checklist

- [ ] **Valid source:** Joiner event originates from HR/VMS or a recognized source, with an effective date and approved status.
- [ ] **Identity:** Identity is verified to an appropriate level with a stable key; old/duplicate accounts handled safely.
- [ ] **Engagement:** Employment relationship, sponsor/manager, position/project, and start/end milestones are defined.
- [ ] **Target accounts:** List of mandatory apps and account creation methods are clear (SCIM/API/JIT/manual).
- [ ] **State:** Pre-provisioning and activation are separated; before the milestone, out-of-policy usage is blocked.
- [ ] **Permissions:** RBAC/ABAC/SoD and least privilege apply to the right resources, scope, and timeframe.
- [ ] **Authenticator:** User has a secure path to activate the account, enroll MFA/passkey, and recover safely; no credential leaks.
- [ ] **Mapping:** Identity → account ID relationships are stored per application, not merely email/display name.
- [ ] **Idempotency:** Duplicate events or timeouts do not auto-create extra accounts; conflict errors are handled safely.
- [ ] **Readback:** Actual accounts, statuses, and entitlements are confirmed on every mandatory target.
- [ ] **Audit:** Source, event ID, decision, target, timestamp, outcome, and exception handler are recorded.
- [ ] **Readiness:** Users and helpdesk know which apps are ready and which are pending.
- [ ] **Lifecycle:** Mover can recompute access; Leaver can locate and revoke all related accounts/sessions/tokens.
- [ ] **Machine identities:** Service accounts have separate workflows, owners, credentials, and permissions, never used as shared human accounts.

**Key takeaway:** In the **Joiner lifecycle**, account creation is **a controlled workflow from valid identity and engagement to ready-to-use accounts across systems**. Quality is measured by **right person, right account, right time, right permissions, readback results, and end-to-end governability across Joiner–Mover–Leaver**. Good design at account creation allows IdP/SSO/SCIM and RBAC/ABAC to coordinate accurately, simplifies auditing, and reduces orphan accounts and residual access later on.
