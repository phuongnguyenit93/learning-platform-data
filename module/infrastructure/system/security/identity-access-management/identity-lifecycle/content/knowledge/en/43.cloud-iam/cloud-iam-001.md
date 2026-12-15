# Cloud identity

**Chapter:** Cloud IAM  
**Topic:** Cloud identity  
**Scope:** Identity lifecycle management in Identity and Access Management (IAM) systems, specifically identities accessing infrastructure, platforms, and applications in the cloud.

## 1. What is a cloud identity?

A **cloud identity** is a digital identity used by a trusted system to recognize and manage a subject that can access cloud resources. That subject may be an employee, contractor, partner, administrator, or a workload such as an application, virtual machine, container, or CI/CD pipeline. An identity is recognized through a stable identifier and attributes; the system authenticates the identity before evaluating corresponding access permissions.

For example, an employee signs in to the cloud console using a corporate account; a service running on Kubernetes calls a storage API through a workload identity; a CI/CD system is granted permission to deploy a new release. All three scenarios involve cloud identity, but **the way they are authenticated, authorized, and terminated in their lifecycle differs**.

In the Identity Lifecycle module, cloud identity must be viewed across the entire **Joiner – Mover – Leaver (JML)** process:

- **Joiner:** Verify the new person or workload, establish the identity, and grant justified initial permissions.
- **Mover:** Update groups, roles, and permissions when changing departments, projects, responsibilities, or environments.
- **Leaver:** Disable the invalid identity, revoke permissions, active sessions, and appropriate access keys, and check for residual access.

A cloud identity is not merely a login account. A single person may be represented by an account at an **Identity Provider (IdP)**, federated identities across multiple cloud tenants/accounts, group memberships, and temporary access sessions. Therefore, disabling an account in one location does not necessarily remove all access paths.

After this lesson, learners will be able to explain the boundary between identity, authentication, and authorization; describe the IdP–SSO–SCIM connection with cloud IAM; design JML flows for users and workloads; detect residual permissions; and identify audit evidence that must be retained.

## 2. Concepts to distinguish

| Concept | Meaning | Example in a cloud environment |
| --- | --- | --- |
| **Identity** | A record representing a subject; has an identifier and attributes | An employee with an internal ID, an application's service account |
| **Principal** | The entity whose permissions the system evaluates in a request | User, role session, service account, workload principal |
| **Account** | A record at an IdP, application, or cloud provider | Entra ID account, cloud-local user |
| **Credential** | Evidence used to authenticate or exchange for an access session | Passkey, MFA, private key, short-lived token |
| **Authentication** | Verifying whether the requesting subject has sufficient proof of identity | SSO sign-in with MFA |
| **Authorization** | Deciding what a subject is allowed to do on which resource | Reading a bucket, deploying an application, administering billing |
| **Entitlement** | A unit of permission or access capability attached to an identity | Group membership, role binding, project permissions |
| **Federation** | Allowing a system to trust an identity authenticated by another system | Corporate IdP issuing a SAML assertion for AWS |
| **Session** | An authentication state/artifact valid for a defined period of time | Cloud console session, STS temporary credentials |
| **Identity lifecycle** | The process of creating, modifying, suspending, and terminating an identity | JML, access review, revoking permissions upon offboarding |

**Key distinction:** Identity answers "who or what?", authentication answers "has the identity been proven?", and authorization answers "is this action permitted on this resource?". A person who signs in successfully can still be denied an operation if they lack cloud IAM permissions.

### 2.1. Three layers that can exist simultaneously

1. **Source of truth:** Human Resources Information System (HRIS) for employees; partner management system for contractors/collaborators; workload registry, CMDB, or issuance platform for machine identities. The source of truth determines when an identity is valid and who owns it.
2. **Identity store and IdP:** Stores principals, groups, attributes, and authentication methods; issues sign-in results or tokens to trusting systems.
3. **Cloud IAM and target applications:** Maps principals/groups/attributes to roles, policies, and permissions. Some services have internal accounts and permissions that require separate synchronization and inspection.

Do not equate an IdP account with a cloud-local account: a cloud provider may have root principals, emergency accounts, service accounts, or role sessions that exist independently of employees in the IdP. These types must be inventoried and have an ownership process.

## 3. Cloud identity architecture in the enterprise

~~~mermaid
flowchart TD
    HR["HRIS / HR system<br/>Status, department, identifier"] --> LC["Identity lifecycle / IGA<br/>JML, approval, reconciliation"]
    LC --> IDP["IdP / Directory<br/>Accounts, groups, MFA, sign-in policies"]
    LC --> PROV["Provisioning / SCIM or API<br/>Create, update, disable"]
    IDP -->|"SSO: SAML / OIDC"| FED["Cloud federation / trust"]
    FED --> IAM["Cloud IAM<br/>Role, policy, scope, conditions"]
    PROV --> APP["SaaS applications / target accounts"]
    IAM --> RESOURCE["Resources: compute, storage, database, API"]
    REG["Workload registry / CI-CD<br/>Owner, environment, purpose"] --> WI["Workload identity / federation<br/>Short-lived token or credential"]
    WI --> IAM
    IDP -.-> AUD["Logs / SIEM / audit"]
    PROV -.-> AUD
    IAM -.-> AUD
    LC -.-> AUD
~~~

The diagram illustrates logical relationships; actual products may combine multiple components. For example, an IGA platform may perform provisioning itself, or a cloud provider may offer both an identity directory and authorization tools.

A typical user access flow proceeds as follows:

1. HRIS confirms the employee is active and holds their current responsibilities.
2. The JML/IGA system creates or updates the profile in the IdP, computes groups, and requests approval for privileged permissions.
3. The user authenticates at the IdP; the IdP enforces MFA, device, and sign-in risk policies if configured.
4. Through federation/SSO, the cloud trusts the authentication result per the trust configuration; it then maps the identity to a principal, role, or session.
5. Cloud IAM checks permissions against policies and resource scopes at request time.
6. Centralized systems record sign-in events, permission grants/modifications/revocations, and sensitive activities for reconciliation and investigation.

**Control point:** Centralized authentication manages sign-in; **authorization and revocation at the target system must still be verified**. If an employee leaves the company but still has an independent access key, a direct role binding, or an unexpired session, SSO does not automatically eliminate all of those access paths.

## 4. Authentication, SSO, and identity federation in the cloud

### 4.1. SAML, OpenID Connect, and OAuth 2.0

| Mechanism | Suitable role | Common output | Points to control |
| --- | --- | --- | --- |
| **SAML 2.0** | Federation/SSO, especially enterprise applications and cloud consoles | SAML assertion containing subject, validity period, audience, attributes | Signature, issuer, audience, expiration, role mapping, trust configuration |
| **OpenID Connect (OIDC)** | Modern sign-in on web/mobile; federation | ID token, usually a JWT, describing the authentication event | issuer, audience, signature, expiry, nonce/state per flow, subject |
| **OAuth 2.0** | Authorization for a client to receive permission to call an API | Access token with scopes or granted permissions | Correct token audience/recipient, scope, lifetime, token protection |

OIDC is built on OAuth 2.0, but **ID tokens and access tokens serve different purposes**. An ID token is authentication information intended for a client matching the audience; an access token is the means to call a resource server. Do not use an ID token in place of an access token when an API requires an access token.

For example, an engineering team opens the cloud console via SAML SSO; a deployment pipeline may use an OIDC token issued by CI/CD to exchange for temporary cloud permissions. Both use a trust model, but the pipeline is a **workload** and must be restricted by repository, branch, environment, and allowed role.

### 4.2. Trust boundaries and access sessions

When configuring federation, you must determine:

- **Who is trusted:** The IdP/issuer, signing keys and key rotation mechanism, and source tenant or organization.
- **Whether the token is intended for this system:** Audience, recipient, validity period, and protocol conditions.
- **How the subject is mapped:** Stable identifier, roles/groups, and trusted attributes; avoid correlating identities solely by email, which can change or be reused.
- **How long the session can be used:** Lifetime of sessions and credentials, how to terminate a session during an incident, and the revocation process for issued tokens.

Locking an IdP account usually prevents **the next sign-in**, but does not guarantee that all already-issued tokens or sessions become invalid immediately. This behavior depends on the protocol, cloud provider, caching behavior, and the service's session/token revocation capabilities. The Leaver process must include a real verification step.

For highly privileged identities, prioritize **phishing-resistant MFA** (e.g., passkeys or security keys per organizational policy), apply sign-in conditions, and grant administrative privileges only for the required duration.

## 5. Authorization: Cloud IAM, RBAC, and ABAC

Cloud IAM is the layer that makes resource access decisions. The existence of an identity record does not mean the subject has permissions. Permissions are typically evaluated from **principal + action + resource + context**, and are then constrained by organization-level policies, permission boundaries, deny rules, or other conditions if supported by the platform.

**Role-Based Access Control (RBAC)** bundles permissions into roles: for example, a developer group can read logs in the dev environment; an on-call operator can deploy to a specific project. **Attribute-Based Access Control (ABAC)** evaluates attributes of the subject, resource, and context: for example, allowing reads only on resources whose project tag matches the assigned project, if the platform provides the corresponding mechanism.

| Control dimension | Weak model | Target model |
| --- | --- | --- |
| Scope | Organization-wide administrative privileges | Permissions scoped to the required account/project/subscription/resource |
| Permission assignment | Granted directly per individual, hard to trace | Standardized groups/roles with owners and approval policies |
| Duration | Privileged permissions exist indefinitely | Temporary permissions with expiration and periodic review |
| Conditions | Based solely on the account | Combines strong authentication, context, and appropriate attributes |
| Revocation | Deleting the account is treated as complete | Compares desired access against actual access across all related systems |

One guiding principle is **least privilege**: grant the minimum set of permissions needed to do the job, across the minimum scope and for the minimum duration. However, in practice this must be balanced with operability: do not automatically grant every permission based on HR attributes if that permission is sensitive or requires independent approval.

### 5.1. Example contextual policy

This is **illustrative pseudocode**, not syntax accepted by every cloud provider:

~~~yaml
principal:
  type: workforce
  employmentStatus: active
  team: platform
resource:
  environment: dev
  project: platform-learning
request:
  action: logs.read
decision:
  permit_when:
    - principal.employmentStatus == active
    - principal.team == platform
    - resource.environment == dev
    - resource.project == platform-learning
~~~

When an employee switches teams, attribute-dependent conditions can alter access decisions. However, **old direct role bindings or grants must still be detected and revoked**; ABAC does not automatically remove all residual privileges.

### 5.2. Privileged identities

Administrative accounts, break-glass accounts, root account owners, or identities with permission to modify IAM require separate policies: designated owner, strong authentication method, an independent access channel if the IdP fails, usage alerts, periodic checks, and retained audit trails. Emergency access must be protected while still remaining operational during an identity federation outage.

## 6. Joiner–Mover–Leaver for cloud identities

The JML trigger source should be an authoritative event (such as HR confirmation of onboarding, a title change, or a contract end date). A manual request without approval status and a clear owner easily creates orphan accounts.

| Phase | Trigger condition | Actions to perform | Completion evidence |
| --- | --- | --- | --- |
| **Joiner** | Verified employee/partner ID, effective date, owner | Create identity in IdP; assign role-based groups; provision necessary target accounts; grant approved cloud roles | Identity properly linked; sign-in valid; actual permissions match baseline |
| **Mover** | Change of team, project, position, environment, or sensitivity level | Recompute desired access; revoke permissions tied to the old role; grant new role permissions per policy/approval; check secondary accounts | Differences between old and new permissions resolved; owner/scope updated |
| **Leaver** | Offboarding, contract expiration, loss of eligibility | Block sign-in; disable target accounts; revoke grants/role bindings, revocable sessions or keys; handle delegated accounts, tokens, groups, guests | Identity cannot access via identified paths; logs and target confirmations recorded |

### 6.1. Joiner: create the right identity from the start

Required information should include: immutable identifier from the source system, active status, personnel type, organizational unit, role, manager, and start/end dates if applicable. Email or display name are typically **mutable attributes** and should not serve as the sole key to correlate identities across systems.

For example, the onboarding system has source ID **EMP-1042**; the IdP creates a stable user ID and binds it to that code. HR changes the user's email after a name change; cloud account correlation still relies on the properly matched identifier, avoiding the creation of a duplicate account.

Provisioning must follow the **effective date** and policy: an identity may be prepared before the start date, but necessary permissions should only be activated at the appropriate time; production or administrative permissions require separate approval.

### 6.2. Mover: revoking old permissions is mandatory

When an employee moves from production operations to analytics, merely adding the new group leaves behind the old operational permissions. The proper flow includes:

1. Receive the change event and determine the effective time.
2. Compute **desired access** based on the new role and active exceptions.
3. Compare against **actual access** from the IdP, IAM, and target applications.
4. Revoke roles, groups, grants, and delegated permissions that no longer have a valid justification; grant new permissions once approval conditions are satisfied.
5. Re-verify state at the target systems; record short-term exceptions with an expiration date.

For high-risk changes, the order of granting and revoking must be controlled to avoid a window where the user simultaneously holds two conflicting permission sets. This is a **separation of duties (SoD)** requirement alongside least privilege.

### 6.3. Leaver: block access and address residual permissions

A Leaver process can include the following revocation layers:

**Identity layer:** Update source status; lock/disable in the IdP and cloud-local accounts; handle guest accounts and backup accounts tied to the individual.

**Permission layer:** Remove group memberships, role assignments, policy bindings, and direct permissions across relevant cloud tenants/accounts/projects and SaaS applications.

**Credential/session layer:** Revoke or disable access keys, personal access tokens, refresh tokens, and sessions that support revocation; require re-authentication or wait for expiration for mechanisms that do not support immediate revocation; rotate shared credentials if the departing person previously held them.

**Ownership layer:** Transfer resources, pipelines, keys, service accounts, and automation owned by that person to a valid owner before stopping necessary dependencies.

**Verification layer:** Reconcile both the identity source and target systems; test and confirm no permissions remain under permitted test scenarios; store completion status and failures for follow-up.

**Note:** Some systems use "suspend/disable" while others use "delete/deprovision"; do not delete data required to be retained by retention or business policies merely to complete revocation. The security objective is to block access and remove invalid permissions while complying with data policies.

## 7. Provisioning: SCIM, APIs, JIT, and reconciliation

**System for Cross-domain Identity Management (SCIM)** is a protocol/specification commonly used to manage users, groups, and certain attributes via API. The source system can request creating an account, updating attributes/groups, or transitioning a user to an inactive state if the target system supports it.

SCIM and SSO solve different parts of the problem:

- **SSO/Federation:** The user authenticates and is accepted for sign-in through a trust relationship.
- **SCIM/Provisioning:** The target system receives and updates account/group state.
- **Cloud IAM:** The target system checks operational permissions against resources.

**Just-in-time (JIT) provisioning** can create an account when a user signs in for the first time. That is not the same as **JIT privileged access** (granting time-bound privileged access), nor does it replace a Leaver process if an account already exists and the user never signs in again.

### 7.1. Identity synchronization lifecycle pattern

~~~mermaid
sequenceDiagram
    participant H as HRIS / authoritative source
    participant L as Lifecycle / IGA
    participant I as IdP
    participant T as Cloud / SaaS
    H->>L: Joiner or Mover or Leaver
    L->>I: Create/update/disable identity
    L->>T: Provision or revoke via SCIM/API
    T-->>L: Execution result
    L->>T: Read back actual state and permissions
    T-->>L: User, groups, role bindings, status
    L->>L: Compare desired vs actual; log audit
    opt Discrepancy or transient error
        L->>T: Controlled retry / create remediation event
    end
~~~

Required operational capabilities include:

1. **Stable identifier:** Accurately match the person to target accounts using managed mappings; guard against reused emails, duplicate names, and account merges.
2. **Idempotency:** Re-running a request does not create duplicate users or grants; use correlation keys and detect already-completed operations.
3. **Retry and error handling:** Distinguish transient errors from incorrect API permissions, invalid data, and conflicting accounts; alert when deprovisioning cannot complete on time.
4. **Reconciliation:** Periodically pull actual access from the cloud rather than simply trusting that an API returned success.
5. **Audit trail:** Record the source event, executing actor/service, approvals, before/after changes, timestamps, and verification results.
6. **Latency:** Set reasonable processing thresholds by risk level; for offboarding personnel or compromised-account incidents, prioritize blocking sign-in immediately and then completing target permission revocations.

When HR data is incomplete or contradictory, the system should place the request into a review/remediation state instead of automatically attaching sensitive permissions. A failed Leaver event cannot be considered complete merely because a request was sent.

## 8. Workload identities, service accounts, and CI/CD

Not every cloud identity belongs to a human. An application may read a secret, a virtual machine may write logs, a workload on Kubernetes may call storage, or CI/CD may deploy a release. These identities also require a lifecycle, owners, and permission boundaries.

| Identity type | Common authentication method | Key risk | Governance approach |
| --- | --- | --- | --- |
| Cloud-hosted workload | Managed identity, instance/workload role, platform-issued token | Overly broad role; shared across environments | Per-workload/per-environment scope, short-lived tokens |
| External CI/CD | OIDC federation or token exchange | Trust policy allows any repository/branch | Restrict issuer, audience, repository, branch, environment |
| Traditional service account | Static key/secret if no alternative exists | Exposed key, multi-year lifetime, unclear owner | Secret vault, rotation, expiry, monitoring, and key retirement |
| Human-created machine account | May be tied to a personal account | Person leaves while jobs still run, or vice versa | Separate ownership by service; handover and disablement plan |

**Prefer short-lived credentials and federation/managed identity** when supported by the platform. For example, a pipeline receives a short-lived OIDC token, proves a valid execution origin, and exchanges it for temporary cloud credentials scoped to a single deployment role. The pipeline does not need to store long-lived access keys in environment variables.

Mandatory governance attributes for a workload should include: ID, owning system, primary/backup owner, purpose, environment, required permissions, deployment location, creation time, review/expiration date, and link to the code repository/CI/CD where applicable.

**JML for workloads** can be understood similarly:

- **Joiner:** Create the identity via Infrastructure as Code or an approved workflow; assign an owner and least-privilege role; enable logging.
- **Mover:** When changing environments, applications, or owners, recompute trust/policies; revoke unneeded keys and roles.
- **Leaver:** When deleting a workload/pipeline, revoke related trust, role bindings, and secrets; verify no valid API calls remain from that identity.

Avoid binding an application's runtime permissions directly to an individual developer's personal account. An employee leaving the company must not halt a critical workload due to lack of handover, and a workload must not retain the access path of a former employee.

## 9. Applying across major cloud ecosystems

Each provider uses different terminology, yet two common questions remain: **who is the subject proven to be** and **which permissions are allowed on which resources**.

| Ecosystem | Typical identification/authentication component | Typical cloud authorization component | Preferred machine identity when applicable |
| --- | --- | --- | --- |
| **AWS** | External IdP connected to AWS IAM Identity Center, or other federation mechanisms | AWS IAM roles, policies, AWS STS temporary credentials, account/resource permissions | IAM roles for compute/workloads; OIDC federation for CI/CD |
| **Microsoft Azure** | Microsoft Entra ID, federation/SSO, MFA, and sign-in policies | Azure RBAC role assignments at management group/subscription/resource group/resource; service-specific permissions | Managed identities, workload identity federation |
| **Google Cloud** | Google Cloud Identity or Google Workspace and external IdP federation | Google Cloud IAM principals, roles, policy bindings at organization/folder/project/resource | Service accounts combined with Workload Identity Federation or platform identity mechanisms |

The table provides architectural examples only; detailed capabilities depend on the service, version, and configuration. Never assume that a user who is "an admin in the IdP" automatically has admin privileges across every cloud account/project.

### 9.1. Multi-cloud model

Organizations using multiple clouds should establish a shared personnel identifier and a unified JML process, while **inventorying actual permissions separately per target**. One individual may simultaneously hold IdP groups, Azure RBAC assignments, AWS IAM role trusts/permission sets, and Google Cloud IAM bindings. Revoking in one place does not prove the other targets are clean.

Equivalent-sounding roles across providers rarely share the exact same scope. When migrating workloads or personnel, review policies by specific resources and actions rather than copying role titles.

## 10. End-to-end scenario: employee changes roles then leaves

Suppose **Mai** joins the platform engineering team; her HR record has immutable ID **EMP-1042**. The company has a central IdP and three cloud environments: dev, staging, and production.

**Step 1 – Joiner.** HR emits an onboarding event; the workflow creates the IdP account, assigns the engineering group, enforces strong authentication, and grants roles to read logs and deploy to dev. Mai signs in via SSO and selects the corresponding role; she has no production administration privileges. The system logs: the HR event, subject ID, approver, attached roles, and permission readback result.

**Step 2 – Mover.** Mai transfers to the data analytics team. The new policy allows reading classified data in the analytics project; dev deployment permissions from her previous role are no longer needed. The workflow removes the old groups/roles, adds the new role, checks directly attached grants, and confirms production privileges still do not exist.

**Step 3 – Leaver.** HR confirms her termination date; the IdP account is disabled on time. Cloud IAM is reconciled to revoke remaining role bindings, personal API keys if any, guest accounts, and revocable sessions. If Mai was the owner of a pipeline, ownership is transferred and credentials are rotated per procedure. Checks across target clouds show no valid access paths remain.

Example of a permission discrepancy detection event (fictional data):

~~~json
{
  "eventType": "identity_access_reconciliation",
  "identityId": "EMP-1042",
  "lifecycleState": "moved",
  "resourceScope": "cloud-dev/project-platform",
  "desiredRoles": [],
  "actualRoles": ["developer-deploy"],
  "decision": "revoke_stale_role",
  "approvalReference": "MOVE-2048",
  "verificationState": "pending",
  "timestamp": "2026-11-23T07:00:00Z"
}
~~~

This event is **not yet proof of revocation**: `verificationState` is still `pending`. Only when the target operation succeeds and a readback confirms the old role is gone should it be updated to `verified`; if it fails, alert and continue remediation.

### 10.1. Desired access and actual access model

~~~text
desired = policy(identity.currentStatus, role, team, scope, approvals)
actual  = discoverEffectiveAccess(identity, allRelevantTargets)

stale   = actual - desired
missing = desired - actual

for entitlement in stale:
    revoke(entitlement)

for entitlement in missing:
    grant_only_if_authorized(entitlement)

verify_against_targets()
record_approval_changes_outcomes_and_exceptions()
~~~

This is a conceptual model: effective permissions may be inherited via groups, nested groups, role assumption, resource policies, or conditional rules. Therefore, `discoverEffectiveAccess` must inspect all relevant grant paths; simple set subtraction is only valid once data has been normalized to the same scope and semantics.

## 11. Common risks and detection

| Risk | Indicator | Control or action |
| --- | --- | --- |
| **Orphan identity** | Account has permissions but no valid owner or source record can be found | Reconcile identity ID against HR/registry, assign an owner, suspend and investigate per procedure |
| **Privilege accumulation** | User changing roles retains old groups and permissions | Compare desired/actual, revoke at target systems, conduct periodic reviews |
| **Long-lived credentials** | Access keys or secrets exist for a long time without rotation dates | Migrate to workload federation/managed identity; set expiration and rotation |
| **Federation misconfiguration** | Trust accepts tokens from an overly broad issuer, audience, or subject | Strictly bind issuer/audience/claims; verify signatures and role-granting conditions |
| **Shadow/local accounts** | Cloud-local users exist outside the IdP and outside JML | Inventory cloud principals, assign owners, manage emergency accounts separately |
| **Provisioning drift** | IdP is disabled but SaaS/cloud account remains active | Monitor SCIM/API failures; reconcile; verify revocation directly |
| **Overly broad groups/roles** | Members of a shared group receive bulk admin privileges | Scope roles by function and boundary; require approval/PIM/JIT for sensitive privileges |
| **Missing audit logs** | Only the "revoke" request appears without an outcome | Log source events, change commands, target outcomes, approvers, and timestamps |

Useful operational metrics:

- **Time to revoke access:** Duration from Leaver effective time until related permissions are verified revoked (e.g., measure P95 by risk tier).
- **Orphan identity count:** Principals holding permissions without a valid source or confirmed owner.
- **Permission drift rate:** Identities whose actual access differs from desired access after a reconciliation cycle.
- **Unreviewed privileged accounts/credentials:** Includes direct grants, static keys, break-glass accounts, and workload identities.
- **Evidence-backed completion rate:** JML events that have a target readback result rather than only a request log.

Metrics should be segmented across users, privileged accounts, and workloads; a single uniform threshold can hide severe risks in sensitive tiers.

## 12. Cloud identity design and operations checklist

When implementing or assessing a cloud identity system, check the following items:

1. **Source and ownership:** Every person/workload has a stable identifier, an authoritative source, and a clear owner.
2. **Separation of responsibilities:** IdP authenticates, IAM policies authorize, and IGA/lifecycle orchestrates changes and verification.
3. **Secure federation:** Tokens/assertions are validated for issuer, audience, signature, expiration, and appropriate trust conditions.
4. **Least privilege:** Roles/policies are constrained by action, resource, and environment; elevated privileges require approval and are time-bound where feasible.
5. **Verified synchronization:** SCIM/API/JIT implement identity matching rules, idempotency, retries, error handling, and actual-access reconciliation.
6. **Complete Mover and Leaver:** Remove old permissions and handle cloud-local accounts, owned service accounts, credentials, and sessions per platform capabilities.
7. **Dedicated workload identities:** Do not embed long-lived access keys where federation/managed identities can be used; every workload has an owner and lifecycle.
8. **Auditability:** Maintain logs for JML, approvals, role bindings, sign-ins, significant token/credential events, and post-revocation confirmations.
9. **Periodic reviews:** Detect direct grants, orphan identities, expired guests, ownerless groups, and multi-cloud drift.
10. **Contingency plan:** Have procedures for IdP/federation outages, compromised privileged accounts, and deprovisioning failures while preserving evidence.

## 13. Concept summary

Cloud identity is the representation layer for subjects across cloud infrastructure and services; cloud IAM uses the authenticated identity along with policies and context to make authorization decisions. **IdP and SSO** unify the authentication experience; **SCIM/APIs** synchronize account states; **RBAC/ABAC** organize permissions; and **JML and reconciliation** ensure permissions track the actual status of humans or workloads.

An identity lifecycle management system is considered fully executed only when Joiner, Mover, or Leaver events result in **the correct permission state at the target clouds**, verified with audit evidence. In particular, you must proactively find and eliminate **residual access** after role changes, contract terminations, or workload retirements.
