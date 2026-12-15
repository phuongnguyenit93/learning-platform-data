# Identity Subject: The Subject in the IAM Model

In **Identity and Access Management (IAM)**, an *identity subject* is an entity whose identity is recognized by the system and that can request an action on a protected resource. A subject can be an individual, an application, a service, or a workload. When a request is processed, IAM needs to determine **who is performing the action**, how the subject has been authenticated, which permissions are currently in effect, and whether the request complies with policy.

This is a core concept of the **Subjects and Roles** chapter in identity lifecycle management. Under the **Joiner–Mover–Leaver (JML)** model, each change in a subject's relationship, duties, or status can lead to changes in accounts and access permissions. Misidentifying a subject or confusing a subject with a role easily allows old permissions to persist after personnel transfer positions or leave the organization.

## 1. How Does an Identity Subject Differ from Identity, Account, and Role?

| Concept | Question Answered | Example |
| --- | --- | --- |
| Subject | Which entity is requesting the operation? | Employee Mai; report synchronization service |
| Identity | How does the system describe and distinguish that entity? | Employee profile with source ID; workload identity |
| Principal | Technical representation of the subject in a specific security context | Authenticated principal in an API session |
| Account | Which account does the subject use in a system? | IdP account, application account |
| Role | Which function or set of permissions is assigned to the subject? | `support-agent`, `billing-reviewer` |
| Entitlement / permission | Which specific action is allowed? | View ticket, approve invoice below threshold |
| Resource | Which object is affected? | Ticket, invoice, database |

A **subject is not synonymous with an account**, because one person can have multiple accounts; a shared account (if it exists) is insufficient to identify the individual who performed an operation. A **role is not a subject**: a role describes permissions or responsibilities assigned to a subject. At the same time, depending on the platform, the term `principal` may refer to the technical object representing an identity within an authentication session; it does not necessarily have a one-to-one relationship with a real person.

For example: Mai logs in with the account `mai@company.example`, is authenticated by the Identity Provider (IdP), receives the role `support-agent`, and then requests to view ticket `T-1024`. Mai is the **human subject**, the account is the login mechanism, the role is an input for authorization, and the ticket is the accessed resource.

## 2. Common Types of Subjects

### 2.1 Human Subject

Includes employees, interns, contractors, partners, and external users. The subject's lifecycle is usually based on an authoritative source such as HR or a partner management system. IAM needs to link the real person with the source identity and related accounts, including privileged accounts or accounts on legacy applications.

Typical events include: starting work (**Joiner**), transferring departments or changing duties (**Mover**), and contract expiration or termination (**Leaver**). These events can change access eligibility without changing the underlying identifier.

### 2.2 Service and Workload Subject

Includes applications, automated jobs, backend services, containers, or workloads that need to call APIs. They should have their own **non-human identity**, an accountable owner, least-privilege scope, and an appropriate authentication method such as workload federation or short-lived certificates when supported by the platform.

For example: a nightly report generation service should only read a defined dataset. You should not use an employee's personal account to run a long-lived job or grant system-wide administrative permissions. When a workload is decommissioned, changes ownership, or changes function, related credentials and permissions must be reviewed and revoked.

### 2.3 External and Delegated Subjects

Contractors or partners may be authenticated through a federated IdP yet remain subject to the resource access policies of the service-providing organization. A user logging in through an external IdP **is not automatically granted internal permissions**.

In a delegation model, it is necessary to distinguish the **acting subject** from the **represented subject**. For example, when an application calls an API on behalf of a user: the system may need to know both the user and the calling application to check the authorization scope, rather than treating every request as coming from the same subject.

## 3. How Is an Access Request Evaluated?

An authorization decision typically relies on at least four elements: **subject**, **resource**, **action**, and **context**. Roles and attributes are supporting inputs for the decision, not a substitute for identity authentication.

```mermaid
flowchart LR
    S[Subject: user or workload] --> A[Authenticate via IdP or appropriate mechanism]
    A --> R[Request resource and action]
    R --> P[Evaluate RBAC / ABAC and lifecycle state]
    P --> D{Allow?}
    D -->|Yes| ALLOW[Execute and record audit log]
    D -->|No| DENY[Deny and record appropriate reason]
```

An illustrative policy in pseudocode:

```text
ALLOW read_ticket IF
    subject.type == "human"
    AND subject.lifecycle_status == "active"
    AND "support-agent" IN subject.roles
    AND resource.team_id IN subject.assigned_team_ids
    AND action == "read"
    AND session.assurance_level >= resource.required_assurance
ELSE DENY
```

This is **pseudocode**, not the standard syntax of a specific IAM product. A real-world policy must clearly specify the source of each attribute, how to handle missing or stale data, session assurance level, and the enforcement mechanism at the application.

**RBAC (Role-Based Access Control)** uses roles to organize common permissions, for example the `support-agent` role is allowed to read tickets. **ABAC (Attribute-Based Access Control)** adds conditions based on attributes of the subject, resource, and environment, such as only viewing tickets belonging to the assigned team. The two mechanisms can be combined to restrict permissions according to actual need.

## 4. Subject, Authentication, and Account Provisioning

IAM components have distinct responsibilities:

| Component | How It Relates to the Subject | What to Verify |
| --- | --- | --- |
| Authoritative source | Initiates and updates business facts about the subject | Relationship, effective date, status, and manager |
| IdP | Authenticates and issues identity information for a login session | Stable subject identifier, strong authentication, account status |
| SSO | Allows the subject to log in to connected applications | An active session does not mean all permissions remain valid |
| SCIM / provisioning connector | Synchronizes accounts or groups to the target application | Did create, update, and disable actually succeed? |
| Application / API | Enforces permissions on specific resources | Check roles, attributes, and current context |
| Audit system | Records action and decision trails | Which subject, which account/session, when, and what outcome? |

For example, the IdP authenticates Mai via SSO; the CRM application receives Mai's identity information but must still check whether Mai is allowed to read a specific customer record. SCIM can help update or disable the CRM account, yet **changing an account via SCIM does not guarantee that all tokens, sessions, or local permissions are invalidated immediately**.

When using tokens, distinguish identifiers with different meanings such as `sub` (subject within the token issuer's context), `iss` (issuer), `aud` (audience), and scope/role if present. **Do not assume `sub` is a global employee ID**: the subject value must be interpreted within the scope of the specific issuer and identification scheme. Applications must verify signature, issuer, audience, expiration, and relevant authentication conditions according to the applicable protocol before trusting claims.

## 5. Lifecycle of a Subject under Joiner–Mover–Leaver

### Joiner: A New Subject Appears

1. Verify the person or workload from an authoritative source and prevent duplicate identity creation.
2. Assign a stable identifier, specify the subject type, and assign an accountable owner.
3. Create necessary accounts and enroll appropriate authentication methods.
4. Grant permissions according to initial duties; avoid cloning all permissions from an existing account.
5. Read back provisioning state and record the justification for granting access.

**Example:** a contractor with a three-month contract is only granted access to a specific project, starting on the contract start date and with an explicit expiration date.

### Mover: Same Subject, Changed Responsibilities

When an employee transfers from finance to customer support, the **human identity may stay the same**, but roles, department attributes, and application permissions must change. The Mover process must compare old and new permissions, revoke permissions no longer needed, grant new permissions upon approval, and handle temporary permissions or existing sessions.

A common risk is **privilege accumulation**: an account retains permissions from multiple previously held positions. This is especially dangerous for privileged accounts, local accounts, and systems not directly synchronized with the IdP.

### Leaver: Subject Loses Basis for Access

When a contract or employment relationship ends, the organization must prevent the subject from continuing access at the exact policy-defined time, while addressing:

- IdP accounts and application accounts; groups, local permissions, and privileged roles.
- Login sessions, refresh tokens, personal API keys, and remaining credentials.
- Access to shared resources, data ownership, and handover tasks.
- Orphaned accounts or deprovisioning failures, and evidence of successful revocation.

For tokens that do not support immediate revocation, account for token lifetime and application-level permission checks. Marking a subject as `terminated` in the source system **is not enough to claim that permissions at every target have expired**.

## 6. Managing Subjects in Special Situations

### Privileged Accounts

One person may use a regular account and a separate administrative account. Both accounts must be linkable to the same accountable person, while enforcing strong authentication, operation scope, grant duration, and auditing. Temporary privileged accounts should have an expiration time and a verified revocation mechanism.

### Shared Accounts

Shared accounts reduce the ability to hold an individual accountable. If a legacy system requires using one, additional controls and traceability are needed such as a vault, individually identified session issuance, audit logging, and secret rotation procedures; prefer replacing them with individual accounts whenever feasible.

### Returning Personnel or Relationship Changes

A person who leaves and returns with a different email should not automatically be treated as a different person. Verify identity, decide on profile linking per policy, avoid unintentionally restoring old permissions, and only grant permissions appropriate for the new position.

### Workload Ownership Transfer

A workload can continue running even after the person who created it has left. A service subject must have an active owner and a clear handover process; rotate credentials or adjust permissions when the owner, purpose, or deployment environment changes.

## 7. Auditing and Metrics to Detect Residual Permissions

Access decision logs should help answer: **which subject, authenticated by which method, using which account or session, requested what action on which resource, why was it allowed or denied, and when did the decision take effect?**

When accountability is needed, `personId` or `workloadId` can be correlated with `accountId`, session ID, and business events, while minimizing unnecessary personal data collection and never logging raw tokens, passwords, or secret keys.

Useful metrics:

- Number of accounts not linked to a valid subject or owner.
- Percentage of subjects who recently changed roles yet still retain entitlements from their previous role.
- Time from a Leaver event until each target application actually blocks access.
- Number of overdue temporary permissions and unreviewed privileged accounts.
- SCIM/provisioning synchronization failure rate and remediation time.

## 8. Self-Check Scenarios

**Scenario A:** An employee leaves, their IdP account is locked, but a legacy application still has an independent login account. Is Leaver complete? **No.** Actual access on the legacy application must be verified and the remaining account handled.

**Scenario B:** Two users share the same `support-agent` role, but each belongs to a different customer team. Should both be allowed to view every ticket? **No.** RBAC provides the base role, while ABAC or resource-scoped checks restrict data to the assigned team.

**Scenario C:** A service calls an API on behalf of a user. Which identity must be checked? **Depending on the delegation model**, it is usually necessary to identify both the calling application and the represented user, then check the appropriate action scope. Do not infer user permissions solely from the service's permissions.

**Scenario D:** An employee transfers departments; old permissions are removed on the IdP, but local permissions in the target system remain unchanged. Why is there still a risk? **The policy enforcement point in the target system may still recognize the old permissions**; state and continued access capability must be reconciled.

## Key Takeaways

An **identity subject** is the entity requesting access; an **identity** is the profile used to identify the entity; an **account** is an account in a specific system; a **role/entitlement** describes permissions; **resource/action/context** determine whether that permission may be used in an actual request. Effective subject management connects authoritative data with **Joiner–Mover–Leaver**, **IdP/SSO**, **SCIM**, **RBAC/ABAC**, service accounts, and auditing to grant the right access and revoke residual permissions when context changes.
