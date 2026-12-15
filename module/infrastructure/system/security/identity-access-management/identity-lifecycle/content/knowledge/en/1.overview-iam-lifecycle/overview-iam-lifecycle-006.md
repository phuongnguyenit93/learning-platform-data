# Joiner–Mover–Leaver

## 1. What Problem Does Joiner–Mover–Leaver Solve?

In an enterprise, access to applications and data must change with the working relationship. A new employee needs tools on their start date; an employee transferring departments needs new permissions **and old permissions revoked**; a departing employee must be blocked from accessing every relevant system.

**Joiner–Mover–Leaver (JML)** is a model for managing three critical event groups in the **identity lifecycle**:

- **Joiner:** a person or entity begins a valid relationship with the organization; IAM verifies the identity, creates/links accounts, and grants required permissions.
- **Mover:** the person or entity remains managed by the organization, but their role, team, project, scope, or access conditions change; IAM recomputes the entitlement set and adjusts target systems.
- **Leaver:** the relationship or usage purpose ends; IAM blocks login paths, revokes permissions and credentials, verifies actual state, and transfers resources when needed.

JML applies to employees, interns, partners, contractors, and **workload identities / service accounts**, even though their event sources differ.

This lesson belongs to the **`SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`** module, aiming to explore **verification, account creation, access provisioning, reviews, and revocation** in IAM, connecting **IdP, SSO, SCIM, RBAC/ABAC**, machine identities, and auditing to **reduce residual access**.

### A First Example

**Trung** is hired into the customer support team, later transfers to finance, and eventually leaves the company.

| Point in Time | Event | Desired Entitlement Set |
| --- | --- | --- |
| Work start date | Joiner | Email, internal tools, permission to read/update tickets within assigned scope |
| Department transfer date | Mover | Revoke no-longer-needed support permissions; grant approved finance permissions |
| Effective departure date | Leaver | No remaining login rights or access to applications, data, and related credentials |
| Post-departure | Reconciliation | No out-of-policy residual accounts/sessions/permissions; logs retained per regulation |

**The JML process cannot be considered complete merely because HRIS recorded the change.** IAM must turn the event into **actual** changes in target systems and prove that outcome.

## 2. Distinguishing Business Events from Technical Operations

A JML event typically originates from an **authoritative source**, for example:

- **HRIS** for employees: new hires, position changes, leaves of absence, contract termination.
- **Contract system or internal sponsor** for partners and contractors: signing, renewal, scope change, termination.
- **Service catalog, deployment registry, or IaC** for workloads: service creation, environment/owner change, service retirement.

The business event `employee.terminated` **is not** the technical command `disable user`. A single event can generate multiple actions:

```mermaid
flowchart TD
    S["Authoritative source: HRIS / contracts / service catalog"]
    S -->|"JML event"| I["IAM / IGA<br/>Identify identity and status"]
    I --> D["Compute target entitlement set<br/>RBAC / ABAC / approvals"]
    D --> P["Provision / modify / deprovision"]
    P --> A["IdP and directory"]
    P --> B["SaaS via SCIM / API"]
    P --> C["Cloud / internal systems"]
    A --> V["Read back and reconcile"]
    B --> V
    C --> V
    V -->|"Mismatch"| E["Retry / alert / exception handling"]
    E --> P
    V --> U["Audit / evidence"]
```

**Key point:** the business source decides **what is allowed to exist**, while IAM must track **what actually exists** in the IdP and each application.

### Distinguishing Identity, Account, and Entitlement

| Concept | Example | How JML Impacts It |
| --- | --- | --- |
| **Identity** | Person with internal ID `person-701` | Create, update attributes, transition lifecycle status |
| **Account** | IdP, Git, CRM, cloud accounts | Provision, update, disable, link, or handle retention |
| **Entitlement** | `SupportAgent` role, `finance.report.read` permission | Grant new, keep, restrict, or revoke |
| **Credential/session** | Passkey, SSH key, PAT, refresh token, web session | Issue, rotate, expire, or revoke per platform support |
| **Resource ownership** | Repository, pipeline, document, workflow | Hand over or change owner on Mover/Leaver |

One identity can have many accounts. Locking one account does not automatically change all other accounts; revoking an entitlement also does not necessarily invalidate previously issued sessions.

## 3. Minimum Data Required to Process JML

Before automating, the system needs to know **which identity**, **which event**, **when it takes effect**, and **which policies apply**.

| Data | Purpose | Common Mistake |
| --- | --- | --- |
| `sourceSystem`, `sourceSubjectId` | Identify authoritative source and source record | Using only email or display name as the key |
| `identityId` | Stable governance ID mapping multiple accounts | Creating a new identity on every email change |
| `eventId`, `eventType` | Traceability, avoid processing the same event multiple times | Re-running events causing duplicate permission grants |
| `effectiveAt` | When the business change takes effect | Equating notification receipt time with departure time |
| `eventVersion` / revision | Handle stale, out-of-order events | A late Mover event reopening access after Leaver |
| `department`, `jobRole`, `managerId` | Compute permissions, approval workflows | Trusting user self-declared attributes |
| `employmentType`, `contractEndAt` | Distinguish employee/contractor and expiration | Contractor accounts never expiring |
| `requestedExceptions` / approval | Govern out-of-baseline permissions | Granting requested privileges without an approver |
| `targetAccounts` / mapping | Identify target accounts to update | Missing unlinked local accounts |
| `correlationId` | Link event logs, requests, actions, and results | Inability to prove permissions were revoked |

Example of a Mover event, **illustrative data**:

```json
{
  "eventId": "hr-event-906",
  "eventType": "employee.department.changed",
  "sourceSystem": "hris",
  "sourceSubjectId": "HR-0701",
  "identityId": "person-701",
  "eventVersion": 8,
  "effectiveAt": "2026-12-01T09:00:00+07:00",
  "attributes": {
    "oldDepartment": "Support",
    "newDepartment": "Finance",
    "newJobRole": "FinancialAnalyst",
    "managerId": "person-107"
  },
  "correlationId": "jml-2026-00418"
}
```

The fields in this example are not a universal standard schema. Event names and integration structures depend on the actual platform.

### Three Types of Timestamps to Observe

- **Effective time:** when the business change takes effect, e.g., contract expiration on the approved date.
- **Processing time:** when IAM receives and processes the event; may lag due to queues.
- **Enforcement/verification time:** when permissions are **actually** granted/revoked at the target app and verified.

For security requirements, measure Leaver latency by **when access is blocked**, not merely when HRIS was updated.

## 4. The Joiner Process: Verification, Preparation, and Initial Access

**Joiner** must achieve two goals simultaneously: newcomers can work on time and are granted only the permissions they need.

### 4.1. Implementation Flow

1. **Receive approved event:** verify source, employee/partner ID, start date, and manager. Avoid trusting an email address as proof of identity.
2. **Verify identity and handle duplicates:** look up by stable ID; for rehires, check the relationship to the previous identity.
3. **Create identity:** assign `identityId`, identity type, `pending` status or equivalent, owner/manager, and attribute source.
4. **Determine birthright/baseline access:** applications needed for the job type and department, such as email, time tracking, and internal docs.
5. **Evaluate additional access:** sensitive financial, admin, and production permissions must have justification, approval, and an expiration time if appropriate.
6. **Provision accounts:** create accounts in the IdP/directory and target systems via SCIM, connectors, APIs, or controlled processes.
7. **Configure AuthN:** enroll passkeys, MFA, or appropriate authentication methods; ensure account recovery steps are secure.
8. **Activate at effective time:** access rights take effect only when policy allows; pre-provisioning an account does not mean opening access early.
9. **Verify and notify:** read back status from each target system, handle errors, and save evidence of provisioned accounts/permissions.

### 4.2. Role-Based Provisioning Example

Employee **Mai** joins the support department:

| Permission | Auto-Granted? | Basis |
| --- | --- | --- |
| Email and general internal systems | Usually yes, as baseline | Active employment relationship |
| CRM: view and update team tickets | Can be granted by role | `SupportAgent` and team scope |
| Export all customer data | Not by default | Separate approval, purpose, and time limit |
| IdP administration | No | Special admin role, PAM controls |
| Production deployment | No | Job need, approval, short-lived access |

**Role-Based Access Control (RBAC)** can assign baseline permissions by job role. **Attribute-Based Access Control (ABAC)** can restrict by department, tenant, region, active status, or session conditions.

### 4.3. Difference Between Account Readiness and Active Permissions

An account may be successfully created via SCIM without having the required groups. Conversely, an account may already have a role yet remain disabled because the start date has not arrived. Therefore Joiner must confirm:

- Does the account exist for the right person and right tenant?
- Does the account have the right status and groups at the **current time**?
- Does the user have a valid, secure authentication mechanism?
- Do sensitive permissions have full approvals?
- Are permissions active in the API/app itself, or only recorded in an IAM request?

### 4.4. Special Joiner Cases

- **Pre-joiner:** prepare identity/accounts while restricting permissions and preserving the effective date.
- **No-show / offer rescinded:** deactivate and clean up pre-provisioned permissions; do not leave pending accounts lingering forever.
- **Rehire:** verify the subject, decide on linking previous identity/accounts; **never auto-restore old privileges**.
- **Contractors:** require a sponsor, purpose, and contract expiration date; access should not continue past expiration without valid renewal.

## 5. The Mover Process: Granting New Access and Revoking Old Access

**Mover** occurs when department, job title, project, manager, contract, environment, or job scope changes. The user may continue logging in with the same IdP account while needing a different entitlement set.

### 5.1. Why Is Mover Easily Overlooked?

Onboarding systems are usually good at **granting permissions**; when a role changes, the new unit may request adding new groups while no one takes responsibility for removing old groups. This is the source of **privilege accumulation** and **residual access**.

Example permissions for someone transferring Support → Finance:

```text
Actual permissions before Mover:
  {crm.ticket.read, crm.ticket.update, docs.read}

Target permissions after Mover:
  {finance.report.read, docs.read}

Permissions to revoke:
  {crm.ticket.read, crm.ticket.update}

Permissions to grant:
  {finance.report.read}

Permissions to keep:
  {docs.read}
```

Set subtraction is a simplified representation. In practice, permissions granted across multiple groups, exception permissions, project permissions, separation of duties, and ABAC attributes must also be handled.

### 5.2. Mover Implementation Steps

1. **Receive valid change event** with effective date, stable ID, and before/after attributes.
2. **Compute target permissions** from current role, attributes, owner, org policy, and still-valid exceptions.
3. **Read actual permissions** from IdP, applications, cloud, and major manual provisioning sources.
4. **Classify differences** into: keep, grant new, revoke, exception permissions requiring re-evaluation.
5. **Check SoD** (separation of duties) and privileged access before granting new roles.
6. **Revoke no-longer-valid old permissions**, grant new ones in an approved operational order; if handover is needed, set a deadline and owner.
7. **Update accounts/groups/attributes** via SCIM, API, or connectors while ensuring app enforcement points use updated info.
8. **Reconcile results**, logging exceptions where target systems have not applied changes.
9. **Post-transfer review** to detect residual access or permissions arising outside the governance system.

### 5.3. Mover and Temporary Roles

An employee may hold dual duties for two weeks. If the job genuinely requires old permissions, policy may allow a **time-bound overlap**:

| Field | Illustrative Value |
| --- | --- |
| Temporarily retained permission | `crm.ticket.read` |
| Reason | Handover of backlog tickets |
| Approver | Previous team manager and resource owner per policy |
| Expiration date | 14 days after team transfer |
| Action after expiration | Revoke and verify in CRM |
| Evidence | Approval ticket, revoke log, readback state |

Temporary permissions must **not** persist indefinitely just because no new event was emitted. If the application does not support automatic expiry, the workflow must include a revocation task and overdue alerts.

### 5.4. Mover Does Not Necessarily Change AuthN

Usually the user keeps the same IdP account and login method. The critical concern in Mover is **AuthZ**: roles, attributes, and entitlements must change. However, if the new duties are more sensitive, MFA/step-up or appropriate PAM controls may be added.

## 6. The Leaver Process: Verified Revocation Across Every Access Path

**Leaver** takes place when a user ends their relationship or a workload stops serving its purpose. A `terminated` status in HRIS is only a signal for the organization to **execute revocation**; it does not prove access has stopped.

### 6.1. Layers to Check

| Layer | Potentially Needed Action | Reason |
| --- | --- | --- |
| **Identity source / identity registry** | Mark ended/terminated at effective time | Source decision on access eligibility |
| **IdP and directory** | Disable account, block new authentication | Cut off entry via SSO |
| **SaaS and internal apps** | Deactivate, remove groups/roles, or revoke accounts | Local accounts may still exist |
| **Cloud/VPN/privileged** | Revoke IAM roles, admin rights, infrastructure access | Admin paths do not necessarily go through the IdP |
| **Sessions, refresh tokens** | Revoke sessions/refresh tokens if supported by system | Previously created sessions may remain valid |
| **Access tokens** | Use revocation/introspection mechanisms or limit lifetime per architecture | Already-issued tokens may not have expired yet |
| **SSH keys, PATs, API keys, secrets** | Revoke or rotate personal/shared credentials when needed | Credentials can operate independently |
| **Assets and ownership** | Transfer repositories, workflows, apps, service accounts | Reduce risk of ownerless assets and outages |
| **Audit and retention** | Retain history per policy, classify data to preserve | Must prove access was blocked without deleting evidence |

### 6.2. Priority Order on Leaver

Exact order depends on risk and operational needs, but typically requires:

1. **Receive valid event with termination timestamp.** High-risk cases may require immediate lockout by an authorized decision.
2. **Block centralized authentication paths** and high-impact privileged access.
3. **Disable target accounts** via SCIM/API/connectors, tracking each system individually.
4. **Handle sessions and credentials** according to app capabilities and issued credentials.
5. **Transfer ownership** for still-needed resources and automations to avoid breaking business operations.
6. **Read back and reconcile state**: verify whether accounts, groups/permissions, and access paths remain.
7. **Record evidence, close exceptions**, and archive records per policy.

Some handover steps should be prepared **before** the departure time. Access blocking should not wait for handover completion once a valid revocation request is effective.

### 6.3. Why Is Locking the IdP Not Enough?

An application may continue accepting:

- local accounts logging in with separate credentials;
- web sessions created before the IdP was disabled;
- self-contained access tokens not yet expired and lacking a revocation mechanism;
- personal access tokens, SSH keys, API keys, or delegated services;
- roles/groups managed independently by the target system.

Example: an API accepts JWTs and only verifies signature and expiration. Without a mechanism to check user status or revoke appropriately, an issued token may still be accepted after HRIS marks Leaver. Depending on risk, choose short lifetimes, refresh token revocation, status checks, or blocking at the resource server.

### 6.4. Leaver, Privacy, and Retention

**Disabling access** does not mean **immediately deleting all records**. An enterprise may need to retain documents, logs, and HR records per regulation. Data deletion or retention must follow a separate policy; an account retained for record-keeping **must have no valid active access path**.

## 7. Lifecycle States and Exceptions Beyond the Three Letters JML

JML is a way of grouping business events, **not** a mandatory standard state set across all platforms. An organization might define:

| Illustrative State | Interpretation | Access Principle |
| --- | --- | --- |
| **Pending** | Verified, but start date has not arrived | Accounts may be staged; restrict permissions before effective time |
| **Active** | Relationship is currently effective | Allow per current policy |
| **Changing** | Changing department/role | Must complete target permission adjustments |
| **Suspended** | Temporarily paused for business or risk reasons | Block or restrict access via an approved workflow |
| **Terminated** | Relationship ended | Revoke and verify access rights |
| **Archived** | Inactive identity, records kept only | Grant no usage permissions; manage archived data |

Illustrative lifecycle diagram:

```mermaid
stateDiagram-v2
    [*] --> Pending: Source verified
    Pending --> Active: Start work
    Pending --> Terminated: Onboarding cancelled
    Active --> Changing: Mover
    Changing --> Active: Permission update complete
    Active --> Suspended: Temporarily paused
    Suspended --> Active: Restoration approved
    Suspended --> Terminated: Terminated
    Active --> Terminated: Leaver
    Terminated --> Archived: Revoked and handed over
```

Some special scenarios:

- **Leave of absence:** extended leave without ending the relationship; may require temporary permission restrictions.
- **Termination cancelled:** departure cancelled before the effective date; must check event version before acting.
- **Rehire:** establish a newly verified relationship; do not auto-restore old permissions.
- **Dual employment/project:** one person holds multiple concurrent roles; determine which permissions remain justified.
- **Emergency suspension:** emergency access lockout may need to outpace normal HR flows, but requires an authorized actor and audit.

## 8. RBAC, ABAC, and Determining Target Permissions

JML tells **when** permissions must change. **RBAC/ABAC** help answer **which** permissions should exist after the change.

### RBAC – Role-Based Access Control

RBAC assigns entitlement sets to business roles. Example:

| Role | Illustrative Baseline Permissions |
| --- | --- |
| `SupportAgent` | `crm.ticket.read`, `crm.ticket.update-assigned` |
| `FinanceViewer` | `finance.report.read` |
| `FinanceApprover` | `finance.payment.approve` within limits |
| `CloudOperator` | `cloud.logs.read`, operate designated resources |

On Mover, the system must recompute roles **and revoke roles no longer needed**. On Leaver, permissions granted through roles must also lose effect per policy.

### ABAC – Attribute-Based Access Control

ABAC makes decisions based on attributes of the subject, resource, action, and context.

Pseudocode example, **not the syntax of a specific product**:

```text
PERMIT invoice.read WHEN
    subject.lifecycleStatus == "active"
    AND subject.department == "Finance"
    AND subject.tenantId == resource.tenantId
    AND subject.region == resource.region
    AND session.authenticationStrength >= resource.requiredStrength
OTHERWISE DENY
```

If a user transfers departments or leaves, attributes must update on time. Roles or attributes cached in tokens/sessions can create a **window where old permissions stay valid**; systems need TTL, refresh, and status-checking policies matching access sensitivity.

### Exception Permissions and SoD

Computing the entitlement set is only the starting point. IAM must also account for:

- approved out-of-role permissions still within validity;
- project/handover permissions with an owner;
- SoD: conflicting permission combinations, such as creating and approving a transaction;
- privileged permissions and JIT/PAM usage;
- permissions in legacy systems lacking connectors;
- environment, tenant, data, or regional constraints.

**Default deny / least privilege** limits risk when reliable data or approvals are missing.

## 9. How Do IdP, SSO, and SCIM Support JML?

These mechanisms play complementary roles and cannot replace each other.

| Component | Role in JML | What to Verify |
| --- | --- | --- |
| **HRIS / authoritative source** | Emits events and relationship status | Stable ID, accurate data, effective date |
| **IdP / Directory** | Authentication, centralized account, group, and login policy management | Have accounts/groups/sessions updated appropriately? |
| **SSO via OIDC/SAML** | Allows applications to trust IdP login results | SSO does not automatically create or revoke every target account |
| **SCIM 2.0 / connector** | Creates, updates, deactivates accounts/groups in applications | Per-app support and reconciliation capability |
| **RBAC/ABAC** | Determines entitlements or usage conditions | Does the resource/API enforce the decision? |
| **IGA** | Access requests/approvals, recertification, SoD controls | Was the decision enforced at the target? |
| **PAM** | Controls admin rights and privileged access | Have privileged permissions/sessions expired or been revoked? |
| **Audit / SIEM** | Monitors changes, errors, and access events | Can HR events be correlated with target outcomes? |

Example of a SCIM PATCH request to **deactivate** an account (illustrative ID and endpoint):

```http
PATCH /scim/v2/Users/6a0bd642-4492-48c6-91e0-f9638c9657ad HTTP/1.1
Authorization: Bearer <redacted>
Content-Type: application/scim+json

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

In the SCIM model, the `active` attribute indicates a User's active status. However, **one must not infer** that this operation automatically revokes all sessions/tokens. How an application implements and supports deprovisioning must be confirmed and tested.

### JIT Account Provisioning vs. JIT Privilege

- **JIT account provisioning:** an application may create an account when a user first logs in via SSO.
- **JIT privileged access:** sensitive permissions are granted **for a short time** upon a valid request/approval.

Both phrases contain “JIT” yet serve two different needs. An app that creates accounts via SSO still needs a way to disable accounts on Leaver.

## 10. Desired State and Actual State: The Key to Verifying JML

IAM systems typically maintain two separate states:

- **Desired state:** the identities, accounts, permissions, and attributes **permitted** to exist per trusted source, role, approvals, and timestamp.
- **Actual state:** the accounts, permissions, and credentials **actually existing** in the IdP, SaaS, cloud, and internal systems.

Example after a Leaver event:

| Component | Desired State | Actual State | Conclusion |
| --- | --- | --- | --- |
| IdP account | Disabled | Disabled | Met |
| CRM account | Inactive | Active | **Not met** |
| Git personal access token | Revoked | Token still valid | **Not met** |
| Cloud admin group | No longer a member | Revoked | Met |
| Pipeline ownership | Handed over | No new owner yet | Needs operational action |

**Reconciliation** is the process of comparing desired and actual states, detecting **drift**, fixing mismatches, or notifying accountable owners.

Avoid marking `COMPLETED` merely upon sending commands. In a multi-application workflow, states like **PARTIALLY_COMPLETED**, **RETRY_PENDING**, **ESCALATED**, or equivalent may be needed to keep actual progress transparent.

## 11. Handling Errors, Duplicate Events, and Out-of-Order Events

A production JML system must account for non-ideal cases:

### 11.1. Duplicate Events

HRIS resends the same Joiner event. If the handler is not **idempotent**, it may create duplicate accounts or grant wrong permissions. When reprocessing, the system must inspect existing state and apply only necessary changes.

### 11.2. Out-of-Order Events

A department transfer event arrives late after Leaver took effect. Without checking revision/timestamp, the system could accidentally re-grant access.

**Control:** use event versions or a mechanism to query the latest state from the authoritative source; handle concurrency conflicts. Do not rely solely on message arrival order in a queue.

### 11.3. Target Application Failure

The IdP locks the account successfully, but the CRM returns an HTTP error or fails to respond. The system should:

1. Record the failure specifically for the CRM; do not mark the entire Leaver complete.
2. Retry with limits using an appropriate strategy; avoid blind retries causing side effects.
3. Alert / escalate to manual handling when overdue or when risk priority requires.
4. Apply compensating controls where possible, such as blocking at another access point per policy.
5. Read back CRM state after execution and store evidence.

### 11.4. Manually Edited Attributes

An application admin adds a role outside IAM. Reconciliation must detect roles outside desired state and apply policy: auto-revoke if authorized, or route to review with an owner and deadline.

### 11.5. Dependencies That Cannot Be Removed Immediately

A service account running a workload is owned by someone about to leave. Disabling everything immediately without handover could take down production. Conversely, leaving credentials untouched forever is also unsafe.

**Approach:** prepare ownership transfer, rotate related credentials, re-scope permissions, and verify the workload continues running safely; revoke permissions tied to the departing person.

### 11.6. Controlled Event-Processing Pattern

Pseudocode illustrating the idea, **not directly deployable code**:

```text
processJmlEvent(event):
    verifyAuthoritativeSource(event)
    identity = resolveStableIdentity(event.sourceId, event.subjectId)

    if event.isStaleComparedTo(identity.lastAppliedVersion):
        audit("ignored-stale-event", event)
        return

    updateIdentityFromEvent(identity, event)

    desired = computeDesiredState(
        identity = identity,
        rolePolicy = activePolicy,
        approvals = validApprovals,
        effectiveAt = event.effectiveAt
    )

    actual = readActualAccountsAndEntitlements(identity)
    changes = diff(actual, desired)

    for change in prioritizeRisk(changes):
        result = applyIdempotently(change)
        recordResult(event, change, result)

        if result.failed:
            queueRetryAndEscalation(change)

    reconcileWithTargetSystems(identity, desired)
```

In real implementations, version checking and state updates need **concurrency control**, protection for source messages, and guarantees not to lose events on retry. For sensitive Leavers, access-blocking tasks may need priority over lower-risk work.

## 12. Responsibility Assignment in JML

JML spans multiple teams. Without clear accountability, failures can sit in queues unhandled.

| Organizational Role | Typical Responsibilities |
| --- | --- |
| **HR / contract management** | Provide trustworthy events for joining, transfers, terminations, and effective dates |
| **Line manager / sponsor** | Confirm access needs, approve permissions, or sponsor contractors within delegated authority |
| **IAM / IGA team** | Manage policies, identities, provisioning, approval workflows, connector operations, and reconciliation |
| **Application / data owner** | Define app permissions, approve sensitive access, confirm revocations, and handle exceptions |
| **Security / PAM** | Manage privileged controls, emergency scenarios, anomaly monitoring, and investigations |
| **Platform / DevOps** | Manage workload identities, service accounts, trust, credentials, and decommissioning workflows |
| **Audit / compliance** | Verify evidence, effectiveness, and outcomes of controls |

Assignments vary by organization; what matters is that **every event, sensitive permission, and execution failure has a clearly accountable owner**.

### Approvals and Separation of Duties

For instance, financial permissions may require approval from the resource owner or authorized management; a requester must not self-approve their own privileges. Workflows should check **SoD (Separation of Duties)** for conflicting permission combinations.

Approval is the **basis to grant access**, but completing approval does not mean the target account has been updated. IAM must track execution separately.

## 13. Access Review: What If There Is No JML Event?

Even when an employee does not change teams, a permission once needed may become unnecessary because a project ended or job scope shifted without being fully reflected in HR data. Therefore JML must be paired with **access review / recertification**.

A review cycle should:

1. Extract **actual permissions** from target systems, not just expected IAM data.
2. Map each permission to an identity, role, owner, and grant basis.
3. Route to the right decision-makers: line managers, application owners, or data owners.
4. Require a **keep / revoke / justify** decision, especially for privileged access and service accounts.
5. Convert revocation decisions into execution tasks.
6. Confirm permissions were revoked and save completion evidence.
7. Track ownerless permissions or overdue exceptions.

A review that merely records “this permission is inappropriate” without revoking it in the application **has not reduced residual access**.

## 14. Applying JML to Service Accounts and Workloads

**Non-human identities** include service accounts, workloads, API-calling applications, CI/CD, bots, and automations. They do not join or resign like employees, yet they still have a corresponding **lifecycle**.

| JML | Workload Example | Recommended Controls |
| --- | --- | --- |
| **Joiner** | Deploying the `invoice-worker` service for the first time | Create workload identity, assign owner, define purpose, grant minimal scopes/roles |
| **Mover** | Service changes team, environment, or expands features | Update owner, re-evaluate permissions, restrict trust and credentials |
| **Leaver** | Retiring a service or deleting a pipeline | Revoke associated accounts, roles, keys, certificates, trust relationships, and secrets |
| **Access review** | Long-lived service with low activity | Confirm owner, purpose, credentials, and validity period |

Key principles:

- Every workload has a clear **owner and purpose**, linked to a service catalog or equivalent management source.
- Prefer **workload identity/federation** and short-lived credentials when supported; limit long-lived static keys.
- Isolate permissions by service, tenant, and environment; avoid reusing one credential across multiple apps.
- Have **rotate, revoke, and expire** workflows for credentials and policies.
- Decommissioning a workload must include revoking permissions, not just deleting containers or code.
- When a workload owner leaves, **transfer ownership and review secrets/tokens**, avoiding blind deletion of systems still serving the business.

For example, a service account still active after the old team disbanded is a form of **orphan identity** requiring investigation. A powerful service account should not persist just because “nobody asked to delete it.”

## 15. What Evidence Must JML Auditing Retain?

To prove access was managed properly, logs must connect **source event → IAM decision → target operation → verification outcome**.

| Evidence Group | Example Fields |
| --- | --- |
| **Source and subject** | `eventId`, `source`, `sourceSubjectId`, `identityId` |
| **Timestamps** | `effectiveAt`, `processedAt`, `enforcedAt`, `verifiedAt` |
| **Change type** | `joiner`, `mover`, `leaver`, account created, entitlement revoked |
| **Target system** | `targetSystem`, `tenant`, `targetAccountId` |
| **Basis** | Policy version, manager, sponsor, approval ID, exception reason |
| **Outcome** | Success, failure, retry, escalated, actual account/permissions |
| **Correlation** | Correlation ID, workflow run ID, affected objects |

Example log for **revoking a permission after Mover**:

```json
{
  "eventType": "jml.entitlement.revoked",
  "eventId": "hr-event-906",
  "correlationId": "jml-2026-00418",
  "identityId": "person-701",
  "source": "hris",
  "targetSystem": "crm",
  "targetAccountId": "crm-user-201",
  "entitlement": "ticket.update",
  "reason": "department-change",
  "actor": "iam-automation",
  "policyVersion": "policy-2026-12",
  "result": "success",
  "enforcedAt": "2026-12-01T02:00:21Z",
  "verifiedAt": "2026-12-01T02:00:30Z"
}
```

This is only an illustrative schema. Actual logs must suit the system and data policy. Protect logs from unauthorized modification/deletion, enforce retention periods, and control access. **Never log passwords, access tokens, or secrets in plaintext**.

### How to Answer During an Incident

If unauthorized access occurs after an employee departs, the audit trail must support investigating:

1. When was the Leaver event created and when did it take effect?
2. When did the IAM system receive and decide to revoke?
3. Which target systems failed or responded slowly?
4. Which tokens, sessions, or roles remained active at the time of access?
5. Did alerting/reconciliation mechanisms detect the drift?
6. When was remediation applied and verified?

## 16. Metrics for Measuring JML Quality

A JML system should not measure only accounts created or tickets closed. The goal is **timely readiness and timely blocking of drifted access**.

| Metric | Meaning | Measurement Hint |
| --- | --- | --- |
| **Joiner readiness** | Do newcomers have sufficient baseline access at start? | Percentage of required accounts/permissions verified active on time |
| **Joiner overprovisioning** | Do newcomers have access beyond baseline? | Count of permissions without valid basis/approval |
| **Mover residual entitlements** | Do old permissions persist after role change? | Count or percentage of permissions outside desired state after Mover effective time |
| **Leaver revocation latency** | How long does access remain after Leaver? | Delta from effective time until target confirms blocked |
| **Deprovisioning success rate** | How many revocation tasks succeed? | Tasks confirmed by target systems / total required revocations |
| **Orphan account count** | Are there accounts lacking a valid identity/owner? | Reconciliation between account inventory and registry |
| **Expired exceptions** | Have temporary grants expired without revocation? | Count of overdue exceptions and overdue duration |
| **Review remediation completion** | Were permissions marked for revocation actually revoked? | Percentage of decisions with execution evidence |
| **Workload ownership coverage** | Do machine identities have owners? | Percentage of service accounts/workloads with a valid owner |

No single SLA level fits every organization. Time thresholds and review cadences should be based on data sensitivity, subject type, privilege risk, and target system availability.

### Beware Misleading Metrics

For example, `100% Leaver tickets closed` may sound good but carries no security meaning if the CRM still has an active account. Distinguish **workflow status**, **API call result**, and **actual access state**.

## 17. End-to-End Scenario: One Employee Through Full JML

**An** joins Support on Dec 1, transfers to Finance three months later, and resigns at the end of the following year.

### Milestone A – Joiner

1. HRIS supplies stable ID, start date, department, and manager.
2. IAM creates identity `person-701` and links the IdP account.
3. The provisioning tool creates the CRM account and assigns `SupportAgent`.
4. An enrolls MFA and logs into the CRM via SSO.
5. IAM reconciles: account is active on time with only scoped support permissions.

**Control check:** default permissions are sufficient for work; no unjustified finance or production permissions granted.

### Milestone B – Mover

1. HRIS updates `department=Finance` with an effective date.
2. IAM determines new permissions: `finance.report.read`; old permission `crm.ticket.update` must be revoked.
3. The resource owner approves finance permissions and SoD checks pass.
4. The CRM is updated via connector; the finance app is provisioned.
5. IAM reads back target state and tracks any unrevoked old permissions.

If a one-week ticket handover is needed, temporary read access must have approval and expiry. Successful MFA does not fix application permission drift.

### Milestone C – Leaver

1. HRIS confirms the relationship end date.
2. The IdP is locked at the effective time; finance and cloud permissions are revoked.
3. Target apps are disabled; related tokens, sessions, and keys are handled per capability.
4. Reports and scheduled jobs owned by An are handed over.
5. IAM reviews residual access and archives offboarding evidence.

### Milestone D – Failure at One System

Suppose the IdP locked An, but the finance app does not respond. Then:

- The workflow must show **partially completed**, explicitly naming the failing app.
- Retries and alerts are needed; if risk is high, apply appropriate compensating controls.
- Once the system recovers, IAM confirms the account is inactive and entitlements are revoked.
- Record enforcement and verification timestamps; never retroactively alter event history.

This flow illustrates a key property of JML: **cross-system orchestration is not always atomic**, so reconciliation and remediation mechanisms are essential.

## 18. Common Mistakes When Implementing JML

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Relying solely on email to identify an identity | Duplicate accounts, mislinkage on email change/reuse | Use stable IDs and authoritative sources |
| Granting on Joiner without auto-revoking on Mover | Privilege accumulation | Compute desired/actual diff; revoke old permissions |
| Granting new roles first and forgetting to remove old ones | Conflicting permission sets, SoD | Review old roles and overall entitlement set |
| Treating IdP lockout as Leaver complete | Local apps, tokens, and sessions may remain valid | Deprovision each system, handle credentials, verify targets |
| Not managing effective dates | Granting too early or revoking too late | Align timestamps/time zones and schedule controls |
| Lacking idempotency/versioning | Duplicate or stale events recreate or reopen access | Event IDs, version checks, and desired state |
| Reviews only record decisions | Rejected permissions persist | Tie reviews to revoke tasks and readback |
| No owners for service accounts | Long-lived keys, ownerless machine access | Service catalog, ownership, rotation, decommission |
| Marking success upon sending command | Missed sync errors and actual drift | Retries, reconciliation, outcome auditing |
| No controls on temporary privileges | Emergency permissions persist indefinitely | JIT/PAM, expiry, and post-use audit |

## 19. JML Implementation Checklist

A reliable JML design must answer these questions:

1. Which **authoritative source** do Joiner/Mover/Leaver events come from?
2. Does the identity have a **stable ID**, mappings to accounts, and an appropriate owner?
3. Do events include **effective date, version, correlation ID**, and handling for duplicates/out-of-order delivery?
4. For Joiner, are baseline accounts/permissions ready on time and special permissions approved?
5. For Mover, does the system **revoke old permissions**, check SoD, and enforce time-bound exceptions?
6. For Leaver, have IdP, target accounts, sessions, tokens, SSH/PAT/API keys, and privileged access been checked?
7. For apps using SSO without SCIM, what is the **deprovisioning process**?
8. Do RBAC/ABAC use accurate attributes and enforce decisions at the backend/API?
9. Does every failed task have retries, an owner, alerts, and a clear remediation path?
10. Can **actual state** be read back and compared against desired state?
11. Do service accounts have owners, purposes, credentials, and a decommission process?
12. Can audits trace **source event → approval → permission change → target outcome**?

### Summary

**Joiner–Mover–Leaver is a model for orchestrating access rights along an identity's real lifecycle.** Joiner creates and grants appropriate access when a relationship starts; Mover updates **and revokes** access to match new duties; Leaver blocks access paths and confirms access has ended. To implement it effectively, IAM must combine authoritative event sources, IdP/SSO, SCIM/connectors, RBAC/ABAC, service account governance, retries, reconciliation, and auditing. JML success is measured by **actual account and permission state in target systems**, thereby reducing residual access.
