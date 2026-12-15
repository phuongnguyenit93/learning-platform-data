# Identity and Account

## 1. Why Must We Distinguish Identity and Account?

An employee named **Linh** works in an organization that uses an HR system, a centralized login platform, email, Git, a CRM, and a cloud platform. Linh is **one person** with an employment relationship with the organization, but may have **multiple accounts** across different applications. Each account has its own permissions, login sessions, authentication credentials, and status.

Suppose Linh transfers from Support to Operations. The organization does not need to create a new person, but it must update attributes and permissions across several accounts. When Linh leaves the company, locking the centralized login account may not be enough: a local Git account or personal access token may still work.

**Identity** answers: **“Who or which entity are we managing?”**

**Account** answers: **“How is that identity represented and used within a specific system?”**

Distinguishing these two concepts is the first condition for building identity lifecycle management under **Joiner–Mover–Leaver (JML)**: verifying the identity source, creating accounts on onboarding, adjusting permissions on role changes, and revoking access paths on departure.

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module and focuses on IAM (Identity and Access Management) for humans and workloads, connecting **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and the problem of reducing **residual access**.

## 2. Defining Identity: The Entity Recognized by the Organization

An **identity** is the digital representation of a **person, organization, application, or workload** that a system must distinguish, recognize attributes for, and manage within a trust scope.

An identity can carry information such as:

| Information Group | Example for an Employee | Example for a Workload |
| --- | --- | --- |
| **Stable identifier** | Internal employee ID `person-1042` | Service ID `service-billing-01` |
| **Authoritative source** | HRIS or approved HR workflow | Service catalog or deployment platform |
| **Lifecycle status** | Pending, active, suspended, terminated | Planned, deployed, suspended, decommissioned |
| **Business attributes** | Department, job role, start date, manager | Owning team, environment, purpose, associated application |
| **Linkages** | SaaS, IdP, and internal system accounts | Service accounts, workload identities, cloud accounts |
| **Governance basis** | Approver, contract, effective timestamp | Owner, approval document, expiration date or review schedule |

**Key point:** an identity is a **governed record about a subject**, not a password, an email address, or an account in a single application.

Example: employee Linh changes their full name or email address after an HR information update. It remains the same identity if evidence from the trusted source and the stable ID show it is the same person.

### Identity Is Not Identical to Personal Data

An identity may contain or reference personal data, but IAM should only collect and synchronize **attributes necessary** for verification, provisioning, and operations. One should not replicate an entire HR record to every application merely because the application has an associated account.

### Uniqueness Always Has a Scope

An ID like `1042` may only be unique **within a single organization or source system**. When linking multiple tenants, organizations, or partners, a **namespace/source/tenant** must be specified to avoid key collisions. A system-wide internal identifier or a composite key tied to the source can be used, depending on the architecture.

## 3. Defining Account: The Record Used in a Specific System

An **account** is a record in a system, application, directory, or identity provider representing a subject when that system authenticates, authorizes, or governs access.

An account typically contains:

- an **Account ID** issued by the target system, unique only within that system/tenant scope;
- a **username/display email**, which may change;
- a **status** such as enabled, disabled, locked, or deleted;
- **groups, roles, and entitlements** applied by the target system;
- an **authentication mechanism or SSO link** and appropriate login data;
- **timestamps** for creation, modification, login, and disabling if supported by the system;
- a **link back to the source identity** or owning person/application.

For example, Linh might own the following accounts:

| System | Illustrative Account ID | Purpose |
| --- | --- | --- |
| Organization IdP | `idp-user-482` | Centralized authentication, membership in org groups |
| Email | `mailbox-902` | Sending/receiving email and collaboration resources |
| Git | `git-user-731` | Repository access, pull requests |
| CRM | `crm-user-114` | Viewing and handling customer tickets |
| Cloud | `cloud-principal-52` | Accessing cloud resources per policy |

All five accounts can link to the **same identity** `person-1042`. If Linh leaves the organization, IAM must know which accounts are linked so it can apply deprovisioning policies for each system.

An account can also exist before the identity is formally activated, such as a “pre-provisioned” account prepared for a start date. That does not mean its access rights are permitted for immediate use.

## 4. Comparing Identity and Account

| Criterion | Identity | Account |
| --- | --- | --- |
| **Represents** | A governed person, partner, or workload | A subject's record within a system |
| **Scope** | The organization's source and identity model | An application, directory, tenant, or target system |
| **Identifier** | Stable subject ID tied to a trusted namespace | Target-system-issued ID, username, or login identifier |
| **Creation time** | When there is a basis to recognize the subject | When a target system needs an account created/provisioned |
| **Cardinality** | Typically one governed identity per subject in scope | One identity can link to multiple accounts |
| **Core attributes** | Relationship status, subject type, owner, department | Account status, app groups, local roles |
| **On role change** | Update attributes and target entitlement set | Update groups/permissions or disable unneeded accounts |
| **On departure / service retirement** | Transition to terminated status per policy | Lock or revoke each account's access; handle credentials/sessions |
| **Auditing** | Who is represented, which source confirmed it, and why it is still valid? | Which account accessed what, what permissions were granted, and when were they revoked? |

**One identity can have 0, 1, or many accounts.** A pending identity before start date may have zero accounts yet; an active employee may have many accounts. The identity record may still be retained after accounts are disabled, depending on retention policies.

**One account should map to one accountable subject or usage purpose.** Accounts shared among multiple people degrade traceability; if unavoidable in special cases, additional controls are needed to record the actual actor and time limits.

## 5. Related Concepts That Are Not Interchangeable

When designing IAM, many related terms are often lumped together as “user account.” Distinguishing them clearly avoids flawed implementations.

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Identity** | Who or what is being governed? | Employee Linh, workload `billing-api` |
| **Account** | Which system's access record is it? | Git account `git-user-731` |
| **Principal** | Which subject is the security system evaluating the request from? | Subject in an OIDC session, cloud service principal |
| **Credential** | What does the subject prove its identity with? | Passkey, password, certificate, API key |
| **Authenticator** | Medium/factor used for authentication | FIDO2 device, authenticator app |
| **Session** | How long does an established login state persist? | Web session in the CRM |
| **Token** | What proof/delegation artifact is carried per protocol? | OIDC ID token, OAuth access token, refresh token |
| **Entitlement** | What specific permission is currently granted? | `ticket.update`, `ops-readers` group |
| **Role** | How are permission sets or responsibilities grouped? | `SupportAgent`, `FinanceViewer` |
| **Resource** | Which object needs protection? | API, invoice, repository, bucket |
| **Policy** | What conditions permit or deny an action? | Read invoices only for the assigned region |

### Identity, Authentication, and Authorization

A resource usage request typically involves three logical steps:

1. **Identification:** the subject declares, or the system identifies, the identity being used.
2. **Authentication (AuthN):** the system verifies evidence for the declared identity or principal.
3. **Authorization (AuthZ):** the system evaluates which actions the authenticated principal may perform on which resources in the current context.

Having a valid account and logging in successfully **does not mean** being allowed to view all data. An account with no remaining permissions or a suspended identity can still be denied at the authorization step.

### Credentials Are Not Identities

A person can register multiple passkeys or change passwords without changing their identity. A service account can rotate secrets without creating a new workload. Conversely, when a credential is compromised, the credential must be revoked or rotated and related permissions reviewed; changing an account's display name does not resolve the incident.

## 6. Relationships Between Identity and Accounts Across Multiple Systems

Simple model:

```mermaid
flowchart TD
    I["Identity: person-1042<br/>Source HRIS"] --> A["IdP Account<br/>idp-user-482"]
    I --> B["Git Account<br/>git-user-731"]
    I --> C["CRM Account<br/>crm-user-114"]
    I --> D["Cloud Account<br/>cloud-principal-52"]

    A --> S["Authentication / SSO"]
    B --> G["Repository permissions"]
    C --> R["CRM permissions"]
    D --> P["Cloud permissions"]
```

**Key point:** multiple accounts may link to one identity, yet each account still has its own **status, permissions, and sessions**. When an identity changes state, IAM workflows must act on all affected accounts.

Common relationship patterns:

- **One identity → many accounts:** the normal case for employees using multiple SaaS apps.
- **One identity → multiple accounts in the same app:** sometimes a standard account and a separate privileged account exist, e.g., an admin has a daily-use account and a specially controlled admin account.
- **Unlinked account:** an orphan account or unreconciled migration data; must be verified before assigning an owner.
- **One account shared by many people:** a high-risk exception for accountability that should be avoided, replaced by individual accounts or access mechanisms that log the underlying human entity.
- **One workload using multiple technical identities:** an application may use different service principals by environment or function; all must have a clear owner and purpose.

### Do Not Infer Relationships from Email Alone

Two accounts sharing the same email are **not necessarily** the same identity; a person can change emails. Joining IAM data should rely on **stable source IDs and sourced mappings**, not automatic matching by email string without verification.

## 7. Designing an Identity ↔ Account Mapping Table

A lifecycle management system typically needs an **identity registry** and an **account inventory**. Below is illustrative data, not a mandatory schema for every product.

**Identity record:**

```json
{
  "identityId": "person-1042",
  "identityType": "workforce",
  "source": {
    "system": "hris",
    "sourcePersonId": "HR-000482"
  },
  "lifecycleStatus": "active",
  "department": "Operations",
  "managerIdentityId": "person-0017",
  "effectiveFrom": "2026-11-01T00:00:00+07:00",
  "version": 12
}
```

**Account linkage record:**

```json
{
  "identityId": "person-1042",
  "targetSystem": "crm",
  "targetTenant": "company-prod",
  "accountId": "crm-user-114",
  "userName": "linh.nguyen@example.org",
  "accountStatus": "active",
  "provisioningMethod": "scim",
  "lastReconciledAt": "2026-11-23T07:20:00Z"
}
```

Minimum fields that should be identifiable:

1. **Stable subject identifier** (e.g., `identityId`) and **authoritative source**.
2. **Target system and tenant** to establish the account's uniqueness scope.
3. **Target-issued Account ID**, independent of email or display name.
4. **Linkage source / mapping evidence** to avoid erroneous auto-linking.
5. **Desired and actual status** along with sync/reconciliation timestamps.
6. **Owner and error-handling assignee** if the account no longer matches an identity.
7. **Auditable change history** per retention policies.

Reference data in examples uses the `example.org` domain and fictitious IDs; they do not represent real users.

### OIDC and SCIM Identifiers to Understand Correctly

In OIDC, the pair **`iss` (issuer) + `sub` (subject)** identifies a subject within the issuer's context; one should not assume `sub` is globally unique or use an email address as a replacement key. An IdP may issue pairwise subject identifiers per application, so mapping must follow the integration contract.

In SCIM, the **`id`** field is the resource identifier assigned by the **SCIM service provider**; **`externalId`** is typically used to map back to the identifier from the provisioning system. `userName` is the login/display name defined by the service provider and should not be assumed immutable. Organizations must understand each application's and tenant's mapping behavior.

## 8. How Do IdP and SSO Change the Identity–Account Relationship?

An **Identity Provider (IdP)** is the component that authenticates and issues identity information to trusting applications. **Single Sign-On (SSO)** uses this trust relationship so users can log into multiple applications without re-authenticating separately at each application under appropriate conditions.

Example:

1. Linh has **identity** `person-1042` from HRIS.
2. The IdP has **account** `idp-user-482` linked to that identity.
3. Linh authenticates at the IdP using a supported mechanism, such as a passkey or MFA.
4. The CRM application accepts the federated authentication assertion/token via **OIDC or SAML** and creates an access session.
5. The CRM identifies the corresponding local account, then checks `ticket.read` or `ticket.update` permissions for the specific request.

```mermaid
sequenceDiagram
    participant U as User
    participant A as CRM App
    participant I as IdP
    U->>A: Access resource
    A->>I: Redirect authentication request
    U->>I: Authenticate (per policy)
    I-->>A: Federated login assertion/token
    A->>A: Map account / create session
    A->>A: Check application permissions
    A-->>U: Return resource if permitted
```

SSO unifies the authentication mechanism, but **does not guarantee** that the system has created or revoked target accounts. Some applications support **JIT (just-in-time) account provisioning** on first login; others require accounts to be pre-provisioned via SCIM or API. Policies, account creation behavior, and session revocation must be verified for each integration.

**Do not equate:** “The IdP locked Linh's account” with “all of Linh's application accounts, sessions, and tokens have been disabled.”

## 9. Which Part of Account Management Does SCIM Solve?

**SCIM (System for Cross-domain Identity Management)** is an interface and resource model standard for **provisioning and synchronizing identities/accounts** between a management system and target services.

Common operations:

- Creating user accounts in target applications on Joiner.
- Updating attributes, such as changed display name, department, or email.
- Managing group memberships as supported by the application.
- Disabling accounts on Leaver or when policy requires.
- Reading status and identifying drift for reconciliation.

Example PATCH to disable a SCIM account, using a fictitious ID:

```http
PATCH /scim/v2/Users/7ce6d65b-9ae6-4b26-8bd5-2b2d6f6d96c2 HTTP/1.1
Content-Type: application/scim+json
Authorization: Bearer <redacted>

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "replace",
      "path": "active",
      "value": false
    }
  ]
}
```

Setting `active=false` represents an inactive status under the SCIM User schema. However, **how the application enforces disabling, handles sessions/tokens, and controls groups** depends on the vendor's implementation. Returning a success response does not prove every access path has expired if the application retains independent sessions, credentials, or privileges.

### When the Target System Does Not Support SCIM

Admin APIs, connectors, file-based sync, or controlled manual workflows can be used. Regardless of mechanism, the process must **verify that the target account reached the desired state** and assign someone to handle failures.

## 10. Having an Account Does Not Equal Having Permissions: RBAC and ABAC

An account may exist to preserve records or because an application must keep history, yet that account **should have no access rights** when the identity is invalid. Conversely, an active account might be granted very narrow permissions.

### RBAC: Role-Based Permissions

With **Role-Based Access Control (RBAC)**, permissions are grouped into roles and assigned to subjects/accounts based on job responsibilities.

| Role | Example Permissions | Business Condition |
| --- | --- | --- |
| `SupportAgent` | View and update assigned tickets | Employee actively working in Support |
| `FinanceViewer` | Read financial reports for assigned scope | Approved employee in a Finance role |
| `CloudOperator` | Operate required cloud resources | Passed privileged controls and environment limits |

In Mover, RBAC supports **revoking old roles and granting new roles**. Granting only the new role without revoking the old role causes privilege accumulation.

### ABAC: Attribute- and Context-Based Permissions

With **Attribute-Based Access Control (ABAC)**, policies inspect attributes of the identity, resource, and request. Pseudocode example:

```text
ALLOW customerRecord.read WHEN
    subject.lifecycleStatus == "active"
    AND subject.department == "Support"
    AND subject.region == resource.region
    AND resource.assignedTeam == subject.team
    AND session.authenticationAssurance >= resource.requiredAssurance
OTHERWISE DENY
```

Identity attributes must be updated accurately and supplied securely to the decision point. Local accounts or tokens containing stale attributes can cause outdated decisions if the application lacks refresh/checking policies.

### Three Distinct Questions

- **Is the identity valid?** Has HRIS or a trusted source confirmed the work relationship is still active?
- **Is the account ready?** Does the CRM have a matching account and is that account unlocked?
- **Is access permitted?** Does the user have permission to read the specific record under current policy?

Resource access should be granted only when all required conditions are satisfied.

## 11. Identity and Account Lifecycle Through Joiner–Mover–Leaver

Viewed from the identity perspective, a JML workflow changes **relationship status** and **attributes**. Viewed from the account perspective, it creates/updates/locks specific records. Outputs must be reconciled against real systems.

| Event | Identity Changes Needed | Account Changes Needed | Permission and Credential Changes Needed |
| --- | --- | --- | --- |
| **Joiner** | Verify source, create stable identity, set effective timestamp | Provision IdP and mandatory accounts | Grant role-based baseline; set up auth and MFA; special permissions via approval |
| **Mover** | Update department, job, manager, or relevant attributes | Sync attributes, groups/accounts per new needs | Revoke old permissions, grant new permissions, handle time-bound exceptions |
| **Leaver** | Transition to terminated status at effective date; block access | Disable/deprovision accounts in each relevant app | Revoke roles, sessions, tokens, and related credentials as supported; transfer ownership |
| **Rehire** | Verify new relationship, decide whether to link old identity per policy | Provision/reactivate appropriate accounts with controls | Compute new permissions from scratch; never auto-restore all past permissions |
| **Suspend** | Record reason, timestamp, and restoration conditions | Lock/restrict accounts per policy | Pause sensitive permissions or sessions; verify state before reopening |

### Joiner Example

Linh has a pending identity: `person-1042` with `status=pending`. Before the start date, IAM prepares the IdP and email accounts. At the effective time, the organization grants baseline permissions for the Support team. Elevated privileges require separate approval.

### Mover Example

Linh transfers to Operations. Identity `person-1042` **does not change**, but `department` and the target entitlement set change. The CRM reduces ticket permissions; cloud may add log-read access upon approval; Git retains repository permissions if duties still require them. If a system fails to revoke access, that account's state becomes an exception requiring remediation.

### Leaver Example

HRIS confirms Linh resigned. The identity transitions to `terminated` when the event takes effect. IAM locks the IdP, disables application accounts, revokes privileged access, and handles sessions and credentials. The identity record may be retained for auditing while access rights cease per policy.

**Important separation:** a disabled account may continue existing for history. **Deleting the identity/account immediately is not required to block access**; data deletion and record retention are separate data-lifecycle decisions governed by their own policies.

## 12. Handling Service Accounts and Workload Identities

Humans are not the only IAM principals. An API-calling app, CI/CD pipeline, or cloud service also needs an identity and accounts.

Example `invoice-worker` service processing invoices:

- **Workload identity:** record `service-invoice-worker`, linked to application, environment, owner, and usage purpose.
- **Cloud service principal/account:** record used by the cloud provider or infrastructure platform to recognize the workload.
- **Credential:** workload federation mechanism, certificate, or key used for authentication; prefer short-lived credentials if supported by the platform.
- **Entitlement:** permission only to read the `invoice-events` queue and write to a specific processing store.
- **Resource:** the queue, database table, or bucket the workload is allowed to use.

When a workload changes owning team, the **identity/purpose may remain the same**, but the owner, linked accounts, and permissions must be re-evaluated. When the service retires, permissions and credentials must be revoked and associated accounts decommissioned. A service account without a valid owner is an audit and operational risk, even if it has never logged in via a UI.

### Characteristics of Non-Human Identities

| Characteristic | Workforce | Workload |
| --- | --- | --- |
| Authoritative source | HRIS, contracts | Service catalog, deployment registry, IaC |
| Proof of identity | MFA, passkeys, user mechanisms | Workload federation, certificates, tokens, secrets |
| Lifecycle changes | Position change, team transfer | Service, environment, owner, or scope change |
| Prominent risks | Residual access after Mover/Leaver | Long-lived keys, broad permissions, vanishing owner |
| Recommended controls | JML, approvals, reviews, offboarding | Owner, least privilege, rotation, expiry, decommission |

**Do not share one service account across multiple applications** if doing so makes it impossible to determine which workload performed an action. When a shared account is unavoidable, build additional controls and logging to preserve traceability.

## 13. Common Mistakes When Mapping Identity ↔ Account

### 13.1. Using Email as the Sole Unique Key

Suppose two users at different times were both assigned `support@example.org`. If old and new accounts are linked only by email, the system could misassign data or permissions.

**Solution:** map using stable identifiers, trusted authoritative sources, tenant, and target IDs; an email change is an attribute update event, not a trigger to auto-create a new identity.

### 13.2. Granting Permissions on an Account Without Knowing the Owning Identity

A cloud account `ops-admin-old` holds high privileges and has no clear owner. When the former employee leaves, IAM does not revoke it because the account is missing from the linkage list.

**Solution:** periodically reconcile the account inventory against the identity registry. Accounts with no identifiable owner must be triaged, investigated, and restricted based on risk.

### 13.3. Believing Locking the IdP Is Enough

The IdP account is disabled, yet applications continue accepting already-issued tokens or keep local accounts active.

**Solution:** design application-level deprovisioning steps and session/token/credential revocation mechanisms per platform capability; measure enforcement latency, not just IdP status.

### 13.4. Equating Identity Status with Account Status

The identity is `terminated`, yet the Git account remains `active`. Conversely, a CRM account might be temporarily locked due to a policy violation while the workforce identity remains `active`.

**Solution:** store **desired state** from policy separately from **actual state** from applications; compare them and alert on drift.

### 13.5. Auto-Restoring All Old Permissions on Rehire

Someone who used to be a cloud admin returns in a data analyst role. Reactivating the old account and all previous groups may grant unneeded privileges.

**Solution:** verify the new relationship, compute permissions based on the current role, and require fresh approval for special privileges.

### 13.6. Transferring Service Account Ownership Without Managing Keys

A workload still runs normally, but the person who created its API key resigned. Changing only the owner in an identity table does not invalidate the old key.

**Solution:** review credentials, secrets, tokens, and trust relationships; rotate/revoke via a process that avoids service disruption.

## 14. Building a Safe Synchronization Mechanism Between Identity and Account

An IAM architecture typically receives events from an authoritative source and translates them into changes across multiple applications:

```mermaid
flowchart TD
    H["Authoritative source<br/>HRIS / service catalog"] --> E["JML event<br/>identity + version + effective time"]
    E --> I["Identity registry<br/>Stable ID, status, attributes"]
    I --> D["Policy / RBAC / ABAC<br/>Target entitlement set"]
    D --> M["Account mappings<br/>System + tenant + account ID"]
    M --> P["Provision / update / revoke<br/>SCIM / API / connector"]
    P --> A["IdP / Directory"]
    P --> B["SaaS apps"]
    P --> C["Cloud / On-premises"]
    A --> R["Readback / reconciliation"]
    B --> R
    C --> R
    R -->|"Mismatch / failure"| Q["Retry, alert, exception handling"]
    Q --> P
    R --> U["Audit: who, what, when, outcome"]
```

### Conditions Required for a Reliable System

1. **Authoritative source:** only authorized sources may update critical statuses/attributes.
2. **Stable identity key:** link by stable ID rather than email, managing tenant and source scope.
3. **Idempotency:** receiving the same event again does not create new accounts or duplicate permissions.
4. **Event ordering/versioning:** late stale events do not reactivate terminated accounts.
5. **Effective time:** apply changes at the effective timestamp, minding time zones and emergency conditions.
6. **Least privilege:** compute minimal entitlement sets by role and context; require approvals for exceptions.
7. **Retries and partial failures:** if an app fails, record and retry it without assuming atomic cross-system transactions.
8. **Reconciliation:** read target state to see if accounts/permissions still have drift.
9. **Auditing and ownership:** every account and entitlement can be traced back to its subject, basis, and execution outcome.

### Illustrative Event-Processing Pseudocode

```text
onLifecycleEvent(event):
    verifySourceAndSignature(event)
    identity = findByStableSourceId(event.source, event.subjectId)

    if event.version <= identity.lastAppliedVersion:
        audit("stale-or-duplicate-event", event)
        return

    updateIdentityAttributes(identity, event)
    desiredAccounts = calculateAccountsAndRights(identity, currentPolicy)

    for target in requiredTargetSystems(identity):
        account = resolveLinkedAccount(identity.id, target.tenant, target.system)
        change = diff(readActualAccountState(account), desiredAccounts[target])

        result = applyIdempotently(change)
        audit(event, account, result)
        if result.failed:
            recordExceptionAndScheduleRetry(account, change)

    reconcileLinkedAccounts(identity)
```

This is a mental model, not production-ready code. In reality, version and status updates require concurrency control; during urgent Leavers, blocking access may need priority over less critical tasks.

## 15. Should Auditing Be Recorded at the Identity or Account Level?

**Both** are needed. If logs only record `crm-user-114`, an investigator might not know it belonged to Linh at the time of the event. If they only record `person-1042`, the investigator will not know which application and account performed the action.

Example entitlement revocation event:

```json
{
  "eventType": "account.entitlement.revoked",
  "time": "2026-11-23T07:30:00Z",
  "identityId": "person-1042",
  "sourceEventId": "hr-mover-782",
  "targetSystem": "crm",
  "targetTenant": "company-prod",
  "accountId": "crm-user-114",
  "entitlement": "ticket.update",
  "actor": "iam-automation",
  "reason": "department-change",
  "result": "success",
  "verifiedAt": "2026-11-23T07:30:08Z",
  "correlationId": "iam-workflow-582"
}
```

Fields that should appear in an audit trail:

- **Who or what:** identity ID, subject type, account ID, executing actor;
- **Where:** application, resource, tenant;
- **What changed:** account state, role/group/entitlement, related credential or session;
- **Why:** JML event, request/approval record, policy version;
- **When:** effective time, dispatch time, enforcement time, verification time;
- **Outcome:** success, failure, retry, manual handling, and evidence;
- **Linkage:** correlation ID connecting events across HRIS, IAM, IdP, and applications.

Logs need access control, integrity protection, and appropriate retention periods. **Do not log passwords, API keys, access tokens, or secrets in plaintext** in audit logs.

### Metrics Directly Linking Identity to Account

| Metric | Measurement / Meaning |
| --- | --- |
| **Account linkage coverage** | Percentage of application accounts mapped to a valid identity or owner |
| **Orphan account count** | Number of accounts with no verified identity/owner |
| **Identity–account state drift** | Number of accounts whose state conflicts with lifecycle/policy |
| **Joiner account readiness** | Percentage of required accounts ready on the effective date |
| **Mover residual entitlements** | Number of permissions remaining on accounts after leaving the target entitlement set |
| **Leaver revocation latency** | Latency from a valid departure event until each account/access path is confirmed blocked |
| **Credential ownership coverage** | Percentage of keys/tokens/service accounts with an identified owner and lifecycle |

SLA/SLO targets depend on sensitivity, business requirements, and platform capabilities; there is no single threshold for every system.

## 16. Case Study Exercises

### Scenario 1: Email Change

Employee `person-1042` changes email from `linh.old@example.org` to `linh.new@example.org` while keeping the same employee ID.

**Question:** Should a new identity be created? How should Git and CRM accounts be handled?

**Solution guide:** Keep the identity and stable ID. Update the email attribute on linked accounts if required by the application; verify mapping by target ID rather than email alone. Check which applications use email as login/identifier to ensure a safe transition.

### Scenario 2: Department Transfer

The CRM account still has the `SupportAgent` role even though the identity already has `department=Finance`.

**Question:** Is the identity or the account wrong? Why might RBAC/ABAC be affected?

**Solution guide:** The identity may already be right, while entitlement state on the account has drifted. Compare desired vs. actual; revoke the old role, grant new permissions per approval, and verify in the CRM. If ABAC relies on stale session attributes, refresh policy data.

### Scenario 3: Employee Departure

The IdP disabled account `idp-user-482`, but Git account `git-user-731` and a personal access token still work.

**Question:** Can Leaver be declared complete?

**Solution guide:** Not yet. The Git account must be checked and deprovisioned, relevant tokens/sessions/credentials revoked, reconciled, and enforcement timestamps recorded per system.

### Scenario 4: Ownerless Service Account

A service account has production permissions and long-lived credentials; its creator transferred teams.

**Question:** Which entity needs to be managed?

**Solution guide:** Identify the using workload/application, authoritative source, and current owner. Link the account to a workload identity or proper governance registry, re-evaluate least privilege, and perform rotation/revocation as needed.

### Scenario 5: Rehire

A former administrator returns after one year in a customer support role.

**Question:** Can the old account be reactivated with its original roles intact?

**Solution guide:** Do not auto-restore permissions. Verify the new relationship, decide on reusing the identity/account per policy, compute new permissions, and require fresh approval for any special privileges.

## 17. System Design Self-Checklist

Before integrating a new application into IAM, answer:

1. **Which identity** represents the subject, and which source confirms that identity?
2. What is the **Account ID** in the target app, which tenant/namespace does it live in, and which key links it?
3. Can username/email change? If it changes, does the mapping stay accurate?
4. Who is the **owner** of the account, especially for service accounts and privileged accounts?
5. Does the app use **SSO/OIDC/SAML** for authentication? Are there local accounts or JIT provisioning?
6. Is there **SCIM/API/connector** support to create, update, and disable accounts and groups?
7. Are permissions decided by **RBAC, ABAC**, or local policies? Do permissions have expiration times?
8. On **Mover**, which accounts must lose permissions? On **Leaver**, which accounts, sessions, tokens, and keys must be revoked?
9. If the app fails or events arrive out of order, does the system have retries, versioning, and reconciliation?
10. Can you trace from an identity to **every account, permission, and actual revocation result**?

### Key Takeaways

**An identity is the entity governed by the organization; an account is that identity's presence in a specific system.** One identity can link to multiple accounts, and each account has its own status, permissions, credentials, sessions, and history. IAM lifecycle management under **Joiner–Mover–Leaver** is truly effective only when **identity state from authoritative sources translates into accurate changes across every linked account**, using IdP/SSO, SCIM, RBAC/ABAC, reconciliation, and auditing to prevent residual access.
