# Creating a New Identity in the Joiner Lifecycle

> **Chapter: Joiner lifecycle.** Creating a new identity is the step of establishing a trustworthy identity record with a stable identifier linked to an authoritative data source, enabling lifecycle management of authentication, accounts, and access. In IAM, identity creation is **a controlled workflow**, not merely inserting a User row into a database.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **identity**, HR record, IdP User, target application account, credential, and entitlement.
2. Identify the conditions for creating a new identity: valid Joiner event, source verification, identity proofing, deduplication matching, and policy approvals.
3. Design durable identifiers, cross-system mappings, and identity lifecycle states.
4. Describe the flow of creating an identity in the IAM store, provisioning accounts via IdP/SCIM, setting up SSO, and assigning initial permissions under RBAC/ABAC.
5. Handle duplicate events, out-of-order events, partial provisioning failures, pre-existing accounts, and excess access.
6. Establish completion criteria, readback checks, audits, and clean handoff to Mover–Leaver.

## 1. Why Must an Identity Be Created Before Granting Access?

Suppose an enterprise hires **Minh** into the software engineering team. Minh needs email, source code tools, a document repository, and several test environments. An uncontrolled approach has each system create accounts independently from an email sent over chat. Consequences can include duplicate accounts, permissions granted to the wrong person, no owner to revoke access when Minh leaves, or an old account being reopened with high privileges.

In an **Identity and Access Management (IAM)** model, an official identity must be established to answer:

- **Who is this?** Is there an event from HR or an authorized source confirming a valid relationship?
- **Does this identity already exist?** An employee who was once a contractor or previously left may already have a linked record.
- **Is verification evidence sufficient?** Does identity proofing meet the assurance level required by risk and policy?
- **Which identifier durably recognizes the identity?** Can it be traced even if the person changes name, email, department, or application accounts?
- **Which accounts must be created and which permissions granted?** Are permissions right for the function, scope, duration, and approvals?
- **Who is accountable and how do we know creation succeeded?** Is there an owner, data source, actual state, and audit log?

The desired outcome is not simply "user created successfully," but **an identity established for the right person, governed by policy, with clear paths to accounts and access permissions**.

### Six Related Objects

| Object | Role | Example in Joiner |
|---|---|---|
| **Person / workforce record** | Human and employment relationship record at the HR source. | EMP-2041, start date, contract type, unit. |
| **Identity** | Identity representation in IAM, with internal key and source link. | ID-8F31 representing Minh. |
| **IdP User** | Record supporting authentication, groups, and login policies. | Minh's user in the enterprise identity system. |
| **Application account** | Account inside a specific application. | Git, CRM, or SaaS account. |
| **Credential / authenticator** | Factor proving control over an account. | Passkey, initial password, hardware key. |
| **Entitlement** | Assigned role, group, permission, or privilege. | DeveloperReader on project A. |

**One identity can link to multiple accounts.** Creating an identity does not automatically create accounts across all applications. Conversely, an existing local account does not prove it is properly bound to the right person in HR.

## 2. Joiner Input Conditions

Identity creation should begin from a **valid event from an authoritative source**: HRIS/HCM for employees, contract system for contractors, approved registration workflow for partners, or workload registry for machine identities.

| Input Data | Purpose | Minimum Checks |
|---|---|---|
| **Source system + source ID** | Identifies subject within the right source system. | Trusted source, existing ID, namespaced. |
| **Relationship type** | Distinguishes employee, contractor, partner, or workload. | Right proofing workflow, owner, and duration. |
| **Status and effective date** | Prevents granting access too early or after need ends. | Approved Joiner; valid and consistent timestamps. |
| **Organizational attributes** | Input for roles, scope, and approvers. | Verified department, job title, manager/sponsor. |
| **Proofing result** | Ensures declared identity binds to the right subject. | Method, result, timestamp, policy-required assurance level. |
| **Required target applications** | Determines accounts and permissions to provision. | Business need and resource owner present. |
| **Event/correlation ID** | Prevents duplicate processing and traces the full flow. | Event ID, source version, or effective milestone. |

Do not rely on an unverified email or a self-filled form as the sole basis for granting employee access. The **authoritative source for employment status** and **identity proofing evidence** may come from two different systems; both must be checked against policy.

### Joiner Occurring Before the Start Date

Enterprises often need to prepare ahead: creating an identity in a pending state, scheduling provisioning, or sending authentication setup details. Distinguish:

- **Allowed to prepare:** create identity record, validate data, register requests, and schedule provisioning.
- **Allowed to activate:** enable login and access only from the policy-permitted time, potentially dependent on contract start date and proofing completion.
- **Allowed to access sensitive resources:** also depends on MFA, approvals, roles, access conditions, and application policies.

Avoid using a single "account created" flag to infer all three have succeeded.

## 3. Verifying Identity and Detecting Existing Records

Before creating an identity, check the risks of **identity duplicate** and **account misbinding**.

A worker may return to work, convert from contractor to full-time, or hold multiple contract relationships concurrently. If every event creates a new identity, permissions become fragmented, hard to reconcile, and easy to miss during Leaver.

### Controlled Matching Strategy

1. Identify a **clearly scoped source key**, e.g., the pair (HRIS-A, EMP-2041), rather than taking EMP-2041 alone if multiple sources can share values.
2. Look up the source → identityId mapping table to detect already registered relationships.
3. Check status: whether the identity is active, disabled, pending, or previously merged by an earlier decision.
4. When signs point to the same person with a new source key, use an evidenced **identity resolution** workflow; avoid auto-merging merely on matching full name, phone number, or email.
5. Verify identity proofing and required trust level before linking privileged accounts.
6. Record the decision: **CREATE_NEW**, **LINK_EXISTING**, or **REVIEW_REQUIRED** along with basis and accountable owner.

**Do not reuse released identifiers for another person.** Email or username may change or be reissued; `identityId` and linking keys can be designed as immutable to preserve traceability.

### Example: Rehired Employee

Minh previously held an account with email minh@example.org, resigned, and returned two years later. The workflow receives a new HR event but detects an old identity with the same name and email.

- If the source has grounds confirming it is the **same person**, process the rehire relationship per policy and re-evaluate proofing.
- If uncertain, route to review; **do not auto-reactivate** the old account or carry over permissions from the old profile.
- Even for the same person, permissions must be recalculated from the current job. Never auto-restore previous admin groups or privileged permissions.

## 4. Designing Identifiers and the Identity Data Model

For an identity to survive through Joiner–Mover–Leaver, separate the **stable internal identity ID** from mutable attributes.

| Conceptual Data Field | Example | Design Notes |
|---|---|---|
| identityId | ID-8F31 | Internal IAM key; avoid embedding time-changing semantics. |
| sourceAuthority | HRIS-A | Name/namespace of relationship source. |
| sourcePersonId | EMP-2041 | Key from source; must accompany sourceAuthority. |
| identityType | EMPLOYEE | Selects workflow fitting the identity type. |
| lifecycleState | PENDING_ACTIVATION | State managed via controlled state transitions. |
| startAt, endAt | Per source event | Effective timestamps for activation and revocation. |
| department, managerRef | Engineering, ID-MGR21 | Org attributes with source, version, and update timestamp. |
| proofingStatus, proofingRef | VERIFIED, CASE-102 | Result reference; do not copy all sensitive evidence automatically. |
| linkedAccounts | IdP, Git, CRM | Stores identity ↔ local account ID mapping per target. |
| desiredEntitlements | DeveloperReader | Policy-desired permissions; distinct from actual permissions. |

Illustrative IAM-layer JSON model:

~~~json
{
  "identityId": "ID-8F31",
  "type": "EMPLOYEE",
  "source": {
    "authority": "HRIS-A",
    "personId": "EMP-2041",
    "eventVersion": 37
  },
  "lifecycle": {
    "state": "PENDING_ACTIVATION",
    "startAt": "2026-12-01T08:00:00+07:00",
    "endAt": null
  },
  "proofing": {
    "status": "VERIFIED",
    "evidenceRef": "CASE-102"
  },
  "organization": {
    "department": "ENGINEERING",
    "managerIdentityId": "ID-MGR21"
  },
  "desiredEntitlements": [
    {
      "resource": "CODE_REPOSITORY",
      "role": "DeveloperReader",
      "scope": "project-a"
    }
  ],
  "linkedAccounts": []
}
~~~

**This is an illustrative schema, not a standard SCIM or OIDC protocol format.** Production implementations need attribute read/write authorization, personal data protection, tenant identification, and change history modeling.

### Why Should Email Not Be the Primary Key?

Email can change due to name changes, domains, security requirements, or org structure; it can also be reused. Records linked solely by email can cause **account takeover** or grant access to the wrong subject when an email is reissued.

Maintain a namespaced mapping table:

| IAM Identity | Target System | Local Account ID | Status |
|---|---|---|---|
| ID-8F31 | Corporate IdP | idp-u728 | ENABLED |
| ID-8F31 | Code repository | git-u310 | ACTIVE |
| ID-8F31 | Issue tracker | issue-u095 | PENDING |

When the identity transfers departments or becomes a Leaver, the system knows exactly which accounts to adjust without guessing by name or email.

## 5. Phased Workflow for Creating a New Identity

~~~mermaid
flowchart TD
    A["Authoritative source emits Joiner<br/>ID, relationship type, effective date"] --> B["Validate source, schema,<br/>signature/permissions, and status"]
    B --> C["Find existing identity<br/>and check duplicates/links"]
    C --> D{"Identity decision"}
    D -->|Valid existing| E["Link/continue workflow<br/>per policy"]
    D -->|Conflict| X["REVIEW_REQUIRED<br/>do not auto-grant access"]
    D -->|Create new| F["Check proofing result<br/>and assurance requirements"]
    F --> G["Create stable identityId<br/>record state, source, owner"]
    E --> H["Compute desired access<br/>RBAC/ABAC, approvals, effective time"]
    G --> H
    H --> I["Provision IdP User and<br/>target apps via SCIM/API"]
    I --> J["Set up auth, MFA,<br/>SSO, and login policy"]
    J --> K["Readback each target:<br/>account, role, status"]
    K --> L{"Right access and<br/>right time?"}
    L -->|Yes| M["READY/ACTIVE per policy<br/>log audit and correlation ID"]
    L -->|No| N["PARTIAL/FAILED<br/>retry, alert, reconcile"]
    N --> K
~~~

The workflow above is only a reference architecture. In practice, authenticator setup may occur before or after account creation at each application; some applications provision accounts on first login, while others use SCIM or connectors. **Completion criteria are based on actual state**, not a fixed API call sequence.

### Step 1 — Receive and Validate the Joiner Event

Accept events only from authorized sources. Check event ID, business version/timestamp, subject, relationship type, effective date, and status. Incomplete events should enter a stateful handling queue rather than creating a "best-guess" identity.

### Step 2 — Match Identity and Verify Proofing

Look up related identities using normalized source keys; evaluate duplicate risk, rehires, contract-type changes, or conflicting data. Identity proofing results must bind to the right person and satisfy workflow trust requirements. **MFA does not replace proofing**, because MFA verifies control of an authenticator whereas proofing verifies initial identity binding.

### Step 3 — Create the Official Identity

Once eligible, generate a stable `identityId`, record source linkage, identity type, state, effective timestamps, organizational info, and evidence references. Enforce per-field write authority: HR owns employment data, IAM manages identity state, and the proofing system owns verification outcomes.

An identity creation transaction needs deduplication by source key. For instance, sending the same Joiner event twice must not generate two distinct `identityId` values.

### Step 4 — Determine Baseline Job Access

Apply **least privilege** to default/birthright access groups. Distinguish:

- **Baseline access:** permissions genuinely needed for a role or worker type, with a reasonable default scope.
- **Conditional access:** granted only when attributes satisfy policy, e.g., specific department, tenant, or project.
- **Approval-required access:** sensitive permissions requiring manager, resource owner, or independent controls.
- **High privileges:** may require PAM, elevated MFA, JIT, session limits, and SoD checks.

Permissions should be described as **subject + action + resource + scope + conditions + duration**. For example, DeveloperReader on project-a does not mean write access to all code repositories in the organization.

### Step 5 — Provisioning at IdP and Applications

The IdP usually manages Users for authentication; **SSO** enables login to multiple federated apps, while **SCIM** or provisioning APIs create/update Users and groups in target systems. These three complement each other but play different roles:

| Technology | Role Regarding New Identity | What Not to Infer |
|---|---|---|
| **IdP** | Creates User, sets auth policy, MFA, groups, and attributes. | All apps have accounts or all business permissions are right. |
| **SSO / OIDC / SAML** | Federates login between IdP and trusting applications. | Auto-creates all target Users or revokes all local permissions. |
| **SCIM** | Exchanges User/Group data—create, update, disable per system capability. | Verifies human identity or manages all sessions/tokens. |
| **RBAC/ABAC** | Determines access by role, attributes, and conditions. | Role existence means access to all tenants/resources. |
| **IGA / workflow** | Requests, approves, reviews, and reconciles permissions. | Workflow approval equals target app already applied permissions. |

Accounts may be created in advance without being permitted to log in yet. Record **per-target outcomes** along with local account IDs and actual status.

### Step 6 — Safe Activation

At the permitted time:

1. Verify employment relationship status, proofing result, and access grant conditions.
2. Let the user enroll a secure authenticator, set up MFA/SSO per policy, and protect recovery flows.
3. Activate the User or appropriate access policy, without sending secret credentials over uncontrolled channels.
4. Verify login via legitimate mechanisms if needed, and verify permissions on actual APIs/resources.
5. Record provisioning and readback results; notify the owner when target systems are not ready.

### Step 7 — Verification, Auditing, and Lifecycle Handoff

An identity should only be considered **READY** when mandatory Joiner conditions are met. Non-mandatory accounts and permissions can continue processing in a tracked state; do not mark "all apps complete" when only the IdP succeeded.

Log `identityId`, source person ID, Joiner event, proofing evidence by reference, access decisions, local account IDs, approvers, effective timestamps, and reconciliation results. Thereafter, the lifecycle engine must continue processing Mover/Leaver events along the same source link.

## 6. State Machine: Identity Created Differs from Access Ready

An illustrative state model:

| State | Meaning | Appropriate Permissions / Actions |
|---|---|---|
| **RECEIVED** | Joiner event received. | No access granted yet; validating inputs. |
| **IDENTITY_REVIEW_REQUIRED** | Duplicate, invalid data, or insufficient proofing. | Await verification; block automatic sensitive grants. |
| **IDENTITY_CREATED** | `identityId`, source mapping, and base metadata created. | Do not infer IdP/apps already have accounts. |
| **PROVISIONING** | Creating or updating accounts and permissions. | Track individual target states. |
| **PENDING_ACTIVATION** | Accounts prepared but effective time not reached or auth step remaining. | Maintain access restriction before effective date. |
| **READY / ACTIVE** | Mandatory conditions verified and access state valid. | Permitted to log in and use policy-scoped permissions. |
| **PARTIAL_FAILURE** | Target failed or state mismatched. | Retry, alert, reconcile; do not declare completion. |
| **SUSPENDED** | Policy requires restricting access. | Handle incident or unmet conditions. |

These are **design-level state names**, not a mandatory IdP/SCIM schema. In practice, define valid state transitions, retryability, error-handling owners, event ordering, and **effective dates**. An identity may already exist while accounts are unready; a provisioned account may also not yet be allowed to activate.

## 7. Deduplication, Retry Handling, and Partial Failures

### Duplicate Joiner Events Delivered

HR webhooks or event queues frequently resend on timeout. If every delivery creates a new account, the system generates duplicate identities and permissions.

Apply **idempotency** keyed on source + subject ID + event ID or event version, combined with unique constraints on source mappings. Never treat a timed-out response as certain failure: **check actual state** before retrying creation.

Conceptual pseudocode:

~~~text
processJoiner(event):
    assert trustedSource(event.source)
    assert validEffectiveDates(event)

    if alreadyProcessed(event.id, event.version):
        return previousOutcome(event.id)

    identity = findBySourceKey(event.source, event.subjectId)
    if identity is ambiguous:
        createReviewCase(event)
        return IDENTITY_REVIEW_REQUIRED

    if identity is absent:
        assert proofingRequirementSatisfied(event.subjectId)
        identity = createWithUniqueSourceMapping(event)

    desired = calculateEntitlements(identity, policy, approvals)
    results = reconcileTargets(identity, desired)
    recordAudit(event, identity, desired, results)

    if mandatoryTargetsVerified(results) and activationAllowed(identity):
        return READY
    return PARTIAL_FAILURE_OR_PENDING
~~~

The snippet illustrates design logic, omitting transaction details, concurrency locks, security controls, and platform-specific syntax.

### IdP Succeeds but Target App Fails

For example, IAM creates the IdP User successfully and sends a SCIM request to create a Git account, but Git returns a transient error. In that case:

- Retain the identity and mapping to the created IdP User; avoid creating a new ID.
- Mark Git as failed or pending, recording the correlation ID and appropriate technical cause.
- Retry under a backoff and deduplication policy, checking whether the account already exists before sending another POST.
- Reconcile desired state against observed state; do not mark Git usage as READY until verified.
- Notify the owner if recovery exceeds deadlines; apply rollback/compensation when policy requires and when safe to do so.

**Do not delete the entire identity just because one target app had a transient error.** If rollback is required, clearly define which resources were newly created, which permissions pre-existed, and how to revoke safely without harming valid accounts.

### Account Already Exists in Target Application

When provisioning discovers an existing username/email, do not automatically attach it to the new identity. First verify:

- Whether the existing account belongs to the same person and organization/tenant.
- Whether there is a trustworthy source mapping or link history.
- Whether current permissions, credentials, and account status may be inherited.
- Whether the account belongs to an old identity, an exception local account, or someone else.

If conflicting, route to **manual review** to avoid misassigning access or account takeover.

### Out-of-Order Events

An effective Mover or Leaver may arrive before a Joiner retry finishes. Workflows must compare source versions and effective timestamps so old permissions are never reactivated after an employee has changed roles or left the organization.

For instance, if Leaver has taken effect, a Joiner retry job must never re-enable the User merely because it sees a backlogged provisioning task. Always use the **latest lifecycle state** in every access evaluation and run periodic reconciliation.

## 8. Service Accounts, Contractors, and Special Cases

### Contractors and External Personnel

Contractors may lack an official employee record in HR, yet still need a **source of authority**, sponsor/owner, relationship type, expiration date, and appropriate proofing level. Baseline permissions generally need tighter restrictions tied to project scope and contract duration.

Do not default to an infinite duration simply because the contractor source omits `endAt`. When critical data is missing, use a verification workflow or apply time-bounded policies with approved renewals.

### Service Accounts and Workload Identities

For machine identities, identity creation differs from human proofing:

| Component | Human Identity | Workload Identity |
|---|---|---|
| Creation source | HR, partner, user registration workflow. | Authoritative service/workload registry, CI/CD, or infrastructure. |
| Verification step | Risk-based identity proofing. | Confirm service exists, owner, deployment source, and trust relationship. |
| Authentication method | Passkey, MFA, SSO per policy. | Workload federation, short-lived certificates/tokens when supported. |
| Default access | By job, role, data scope. | By specific service, environment, API, and resources. |
| End-of-lifecycle event | Mover/Leaver, contract end. | Service decommission, owner change, trust revocation, project end. |

**Avoid creating a shared service account across many jobs** when separate machine identities can be used. Every workload identity must have an owner, purpose, permission scope, lifespan or existence condition, credential rotation/revocation process, and auditability.

### Admin and Break-Glass Accounts

A person may have a primary identity and a separate admin account linked to the same accountable individual. However, **creating an employee identity does not implicitly grant admin privileges**. Admin access requires approvals, SoD checks, PAM/JIT, strong MFA, and time or session limits where feasible.

Emergency (break-glass) accounts are exceptions with explicit policy and ownership; they require special monitoring, controlled testing, and post-use review.

## 9. Security Controls and Auditing for Identity Creation

### Risks to Monitor

| Risk | Typical Symptoms | Controls |
|---|---|---|
| **Created for wrong person** | Two people share name/email; old account mislinked. | Stable source keys, proofing, controlled identity resolution. |
| **Duplicate identities** | Multiple `identityId`s for the same source key. | Unique constraints, idempotency, and reconciliation. |
| **Early creation and activation** | Account active before start date. | Pending states and time-based activation controls. |
| **Overly broad initial access** | Newcomers get admin or wildcard roles by default. | RBAC/ABAC, least privilege, privilege approvals. |
| **Partial provisioning failure** | IdP succeeds but app lacks User or has wrong access. | Per-target status, retry, readback, and alerts. |
| **Stale source data** | Joiner activated after Mover/Leaver. | Versioning, effective dates, check latest state. |
| **Insecure credential delivery** | Initial passwords appear in emails/logs/tickets. | Safe enrollment, secret management, and log minimization. |
| **Unclear owner** | Account exists with no accountable person. | Enforce appropriate manager/sponsor/service owner. |

### Minimum Audit Evidence

A log or case record should store:

1. **Identity and source:** `identityId`, source authority, source subject ID, identity type.
2. **Event source:** event ID, version/correlation ID, received timestamp, and effective timestamp.
3. **Check results:** proofing status/reference, duplicate matching, create/link/review decision.
4. **Access and approvals:** roles, scopes, duration, policy version, requester/approver.
5. **Provisioning results:** system name, local account ID, operation, status, errors, and readback.
6. **Post-creation lifecycle:** owner, contract duration, review schedule, and data needed for Mover/Leaver.

Do not place passwords, secrets, private keys, full tokens, or unnecessary ID document copies in logs. Restrict log read access, protect integrity, set retention periods, and comply with personal data protection policies.

### Useful Operational Metrics

| Metric | Meaning |
|---|---|
| Time from valid Joiner to identity created | Evaluates foundational identity setup speed. |
| Time until mandatory applications are READY | Evaluates practical onboarding readiness. |
| Count of CREATE/REVIEW cases from duplicates or bad mappings | Detects source data quality and identity resolution capability. |
| Provisioning failure rate per target | Identifies unstable connectors/SCIM/APIs. |
| Accounts activated before effective date | Evaluates start-date controls. |
| Initial permissions lacking basis or approval | Detects overprovisioning. |
| Rate of accounts lacking identity mapping | Detects orphan or out-of-band accounts. |

## 10. End-to-End Example: Creating an Identity for a New Employee

**Context:** Minh starts work in Engineering on 01/12. HR provides employeeId EMP-2041 with a verified manager. Minh needs email, Git, and the issue tracker, but initially only read access to the project-a repository.

**Processing sequence:**

1. HR emits Joiner with source key HRIS-A:EMP-2041, effective date, and event version.
2. IAM checks proofing, queries source mapping, confirms no existing identity or unresolved duplicate case.
3. IAM creates ID-8F31 in state PENDING_ACTIVATION, attaching source key and owner.
4. Policy engine computes role DeveloperReader scoped to project-a, without auto-granting production write access.
5. IdP creates User, configures login/MFA policy, stores local IdP User ID.
6. SCIM/connector creates or links Git User and issue tracker account when permitted, verifying exact local IDs.
7. At the valid time, Minh enrolls an authenticator and logs in via SSO; apps check role and project scope.
8. IAM reads back status from each system; Git succeeds while issue tracker reports a transient error. Workflow retains incomplete status for issue tracker, schedules retry, and notifies owner.
9. Once issue tracker reconciles successfully, IAM marks READY for mandatory apps and stores evidence.

**Future events:** Six months later, Minh transfers to Finance. IAM uses the **same identityId** to recalculate permissions, remove unneeded Engineering access, and grant new approved permissions. When Minh leaves, the system follows the mapping to revoke all active accounts, permissions, tokens, and credentials per each target's capability.

## 11. Self-Check Questions

**Q1.** A new email appears on the onboarding list. Is that enough basis to create an official employee identity and grant default permissions?

*Hint:* No. Must verify authoritative source, source ID/employment relationship, proofing result, deduplication matching, and effective-date policy.

**Q2.** Why separate `identityId` from email and `applicationUserId`?

*Hint:* Email can change or be reused, and each app's User ID has its own namespace. A stable `identityId` enables linking accounts, traceability, and Mover/Leaver processing.

**Q3.** HR sends the Joiner event twice due to a timeout. How should IAM handle it?

*Hint:* Idempotency by source + subject + event, unique constraint on mapping, inspect actual state, and return prior outcome when appropriate to avoid creating two identities.

**Q4.** IdP created the User, but SCIM provisioning to Git failed. Should overall onboarding be reported as complete?

*Hint:* No. Track per-application results, run controlled retries, readback, and alerts. Keep the identity and valid created accounts without creating duplicates.

**Q5.** A rehired employee shares the same email as an old account. Should all previous permissions be turned back on?

*Hint:* No. Verify identity linkage and proofing as needed; compute permissions for the new role, revoking/not restoring excess old access.

**Q6.** If Joiner still has a retry job pending when Leaver takes effect, what must the system do?

*Hint:* Respect the latest lifecycle state and effective date, never letting stale retries reactivate access; reconcile all targets.

**Q7.** Does creating a service account identity require capturing a "user's" ID documents?

*Hint:* Do not blindly apply human proofing. Verify workload, source system, owner, permission scope, credentials, and service lifecycle.

## Key Takeaways

- **Creating a new identity** establishes an identity record with source, evidence, stable identifier, owner, and lifecycle state—distinct from merely adding an application account.
- Before creation, verify **valid Joiner source, identity proofing, and deduplication**. Rehires or contract-type changes do not automatically inherit old permissions.
- **IdP/SSO** handles authentication and federated login; **SCIM/connectors** assist account/group provisioning; **RBAC/ABAC** and approval workflows govern appropriate permissions.
- **Baseline permissions must be minimal and appropriately time-bound/scoped.** Creating an account does not mean it is permitted to activate or has succeeded across all targets.
- Design **idempotency, event order checks, controlled retries, readback, and state reconciliation** to avoid duplicate accounts, partial failures, and misgranted permissions.
- Identities created in Joiner must continue under **Mover–Leaver** management to adjust permissions to role changes and revoke residual access when need ends.
