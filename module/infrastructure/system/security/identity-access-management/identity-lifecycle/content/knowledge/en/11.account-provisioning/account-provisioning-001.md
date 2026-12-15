# What is Provisioning in IAM Account Management?

## 1. Concept and Objectives

**Provisioning** in **Identity and Access Management (IAM)** is the process of **creating, configuring, and granting accounts or necessary access capabilities for an identity across target systems**, based on identity state, policies, and authorized decisions. Provisioning is not merely inserting a row into a user database; in practice, it can include initializing an IdP account, synchronizing attributes, assigning groups, assigning roles, enabling applications, preparing authentication credentials, and confirming that the application has applied the changes.

For example, when employee Mai joins the organization, the HRIS confirms the employment relationship, IAM links Mai to a stable `identityId`, and IGA determines the baseline permissions allowed to be granted. A provisioning engine can create an account at the IdP, set the `employees` group, create a profile in the timekeeping system, and provision accounts for the appropriate applications. Mai then signs in via **SSO**. **SSO enables sign-in; provisioning establishes the account state and necessary permissions at the target system.** The two mechanisms can work together, but they are not synonymous.

Within the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, provisioning is the critical execution part of the **Joiner–Mover–Leaver (JML)** lifecycle: creating and granting access upon joining, adjusting when changing roles, and disabling/revoking when leaving the organization. It connects identity sources, IdP, SSO, **SCIM**, **RBAC/ABAC** policies, service accounts, auditing, and residual access control.

This lesson aims to help readers:

- Distinguish provisioning from identity registration, authentication, authorization, and access revocation.
- Understand input data, decision systems, connectors, and output states in a provisioning flow.
- Know the automatic, manual, scheduled, JIT, and API/SCIM provisioning approaches; choose according to application capabilities.
- Explain how provisioning supports JML, least privilege, approvals, and segregation of duties.
- Identify synchronization errors, duplicate accounts, partial failures, and how to reconcile actual state.

## 2. What Does Provisioning Do?

The word **provision** generally means preparing and allocating resources. In IAM, the provisioned object can be an account, group, role, attribute, or application access right.

| Operation | Example | Result to Verify |
| --- | --- | --- |
| **Account creation** | Creating a user profile on SaaS from an internal identity | Target account exists and links to the right subject |
| **Attribute synchronization** | Updating display name, department, contact email | Attributes are modified from the right source and with the right values |
| **Group/role assignment** | Adding an employee to a reporting permission group | Membership and related permissions match the approved scope |
| **Account activation/locking** | Allowing usage upon starting work; disabling upon leaving | Actual state matches effective time and policy |
| **Permission change** | Switching from CRM permissions to finance permissions | New permissions are effective; old permissions are gone if no longer justified |
| **Time-bound privileged access** | Allowing an engineer to operate on production during an incident shift | Scope, duration, approval, and monitoring are enforced |
| **Revocation/deprovisioning** | Disabling a guest after contract expiration | Permissions, accounts, and access paths requiring revocation are handled |
| **Reconciliation** | Comparing CRM permissions against decisions in IGA | Discrepancies are detected, recorded, and remediated |

A target system may have an account created **before** the user is permitted to sign in. For example, a `PRE_HIRE` account is prepared before the start date but kept in an inactive state. Conversely, not every application needs pre-created accounts: some systems create profiles upon receiving a valid login session via *just-in-time provisioning*.

### Difference Between Identity and Account

An **identity** is a record describing a subject managed by the organization; an **account** is the technical representation of that subject at a specific system. An employee may have `identityId=id-1042`, IdP account `idp-user-610`, ERP account `erp-772`, and Git account `git-941`. The provisioning engine needs to maintain a **one subject, many target accounts** mapping without creating duplicates or mismatching people. Usernames and emails can change, so they should not be used as the sole cross-system key.

## 3. Distinguishing Provisioning from Adjacent Concepts

| Concept | Key Question | Role in the System |
| --- | --- | --- |
| **Identity proofing** | Who is the claimed person; is the identity evidence trustworthy? | Verifies evidence, binds the right subject to the profile |
| **Identity enrollment** | Is the identity eligible to be registered/linked in IAM? | Intakes, validates source, checks data, and creates/links profile |
| **Provisioning** | Which approved accounts, attributes, and permissions must be set in which systems? | Executes changes to target systems |
| **Authentication** | Does the subject prove control over the login factor? | IdP verifies passkey, MFA, or appropriate credential |
| **SSO/federation** | To which applications is the authentication result securely shared? | OIDC/SAML carries authentication results across trust boundaries |
| **Authorization** | Is the subject allowed to perform a specific action on a specific resource? | RBAC/ABAC or policies at the application/API decide |
| **Deprovisioning** | Which states must be disabled or revoked? | The reverse of provisioning: removing groups, locking accounts, revoking permissions/credentials per policy |
| **Reconciliation** | Does the actual state at the target match the approved state? | Reconciles and resolves drift or provisioning errors |

**Provisioning does not replace runtime authorization.** For example, adding a user to the `finance-readers` group only sets an input for the access decision. When that person calls an API to read a report, the application must still check permissions on the object and data scope. Conversely, successful OIDC authentication does not allow the provisioning engine to infer that the user can choose an administrative role on their own.

## 4. Typical Architectural Model

```mermaid
flowchart LR
    A["HRIS / Contract registry / Service catalog"] -->|JML events and authoritative attributes| B["IAM / Identity registry"]
    B --> C["IGA / Policy engine<br/>RBAC, ABAC, approvals, SoD"]
    C -->|Approved desired state| D["Provisioning orchestrator"]
    D --> E["IdP / Directory"]
    D --> F["SCIM / API connector"]
    D --> G["PAM / Workload identity"]
    F --> H["SaaS / On-prem Applications"]
    E -->|SSO OIDC / SAML| H
    E --> I["Authenticators and sessions"]
    H --> J["Observed state / Reconciliation"]
    G --> J
    E --> J
    J -->|Drift, errors, and evidence| C
```

The diagram illustrates **logical** components and does not force every enterprise to deploy them as separate products. Some systems place provisioning functionality inside the IdP, some use IGA to call SCIM/APIs directly, and some use middleware or queues for orchestration. What matters is distinguishing:

1. **Authoritative source:** confirms workforce status, contracts, services, and related attributes.
2. **Policy decision engine:** determines desired state, roles, approvals, and applicability conditions.
3. **Provisioning engine:** translates decisions into operations on target accounts, tracking each request.
4. **Target system:** stores actual accounts, groups, and permissions.
5. **Reconciliation/audit:** observes results and detects what has not met policy.

The **source of truth** for whether a person is still an employee is usually the HRIS, but the **actual** permission state in an application needs to be read from the application itself or a trusted observation source. Existing permissions must never be automatically treated as approved permissions.

## 5. Inputs and Outputs of a Provisioning Request

A good provisioning request needs to specify **which subject**, **which system**, **what change**, **based on which decision**, and **when it takes effect**.

Illustrative internal data example, **not the standard SCIM format**:

```json
{
  "requestId": "prov-2084",
  "identityId": "id-1042",
  "sourceEventId": "hr-joiner-801",
  "requestType": "CREATE_OR_UPDATE",
  "targetSystem": "timesheet",
  "desired": {
    "enabled": true,
    "department": "FIN",
    "entitlementRefs": ["timesheet-basic-user"]
  },
  "effectiveAt": "2026-12-01T00:00:00+07:00",
  "policyVersion": "workforce-access-v4",
  "approvalRef": "policy-grant-224",
  "correlationKey": "id-1042:timesheet:prov-2084"
}
```

The provisioning engine must verify that `identityId` links to the right subject, the event source is recognized, the role has been approved, and the connector has authority to modify the desired fields. The `enabled=true` field can be **scheduled** according to `effectiveAt` rather than activated immediately upon receiving the request.

| Input Component | Purpose |
| --- | --- |
| `identityId`, `targetSystem` | Precisely identifies the subject and execution target |
| `sourceEventId`, `policyVersion` | Traces the JML event source and decision rules |
| `desired` | Account/permission state to achieve, with clear scope |
| `effectiveAt` and permission expiration | Prevents granting access too early or retaining expired access |
| `approvalRef` | References the approval decision or automated policy |
| `correlationKey` | Traces and prevents duplicate execution on retry |

The output should contain the **account ID at the target system**, execution status, attempt timestamp, correlation ID, actionable errors, and verified state after readback. Do not treat sending a command as evidence that the account exists or that permissions are effective.

## 6. Common Provisioning Approaches

| Approach | How It Works | Suitable When | Limits to Manage |
| --- | --- | --- | --- |
| **Event-driven automated** | JML event triggers orchestrator to create/update/revoke accounts | Many applications, timely updates needed | Late events, duplicates, per-connector failures |
| **Scheduled/batch** | Computes diffs and syncs periodically | Legacy sources, apps without continuous webhooks/APIs | Latency and permission drift window |
| **SCIM provisioning** | Client calls standard SCIM REST API to service provider | SaaS/directories supporting SCIM | Products vary in support for attributes, groups, disablement |
| **Custom API or connector** | Integrates application-specific APIs | Target does not support SCIM | Must manage custom mappings, versions, rate limits, and errors |
| **JIT provisioning** | Creates/links account upon first valid sign-in | Apps supporting JIT, avoiding unused pre-created accounts | Must not bypass approvals; easily creates duplicates if correlation is weak |
| **Manual provisioning** | IGA creates ticket; admin modifies permissions at target | Legacy systems or changes requiring special control | Requires execution evidence, SLA, and independent reconciliation |
| **Just-in-time privileged access** | Grants short-lived privileges on demand and conditionally | Production administration, high-risk tasks | Must revoke on time and manage sessions/credentials |

An organization can use a **hybrid model**: creating IdP accounts automatically, provisioning SaaS licenses via SCIM, granting data permissions via approval, and handling legacy systems via tickets. Therefore, **workflow completion** must be defined per target rather than inferred from a single connector succeeding.

### Push Provisioning vs. Pull/JIT

In the **push** model, the provisioning engine proactively sends data to the target system. In JIT or a model where an application reads from a trusted source itself, the account is created/linked when the user begins using it. JIT does not replace lifecycle governance: mechanisms are still needed to lock accounts on leaver, update on mover, and review accounts remaining in the application after the login session ends.

## 7. Provisioning in Joiner–Mover–Leaver

### 7.1 Joiner: Timely Creation and Activation

When an authoritative source confirms an upcoming employee joiner, the IAM system verifies or links the canonical identity. IGA determines default applications and permissions according to roles, policies, and approvals. The provisioning engine creates an account on the IdP, pushes accounts to required applications, assigns least-privilege permissions, and activates on the permitted date.

Situations requiring control include: employee in `PRE_HIRE` status, target account already existing from a prior internship, duplicate name/email, or pending approval for sensitive permissions. **Do not create a second account simply because a username already exists**; the account-to-subject linkage must be resolved.

### 7.2 Mover: Changing Permissions and Attributes, Handling Old Permissions

When an employee transfers from Sales to Finance, the policy engine recalculates **desired entitlements**. The provisioning engine must add Finance permissions, remove Sales permissions that are no longer valid, retain common permissions, and handle time-bound handover exceptions.

Example:

```text
actualBefore = {crm-read, customer-export, office-login}
desiredAfter = {finance-report-read, invoice-review, office-login}

toGrant  = desiredAfter - actualBefore
         = {finance-report-read, invoice-review}

toRevoke = actualBefore - desiredAfter
         = {crm-read, customer-export}

toKeep   = actualBefore intersection desiredAfter
         = {office-login}
```

In real implementations, comparisons must examine **resource, action, scope, permission source, and effective time**, not just group names. If old and new permissions create a **Segregation of Duties (SoD)** conflict, it may be necessary to **revoke old permissions before activating new ones**. There is no universal "always grant first, revoke later" rule for all permission types.

### 7.3 Leaver: Deprovisioning Does Not Stop at Locking the IdP

When HRIS, sponsor, or contract source confirms relationship termination, the provisioning engine transitions accounts to the appropriate state, revokes groups/permissions, and handles guests, tokens, or credentials per policy. Setting `active=false` on a SCIM system **does not guarantee** that sessions, personal access tokens, local accounts, or shared permissions across all applications are terminated. Revocation paths must cover actual access paths and be followed by reconciliation.

**Do not confuse permission revocation with immediate data deletion.** Transaction records, emails, business content, and audit logs may have separate retention or handover policies. Leaver workflows typically require timely access disablement before executing legally conditioned data actions.

### 7.4 Rehire and Relationship Type Transitions

A returning employee or a contractor converting to an employee may use the same old account or a new record depending on policy. Before provisioning, verify identity linkage, distinguish employment/contract periods, and review permissions from the prior relationship. **Do not restore all old permissions simply because of the same email, employee ID, or `identityId`**.

## 8. SCIM: Common Protocol for Account Provisioning

**System for Cross-domain Identity Management (SCIM)** is a specification set allowing systems to exchange and manage identity information, primarily via a REST interface and standard schemas. Common resources include **User** and **Group**; SCIM defines read, create, replace, partial update, and delete operations, depending on the service provider's level of support.

In a SCIM connection:

- **Provisioning client** is the system sending requests to the target.
- **SCIM service provider** is the system implementing the endpoints and maintaining resources.
- **User/Group schema** describes attributes with specific properties regarding type, requirement, and mutability.
- **Mapping** determines which IAM attribute or identifier corresponds to an attribute in the target.

A simplified **SCIM User** example for learning documentation, not a response from a real system:

```json
{
  "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
  "externalId": "id-1042",
  "userName": "mai.nguyen@example.org",
  "name": {
    "formatted": "Mai Nguyen",
    "givenName": "Mai",
    "familyName": "Nguyen"
  },
  "emails": [
    {"value": "mai.nguyen@example.org", "type": "work", "primary": true}
  ],
  "active": true
}
```

Important notes:

1. **`id`** is assigned by the SCIM service provider for the resource at the target; it is not by default the canonical ID across the entire organization.
2. **`externalId`** is an attribute for the provisioning client to identify or match resources within the integration context; it is not a global key agreed upon by all targets.
3. **`userName`** has constraints specific to SCIM and its implementation; it should not be treated as an immutable human ID.
4. **`active`** is typically used to express the account's operational status, but its exact meaning for login capability, sessions, and tokens must be verified with the provider.
5. Groups and membership must be mapped accurately from approved identities and permissions. Some targets do not fully support SCIM Group or PATCH in the same way.
6. **SCIM does not replace OIDC/SAML**; it is not a sign-in protocol or an MFA verification mechanism.

### Example: Updating User Status

When an account with verified mapping needs to be disabled, the provisioning client can use SCIM PATCH according to service provider capabilities:

```http
PATCH /scim/v2/Users/sp-user-771 HTTP/1.1
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {"op": "replace", "path": "active", "value": false}
  ]
}
```

This HTTP snippet is a request structure example, **excluding connection authentication**, and does not mean a hypothetical URL will work in every application. In deployment, TLS, client authentication, API permission scoping, and provider-specific endpoint configuration must be used; never embed real access tokens in instructional materials or logs.

After the API succeeds, the provisioning engine must **read back the resource or obtain equivalent state evidence**, while checking access mechanisms not covered by the `active=false` operation.

## 9. RBAC, ABAC, Approvals, and Access Scoping

Provisioning is the **execution mechanism for access decisions**. If policy inputs are wrong, automation only grants wrong permissions faster.

### RBAC: Business Roles Mapped to Permissions

**Role-Based Access Control (RBAC)** typically uses roles such as `sales-agent` or `finance-analyst` to determine required groups or permissions. IAM/IGA manages the approved mapping table, while the provisioning engine executes account and group assignments/revocations at the target. If a new role carries sensitive permissions, separate approval from the application owner or data owner may be required.

### ABAC: Attributes and Context Controlling Scope

**Attribute-Based Access Control (ABAC)** uses subject attributes (department, contract type), resource attributes (data classification, project ownership), actions, and context (MFA level, time, environment). Some ABAC rules are evaluated **at access time**, so provisioning only syncs necessary inputs or conditions; the application must still make the final decision when handling requests.

For example, a user with the `partner-orders-reader` role may only view orders belonging to their own `partnerId`. Do not grant data access across all partners merely because a guest account was successfully created.

### Segregation of Duties (*SoD*) and High Privileges

If an employee already has `invoice-create`, automatically adding `invoice-approve` may violate SoD. The policy engine must detect conflicts **before provisioning**, including permissions via groups, direct assignments, and exceptions. For production privileges or administrative operations, **Privileged Access Management (PAM)**, time-bound access, strong MFA, and session monitoring may be required.

**Do not allow a requester to self-declare `role=admin` and have provisioning grant it immediately.** Separate the requester, authorized approver, and execution system; any permission outside default policy requires justification, scope, duration, and evidence.

## 10. Desired State, Observed State, and Reconciliation

A reliable provisioning system does not just have a `createUser()` function. It must manage two layers of state:

- **Desired state**: the correct result according to identity, source of truth, policies, approvals, and effective time.
- **Observed/actual state**: the actual accounts, memberships, permissions, and states currently existing in the target system.

For example, IGA decides an employee needs `finance-report-read`, but the application's API returns a timeout error after performing the update. IAM cannot deduce whether the permission was granted solely from the timeout. It must re-query the account or perform a safe idempotent request to know the actual state.

| Scenario | Desired State | Observed State | Action |
| --- | --- | --- | --- |
| Joiner account provisioning | Account exists, activated on time | Account does not exist yet | Send create command; verify afterward |
| New group provisioning | Has `finance-readers` group | No membership yet | Assign membership per target mechanism |
| Mover permission revocation | No longer has `sales-export` | Still has direct permission in SaaS | Revoke target permission and evaluate root cause |
| Leaver | No permitted access paths remaining | IdP is locked but app session still exists | Handle sessions/tokens and alert on unrevoked parts |
| Partner expired | Guest is disabled | Account is still `active` | Run deprovisioning, reconcile, and handle errors |
| Service account workload stopped | Credentials and permissions no longer valid | API key still works | Revoke key, permissions, and check workload |

**Reconciliation** can run periodically or on events. For leavers and privileged access, detection/remediation times usually need to be stricter. Observed data from an application only confirms **what currently exists in reality**, and does not legitimize an out-of-band grant.

### Orchestration States That Should Be Separated

A workflow may progress through `REQUESTED`, `VALIDATED`, `APPROVED`, `SCHEDULED`, `SENT`, `APPLIED`, `VERIFIED`, or `FAILED/PARTIAL`. These are **illustrative names**. Typically:

- `APPROVED` only indicates the business decision has been approved.
- `SENT` indicates the connector has dispatched the request.
- `APPLIED` may be a success response from the target, but does not yet cover all permissions outside that target.
- `VERIFIED` requires verification evidence of critical state at the target system.
- `PARTIAL` warns that only a subset of multiple systems has completed.

Do not display the entire process as `COMPLETED` while mandatory steps remain unverified.

## 11. Fault-Tolerant and Safe-Retry Provisioning Design

Provisioning typically traverses APIs, connectors, queues, and multiple systems that cannot participate in a single atomic transaction. Focus must be placed on **idempotency, versioning, concurrency handling, retries, and recoverability**.

### Idempotency: The Same Request Must Not Create Two Accounts

If the API sends `create` successfully but the connection drops before receiving the response, the orchestrator may resend. Without checks, one person could end up with two accounts or two sets of permissions. A sound design should:

1. Link by `identityId` and trusted source keys.
2. Look up the target account mapping before creating, then use unique constraints or appropriate synchronization mechanisms.
3. Persist `requestId`, operation status, and executed results.
4. Upon receiving a retry, re-determine target state before creating or modifying.
5. Handle ambiguous account/identity conflicts via authoritative review instead of creating accounts with random suffixes.

### Event Ordering and Effective Time

An old joiner event must not reactivate permissions after the system has already processed a newer leaver event. Check **source version** (if the source provides reliable ordering), current status, and `effectiveAt`. For future movers, the orchestrator can prepare the account in advance but must ensure permissions only take effect according to the approved schedule.

### Handling Partial Success

Suppose the same Joiner needs IdP, ERP, and Git accounts. The first two targets succeed, while Git hits API rate limits. Maintain `PARTIAL` status, retry with appropriate backoff, track errors, and avoid re-creating accounts in the two targets that already succeeded. When a high-privilege revocation step fails, alerting or temporary controls may be needed according to risk level.

**Do not mechanically roll back permissions.** If old permissions were revoked to eliminate an SoD conflict and the new grant then fails, immediately restoring the old permissions may violate policy. Remediation must be based on the current desired permission state and risk level.

### Pseudocode for a Simple Orchestrator

```text
provision(identityId, target, desired, requestId):
    assert decisionIsApprovedAndEffective(identityId, desired)
    assert requesterAndConnectorAreAuthorized(target)
    lockOrSerializeOperations(identityId, target)

    if ledger.hasCompletedRequest(requestId):
        return ledger.previousVerifiedResult(requestId)

    identity = registry.loadCanonicalIdentity(identityId)
    mappedAccount = correlation.findVerifiedTargetAccount(identity, target)

    if mappedAccount.isAmbiguous():
        return NEEDS_MANUAL_REVIEW

    plan = diff(target.readObservedState(mappedAccount), desired)
    ledger.recordPlannedChanges(requestId, plan)

    for operation in plan.safeOrderedOperations():
        result = target.applyIdempotently(operation)
        ledger.recordAttempt(requestId, operation, result)

    observed = target.readObservedState(mappedAccount)
    if observed.satisfies(desired):
        ledger.markVerified(requestId)
        return VERIFIED

    ledger.markPartialAndScheduleReconciliation(requestId)
    return PARTIAL
```

Pseudocode does not express all production requirements. Durable queues, retry limits, policy checks when state changes between steps, connector credential handling, provider errors, lock timeouts, and auditing are needed. For distributed workflows, **transaction + outbox** or equivalent mechanisms can reduce the risk of recording a decision while losing the provisioning event.

## 12. Provisioning for External Users and Service Identities

### Guests and B2B Partners

External users may sign in with their own organization's IdP via OIDC/SAML, yet the resource-owning organization must still decide **whether a guest account is created, whether a sponsor is required, what scope is permitted, and when it expires**. An email from a partner domain does not by itself confirm an active contract. If **JIT provisioning** is used, account creation conditions must still verify trusted issuer/subject, invitation or approved relationship, and permission limits.

When the contract expires, deprovisioning at the host organization must be executed **even if the partner's upstream account remains active**. Relying solely on the partner to disable their user can leave guests with residual access.

### Service Accounts and Workload Identities

Non-human identities usually lack an HRIS or personal password reset flow. Their provisioning relies on **service registries, workload platforms, accountable owners, environments, purposes, and privilege policies**. Outputs may include workload identities, trust relationships, API scopes, cloud permissions, certificates, or managed secrets.

For example, `svc-invoice-export` needs to read the `invoice-events` queue and write to the reporting bucket. The provisioning engine only grants the exact permissions approved by the service owner and resource owner. If supported, prefer **managed identity, workload federation, or short-lived credentials** over long-lived static keys; if secrets are used, storage, rotation, and revocation must be managed.

When the person who created the account leaves the company, a **new owner** must be identified and permissions and credentials reviewed, rather than shutting down all running services by default. When the workload itself is decommissioned, the service identity must be **deprovisioned**, revoking permissions and handling related keys/resources.

## 13. Typical Errors and Remediation

| Symptom | Possible Cause | Appropriate Handling |
| --- | --- | --- |
| One person has two accounts on the same SaaS | Email-based correlation, create retry, old account undetected | Use stable keys, verify mappings, prevent duplicate creation, handle controlled merge |
| Has IdP account but cannot enter application | Target account/role not yet provisioned; incomplete SSO mapping | Check login/federation and separate account/entitlements |
| Mover has both old and new permissions | Only added groups, did not handle direct or exception permissions | Compute desired state, revoke excess permissions, check SoD |
| Leaver still has active API keys | Only disabled account/SSO, skipped out-of-band credentials | Inventory and revoke keys, tokens, sessions, roles per system capabilities |
| SCIM returns `409` conflict error | Duplicate username/identifier or provider rule violation | Look up account again, verify right subject; do not rename arbitrarily to bypass error |
| SCIM/API returns `429` | Rate limit | Respect `Retry-After` when present, backoff, limit concurrency |
| API timeout but account was actually created | Response lost after target updated | Readback and idempotent retry; do not unconditionally send a new `POST` |
| IdP group changed but old token retains permissions | Cached token/session or app policy not re-evaluated | Manage session/token lifetimes according to risk |
| Connector has overly broad privileges | Excessively scoped API token or admin role | Restrict connector permissions, protect secrets, audit operations |
| Service account has no owner | Creator left the organization or registry not updated | Assign owner and backup, review/revoke accounts with no remaining purpose |

**A connector error does not by itself prove an error in the source of truth.** Errors must be classified by location: source data, policy decision, mapping/correlation, connection authentication, target application, or reconciliation. Accurate classification speeds up remediation and avoids re-executing steps that already succeeded.

## 14. Auditing, Monitoring, and Measuring Provisioning Quality

Every grant/revoke decision should leave a trail across systems. An audit trail sufficient for investigation typically includes:

- **Source:** JML event type, authoritative system, subject key, version, and effective time.
- **Decision:** policy/role catalog version, desired permissions, approver or automated condition, exception expiration.
- **Execution:** requestId, connector, target account ID, operation, timestamp, per-attempt status, and handled errors.
- **Reconciliation:** read-back actual permissions/accounts, discrepancies, handler, and closure time.
- **Data protection:** retention policy, log access controls, and limits on logged personal attributes.

**Do not store access tokens, passwords, private keys, or full sensitive payloads in logs.** If cross-system linkage identifiers are needed, use correlation IDs and internal references instead of copying multiple identity documents.

Metrics that can be tracked include:

| Metric | Interpretation |
| --- | --- |
| **Provisioning latency** | Time from effective time or approved decision until target state is verified |
| **Success/partial/failure rate** | Percentage of requests completed, incomplete, or failed per connector |
| **Reconciliation drift** | Count/severity of discrepancies between desired and actual permissions |
| **Orphan accounts** | Application accounts not linked to a valid identity/owner |
| **Leaver deprovisioning time** | Duration from confirmed event until required access paths are verified revoked |
| **Entitlement excess** | Actual permissions lacking justification in current decisions |
| **Retry backlog** | Number of requests awaiting retry or intervention, their age, and root causes |

Do not measure success solely by HTTP 2xx counts. The key metric for IAM is **appropriate access state after the event**, within risk-committed timeframes, accompanied by auditable evidence.

## 15. End-to-End Scenario: Joiner, Mover, Leaver

Suppose an enterprise has three targets: IdP for sign-in, CRM for sales, and ERP for finance. Employee `EMP-1042` is confirmed by HRIS and linked to `identityId=id-1042`.

**Joiner — joining Sales.** The IAM system receives the start date, links the proofed identity, and determines default permissions. IGA approves `crm-read` and the basic employee group. Provisioning creates the IdP account, sends SCIM/API calls to CRM, and assigns memberships; the account is ready by the effective date. Reconciliation confirms no duplicate accounts were created and only approved CRM permissions exist.

**Mover — transferring to Finance.** HRIS confirms the new department and effective date. IGA determines `erp-report-read` is needed and `crm-export` is no longer needed. Provisioning prepares the ERP account, evaluates permission approvals, and schedules activation alongside CRM revocation. The ERP connector succeeds, but CRM still retains `crm-export` which was previously granted directly. The workflow is recorded as `PARTIAL`, excess access remediation is opened, and it completes only after the old permission is revoked/resolved per policy.

**Leaver — leaving employment.** HRIS emits an employment termination event. The system blocks IdP sign-in, sends disable commands to CRM/ERP, revokes groups, and handles related sessions/tokens/credentials. Results are verified at each target; if an application is offline, the workflow does not claim all access has been revoked, but maintains an alert and appropriate temporary compensating controls.

**Outcome:** the same `identityId` is governed from start to finish. Provisioning executes decided changes, while reconciliation ensures those changes are accurately reflected in real systems. Post-leaver accounts may need data retained for handover or archival per policy, while access permissions are disabled.

## 16. Pre-Deployment Checklist for Account Provisioning

1. **Sources:** Who decides identity and JML state? Do attributes affecting permissions come from authorized sources?
2. **Linkage:** Are `identityId`, source keys, and target account IDs stably mapped, avoiding duplicates and person mismatches on email/name changes?
3. **Policies:** Are new permissions derived from RBAC/ABAC and which approval decisions? Are SoD and sensitive privileges checked?
4. **Timing:** Are `effectiveAt`, exception expirations, rehire workflows, and out-of-order events handled?
5. **Connectivity:** Does the target support SCIM, custom API, JIT, or manual? Have specific provider version capabilities been verified?
6. **Connector security:** How are credentials, token scopes, key rotation, administrative permissions, TLS, and logs managed?
7. **Automation:** How are API retries, timeouts, rate limits, duplicate requests, partial errors, and concurrency handled?
8. **Joiner:** Are accounts created, activated, and granted least-privilege access on time, with verification evidence?
9. **Mover:** Are desired permissions recalculated, old permissions removed, valid permissions retained, and conflicts checked before granting?
10. **Leaver:** Are all necessary access paths revoked, including sessions, tokens, keys, guests, and non-SSO application accounts?
11. **Non-human identities:** Do service accounts have owners, purposes, review dates, and credential revocation procedures upon workload decommission?
12. **Reconciliation:** Are results read back at targets, discrepancies persisted, and owners accountable for remediation until closure?
13. **Auditing:** Can source events, policies, approvals, commands, results, and final states be linked via correlation IDs?

**Provisioning is the bridge between identity/access decisions and account state at target systems.** It is only trustworthy when grounded in authoritative sources, policies, and approvals, executed through secure connectors, handling errors and retries safely, and reconciling actual outcomes. When integrated with IdP, SSO, SCIM, RBAC/ABAC, and JML processes for both human users and service accounts, provisioning helps grant the right access when needed and revoke it promptly when justification ends.
