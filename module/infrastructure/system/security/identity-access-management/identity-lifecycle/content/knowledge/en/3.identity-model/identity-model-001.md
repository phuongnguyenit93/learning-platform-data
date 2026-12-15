# Human Identity in the IAM Identity Model

**Human identity** is the managed representation of an individual within an Identity and Access Management (IAM) system: an employee, intern, contractor, partner, customer, or external user. This identity helps an organization answer consistently: **who is this person, what is their relationship with the organization, what resources are they allowed to use, and when must that access change or terminate?**

In **Joiner–Mover–Leaver (JML)** identity lifecycle management, a human identity is the subject that is verified, provisioned with accounts, granted entitlements, reviewed, and revoked when relationships or roles change. A single person may own multiple accounts across different systems, so there must be a reliable way to link those accounts to the same trusted root identity.

## 1. Distinguishing Person, Identity, Account, and Session

| Concept | Meaning | Example |
| --- | --- | --- |
| Person | Real-world individual | Employee An |
| Human identity | Logical identity record containing identifiers and attributes related to the organizational relationship | `personId=E02491`, department, contract type, status |
| Account | Specific account on an IdP or an application | `an@company.example` in the IdP, CRM account |
| Credential / authenticator | Evidence used for authentication | Passkey, FIDO2 security key, password, MFA |
| Session / token | Login context or proof for an access session | SSO browser session, access token |
| Role / entitlement | Assigned role or specific permission | `sales-agent`, permission to view Region A customers |

These concepts are not identical. **Locking one account does not automatically invalidate all sessions, tokens, and permissions across other systems**. Conversely, changing an email address should not create a new person in the IAM directory.

### Example of One Person Having Multiple Accounts

An is an engineering employee. One human identity for An may be linked to:

- A centralized login account via the Identity Provider (IdP).
- An account on the source code management system via Single Sign-On (SSO).
- An operations support account with elevated privileges, separated from the daily-use account.
- An account in a legacy application not yet integrated with SSO.

Each account has its own technical lifecycle. IAM must manage the relationships between them so that role changes or offboarding do not leave behind secondary accounts, local accounts, or privileged entitlements.

## 2. Data Model of a Human Identity

An identity record typically consists of the following attribute groups:

| Attribute Group | Examples | Source or Governance |
| --- | --- | --- |
| Root identifier | Immutable `personId` within the organization's scope | Authoritative identity system |
| Identifying details | Display name, contact email | HR system or verification workflow |
| Relationship | Employee, contractor, partner | HR or partner management system |
| Organization | Department, unit, manager, position | HR source |
| Lifecycle status | Pending, active, suspended, terminated | Effective business event |
| Timestamps / milestones | Start date, transfer date, end date | Authoritative source |
| Account links | IdP user ID, target application, account ID | IAM/provisioning system |
| Permissions | Groups, RBAC roles, ABAC attributes, exception permissions | Policy and approvals |

Do not use email address, phone number, or name as the sole root identifier: they can change, be recycled, or collide across sources. The root identifier must be stable, sufficiently unique within the managed scope, and governed by rules for merging or splitting records.

Illustrative data example (not a mandatory standard schema):

```json
{
  "personId": "E02491",
  "identityType": "human",
  "relationshipType": "employee",
  "lifecycleStatus": "active",
  "department": "customer-support",
  "managerPersonId": "E00120",
  "effectiveFrom": "2026-03-01",
  "accounts": [
    { "system": "central-idp", "externalId": "idp-73210" },
    { "system": "crm", "externalId": "crm-4837" }
  ]
}
```

**Profile data** should be separated from sensitive authentication data. Do not place passwords, recovery codes, or tokens into broadly visible identity records. Collect only the attributes required for business operations and authorization; storage, sharing, auditing, and deletion of personal data must comply with applicable data protection policies.

## 3. Joiner–Mover–Leaver Lifecycle of a Human Identity

```mermaid
flowchart LR
    A[New person: verify source and relationship] --> B[Joiner: create identity, provision accounts]
    B --> C[Active: authenticate, authorize, review]
    C --> D[Mover: change role, attributes, entitlements]
    D --> C
    C --> E[Leaver: stop access, revoke entitlements]
    E --> F[Retain record or delete per policy]
```

### Joiner: Creating an Identity with Provenance

1. Receive a hiring or contract record from an **authoritative source**; verify the correct individual, relationship, manager, and effective date.
2. Check for duplicate identities before creating a new one, especially for rehires or contractors converting to employees.
3. Create or activate the human identity; issue the root identifier, IdP account, and appropriate authentication mechanisms, prioritizing MFA or phishing-resistant authentication where required.
4. Assign baseline entitlements according to the **least privilege** principle based on job function, unit, and start date; sensitive entitlements may require additional approval.
5. Synchronize accounts to applications through a provisioning mechanism such as **SCIM**, and verify the result in the target system.

Example: a customer support employee starts on March 1. Before the effective date, IAM may pre-create the account in a state not yet permitted to access systems per policy, and activate the required permissions only on the start date. This separates **technical preparation** from the **permitted time of use**.

### Mover: Changing Context Without Privilege Accumulation

When an employee transfers teams or changes duties, the root identity usually remains the same while attributes and entitlements change:

- Update unit, role, manager, and effective date from a trusted source.
- Recompute permissions under **RBAC** (roles) and/or **ABAC** (user, resource, and environment attributes).
- Revoke entitlements belonging to the old role if no longer justified; grant new entitlements upon approval.
- Check legacy application accounts, permission groups, active sessions/tokens, and time-bound exception entitlements.
- Log events, reconcile after provisioning, and alert on revocation failures.

Example: An transfers from customer support to data analytics. An may keep the same IdP and SSO account, but permissions to view individual customer profiles in the CRM must be re-evaluated. Successful authentication is **not sufficient** to conclude An is authorized to access that data.

### Leaver: Preventing Residual Access

When a relationship ends, IAM must determine the effective timestamp, disable access capability, and revoke related entitlements. Depending on applications and technologies, this requires handling:

- IdP accounts, local accounts, privileged accounts, and target system access.
- SSO sessions, refresh tokens, personal API keys, individually issued credentials, and enrolled devices.
- Groups, roles, data shares, and resource ownership requiring handover.
- Orphan accounts, SCIM synchronization errors, and applications lacking automated deprovisioning.

Some access tokens may remain valid until expiration if the target system does not support immediate revocation. Therefore, revocation SLAs must measure **when access actually ceases to be effective at the enforcement point**, not merely when IAM dispatches the request.

The `terminated` status does not necessarily mean all HR records must be deleted immediately. Data retention periods, audit evidence, and deletion timing must follow applicable regulations and policies.

## 4. Connecting IdP, SSO, SCIM, and Access Decisions

These components typically coordinate in the following flow:

```mermaid
flowchart TD
    HR[HR or partner source] -->|JML events| IAM[Identity governance / IAM]
    IAM -->|Create, update, disable| IDP[Identity Provider]
    IAM -->|SCIM or connector| APP[Target application]
    PERSON[User] -->|Sign in| IDP
    IDP -->|SSO: authentication info| APP
    APP -->|Evaluate roles, attributes, resources| POLICY[Authorization decision]
```

The **IdP** identifies and authenticates subjects, **SSO** allows reusing login outcomes across trusted applications, and **SCIM** standardizes creating, updating, and disabling user and group objects in target applications. **RBAC/ABAC** determines permissions when the subject performs an action. These functions are related but do not replace one another.

In particular, distinguish **authentication** (verifying who is signing in) from **authorization** (deciding whether a specific action is permitted). Applications must enforce authorization against actual resources and handle cases where attributes or entitlements have recently changed.

## 5. How Human Identity Differs from Service Identity

| Criterion | Human Identity | Service/Workload Identity |
| --- | --- | --- |
| Subject | Individual with an organizational relationship | Application, automated job, machine, or workload |
| Creation source | HR, contracts, user registration | Deployment pipelines, service management |
| Authentication | Passkey, MFA, user account | Workload federation, certificates, managed keys |
| Lifecycle | Joiner–Mover–Leaver driven by human changes | Create–modify–retire of service/workload |
| Owner and review | User, manager, responsible department | Operations team or service owner |

An automated task **should not use an employee's personal account** as a long-term identity. When the employee leaves, the task may break or retain hard-to-control access keys. A dedicated service identity enables independent authorization, credential rotation, and revocation.

## 6. Data Quality Controls and Auditing

A human identity model is only trustworthy if authoritative data, account links, and changes are properly governed:

1. **Identity correlation:** detect accounts belonging to the same individual without mistakenly merging two different people.
2. **Authoritative source:** define which system owns each attribute; resolve conflicts before granting access.
3. **Access review:** review privileged access, sensitive groups, temporary access, and entitlements after Mover events.
4. **Reconciliation:** compare IAM/IdP state against actual accounts and permissions in target applications.
5. **Audit trail:** record identity creation, modification, and deactivation events; who requested/approved them; and the policy, timestamp, and execution result. Minimize logging unnecessary personal data.
6. **Metrics:** measure latency from a Leaver event to blocked access, orphan account count, overdue entitlements, and provisioning task failure rate.

## 7. Practical Scenarios

**Scenario 1 – Returning Employee (Rehire):** A former employee is rehired with a new email address. Should the system rely solely on email to create a completely separate identity? **No.** Identity and rehire policies must be verified, and the relationship with the previous record and old accounts must be resolved before deciding to create or link.

**Scenario 2 – Role Transfer:** An employee moves from finance to customer support. Finance groups in the IdP were removed, but the accounting application still retains local permissions. **The Mover process is incomplete** until target application permissions are reconciled and revoked per policy.

**Scenario 3 – Offboarding:** The IdP account is disabled, but a previously issued access token still works. **Token validation mechanisms at the target system must be checked**, lifetimes shortened or tokens revoked where supported, and actual time-to-termination measured.

**Scenario 4 – Automation:** A critical script runs under the account of someone who transferred departments. **It should be migrated to a workload identity with a clear owner**, least-privilege permissions, and independent credential management.

## Key Takeaways

Human identity is the **governance anchor for an individual's lifecycle**, not merely a login name. From authoritative records to IdP, SSO, SCIM, RBAC roles/ABAC attributes, application accounts, and audit logs, every component must coordinate to grant the right access, update it on **Mover**, and revoke it effectively on **Leaver**. A sound model ensures traceability across **person – identity – account – entitlement – access decision** and helps reduce residual access.
