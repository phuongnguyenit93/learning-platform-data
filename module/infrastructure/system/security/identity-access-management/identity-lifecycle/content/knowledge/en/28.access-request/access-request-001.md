# What Is an Access Request in IAM Identity Lifecycle Management?

## 1. Concept of Access Request

An **access request** is a **structured request to grant, modify, renew, or revoke access** to a specific resource, application, or function. In **Identity and Access Management (IAM)**, this request is the input to a **controlled decision-making and execution process**: identifying who needs access, the reason, scope, conditions, authorized approvers, duration, and evidence of the outcome.

For example, Lan is a new employee in the Finance department. Lan needs to view expense reports, so she submits a request for the **reports.read** permission in the Finance Portal application. The request may go through her manager and the data owner. Once approved, IAM orchestrates the assignment of the group or entitlement in the application. Finally, the system must **read back the access at the target** to verify that Lan can actually access only the permitted reports without excess permissions.

**An access request does not equal access granted.** Clicking "Submit Request," receiving an "Approved" email, or even getting an "HTTP 200" response from a connector is not enough to conclude that access works correctly. Request, approval, provisioning, authorization, and reconciliation are distinct states or responsibilities.

This lesson belongs to the **Access request** chapter in the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. The scope of the module covers identity management across **Joiner–Mover–Leaver (JML)**, from subject verification, account creation, and access provisioning to review/revocation after role changes; connecting **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and reducing **residual access**.

### Learning Objectives

After completing this lesson, readers will be able to:

1. Explain what an access request is and distinguish it from authentication, authorization, approval, and fulfillment.
2. Identify the required information for a valid access request.
3. Describe the request lifecycle, participating roles, and possible resulting states.
4. Understand how **risk, least privilege, SoD, RBAC/ABAC, and JIT access** influence decisions.
5. Connect the request process with **IdP/SSO/SCIM**, actual entitlements, and the JML lifecycle.
6. Design handling for timeouts, rejections, provisioning errors, request modifications, expiration, and revocation.
7. Record audit trails and measure the difference between **requested – approved – provisioned – verified**.

## 2. Distinguishing Commonly Confused Terms

| Concept | Question It Answers | Example | What It Does Not Automatically Guarantee |
|---|---|---|---|
| **Identity proofing** | To what extent is the registrant bound to the claimed identity? | HRIS and verified profile | Having access to an application |
| **Authentication** | Who controls this session/credential? | Lan signs in to the IdP with a security key | Being approved to access Finance data |
| **Access request** | Who requests which permission, on which target, and why? | Requesting `reports.read` for project Alpha | That the request will definitely be accepted |
| **Approval** | Has an authorized party agreed to grant the access? | Data owner approves | That the connector has created the group at the target |
| **Provisioning** | Has the system updated the account/group/entitlement? | SCIM adds a group member | That old sessions/tokens have lost other permissions |
| **Authorization** | Is the action permitted at request time? | The API permits reading a specific report | That an access review has been completed |
| **Fulfillment** | Has the request executed all required operations? | IAM completes access granting | That there is no access discrepancy without readback |
| **Reconciliation** | Does the actual state match the desired state? | Reading back group membership and testing policy controls | That all out-of-scope systems are secure |
| **Access review/attestation** | Is existing access still needed and valid? | Manager certifies roles quarterly | That all invalid access has actually been removed |

**A request is a business object in a workflow**, whereas **permission, entitlement, group, and role** are objects used to represent and enforce access.

### An Easy-to-Remember Phrase

**Request → Decision → Provision → Verify** is the standard logical sequence. When an identity changes or the duration expires, the sequence also requires **Revoke → Verify revoked**.

## 3. Why Do Enterprises Need an Access Request Process?

If access is granted via free-form emails or chat messages like "make me admin please," organizations typically encounter the following issues:

- No consistent way to know **who is requesting access** and **on whose behalf they are requesting it**.
- Failure to record **business purpose, duration, and scope**.
- Granting access based on personal relationships without verifying the **owner** or SoD.
- A vague request can lead to overly broad roles, violating **least privilege**.
- No mechanism to detect expired entitlements that remain active.
- An employee changing departments **accumulates new permissions without revoking old ones**.
- When someone leaves the organization, IAM does not know which permissions were granted under which **relationship** to revoke them.
- Auditors only have emails or tickets that cannot be linked to **actual permission changes**.

Access requests transform access-granting decisions into a **traceable, explainable, automatable, and reconcilable** process. However, adding more approval steps does not automatically improve security; low-risk requests can be **auto-approved by policy** once sufficient conditions are verified.

## 4. Who Participates in an Access Request?

| Role | Typical Responsibility | Boundary to Maintain |
|---|---|---|
| **Requester** | Initiates the request | Does not implicitly have approval authority |
| **Beneficiary / subject** | Person or workload that will receive the access | May differ from the requester |
| **Manager** | Verifies business need, job function, and duration | Not necessarily the data owner |
| **Resource owner / Data owner** | Decides who may access sensitive resources | Should not approve outside their ownership scope |
| **Application owner** | Verifies entitlements and provisioning capability in the app | Does not replace SoD/security policies |
| **IAM/IGA** | Orchestrates requests, policies, approvals, and fulfillment | Should not grant outside approved decisions |
| **Security / Compliance** | Defines risk levels, SoD, exceptions, and auditing | Cannot evaluate access based solely on role names |
| **IdP** | Authentication/MFA/SSO and identity state | Does not automatically know all local app permissions |
| **Provisioning connector** | Calls SCIM/API/CLI within permitted scope | HTTP success alone is not readback |
| **Policy engine / PEP** | Enforces permissions at actual actions and resources | Must rely on verified data |
| **Auditor** | Evaluates the process, evidence, and exceptions | Does not grant access to themselves |

### Requesting Access on Behalf of Someone Else

A manager may request access for a new employee, or a sponsor may request access for a contractor. The system must record **requesterId** and **beneficiaryId** **separately**. Access checks must apply to the **beneficiary**, while permission to submit a request on behalf of another person must apply to the **requester**.

For example, a request may be submitted by a manager, but the account to be provisioned is the employee's user account; submitting a valid request does not allow the manager to sign in using that employee's account.

## 5. Common Types of Access Requests

| Request Type | Purpose | Example |
|---|---|---|
| **Grant** | Grant access that does not yet exist | Assign role `REPORT_READER` |
| **Modify / Change** | Change the scope or conditions of access | Switch region from North to South |
| **Revoke / Remove** | Proactively request access removal | Remove group `SALES_EXPORT` |
| **Renew / Extend** | Extend time-bound access | Extend project access for two more weeks |
| **Temporary / JIT** | Grant access for a short window | `production.deploy` for 30 minutes |
| **Privileged access** | Request sensitive administrative actions | `user.assignRole`, `database.admin` |
| **Delegated access** | Access under controlled delegation | Delegate approves requests within a time limit |
| **Contractor/Partner access** | Access tied to a contractual relationship | Partner accessing the project portal |
| **Non-human access** | Credentials/scopes for services/workloads | Batch job reading a specific bucket |
| **Emergency / Break-glass** | Emergency access via a dedicated procedure | Incident response when the standard approval flow is unavailable |

A single portal can consolidate these types, but **approval policies and revocation mechanisms do not have to be identical**. For instance, a department transfer request must not be used as a way to automatically extend Admin privileges.

### Access Requests Differ from Incident/Change Tickets

- An **Incident** describes an outage or issue requiring remediation.
- A **Change request** describes a planned system modification.
- An **Access request** specifically describes the requested entitlement or access action.

Tickets can be linked together via **purposeRef**, but an open incident **does not automatically mean a privileged access request is approved**.

## 6. Access Catalog: How Do Users Request the Right Access?

An **access catalog** is a directory of permissions or access packages that an eligible subject can request. It prevents users from having to guess technical group names like **app_fin_read_v3**.

A catalog item should describe:

- **Business display name** and clear purpose.
- Protected **Application/resource**.
- Actual **Action or entitlement** granted.
- **Scope**: tenant, region, project, dataset, environment.
- **Risk level** and authentication/MFA requirements.
- **Eligibility**: which roles, relationships, or teams may request it.
- **Approval route**: manager, data owner, security, or policy auto-approval.
- **Default/maximum duration**.
- **Fulfillment method**: SCIM Group, API, or PAM.
- **Owner and access review cadence**.

### Example Catalog Item

~~~json
{
  "catalogItemId": "finance-report-reader",
  "displayName": "View Finance Expense Reports",
  "applicationId": "finance-portal",
  "allowedActions": ["report.read"],
  "resourceScopeType": "department",
  "eligiblePopulation": "ACTIVE_FINANCE_EMPLOYEES",
  "riskLevel": "MODERATE",
  "approvalRoute": ["LINE_MANAGER", "DATA_OWNER"],
  "maxDurationDays": 90,
  "fulfillmentType": "SCIM_GROUP_MEMBERSHIP",
  "technicalEntitlement": "finance-report-read",
  "ownerTeam": "Finance-Data"
}
~~~

This is an **illustrative schema**, not a SCIM core schema. The **technicalEntitlement** value is the identifier to be mapped to the target system; users should not be allowed to type an arbitrary role name and ask IAM to grant it immediately.

### Reducing Role Explosion

The catalog should prioritize **business access** with clear boundaries. Separate attributes such as region, tenant, or project into verified scopes where appropriate, rather than generating a new role for every combination. However, **distinct business functions** such as **report.read** and **payment.approve** still require separate permissions.

## 7. Minimum Information in an Access Request

A request suitable for automation typically needs the following fields:

| Field | Purpose | Rule |
|---|---|---|
| **requestId** | Workflow ID | Server-generated, unique |
| **requestType** | Grant/Change/Revoke/Renew/JIT | Chosen from supported types |
| **requesterId** | Who created the request | Verified from a trusted session/ticket |
| **beneficiaryId** | Who receives the access | Bound to a persistent identity and relationship |
| **relationshipId** | Work/contractual basis | Distinguishes multiple relationships of the same person |
| **applicationId** | Target application | Selected from a governed catalog |
| **catalogItemId** | Requested permission | Reject non-existent permissions |
| **resourceScope** | Resource boundary | Tenant/region/project per policy |
| **justification** | Business purpose | Specific enough and avoids unnecessary sensitive data |
| **requestedFrom/Until** | Effective time window | Includes timezone and does not exceed TTL |
| **approvals** | Who approved and on what basis | Independent, with timestamp and policy |
| **state/version** | Workflow state and version | Supports retry/concurrency |
| **correlationId** | Links events/connectors/audits | Never used as a credential |
| **sourceEventId** | JML reference when applicable | Prevents processing stale events |
| **idempotencyKey** | Prevents duplicate requests when supported | Bound to stable transaction semantics |

**Do not put passwords, access tokens, private keys, recovery codes, or connector tokens into a request.** A request describes intent and decisions, not a secret store.

## 8. Access Request JSON Example

~~~json
{
  "requestId": "ar-20261123-0018",
  "requestType": "GRANT",
  "requesterId": "person-7812",
  "beneficiaryId": "person-2046",
  "relationshipId": "employment-2046-v1",
  "applicationId": "finance-portal",
  "catalogItemId": "finance-report-reader",
  "requestedAccess": {
    "action": "report.read",
    "scope": {
      "tenantId": "org-vn",
      "department": "Finance"
    }
  },
  "purposeRef": "TASK-2026-1427",
  "justification": "Process expense reports for the assigned team",
  "requestedFrom": "2026-12-01T08:00:00+07:00",
  "requestedUntil": "2027-02-28T17:00:00+07:00",
  "requestState": "PENDING_APPROVAL",
  "policyVersion": "finance-access-v4",
  "correlationId": "corr-b3e5"
}
~~~

This example illustrates **a workflow record created or enriched on the server side**, not a payload where the client can choose every field. In a real system, the server must generate `requestId`, verify `requesterId` from the session, resolve the beneficiary/relationship, and validate the duration/tenant.

### Common Misconceptions

- **requesterId differs from beneficiaryId:** the manager is requesting access for the employee.
- **requestedUntil is not grantedUntil:** the approved duration may be **shorter** than the requested duration.
- **A GRANT request is not an ACTIVE entitlement:** the request state is still `PENDING_APPROVAL`.
- **Scope should not be inferred from email:** tenant and department must be checked against authoritative sources.
- **Policy version does not guarantee policy correctness:** it must be governed, reviewed, and tested.

## 9. End-to-End Access Request Process

~~~mermaid
flowchart TD
    START[User or JML event] --> SUB[Submit access request]
    SUB --> VAL{Identity / catalog / scope valid?}
    VAL -->|No| REJ[Reject / request additional info]
    VAL -->|Yes| ELIG{Eligibility + risk + SoD}
    ELIG -->|Failed| REJ
    ELIG -->|Passed| APP{Approval required?}
    APP -->|Yes| ROUTE[Manager / Resource owner / Security]
    ROUTE --> DEC{Approval decision}
    DEC -->|Deny| REJ
    DEC -->|Approve| PROV[Provision to desired state]
    APP -->|Policy auto-approve| PROV
    PROV --> VERIFY{Target readback + authorization}
    VERIFY -->|Incorrect| FIX[Retry / remediation / escalation]
    FIX --> PROV
    VERIFY -->|Correct| GRANT[Fulfilled / access verified]
    GRANT --> EVENT[Expiry / Mover / Leaver / revoke]
    EVENT --> REMOVE[Remove entitlements + revoke token/session]
    REMOVE --> CHECK[Verify revoked and audit]
~~~

This is **a reference workflow**; not every product implements the exact same states. **Retry loops must be bounded and have an owner**; if access cannot be granted or removed properly, the workflow must record **PARTIAL/FAILED** rather than looping indefinitely.

### Eight Recommended Steps

1. **Submit:** confirm the requester and the need.
2. **Validate:** verify input data, relationship, catalog, and effective dates.
3. **Evaluate:** assess least privilege, eligibility, SoD, risk, and duration.
4. **Approve:** collect decisions from authorized subjects/software.
5. **Fulfill:** orchestrate account, group, entitlement, or JIT grant updates.
6. **Verify:** read target state and evaluate effective authorization.
7. **Notify:** report accurate outcomes without false success notifications.
8. **Review/revoke:** re-check upon expiration, role change, or Leaver event.

## 10. Request State Machine: What States Exist?

A system should clearly distinguish between **request state** and **entitlement state**.

| Illustrative Request State | Meaning | Can Access Be Used Yet? |
|---|---|---|
| **DRAFT** | Request not yet submitted | Not via this request |
| **SUBMITTED** | Submitted with a tracking ID | Not yet |
| **VALIDATING** | Checking input and eligibility | Not yet |
| **PENDING_APPROVAL** | Waiting for authorized person/policy | Not yet |
| **REJECTED** | Not approved | No |
| **CANCELED** | Canceled by requester or policy | No; if partially provisioned, must roll back/revoke |
| **APPROVED** | Decision permits fulfillment | Not necessarily |
| **PROVISIONING** | Updating the target application | Not necessarily |
| **VERIFYING** | Reading back state | Not confirmed yet |
| **FULFILLED** | Access granted and verified within scope | Potentially, subject to time window and session |
| **PARTIAL/FAILED** | Discrepancy or failure occurred | Must not be marked complete |
| **EXPIRED/REVOKED** | Related access has ended | Actions should no longer be permitted |

Not every system needs to maintain all these states. What matters is **separating the decision milestone, target operations, and actual usable access**.

### Separate Entitlement States

An entitlement can be in **NOT_GRANTED, ACTIVE, SUSPENDED, EXPIRED, REVOKED** states. After a request becomes `FULFILLED`, a Leaver event can move the entitlement to `REVOKED`, while the request history retains **FULFILLED** as a past granting event. Historical request status must never be used to authorize current access.

### Changes or Cancellations Mid-Flight

If a request is modified in **scope, duration, or beneficiary**, the system must re-evaluate the impact on approval. Prior approval signatures must not be retained for a substantively altered request. If a request is canceled **after the connector has partially provisioned access**, a **compensating action** and reconciliation of the executed steps are required.

## 11. Eligibility: Who Is Allowed to Request?

**Eligibility** determines whether a subject is **allowed to submit a request for a specific access type/scope**. It is distinct from **already having been granted access**.

Examples:

- An ACTIVE Finance employee can request the Finance Reader role.
- An engineer on the on-call schedule can request JIT restart access for that specific service.
- A contractor can only request access to projects with an active sponsor and valid contract.
- A Leaver cannot activate new permissions.
- A manager can submit requests on behalf of employees in their team, but cannot request access for users outside the tenant in violation of policy.

### Conditions to Check

| Condition | Example | Trusted Source |
|---|---|---|
| **Lifecycle state** | ACTIVE, prior to Leaver `effectiveAt` | HRIS/IAM |
| **Relationship** | Active contract | HRIS/contract registry |
| **Job function** | Finance employee | HRIS/IGA approved mapping |
| **Resource ownership** | Belongs to the right project or tenant | Resource/project registry |
| **Training/certification** | Holds required certification per policy | Authorized LMS/system |
| **Existing access** | Already holds or lacks equivalent access | Target readback |
| **SoD constraints** | Holds no conflicting permissions | IAM policy and business history |
| **Risk/MFA/device** | Session has sufficient assurance | IdP, managed device |
| **Time** | Not expired and within valid window | Server clock and policy |

**Do not let users self-assert `lifecycleState=ACTIVE` or `roles=ADMIN` and use them directly in policy.** Every security attribute must come from a verified source.

## 12. Least Privilege: Requesting the Right Action, Resource, and Duration

An access request should follow three dimensions:

\[
AccessNeed = (Action,\ ResourceScope,\ TimeWindow)
\]

Examples:

| Need | Overly Broad Request | Better Request |
|---|---|---|
| View monthly report | Finance Global Admin | `report.read` on assigned department |
| Restart a service | Cloud Owner across entire subscription | `service.restart` for specific service, 30 minutes |
| Export data for audit | Database superuser | `report.export` on approved dataset, with masking |
| Manage a project's group | Directory Admin | `project.member.add` on that project |
| Create deployments | Standing Production Admin | JIT `deployment.deploy` on service/environment |

**The purpose must map to the permission.** A request stating "need admin to do work" without a task description may require additional information. Conversely, overly lengthy justifications should not be forced for low-risk baseline permissions when official evidence already exists.

### Avoiding Role Explosion

Requested access can be expressed using a **functional role** plus a **resource scope** rather than creating separate roles for every region, tenant, and project. This is only safe when the target application **actually enforces the scope**; a catalog listing "region=north" while the connector assigns global-admin is still misconfigured access.

## 13. Approval Workflow: Who Decides to Grant Access?

Approval ensures that access aligns with business need and risk. A route may include:

- **Manager approval:** confirms the task and business reason.
- **Resource/Data owner approval:** confirms permission to access sensitive data or systems.
- **Application owner approval:** confirms the right entitlement and impact on the application.
- **Security/Compliance approval:** handles privileged access, SoD, or exceptions.
- **Automatic policy approval:** when conditions are clear, low-risk, and pre-approved by policy.

### Illustrative Approval Matrix

| Request | Nature | Review Mechanism |
|---|---|---|
| Read department wiki | Low baseline | Policy can auto-approve |
| Finance report reader | Internal data | Manager + data owner when required by policy |
| Export sensitive customer data | High risk | Owner + risk controls/MFA |
| `production.deploy` | Temporary privilege | JIT, step-up, SoD, and independent approver |
| `user.assignRole` | IAM administrative privilege | Appropriate Security/IAM owner |
| Service account `secret.read` | Sensitive credential | Workload owner + secret owner |
| Contractor admin | External relationship | Sponsor, owner, and strict duration |

**Not all requests need the same number of approval rounds.** An overly complex workflow pushes people to seek workarounds. The goal is control based on **risk, policy, and accountability**, not the number of Approve buttons.

## 14. SoD and Cases Where Self-Approval Is Prohibited

**Separation of Duties (SoD)** prevents one person from creating, approving, executing, or verifying conflicting steps within the same process when prohibited by policy.

### Static SoD Example

A user holding **vendor.create** must not simultaneously hold **vendor.payment.approve** within the same scope if internal rules forbid the combination.

### Dynamic SoD Example

Lan holds the **FINANCE_APPROVER** role, but must not execute **invoice.approve** on an invoice Lan created herself. Approval of the role request does not replace per-invoice SoD checks.

### Critical Checks

1. Is the requester self-approving their own request?
2. Is the approver authorized to approve that specific **scope** and still ACTIVE?
3. Does the approver have a dependency/conflict requiring duty separation?
4. Will the new grant give the beneficiary two conflicting permissions simultaneously?
5. Are existing direct grants, nested groups, and role inheritance accounted for?
6. Is approval delegation still valid and not expanding authority beyond policy?

**Do not check role names alone.** Evaluate **effective permissions**, resource scope, and operation history for dynamic SoD.

## 15. Risk-Based Approval and MFA

The system can assess risk based on **resource sensitivity, action, data scope, duration, privilege level, device posture, and behavioral signals**.

| Risk Level | Example | Control Direction |
|---|---|---|
| **Low** | Reading standard internal documents | Eligibility check + appropriate auto-approval |
| **Medium** | Viewing team customer data | Manager/resource owner and scope |
| **High** | Bulk export, modifying IAM permissions | Independent approval, MFA/step-up, monitoring |
| **Critical/Emergency** | Break-glass, production root, secret read | PAM/JIT, short duration, monitoring, and post-review |

### MFA Does Not Equal Approval

**MFA** proves the session meets authentication requirements, whereas **approval** is a business-justified access-granting decision. Having a security key does not automatically make someone an admin; an approver clicking approve also does not replace **phishing-resistant MFA** if required by policy.

### Timing of Authentication

For privileged actions, **step-up authentication near the time of activation or execution** may be required. An SSO session authenticated hours earlier does not implicitly satisfy all high-risk decisions.

## 16. Policy Evaluation Before and After Approval

Safety conditions must be evaluated at **decision time** and, when warranted, **immediately before provisioning**.

Suppose a request is approved at 09:00 and enters a queue. At 09:05, HRIS emits an immediate Leaver event. If the connector still grants access at 09:10 merely because the request was `APPROVED`, the system has created unauthorized access.

### Illustrative Pseudocode

~~~text
function evaluateAccessRequest(request, phase):
    requester = loadTrustedIdentity(request.requesterId)
    beneficiary = loadTrustedIdentity(request.beneficiaryId)
    relationship = loadCurrentRelationship(request.relationshipId)
    catalogItem = loadApprovedAccessCatalog(request.catalogItemId)

    if not requesterCanRequestFor(requester, beneficiary):
        return DENY

    if not relationship.belongsTo(beneficiary):
        return DENY

    if not relationship.isActiveFor(request.requestedFrom):
        return DENY

    if not catalogItem.allows(request.target, request.scope):
        return DENY

    if not meetsLeastPrivilegeAndDuration(request, catalogItem):
        return DENY

    if hasSeparationOfDutiesConflict(beneficiary, request):
        return DENY

    if requiresStrongAuth(request) and not verifiedAssuranceSatisfied():
        return REQUIRE_STEP_UP

    if not approvedUnderCurrentRules(request):
        return PENDING_APPROVAL

    if phase == BEFORE_PROVISIONING:
        latest = readCurrentAuthoritativeLifecycle(beneficiary)
        if latest.isTerminatedOrSuspendedFor(request):
            return DENY
        if request.version != loadLatestRequestVersion(request.id):
            return STALE_REQUEST

    return PERMIT_FULFILLMENT
~~~

This is **illustrative pseudocode**, not standard SCIM/OIDC syntax or production code. Some valid future-dated grants may be prepared before `effectiveAt` but **must not be enforced early**. The process needs separate modeling for **prepared vs. active**, rather than equating "not yet ACTIVE" with "impossible to prepare."

### Policy Does Not Replace Provisioning

A policy returning **PERMIT_FULFILLMENT** only authorizes executing the provisioning step. Final success still depends on **the connector, target state, RBAC/ABAC, and reconciliation**.

## 17. From Access Request to RBAC/ABAC/PBAC and Real Actions

A request may specify a **business entitlement**, while the application backend must evaluate actual runtime authorization.

For example, Lan requests **Finance Reports Reader**. IGA maps the catalog item to the SCIM group **finance-report-read**. When Lan calls the API, the system can evaluate:

~~~text
permit if
    identity.lifecycleState == ACTIVE
    and action == "report.read"
    and subject.hasPermission("finance.report.read")
    and resource.tenantId == subject.tenantId
    and resource.department in subject.allowedDepartments
    and resource.classification <= subject.clearance
    and session.meetsAuthenticationPolicy
else deny
~~~

This is logical pseudocode; comparing `classification` must use an organization-managed ordered hierarchy, not arbitrary string comparison.

### Layers That Cannot Be Skipped

- **RBAC:** which types of actions the role/group permits.
- **ABAC:** subject, resource, and context attributes limiting scope.
- **PBAC:** combining rules and guardrails.
- **ReBAC:** relationship-based access such as owner/member/delegated approver where applicable.
- **Object-level authorization:** **which** specific report is accessible.
- **SoD:** whether conflicts exist with other permissions/actions.
- **Session/MFA:** whether the session is valid and meets assurance requirements.

**An approved access request does not replace per-action authorization checks.** If an application only checks the route or sees a token with a `read` scope, users might access resources outside their tenant.

## 18. How Do IdP, SSO, SCIM, and Access Requests Work Together?

### IdP/SSO

The IdP authenticates users, enforces MFA, and provides federation (SAML/OIDC). **SSO does not automatically create all entitlements.** A user may sign in to an application successfully yet lack the required groups or roles.

### SCIM Provisioning

SCIM 2.0 commonly synchronizes **User/Group** objects over HTTP APIs. An IAM/IdP provisioning connector can add a User to a Group after approval and remove access upon expiration.

Key points to understand:

- A **SCIM User** is not an access request; the User record reflects the account at the SP.
- **SCIM User.groups** in the core schema is read-only; membership changes are typically performed via **Group.members** when supported by the target.
- SCIM does not define a generic **approval request** workflow in its core User/Group schema.
- **`active=false`** is commonly used to request User deactivation, but does not implicitly revoke all local sessions or access tokens.
- Some SaaS roles/licenses/permissions require **dedicated APIs**, not just the Group API.

### Integration Architecture

~~~mermaid
flowchart LR
    HR[HRIS / contract authority] --> IAM[IAM / IGA]
    U[Requester / beneficiary] --> PORTAL[Access request portal]
    PORTAL --> IAM
    IAM --> POLICY[Eligibility / Approval / SoD]
    POLICY --> PROV[Provisioning / SCIM / API]
    PROV --> APP[Target application]
    IAM --> IDP[IdP / SSO / MFA]
    IDP -->|SAML/OIDC| APP
    APP --> AUTH[RBAC/ABAC/PBAC at action]
    APP --> RECON[Target readback / Reconciliation]
    RECON --> IAM
    IAM --> AUDIT[Audit / Access review]
~~~

**Account provisioning, authentication, and authorization are three separate layers.** Access requests give them a shared basis and evidence trail, but never substitute one layer for another.

## 19. Fulfillment: Applying Access on the Target System

Once approved, fulfillment may involve multiple tasks:

1. Create or verify the account on the target system.
2. Link the identity ID to a trusted target account ID.
3. Assign Group/Role/Entitlement according to the catalog mapping.
4. Adjust scope, `effectiveFrom`/`Until`, or conditional policies.
5. Issue short-lived credentials or open a PAM session if JIT.
6. Record each connector's outcome and log evidence.
7. Read back the target state to verify correctness.

### One Request May Require Multiple Connectors

For example, the Finance Analyst entitlement requires a SaaS group, a cloud role, and database view read access. If two operations succeed and one fails, the system must not report "all access granted." It must reflect **PARTIAL** and decide whether to roll back or complete the remainder per policy.

### Do Not Assign Broad Permissions to Mask Errors

If `FINANCE_READER` cannot yet be mapped in an application, operations teams should not "temporarily grant Admin so it works." Fix the catalog/connector mapping, apply least privilege, and record a time-bound exception if permitted by the organization.

## 20. Idempotency, Timeouts, and Out-of-Order Events

IAM systems are often asynchronous: queued requests, connector timeouts, duplicate webhooks, and delayed HRIS updates. Access requests require **controlled retries**.

### Scenario 1: Provisioned Successfully but Response Lost

IAM sends a SCIM PATCH to add `Group.members`; the application adds the member, but the network times out before returning the response. If the worker retries blindly, discrepancies or provider-specific errors can occur.

**Handling:** read back membership, compare `targetUserId`/`GroupId` and desired state before retrying. Do not treat a timeout as "definitely not done."

### Scenario 2: Duplicate User Creation

After a `POST /Users` timeout, retrying `POST` without a lookup can create a duplicate account or return `409`. Use **mapping via immutable ID**, target readback, and multi-candidate handling rather than picking the first account sharing an email.

### Scenario 3: Leaver Occurs While Request Is Pending

A request is `APPROVED` for an employee, but before fulfillment, that employee becomes a Leaver. The worker must not execute the grant using a stale snapshot. It must **re-check authoritative lifecycle state** and block stale workflows via **version/fencing**.

### Scenario 4: Request Modified After Approval

A request is approved for **read**, but the requester edits it to **export**. The old approval no longer covers the new action; the system must **invalidate the prior decision** and route the request through the appropriate review.

### Stability Principles

- Every request has a stable **requestId**.
- Every operation has a **correlation/operation ID** and clear desired state.
- Workers implement **deduplication** and version checks.
- **Read-before-create** for uncertain outcomes.
- Retries have **backoff, limits, and alerting**.
- Never allow stale jobs to re-grant access after Mover/Leaver events.
- Distinguish **acknowledgment** from post-readback state.

## 21. Access Requests in the Joiner Lifecycle

Joiner involves a new identity and the permissions needed to begin work. Organizations can combine automated **birthright access** with access requests for specialized privileges.

### What Is Birthright Access?

This is the baseline set of permissions determined by policy from an official position/relationship—for example, a new hire receiving an email account and access to training materials. **Manual requests are not necessarily required for every baseline permission**, though event/provisioning evidence and auditability are still needed.

### When Does a Joiner Need a Separate Access Request?

- Access to sensitive data beyond baseline.
- Administrative or data export permissions.
- Access requiring resource owner approval.
- Task-based project access not derivable from the job role.
- Time-bound, contractor, or partner access.

### Joiner Flow

1. HRIS/contract source verifies `personId`, `relationshipId`, and `effectiveAt`.
2. IAM checks identity proofing, avoids duplicate accounts, and prepares the IdP account.
3. Enrollment/MFA is completed as required.
4. Policy computes baseline access and request eligibility.
5. Separate requests are submitted as needed, with approval and scope.
6. SCIM/API provisions accounts and entitlements on targets.
7. Applications enforce RBAC/ABAC at action time; IAM performs readback.
8. Readiness is reported only once the permissions **required for work at that time** are achieved.

**Creating an account prior to the start date does not mean requests may activate permissions before `effectiveAt`.** Some systems may pre-stage access early, provided execution is blocked until conditions become valid.

## 22. Access Requests in the Mover Lifecycle

Mover occurs when an employee changes department, role, manager, project, contract, or scope. Both **new access to grant** and **old access to remove** must be managed.

### Example

Lan moves from Sales to Finance:

| Entitlement/Action | Before Mover | Desired After Mover | Operation |
|---|---|---|---|
| CRM Sales Reader | Yes | No | Revoke |
| Customer Export | Yes via exception | No | Early revoke |
| Finance Report Reader | No | Yes | Grant per policy |
| Invoice Approver | No | Only if approved | Access request + SoD |
| Production Admin | No | No | Do not grant |

### The Problem With Handling Only New Requests

If IAM only sees "Finance Reader granted" and closes the Mover workflow, the account may retain customer export rights. This is **privilege accumulation**. Mover requires **comparing the desired permission set against existing access**, generating revoke operations, and verifying at the target.

### Pending Requests During a Role Change

An unapproved request for Sales access when Lan moves to Finance should be **re-evaluated or canceled**. An approval notification from an old assignment must not grant entitlements to the current account. Policy must check **relationship/job version** at both decision and fulfillment time.

## 23. Access Requests in the Leaver Lifecycle

When an employment or contract relationship ends, the system must handle **all open requests** and **previously granted permissions** associated with it.

### Checklist of Actions

1. Verify the Leaver event from an authoritative source, including `relationshipId` and `effectiveAt`.
2. **Block new requests**, activations, or policy-violating renewals.
3. **Cancel/suspend pending requests** whose underlying basis has expired.
4. **Revoke entitlements** granted via prior requests scoped to that relationship.
5. Disable or restrict the IdP/SSO account and terminate sessions appropriately.
6. Deactivate/remove groups on applications via SCIM/API.
7. Handle local accounts, PATs, API keys, SSH keys, access/refresh tokens, PAM sessions, and standalone credentials.
8. Transfer ownership of data/workloads when necessary rather than blindly deleting business resources.
9. Reconcile actual access; if revocation is incomplete, keep the workflow **PARTIAL/OPEN**.

### Urgent Leaver Case

If an employee's termination takes effect immediately at 16:00 while an access request was approved at 15:50 but not yet provisioned, the system must **block fulfillment**. If partially provisioned, target compensation/revocation is required.

### One Person With Multiple Relationships

An individual may simultaneously hold valid **employee** and **contractor** relationships. When one relationship ends, revoke permissions derived from that relationship; do not mistakenly delete valid permissions belonging to another active relationship. **Relationship ID and grant provenance** help determine the exact scope.

### Should Previously FULFILLED Requests Be Deleted?

No. **Historical evidence** should generally be retained per retention policy, while current access state must be revoked/absent once the relationship basis ends. **Never use historical `FULFILLED` status to authorize new sign-in requests.**

## 24. Renewal, Expiration, and Just-in-Time Access

Many permissions should only be granted **for as long as needed**:

- Project access until the project close date.
- Contractor access until contract expiration.
- Export access during an audit period.
- Privileged access for 30–60 minutes or a task window.
- Delegated approval while the accountable person is absent.

### Validity Window

One way to model this:

\[
GrantValid(t) \iff effectiveFrom \leq t < effectiveUntil
\]

The `effectiveUntil` bound is an **exclusive bound**; at or after that timestamp, the grant is no longer permitted. Trusted server time, timezones, and clock skew must be accounted for.

### Should Renewal Be Automatic?

Renewal should not be treated as a self-extending property. Extension requires re-verifying **an ACTIVE relationship, ongoing valid task, owner, approval, SoD, risk level, and total duration limits**. Especially for sensitive privileges, automatic renewal chains must not turn JIT into standing access.

### Eligible Does Not Mean Active

In JIT/PAM/PIM:

- **Eligible:** permitted to **request activation** of a privilege.
- **Active:** an activated grant with defined scope and duration.
- **Expired/Revoked:** must not be used as a basis for `Permit`.

An access request approved for **eligible** status does not mean the role is currently Active. The system must explicitly record which outcome applies.

## 25. Contractors, Partners, and Delegated Requests

Access requests do not serve internal employees alone.

### Contractor/Partner

When a contractor needs project access:

- The sponsor and contract source must verify **relationship, scope, and expiration date**.
- Accounts may be federated to a partner IdP or created as guest accounts per policy.
- Access requires a **resource owner** and environment boundaries.
- Request expiry must not exceed contract terms if prohibited by policy.
- Upon contract termination, cease **eligibility, grants, sessions, and related credentials**.
- Do not assume the internal employee HRIS is a complete source for all contractors.

### Delegated Requester

Managers or service desks may create requests on behalf of others. Requirements:

- Enforce **canRequestFor(requester, beneficiary)**.
- Identify the **beneficiary** via trusted IDs, not email alone.
- Restrict granting access to tenants, regions, or apps outside management scope.
- Record **who initiated, who approved, and who receives access**.
- Prevent delegated requesters from creating requests and self-approving under someone else's name.

### Delegated Access

A request for **delegated authority to perform actions** (e.g., an assistant approving on someone's behalf) differs from "submitting on behalf of." It requires a dedicated policy covering **principal, action, resource, duration, and delegation boundaries**.

## 26. Service Accounts, Workloads, and Non-Human Access Requests

Service accounts, bots, devices, and workloads also need access, yet usually **lack direct HR lifecycles**. Requests must rely on a **workload registry and technical owner**.

| Factor | Example |
|---|---|
| **Beneficiary** | `workload:reporting-batch` |
| **Owner** | Analytics Platform Team |
| **Action** | `object.read` |
| **Resource** | bucket `reports-prod/approved` |
| **Environment** | `production` |
| **Purpose** | Scheduled report generation job |
| **Grant mechanism** | Workload identity federation or narrow IAM role |
| **Credential** | Short-lived tokens, managed identity, certificate |
| **Review/expiry** | Aligned with project and workload lifecycle |
| **Owner Leaver handling** | Transfer ownership, review secrets and permissions |

**Never let bots use an employee's SSO password or share a generic admin account.** When an owning employee leaves, valid production workloads should not necessarily be deleted; **reassign ownership and re-evaluate permissions/secrets**.

### Avoiding the Confused Deputy

If service A requests permission to call API B, the token/grant must specify **subject, client, audience, and resource**. Do not pass a token intended for API A to other services and assume proper authorization.

## 27. Break-Glass: Emergency Access Requests

**Break-glass** is reserved for predefined emergencies when normal workflows may be too slow or unavailable.

| Control | Requirement |
|---|---|
| **Eligibility** | Pre-identified accounts/subjects |
| **Purpose** | Genuine incident and urgent justification |
| **Approval/alternative** | Organizationally pre-approved alternative control path |
| **Scope** | Minimum permissions achievable during the incident |
| **Credential** | Vault/offline protection depending on architecture, no uncontrolled sharing |
| **Duration** | Time-limited and revoked promptly once the incident passes |
| **Audit/Alert** | Near real-time alerting and evidence logging |
| **Post-review** | Post-incident analysis confirming no abuse |
| **Testing** | Verify the emergency path actually works during an IdP/PAM outage |

**Break-glass is not a bypass for auditing or permanent Permit-all.** If certain conditions are temporarily relaxed, clear rationale and compensating controls are mandatory. Do not equate every "URGENT" request with valid break-glass access.

## 28. Audit Trail: Events to Record

To answer "why does this person have this permission?", the audit chain must link:

1. **RequestCreated** – requester, beneficiary, scope, catalog item, purpose.
2. **Validated/Rejected** – eligibility outcome and reason.
3. **ApprovalRequested** – approver route and timestamp.
4. **ApprovalGranted/Denied** – decision, actor, policy version.
5. **ProvisioningStarted** – connector, target, operation ID.
6. **ProvisioningAcknowledged** – API result without secrets.
7. **EntitlementObserved** – readback of account/role/group and timestamp.
8. **AccessActivated** – from when and with what scope.
9. **AccessUsed** – action, resource, outcome at enforcement point when needed.
10. **AccessExpired/Revoked** – cause, session/token, and target cleanup.
11. **RevocationObserved** – evidence that access is blocked.
12. **AccessReviewAttested** – reviewer and decision to retain/remove access.

### Example Audit Event

~~~json
{
  "eventId": "audit-ar-20261123-029",
  "correlationId": "corr-b3e5",
  "requestId": "ar-20261123-0018",
  "operationId": "scim-add-finance-report-2046",
  "subjectId": "person-2046",
  "targetSystem": "finance-portal",
  "targetAccountId": "app-user-7839",
  "entitlement": "finance-report-read",
  "eventType": "EntitlementObserved",
  "observedState": "PRESENT",
  "sourcePolicyVersion": "finance-access-v4",
  "eventTime": "2026-12-01T08:03:00+07:00"
}
~~~

This example is not a standard audit schema. All logs must protect PII according to access control/retention policies and **must never contain passwords, access tokens, refresh tokens, private keys, or session cookies**.

### Separating Approval and Execution Evidence

An `ApprovalGranted` record demonstrates the decision; an `EntitlementObserved` record demonstrates the target state. Without target evidence, one cannot claim the approval was fully executed.

## 29. Reconciliation: Proving Access Was Granted or Revoked Correctly

**Reconciliation** compares:

- **Desired state** – computed by IAM from JML, policies, approvals, and active requests.
- **Observed state** – accounts, groups, roles, direct grants, and sessions/credentials read from target systems.

| Discrepancy | Situation | Remediation |
|---|---|---|
| **MISSING_ENTITLEMENT** | Approved but target has not provisioned | Valid retry, investigate connector |
| **EXCESS_ENTITLEMENT** | Target holds access outside desired state | Remove/investigate basis of access |
| **WRONG_TARGET_ACCOUNT** | Assigned to wrong account sharing email | Lock mapping, fix via identity ID |
| **EXPIRED_BUT_ACTIVE** | Expired access still enforced | Revoke/block and log incident |
| **LEAVER_RESIDUAL_ACCESS** | Account is Leaver yet retains sessions/API keys | Multi-layer remediation |
| **DUPLICATE_REQUEST** | Two requests grant same access with unclear source | Deduplicate without removing validly backed access |
| **UNOWNED_GRANT** | No owner or approval basis | Review/revoke based on risk |
| **PARTIAL_FULFILLMENT** | Some connectors succeeded, others failed | Compensate and continue reconciling |

### Evidence From Each System

- SCIM/API GET/lookup for Users and Groups.
- Cloud IAM role binding/permission readback.
- Database privileges and active sessions.
- SaaS local roles/direct entitlements.
- Token introspection/RS state where applicable.
- PAM session/grant status.
- Controlled resource/action authorization tests.

**A `FULFILLED` request does not prove all other out-of-scope access paths have been revoked.** Reports must document **coverage and visibility gaps**.

## 30. SLAs, Incidents, and Operational Metrics

### Key SLAs to Distinguish

- **Time to first decision:** from Submitted to initial processing/decision.
- **Approval lead time:** from pending approval to decision.
- **Provisioning lead time:** from Approved to connector completion.
- **Time to verified access:** from Approved to verified working access readback.
- **Time to revoke:** from expiration/Leaver timestamp until the target stops accepting the access.
- **Exception resolution time:** duration findings remain open.

For routine access, effectiveness means **reasonable provisioning time and accurate permissions**; for Leavers or emergency revocations, the priority is **actual time-to-block**.

### Suggested Metrics

| Metric | Meaning |
|---|---|
| **Request volume by access type** | Commonly requested permissions, guiding catalog improvements |
| **Auto-approval rate by risk tier** | Rate of auto-approval aligned with appropriate risk |
| **Approval aging** | Stale pending requests, unresponsive owners or approvers |
| **Rejection and rework rate** | Quality of catalog/inputs and policies |
| **Fulfillment success rate** | Rate of accurate provisioning across all required connectors |
| **Partial provisioning backlog** | Unresolved partially fulfilled access |
| **Verified grant coverage** | Share of requests with target readback |
| **Expired rights still active** | Expired permissions not yet revoked |
| **Mover excess entitlement count** | Old permissions remaining after role change |
| **Leaver revoke latency** | Delay in blocking after `effectiveAt` |
| **Unowned access catalog items** | Permissions lacking an owner or approval route |
| **SoD violations prevented** | Conflicting requests blocked |
| **Request-to-identity mapping errors** | Incorrect beneficiary/target IDs |
| **Break-glass usage** | Emergency invocation counts and root causes |
| **Audit/reconciliation coverage** | Level of evidence and covered systems |

Do not measure success solely by **number of approved requests**: fast approvals that grant incorrect scope or cannot be revoked increase risk.

## 31. Runbook: Handling Stuck or Misprovisioned Access Requests

### A. Request Pending Approval Too Long

1. Verify the request has not expired and the beneficiary still has a valid relationship.
2. Check the approval route and catalog item owner.
3. Check whether the approver has changed roles or become a Leaver.
4. Escalate per policy; never reassign approver to the requester themselves.
5. If the need has passed, cancel the request rather than approving late.

### B. APPROVED Without Access

1. Check target account mapping (immutable ID instead of email).
2. Verify the connector is authorized to call the right tenant/endpoint.
3. Inspect each operation's result and HTTP/API errors.
4. For timeouts, perform readback before retrying.
5. Check Group/Role/Permission at the target and effective timestamps.
6. Check SSO/MFA/session if provisioned yet unusable.
7. Never grant broad Admin permissions to fix a Reader request.

### C. Revoked in IAM Yet Still Usable

1. Prioritize blocking high-risk actions at the application/gateway as possible.
2. Check target direct grants, nested groups, and local accounts.
3. Check valid tokens, session cookies, refresh tokens, and role caches.
4. Check SCIM/API outcomes and eventual consistency.
5. Reconcile each in-scope system and open findings for residual access.
6. Close only once target evidence confirms blocking or exceptions are explicitly governed.

### D. Access Granted to the Wrong Person

1. Identify the target account that actually received the entitlement.
2. Stop the erroneous access and assess data impact.
3. Compare requester/beneficiary, identity/relationship, and target mapping.
4. Check duplicate requests, recycled emails, or filters returning multiple users.
5. Fix mapping from authoritative sources; never patch manually based on matching usernames.
6. Record incident/audit details and add regression tests.

## 32. End-to-End Walkthrough: Access Requests Across Joiner–Mover–Leaver

Suppose Lan joins the company, initially in Sales and later transferring to Finance. The organization uses an IdP with SSO, IGA, and applications provisioned via SCIM/APIs.

### Phase 1 — Joiner

HRIS records Lan with **person-2046**, a `relationshipId`, and an effective date. IAM creates the IdP account and grants Sales baseline access. Lan completes MFA enrollment. Lan needs to read Sales reports for project Alpha, so she submits an **Access request** with action **report.read**, resource scope, and duration. Her manager confirms the task, and the data owner approves. The SCIM connector creates membership in the application, and IAM readback verifies tenant-scoped access. Lan signs in via SSO and can read only authorized data.

### Phase 2 — Time-Bound Privileged Request

Lan assists with an incident requiring data export for reconciliation over 45 minutes. Lan does not hold standing **DATA_ADMIN**. The JIT broker verifies eligibility, MFA, ticket, and approval, then activates **report.export** on the permitted dataset for the approved window. Upon expiration, the system removes the grant and checks tokens/sessions to prevent unauthorized exports.

### Phase 3 — Mover

Lan transfers to Finance. HRIS updates the job/relationship version. IAM recomputes desired state: removes Sales permissions, grants Finance Reader per policy, and routes a request for **invoice.approve** through SoD/separate approval. A pending old Sales export request must be canceled or re-evaluated rather than granted after Mover.

### Phase 4 — Leaver

Lan leaves the company, and the Leaver event takes effect. IdP disables login, pending requests are invalidated, and IGA revokes entitlements and JIT grants tied to the relationship. SCIM/API deprovisions accounts/groups in apps while addressing local sessions, PATs, OAuth tokens, secrets, and non-SSO access paths. If a connector reports success while the API still accepts an old token, the workflow is **not considered fully revoked**.

### Phase 5 — Rejoiner

Lan returns to work in a different role. IAM may link identity history per policy, but must verify the new relationship. Old approvals, access requests, or entitlements **do not automatically restore**. New access is granted based on current duties and authoritative approvals.

### Key Takeaway

**An access request is a record of business need and granting decisions, not a permanent access state.** To maintain security throughout JML, every request must be bound to the right identity/relationship, pass appropriate policies and approvals, undergo controlled fulfillment, and be verified via readback and revoked when the underlying basis ends.

## 33. Access Request System Design Checklist

1. **Definitions:** Are request, approval, provisioning, authorization, and reconciliation separated?
2. **Subjects:** Are requester and beneficiary stored separately with trusted identity IDs?
3. **Relationships:** Are `relationshipId`, `effectiveAt`, and HRIS/contract sources validated?
4. **Catalog:** Do requestable items have business names, scope, owners, and entitlement mappings?
5. **Action/resource:** Are specific actions and resource/tenant/environment scopes specified?
6. **Least privilege:** Do requests avoid defaulting to overly broad or indefinite roles?
7. **Eligibility:** Is the beneficiary ACTIVE and within the eligible population?
8. **Approval:** Do approvers have proper authority without policy-violating self-approval?
9. **MFA/risk:** Do sensitive actions enforce step-up and corresponding controls?
10. **Request state:** Are `SUBMITTED`, `APPROVED`, `PROVISIONING`, `VERIFIED`, and `PARTIAL` distinct?
11. **Timeout/retry:** Does the connector perform readback before retrying uncertain outcomes?
12. **Concurrent changes:** Do request versions and JML source versions prevent stale grants?
13. **SSO/SCIM:** Are authentication and account/group provisioning separated?
14. **RBAC/ABAC/PBAC:** Do APIs still enforce action/object/context checks at runtime?
15. **Joiner:** Is baseline granted at the right time, with special privileges requiring separate requests?
16. **Mover:** Is old access revoked and are pending requests re-evaluated?
17. **Leaver:** Are pending requests invalidated and permissions/tokens/sessions/credentials handled?
18. **Expiry/JIT:** Is temporary access time-bound and genuinely revoked?
19. **Rejoiner:** Are old approvals/roles prevented from automatically reactivating?
20. **Contractor:** Are sponsor and contract expiration included in eligibility?
21. **Non-human:** Do workloads have dedicated owners, client identities, and credentials?
22. **Break-glass:** Is there a controlled emergency process with auditing and post-review?
23. **Evidence:** Are requests, decisions, target operations, readbacks, and revocations linked by correlation ID?
24. **PII/secrets:** Are logs free of tokens, private keys, passwords, or unnecessary sensitive data?
25. **Metrics:** Are time-to-verified-access and time-to-revoke measured rather than approval rate alone?
26. **Coverage:** Are non-SSO apps/credentials and reconciliation limits documented?
27. **Closure:** Are fulfillment/revocation closed only once target states comply and discrepancies are handled?

### Key Takeaways

**An access request is a justified request to grant, modify, renew, or revoke a subject's access on a defined resource.** A valid request must answer **who requests, who benefits, what permission, where, why, when, who approves, and how the outcome is verified**. **Submitted is not Approved; Approved is not Provisioned; Provisioned is not necessarily Verified.** Within the **IAM Identity Lifecycle**, access requests must coordinate with **identity proofing, IdP/SSO, SCIM, RBAC/ABAC, JIT/least privilege, session/token management, and reconciliation**; upon **Mover or Leaver** events, unsupported permissions must be removed, stale requests handled, and **zero residual access** verified.
