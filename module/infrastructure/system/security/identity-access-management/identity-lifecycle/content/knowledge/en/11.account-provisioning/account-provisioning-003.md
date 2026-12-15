# Manual Account Provisioning: Processes, Controls, and Verification

In **Identity and Access Management (IAM)**, **manual account provisioning** is the act of an authorized operator using an administrative interface or approved procedure to create an account on a target system. This approach is typically applied when an application does not yet support **SCIM**, suitable administrative APIs, or automated provisioning connectors; occasionally it is used for special cases requiring controlled handling.

**Manual does not mean arbitrary access granting.** Every account must still be linked to the right identity, have business justification, receive the right permissions, maintain an audit trail of approvers and executors, be verified after creation, and continue to be governed when the subject changes roles or leaves the organization.

This lesson belongs to the **Account provisioning** chapter in the **Joiner–Mover–Leaver (JML)** identity lifecycle management module. The content connects HR data sources, identity verification, IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, reconciliation, and reducing residual access. The goal is to design an **operable and auditable** process for manual account creation, even when the IAM tool cannot directly act on the target system.

## 1. What Is Manual Account Provisioning?

An **account** is an entity managed by a specific application or platform: for example, an account in an ERP, CRM, directory service, source code management tool, or legacy operational system. One **identity** representing a human or workload can link to many different accounts.

In automated provisioning, a connector typically sends API/SCIM calls and receives results. In manual provisioning, the IAM system may create a **ticket or task**, while an application administrator opens the target UI to perform the operation. Despite manual execution, the decision on whether to grant the account must still originate from **authoritative sources, policies, and valid approvals**.

| Aspect | Manual Account Provisioning | Automated Provisioning |
| --- | --- | --- |
| Who creates the account at the target system? | Authorized administrator or operator, via UI/approved procedure. | Connector/IAM service via SCIM, API, or integration mechanism. |
| Inputs | Verified request, approval, and access plan. | Events, policies, and correspondingly controlled data. |
| Typical risks | Entering wrong identifier, skipping a step, over-assigning roles, forgetting to record results. | Wrong mapping, API failures, duplicate event processing, or incomplete sync. |
| Minimum evidence | Request/approval, executing actor, target account ID, entitlements, timestamp, readback. | Event/policy, API result, account mapping, and readback/reconciliation. |
| Lifecycle responsibility | Must have an owner to update, review, and revoke later. | Also must have an owner, monitoring, and reconciliation; automation does not guarantee 100% accuracy. |

**Example:** A legacy ERP application only has a "User Administration" screen. HR confirms a new employee; IAM calculates baseline access and generates a request; the application owner approves the required permissions; the ERP administrator creates the account, assigns the role, and records the **ERP account ID** alongside verification evidence. IAM then stores the mapping between the identity and ERP account to handle **Mover/Leaver**. If the application later supports SCIM, the process can be automated while preserving controls and history.

### 1.1. Distinguishing Related Concepts

| Concept | Key Question | Should Not Be Equated |
| --- | --- | --- |
| **Identity enrollment** | Has the identity been verified and a profile established for the right subject? | Having an identity does not mean having accounts in all applications. |
| **Account provisioning** | Has the account at the target system been created/updated for use? | Having an account does not mean having all needed permissions. |
| **Entitlement provisioning** | Which roles, groups, licenses, or permissions were granted? | Can occur simultaneously with or after account creation. |
| **Authentication (AuthN)** | How does the subject prove identity at sign-in? | SSO/MFA does not independently decide business entitlements. |
| **Authorization (AuthZ)** | Is the action on the resource permitted? | Account existence does not automatically permit all actions. |
| **Reconciliation** | Do actual account and permission states match desired state? | "Clicked Save" is not proof that permissions are accurate. |
| **Deprovisioning** | How are permissions/accounts revoked, disabled, or deleted per policy? | Locking the account at the IdP does not necessarily lock all app login paths. |

**Note on the term "manual":** a **manually created** account can still sign in via **SSO**. Conversely, an application using SSO does not necessarily have automated account creation. If an application supports **Just-in-Time (JIT) user provisioning** on first sign-in, user creation can occur automatically in the app; that is a different mechanism from manual account provisioning. **JIT user provisioning** also differs from **JIT privileged access** (granting temporary elevated privileges).

## 2. When Is Manual Account Provisioning Needed?

Common situations:

1. **Legacy applications** that only support user creation via an administrative UI, lacking SCIM/account management APIs.
2. **Automated connector not yet ready**, yet the organization still must deploy approved access within a controlled scope.
3. **Specialized permissions** requiring additional checks before account activation, such as financial applications, operational systems, or sensitive admin platforms.
4. **Low volume with clear ownership**: an app with few users and a tightly governed manual creation/revocation procedure.
5. **Exception cases** such as contractor accounts, technical accounts with specific justifications, or system transition periods.

When manual execution is needed, evaluation must consider the **entire lifecycle**, not just creation effort. An application might have only a few Joiner requests per month yet generate many Movers, Leavers, group changes, and access reviews; lacking an owner for subsequent steps increases residual access.

### 2.1. Cases Requiring Greater Caution

- **Privileged accounts:** require appropriate approval authority, credential protection, session controls, and revocation capabilities commensurate with risk.
- **Applications managing sensitive data:** roles should bind to resource scopes, data/application owner approvals, and SoD checks where relevant.
- **Accounts with local authentication:** creating the account also creates an independent login path; passwords, MFA, lockouts, and sessions must be managed independently of the IdP.
- **Shared accounts:** hard to attribute actions to individuals; prefer individual accounts, using shared accounts only with justification and compensating controls.
- **Service accounts:** must have a workload identifier, owner, purpose, permission scope, secret issuance/revocation mechanism, and dedicated lifecycle.
- **Emergency access:** "urgency" cannot justify skipping logging, monitoring, access restrictions, and post-event review.

## 3. Input Prerequisites Before Creating an Account

Administrators should only act when the request has sufficient justification and reconcilable data.

| Information Group | Required Content | Purpose |
| --- | --- | --- |
| **Subject** | Identity ID, subject type (employee, contractor, workload), appropriate HR/contractor reference. | Identifies the exact person or system owning the account. |
| **Authoritative source** | Relationship status, start/end dates, or access grant decision. | Prevents creating or activating accounts before authorized. |
| **Target application** | System name/ID, tenant, environment, account type. | Avoids creating in the wrong production/test environment or wrong tenant. |
| **Business purpose** | Work to perform, sponsor/manager, request or ticket ID. | Establishes rationale for the account and accountable person. |
| **Desired entitlements** | Specific roles/groups/licenses/scopes, duration, RBAC/ABAC conditions. | Constrains access per least privilege. |
| **Approval** | Authorized approver, decision, timestamp, exceptions/SoD if applicable. | Proves access was validly granted. |
| **Account details** | Username rules, existing account keys, SSO linking and MFA requirements. | Avoids duplicates or mislinking people. |
| **Handover plan** | Permitted access start time, invite/activation method, support owner. | Prevents opening sign-in paths before prerequisites are met. |
| **Lifecycle plan** | Mover/Leaver handling process, expiration date, and verification method. | Ensures the account is not forgotten after creation. |

The **authoritative source** is not necessarily a single system for all attributes. HRIS may be authoritative for employment status, a vendor management system authoritative for contractor engagements, and the application owner authoritative for sensitive ERP roles. The process must specify which field comes from where.

### 3.1. New Hires Without an Employee Identifier Yet

If HR has not yet issued an employee number, IAM can use an **internal identity ID** or approved reference to track the pending request; do not assign a shared placeholder code to multiple people. An **inactive** account can be prepared per policy, but activation and permission granting must rely on effective conditions.

Do not rely solely on name, email, or phone number to conclude an existing account belongs to the right person. When duplicates are found, check **account correlation** based on keys and evidence recognized by the organization.

### 3.2. Reference Responsibility Matrix

| Activity | Typical Executor | Accountability to Define |
| --- | --- | --- |
| Confirm new hire/contractor | HR or sponsor within scope. | Owner of HR/contract record. |
| Determine need and roles | Manager, business owner. | Owner of business permissions and access scope. |
| Approve sensitive access | Application/data owner and stakeholders per policy. | Authority over that entitlement. |
| Manually create account | Authorized application admin/operator. | Operational owner and specific executor. |
| Verify creation/permissions | Another operator, IAM, or independent reviewer per risk. | Person responsible for accepting completion evidence. |
| Review, revoke, remediate errors | Application owner, IAM, service desk, security depending on task. | Process owner and each target's owner. |

This is an illustrative role split, not a mandatory RACI. For sensitive accounts, separate the **requester**, **approver**, **executor**, and **verifier** in alignment with **Segregation of Duties (SoD)** requirements. Someone operating in the UI must not self-grant approval authority merely because they hold technical admin rights.

## 4. End-to-End Manual Account Creation Process

~~~mermaid
flowchart TD
    A["HRIS / sponsor: Joiner or access request"] --> B["IAM verifies identity, status, effective date"]
    B --> C{"Account already exists?"}
    C -->|Yes, matches| D["Link account; review permissions needing change"]
    C -->|Yes, uncertain| E["Stop and resolve duplicate / conflict"]
    C -->|Does not exist| F["Compute needed rights, owner, and duration"]
    F --> G{"Policy, approval, SoD pass?"}
    G -->|No| H["Await approval / reject"]
    G -->|Yes| I["Create ticket with scope and activation conditions"]
    I --> J["Operator creates account in application"]
    J --> K["Assign minimal roles, configure proper authentication"]
    K --> L["Read back account ID, state, and entitlements"]
    D --> L
    L --> M{"Matches desired state?"}
    M -->|No| N["Assign owner to remediate, update ticket"]
    N --> L
    M -->|Yes| O["Persist binding, audit evidence, close request"]
~~~

### Step 1 — Intake and Verify the Request

A valid ticket must tie to an HR event, access request, or approved task. Verify **identityId**, source, active relationship, activation time, and target application. If data conflicts, the operator must return it to **needs verification** rather than guessing.

For example, HR recorded an employee starting October 1; on September 25 the support team requests preparing ERP. The account can be created in a locked/pending state if the platform allows, but transactional permissions must not be opened before the effective date merely because the ticket was created.

### Step 2 — Check Existing Accounts and Prevent Duplicates

Before clicking **Create User**, look up by permitted criteria: stored target account ID, HR/IAM-linked identifier, current username, and application account history. Classify the result into one of three cases:

1. **Exists, confidently linked:** update mapping and permissions if needed; do not create a second account.
2. **Does not exist:** proceed with creation per username and tenant rules.
3. **Similar record exists or unclear owner:** pause and route to identity collision handling; do not merge or grant permissions to an unverified account.

Many applications lack a unified key with the IdP. Therefore, persist **identity ID + target system + target account ID** as a binding after the operation. Username/email can change and be recycled, and should not be the sole basis for risky decisions.

### Step 3 — Determine Entitlements and Approvals

Before creation, explicitly document the desired permission set. Distinguish:

- **Baseline access:** basic permissions permitted for auto-grant under approved policy.
- **Business role:** business responsibility used to select permissions.
- **Technical entitlement:** application-specific group/role/license/permission.
- **Temporary/exception access:** access with justification, owner, expiration time, and additional checks.
- **Privileged access:** sensitive administrative rights, usually needing stronger protection/monitoring.

**RBAC** binds permissions to roles; **ABAC** may additionally evaluate unit, location, project, sensitivity level, and context at execution time. Manually created accounts must still fall within general RBAC/ABAC policy. If the operator does not understand how the application maps roles to permissions, they should require the application owner to confirm before selecting a broad role.

**SoD** may prevent one person from holding both payment creation and approval rights. Checks should examine **existing permissions across related applications**, not just the role being granted in the ticket.

### Step 4 — Create the Account in the Right Application and Environment

The assigned operator enters the admin UI for the **exact tenant/environment** and follows a governed runbook. Key assurances:

1. Select the exact account type: human, contractor, service, or privileged per application capabilities.
2. Enter verified identity information, using usernames per approved rules; avoid using email as an immutable identity key.
3. Link to **IdP/SSO** if the application is configured to support it and the process requires it; verify subject/account mapping.
4. Choose a status matching the effective date, such as disabled/staged for pre-prepared accounts if supported.
5. Assign **roles, groups, and data scopes** matching the approved decision; do not leave overly broad default roles unexamined.
6. Record the **target account ID** returned or displayed by the application, operation timestamp, and operator identity.
7. Do not send sensitive credentials into unprotected tickets/chat/email; use user invitation mechanisms or appropriate credential provisioning channels.

In many products, creating a user automatically assigns default roles, licenses, or permissions. Therefore, **before clicking save** and **after saving**, check default groups/roles. Never treat "the creation screen only has one checkbox" as proof that the app does not auto-grant extra rights.

### Step 5 — Configure Secure Sign-In Paths

**Two different sign-in models require separate controls:**

| Model | Items to Check |
| --- | --- |
| **SSO via IdP** | Does the application account link to the right person's subject? Does the user have MFA/AuthN policy at the IdP? Does the app have an independent local login that must be locked or monitored? |
| **Local authentication at the app** | Is the invitation/activation or credential setup mechanism secure? Is MFA supported/enforced? Who is responsible for password resets, lockouts, sessions, and credential revocation? |

Prefer **time-limited invitation/activation links** or self-service password setup via official channels when supported. If the system forces a temporary password, generate it under a strong policy, transmit over a secure channel, require change on first use if possible, and delete/restrict unnecessary copies. **Never record temporary passwords, secrets, API keys, or full tokens in tickets** as proof of account creation.

**MFA** should apply according to sensitivity and application capability. An account created without enrolling mandatory authentication factors can remain in an **awaiting onboarding completion** state rather than being considered ready for use.

### Step 6 — Read Back from the Application and Verify

The verifier must confirm the **actual state** from a trustworthy source in the target system:

| Verification Item | Question |
| --- | --- |
| **Account identity** | Do target account ID and username link to the right IAM identity? |
| **Status** | Does account active/disabled/staged state match the effective date and decision? |
| **Role/group/license** | Exact desired permissions? Any unapproved default roles, inherited rights, or direct grants? |
| **Data scope** | Are view/edit rights limited to the exact unit, customer, environment, or resource? |
| **Login path** | Is SSO/local login configured properly; are MFA and activation requirements met? |
| **Expiration** | If contractor/temporary access, is expiration date or revocation task recorded? |
| **Evidence** | Who executed, who verified, when, and what evidence confirms the outcome? |

For sensitive permissions, someone other than the operator may perform independent verification per policy. Screenshots can assist, but should minimize personal data/secrets and prefer status logs/exports with clear timestamps, account IDs, and sources if tools allow.

**Note:** "Save successful" only indicates the application accepted the operation. It does not prove all permissions were applied correctly or that the account is blocked in the right state. If the system processes asynchronously, read back after synchronization stabilizes under defined conditions.

### Step 7 — Record Binding, Complete, and Hand Over to Lifecycle

After verification:

- Persist the **IAM identity ID → application/tenant → target account ID** mapping with effective state.
- Record granted entitlements, approval basis, application owner, start/end dates, and **correlation/ticket ID**.
- Record verification results at the target, remaining errors, or approved exceptions.
- Ensure the account appears in the inventory source to handle **Mover/Leaver** and **access reviews**.
- Close the ticket as **verified complete** only when mandatory criteria are met.

A manually created account absent from IAM inventory poses an **orphaned account** risk: later it becomes impossible to tell whom the account belongs to for revocation.

## 5. Ticket and Evidence Templates for Manual Operations

Below is an **internal illustrative schema**, not a fixed SCIM or API standard. In real systems, fields must follow organizational policy and service desk/IAM capabilities.

~~~yaml
requestId: IAM-REQ-4821
requestType: MANUAL_ACCOUNT_CREATE
source:
  system: HRIS
  eventId: JOINER-2026-1284
identity:
  identityId: person-2048
  subjectType: HUMAN
  employmentStatus: PRE_START
target:
  application: LegacyFinanceERP
  tenant: VN-PROD
  requestedAccountType: STANDARD_USER
businessNeed:
  requestedBy: manager-731
  purpose: Read assigned financial reports
  effectiveAt: "2026-10-01T08:00:00+07:00"
access:
  roles:
    - FINANCE_REPORT_READER
  scope: VN-FINANCE
  needsMfa: true
approval:
  policyRef: finance-access-policy-v4
  applicationOwner: owner-finance-erp
  decision: APPROVED
  approvalRef: APR-3512
workflow:
  status: READY_FOR_OPERATOR
  assignedOperator: app-admin-29
  requireReadback: true
  requireAccountBinding: true
~~~

IDs, dates, and roles are purely illustrative. Tickets should not contain copies of proofing documents, passwords, or personal information unnecessary for the operator. If the request is modified after approval, verify **whether the approval still covers the modified role/scope**; do not use an old approval to legitimize broader new permissions.

### 5.1. Example Completion Record

~~~json
{
  "requestId": "IAM-REQ-4821",
  "outcome": "VERIFIED",
  "identityId": "person-2048",
  "target": {
    "application": "LegacyFinanceERP",
    "tenant": "VN-PROD",
    "accountId": "erp-user-90018",
    "accountState": "ACTIVE",
    "observedRoles": ["FINANCE_REPORT_READER"],
    "observedScope": "VN-FINANCE"
  },
  "execution": {
    "operatorId": "app-admin-29",
    "executedAt": "2026-10-01T08:02:00+07:00",
    "method": "ADMIN_UI"
  },
  "verification": {
    "verifierId": "iam-reviewer-08",
    "verifiedAt": "2026-10-01T08:05:00+07:00",
    "status": "MATCHED_APPROVED_ACCESS"
  },
  "references": {
    "approvalId": "APR-3512",
    "auditEvent": "ERP-AUDIT-1184"
  }
}
~~~

This is **illustrative result data**, which may be aggregated from the ticket and target logs; the ERP app does not necessarily export this exact JSON object itself. The **observedRoles** field proves permissions were checked, while **accountId** serves reconciliation and future revocation.

### 5.2. Workflow States That Should Be Distinguished

| State | Meaning | Can Close as Provisioned Complete? |
| --- | --- | --- |
| **REQUESTED** | Request received but checks incomplete. | No. |
| **PENDING_APPROVAL** | Awaiting authorized approval. | No. |
| **READY_FOR_OPERATOR** | Data and approval valid; operator assigned. | No. |
| **IN_PROGRESS** | Operator is executing; may be partially created. | No. |
| **PENDING_ACTIVATION** | Account may exist but effective date not reached/MFA incomplete. | No, if activation conditions are mandatory. |
| **PENDING_VERIFICATION** | Operation entered; account/entitlements not yet read back. | No. |
| **FAILED / NEEDS_REMEDIATION** | Error occurred or actual state mismatches. | No; must have owner and remediation action. |
| **VERIFIED** | Account, permissions, state, and evidence match required checks. | Yes, per process closure criteria. |
| **CANCELLED / REJECTED** | Request no longer valid or denied. | Close with rejection/cancellation reason; do not report provisioned. |

Separate **account creation outcome** from **entitlement granting outcome** if the product allows step-level tracking. For example, an account was created but the role failed to assign; leaving an overall status of "Success" conceals unresolved errors.

## 6. Relationship to IdP, SSO, SCIM, and Authorization

### 6.1. SSO Does Not Mean an Application Account Exists

An **Identity Provider (IdP)** authenticates a user and can issue a SAML assertion or OIDC ID token to a trusting application. **Single Sign-On (SSO)** is the mechanism/flow enabling access to multiple applications based on centralized sign-in credentials.

An ERP supporting SAML login yet **not supporting SCIM** may still require an administrator to **pre-create the user in the ERP** and map it to the IdP's subject/NameID. If the ERP username does not match the identity configuration, the user may sign in to the IdP successfully yet be rejected by the application or mapped to the wrong account.

Thus, a manual account creation step must verify the **identifier the application uses to bind SSO**, rather than assuming it equals email or employee number. When changing usernames, domains, or IdPs, preserve historical mappings and re-verify.

### 6.2. SCIM Handles Provisioning, Not Automatic Permission Approval

**SCIM 2.0** provides a User/Group model and protocol for managing identities across systems. An app lacking SCIM support may require manual operations or custom APIs. If only **part** of the functionality is supported by SCIM, an organization may automate User creation while manually assigning certain entitlements; each step must have its own owner and evidence.

SCIM does not replace the IAM **decision engine**. A user existing in SCIM does not prove the business owner approved permissions. Conversely, a SCIM error does not authorize an operator to manually create an account out-of-band without checking existing records, as the app might have created the user while the response was lost.

### 6.3. RBAC/ABAC and Default Permissions

- **RBAC:** assigns predefined roles per job responsibilities, e.g., "Finance Report Reader".
- **ABAC:** the application may further evaluate department, resource owner, tenant, or data sensitivity when the user acts.
- **Least privilege:** grant only the needed permissions and scope for the exact duration.
- **SoD:** evaluate role combinations that create conflicts, such as someone both creating and self-approving payments.
- **Access review:** after granting, owners periodically certify that access is still needed.

When manually creating accounts, admins are tempted to pick a "Power User" role because it guarantees functionality works. This can exceed approved access. If the smallest role fails business needs, the process must log the missing permission and request an expansion decision per policy, rather than self-elevating privileges and forgetting to revoke them.

### 6.4. Manual Provisioning Does Not Remove Deprovisioning Obligations

An account not created via SCIM **must still be visible to IAM**. When HR reports an employee leaving, the process must generate a disable/revoke task for that exact account. Governing only automatically created accounts leaves manual accounts as residual access paths.

## 7. Joiner–Mover–Leaver Lifecycle with Manual Accounts

### 7.1. Joiner: Create Accurately and Activate Only When Eligible

The Joiner process must verify the person/relationship, select required accounts per role, approve special permissions, create accounts, and configure authentication. If the start date has not arrived, **staged/disabled** is preferred when supported by the system and required by policy. If pending states are unsupported, an owner-approved plan to prevent early access is needed, such as executing creation close to the effective date.

**Verification goal:** no duplicate accounts, username belongs to the right identity, entitlements match approval, and the app can authenticate via the expected flow once activated.

### 7.2. Mover: Retain Account While Updating Permissions

When a user transfers from operations to finance, many apps keep the same account ID; **permissions inside the account** must be updated. For manual apps, IAM must create a ticket:

1. Identify old permissions to remove and new permissions to grant per business role/ABAC.
2. Check SoD conflicts and approve sensitive new permissions.
3. Remove old groups/roles/direct entitlements at effective time, checking alternative grant paths.
4. Grant approved new permissions, avoiding premature grants that create conflicts.
5. Read back the actual permission set; close Mover only when all mandatory targets match policy.

**Creating another new account** for the same person solely due to a role change can create unmanaged accounts or retain old rights. Deciding to create a separate account must rely on segregation-of-duties and application-specific policies.

### 7.3. Leaver: Revoking Manual Accounts Is Also Mandatory

When HR or sponsor confirms relationship termination, IAM must identify all related accounts, including **applications without automated provisioning**. For each target, create tasks per policy:

- **Disable/lock account** to block new sign-ins; verify state.
- **Revoke entitlements** or remove groups/access rights per application contract.
- **Revoke sessions/tokens/credentials** when mechanisms and requirements exist, noting local logins may be independent of the IdP.
- **Handle ownership and data** per handover, retention, and subsequent deletion policies.
- **Reconcile and preserve evidence**: executor, effective time, target outcome, errors, and remediation tickets.

**Disabling an account at the IdP does not guarantee disabling local accounts in the ERP.** SSO may have active sessions; some apps permit local password fallback. For leavers, examine actual access paths to determine appropriate revocation steps.

### 7.4. Contractor Accounts and Access Expiration

Contractors usually have a **sponsor**, contract, and separate expiration date. Manual accounts must have an owner and expiration/renewal tasks. If the app lacks automatic user expiration, IAM must schedule revocation and pre-expiration alerts rather than leaving active status indefinitely.

If a contractor is extended, the new request requires a valid decision and clear duration. **Extending an account** does not implicitly extend all prior privileges.

## 8. Service Accounts, Privileged Accounts, and Exception Cases

### 8.1. Manually Created Service Accounts

A legacy system may require a **batch-reporter** account to run periodic jobs. Do not assign a developer's employee identifier as if the workload were an employee. The profile needs:

| Attribute | Example | Meaning |
| --- | --- | --- |
| Workload/service ID | batch-reporter | Identifies the workload using the account. |
| Owner/team | reporting-platform | Team responsible for the lifecycle. |
| Purpose | Export internal reports nightly | Basis for evaluating permissions. |
| Target resource | legacy-erp/report-api | Limits access scope. |
| Entitlement | REPORT_READ_ONLY | Avoids using admin roles for data-reading jobs. |
| Credential handling | Vault or appropriate workload identity mechanism | Avoids storing passwords/secrets in source code and tickets. |
| Review/expiry | Per risk policy and service lifecycle | Detects unused accounts. |

When an owner changes roles or leaves, transfer ownership, evaluate who previously knew the secret, and rotate credentials if needed. Do not delete a service account serving an active workload merely because an individual owner left; nor leave an account ownerless.

### 8.2. Privileged and Break-Glass Accounts

For administrative accounts, clearly establish:

- Is there justification for a separate account and elevated privileges?
- Who approves, who executes, and who independently verifies?
- Can **PAM/JIT privileged access** be used to reduce standing privileges?
- Are session limits, audit recording, MFA, or credential controls in place?
- When the duration or emergency ends, who revokes/rotates credentials and verifies?

**Break-glass accounts** must serve emergency situations under special procedures, with owners, scope, logs, and post-use reviews. Do not routinely use emergency procedures as a bypass to create normal accounts without approval.

### 8.3. Shared Accounts and Attribution

If multiple people use one account, application logs may record only the shared account name. This undermines **accountability**. Prefer personal accounts; if unavoidable, apply measures such as a PAM broker, per-session approval, logging who checked out access, time limits, and session monitoring per policy.

## 9. Error Management, Duplicate Tasks, and Partial Results

Manual account creation is particularly prone to **partial completion**: user created but role unassigned, MFA incomplete, or two operators picking up the same request.

### 9.1. Preventing Duplicate Operations

Before re-acting after an error or lost session:

1. Read the current ticket and confirm status, owning operator, and event/request ID.
2. Check directly whether the target account already exists; do not re-create simply because the UI did not show a success message.
3. If the account exists, verify identity binding and permission state; proceed with missing parts.
4. Only if the account does not exist, create it under valid approval.
5. Clearly record retry events and results; do not erase trails of prior operations.

To reduce race conditions, each request should have **one active operational owner**, proper locking/claim markers, and a handover process when reassigning. Account correlation must be checked in the right application/tenant, not solely by username.

### 9.2. Handling Errors Based on Actual State

| Error / Finding | Appropriate Action |
| --- | --- |
| Missing or wrong-scope approval | Halt access grant; route for valid approval. |
| Duplicate username or suspected other person's account | Do not create new/overwrite; investigate identity/account linking. |
| Account created but wrong role assigned | Remove/fix unapproved permissions and verify; log audit/incident if needed. |
| Account created but MFA cannot be enabled yet | Keep restricted/locked state if needed; monitor until condition is met. |
| Account not visible after clicking Save | Check target system and audit logs before attempting creation again. |
| Ticket cancelled after user was created | Evaluate/revoke newly created account and entitlements; persist result. |
| HR modifies start date or changes role | Re-evaluate approval, account status, and roles before activation. |
| Unable to disable account on Leaver | Raise risk alert, owner handles, apply feasible access-blocking controls, and verify post-remediation. |

A SaaS system and service desk do not automatically share an **atomic transaction**. If step two fails, step one changes cannot be implicitly rolled back. The process needs distinct states for completed actions, actual state, and controlled **compensating actions**, such as disabling a newly created account if the request becomes invalid.

### 9.3. Illustrative Pseudocode for a Manual Workflow

~~~text
requestManualAccount(identity, target, requestedAccess):
    require verifiedAuthoritativeIdentity(identity)
    require allowedRelationshipAtEffectiveTime(identity)
    require approvedPolicyAndSoD(requestedAccess)

    task = createIdempotentTicket(identity, target, requestedAccess)
    existing = lookupTargetAccountAndBinding(identity, target)

    if existing is CONFLICTING:
        return NEEDS_IDENTITY_REVIEW

    if existing is VERIFIED:
        task.action = REVIEW_OR_UPDATE_ACCOUNT
    else:
        task.action = CREATE_ACCOUNT

    assignAuthorizedOperator(task)
    return READY_FOR_OPERATOR

operatorProcess(task):
    assert task.approvalStillValid
    assert targetAndIdentityMatch(task)
    assert noOtherOperatorOwnsActiveTask(task)

    account = findExistingTargetAccount(task)
    if account is absent:
        account = createAccountByApprovedRunbook(task)

    applyApprovedStatusAndEntitlements(account, task)
    recordOperatorAndTargetAccountId(task, account)
    markTask(PENDING_VERIFICATION)

verifyAndClose(task):
    actual = independentlyReadTargetState(task.targetAccountId)
    desired = approvedDesiredStateAtEffectiveTime(task)

    if actual is not equivalent to desired:
        assignRemediationOwner(task, actual)
        return NEEDS_REMEDIATION

    persistAccountBindingAndEvidence(task, actual)
    enrollAccountIntoJMLAndAccessReview(task)
    return VERIFIED
~~~

This is **conceptual pseudocode**, not an executable program. Implementation must handle business errors, task permissions, asynchronous states, concurrency, and per-application verification mechanisms. The process may use ticketing systems and UIs, but must ensure key steps have **owners and evidence**.

## 10. Reconciliation and Auditing of Manually Created Accounts

### 10.1. Inventory Is the Bridge from Creation to Revocation

Accounts created directly in the UI without recording back to IAM/inventory easily become **orphaned accounts**. An inventory record should include:

- IAM identity ID or workload identity ID; target application/tenant/account ID.
- Account owner, sponsor, account type, active/disabled state.
- Permitted roles/groups/entitlements, data scope, and expiration date when applicable.
- Request/approval reference, executor, timestamp, and evidence source.
- Login path: SSO or local, MFA/credential owner per required level.
- Next review date and how tasks are generated on Mover/Leaver.

**Access review** determines whether current access is still needed. **Reconciliation** compares **desired state** with **actual state** to find missing/excess rights or unmanaged accounts. An account accurately created today can still become residual access after the user changes roles.

### 10.2. Common Sources of Discrepancy

| Desired State | Actual State | Finding |
| --- | --- | --- |
| Employee only allowed department-level ERP read. | ERP admin also assigned global write role. | Entitlement exceeds policy; investigate and remediate. |
| Contractor's contract expired. | Local account still active. | Leaver/expiry not executed or verified. |
| Employee changed roles. | Old team's groups/roles remain. | Mover missed entitlement removal step or failed. |
| One identity has one approved account. | Application has two accounts for the same person. | Account correlation or duplicate creation error. |
| Workload stopped operating. | Service account still has credentials and permissions. | Non-human identity not deprovisioned. |

Do not auto-"fix" a discrepancy if IAM lacks sufficient data or if an emergency/exception requiring verification exists. However, every discrepancy must have an **assigned handler, evaluation deadline, and verified outcome**, especially when privileges are involved.

### 10.3. Measuring Process Quality

Reference metrics:

| Metric | Calculation / Interpretation |
| --- | --- |
| **Verified manual provisioning rate** | Manual account creation tickets with complete readback ÷ completed tickets in scope. |
| **Approval coverage** | Accounts/entitlements requiring approval with valid evidence ÷ total accounts/entitlements in that category. |
| **Unlinked account rate** | Accounts lacking valid binding/owner ÷ total inventoried accounts. |
| **Manual provisioning latency** | Time from valid request milestone until account/permissions are verified. |
| **Manual deprovisioning latency** | Time from required access-block milestone until actual access is verified blocked. |
| **Rework / correction rate** | Tickets requiring account/role fixes due to operator error or missing data ÷ processed tickets. |
| **Overdue review / expiry tasks** | Number of manual accounts overdue for review or policy revocation. |

Metrics must specify denominator, application type, and risk level. One unrevoked production admin account can be more severe than dozens of low-privilege accounts handled properly.

## 11. Real-World Scenario: Creating a User in a Non-SCIM ERP

**Context:** Ngan starts as a financial analyst on October 1. HRIS holds identity ID **person-2048** with confirmed status. The company uses an IdP for SSO, but the legacy ERP does not support SCIM. ERP users must be created by an application admin in the UI. The job-appropriate role is **FINANCE_REPORT_READER**, reading only reports of the assigned unit.

| Step | Event | Required State / Evidence |
| --- | --- | --- |
| 1. HR confirms | Employment relationship and start date recorded by authoritative source. | HR event, identity ID, effective time. |
| 2. IAM decides | Computes baseline access; reader role permitted per policy, no payment approval rights. | Policy ID/version, scope, approval requirement if any. |
| 3. Dispatch task | Ticket sent to application admin, specifying production tenant and activation milestone. | Request ID, assignee, policy, minimal data. |
| 4. Operator acts | Looks up existing account first, creates user if absent, links SSO to right subject, assigns reader role. | Target account ID, operator, timestamp, admin audit log. |
| 5. Verify | Reads back status, role, scope; confirms no overly broad default roles exist. | Verified actual state, reviewer, timestamp. |
| 6. Register lifecycle | Stores account binding and owner to support Mover/Leaver. | Inventory record, review/expiry rule. |

**Mover variant:** three months later Ngan transfers to operations; ERP is no longer needed. IAM creates a **remove role/disable account** task (depending on policy and data retention needs), the operator executes, and the reviewer reconciles. Ngan still being able to sign in to the IdP does not permit retaining ERP access.

**Leaver variant:** HR confirms Ngan leaves employment. Disabling the IdP account is one part, but the ERP admin must also check local accounts, sessions/tokens, and any active permissions. If the ERP is offline or the admin UI fails, the ticket must stay incomplete, with an owner and appropriate risk-mitigation measures until access is verified blocked.

### 11.1. An End-to-End Record Diagram

~~~text
HRIS event JOINER-2026-1284
  -> IAM identity person-2048
     -> Approved access request IAM-REQ-4821
        -> Manual operator app-admin-29
           -> ERP account erp-user-90018
              -> Entitlement FINANCE_REPORT_READER
              -> Verification ERP-AUDIT-1184
                 -> Account inventory / access review / JML follow-up
~~~

Each arrow needs keys or references sufficient for traceability, not just a note saying "granted". When roles change or relationships end, the system must traverse back along the binding to locate the exact account to modify/lock.

## 12. Common Design Mistakes

| Mistake | Consequence | Control |
| --- | --- | --- |
| Creating accounts from chat messages without checking request/approval. | Unauthorized access grants, hard to justify. | Mandate tickets and scoped approval policies. |
| Using email as unique key without saving target account ID. | Email changes or name collisions cause wrong updates. | Bind identity to actual target account ID. |
| Operator picks powerful roles to avoid missing access. | Violates least privilege and risks SoD conflicts. | Owner-approved role mappings; reject unapproved privilege escalation. |
| Not checking default roles after creation. | Account holds unintended permissions. | Readback status, groups, roles, and data scope. |
| Sending temporary passwords, API keys, or tokens in tickets. | Credential exposure and loss of access control. | Secure activation channels, MFA, vault/secret management as appropriate. |
| Account exists without recording in IAM inventory. | Missed by Mover/Leaver for revocation. | Mandate binding and ownership before closing request. |
| Re-creating when UI stops responding without checking target. | Duplicate accounts, fragmented permissions. | Check target, ticket idempotency, single task owner. |
| Disabling only IdP and assuming ERP is locked. | Local login or app sessions may still work. | Deprovision directly per target; check sessions/tokens. |
| Contractors without expiration owner. | Account persists past contract end date. | Sponsor, expiration tasks, alerts, and reviews. |
| Deleting all service accounts when employee owner changes roles. | Running workloads disrupted. | Separate human owner from workload lifecycle; hand over and rotate secrets when needed. |
| Closing ticket immediately upon clicking Save. | Actually missing roles, wrong scope, or MFA unactivated. | Readback and verified completion criteria. |
| No owner for account creation/lock failures. | Prolonged residual access. | Assignment, deadlines, retry/remediation, and reconciliation. |

## 13. Operational Checklist and Exercises

### 13.1. Checklist for Operators and Verifiers

- [ ] Request has an identity ID and authoritative source, relationship type, and valid effective date.
- [ ] Application, tenant, environment, and account type are accurately identified.
- [ ] Checked for existing/duplicate accounts; all collisions resolved with evidence.
- [ ] Roles, entitlements, scope, duration, and approvals match policy; SoD considered as needed.
- [ ] Operator is authorized to act; request/approval/execution duties separated per risk.
- [ ] Created/linked account to right identity, applying activation state per effective time.
- [ ] SSO or local authentication, MFA, and credential delivery path configured securely.
- [ ] No roles/default groups/direct grants outside approved scope.
- [ ] Read back account ID, status, entitlements, and scope from target application.
- [ ] Stored evidence, operator/verifier, timestamp, approval, and target account binding.
- [ ] Account entered into inventory and Mover/Leaver/access review workflows.
- [ ] Any unresolved errors or exceptions have an owner and tracking state, not falsely marked complete.

### 13.2. Scenario A — Duplicate Account at Creation

A ticket requests creating an ERP account for an employee with a new email, yet the system already has an account with the same full name and an old email. How do you distinguish whether this is the same person's account, someone else's account, or an orphaned account? When is linking permitted instead of creating anew?

### 13.3. Scenario B — SSO Exists but App Lacks User

A user signs in to the IdP successfully via SAML, yet the ERP reports "user not found". Distinguish the **AuthN/SSO** issue from **manual provisioning/account mapping**, and list the information the operator must verify without exposing credentials.

### 13.4. Scenario C — Admin Role Not in Approval

The application admin notices the "Reader" role cannot export reports as expected, whereas the "Administrator" role works. May they self-elevate permissions? Propose how to document the missing permission, verify the actually needed scope, and request approval per least privilege/SoD.

### 13.5. Scenario D — Creating a Contractor Account

A contractor joins a project for two weeks, and the application does not support automatic user expiration. Design the creation ticket, revocation task, owner, review, and reconciliation method so no access remains after the contract.

### 13.6. Scenario E — ERP Stops Responding After Clicking Save

The operator clicks "Save User" and the browser times out. The ticket has no target account ID yet. Describe the steps to inspect the target before retrying, handling partially created accounts, and evidence to prevent duplicate accounts.

**Key Takeaway:** Manual account creation is an **execution method for account provisioning** that must still obey IAM policies on **identity verification, approvals, least privilege, authentication protection, auditing, and accountability**. Technical success is confirmed only after **reading back account state and entitlements at the target system**, persisting the identity binding, registering the account in inventory, and ensuring **Mover/Leaver paths exist to update, revoke, and reconcile access** throughout the lifecycle.
