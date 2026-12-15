# Purpose limitation: Purpose limitation for identity data processing in IAM

> **Chapter:** Privacy and identity  
> **Module:** `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`  
> **Objective:** Understand how to define, disclose, record, and enforce purposes for processing identity data across the **Joiner–Mover–Leaver (JML)** lifecycle; apply across identity proofing, IdP/SSO, SCIM provisioning, RBAC/ABAC, service accounts, auditing, and revoking residual access.

## 1. What is purpose limitation?

**Purpose limitation** is the principle that personal data is collected and processed only for **specific, explicit, legitimate, and defined** purposes, and subsequent use must remain compatible with those purposes or have an appropriate basis for a new purpose under applicable rules.

In IAM, the system may know who an employee is, which unit they belong to, which accounts they hold, when they logged in, and what permissions were granted. Having **technical access** to this data does not automatically mean **permission to use it for every purpose**.

For example, login logs are collected to detect anomalous access and investigate incidents. Using those exact logs to score employee productivity is a different purpose, requiring separate evaluation of appropriateness, processing basis, notice, access rights, and relevant rules.

Purpose limitation answers three questions:

1. **Why** does the organization collect or process this attribute?
2. **Who, in which system,** may use it to fulfill the specified purpose?
3. **When the purpose ends or a new purpose arises,** how must the data and processing permissions change?

This is a principle about *using data for the right work*, not merely holding less data.

### 1.1. Distinguishing closely related principles

| Principle | Core question | Example in IAM |
|---|---|---|
| **Purpose limitation** | For which specific purpose is data processed? | MFA logs used to detect defined login risks |
| **Data minimization** | Which fields and granularity are needed for that purpose? | Sending `proofingStatus` instead of document images when sufficient |
| **Storage limitation** | How long must data be kept for that purpose? | Removing profile copies at an app when the need ends |
| **Access control / least privilege** | Who can access data or perform actions? | Helpdesk sees account status only, not proofing dossiers |
| **Transparency** | Are subjects given appropriate information about processing activities? | Disclosing purposes of access data use and recipients |
| **Accuracy** | Is data accurate and kept up to date for the purpose? | Updating `orgUnitId` when an employee changes departments |
| **Accountability** | Can processing decisions be explained and proven? | Storing purpose owner, release decision, and policy version |

These principles reinforce one another. Sending only three fields to a SaaS tool can still violate purpose limitation if the SaaS performs behavioral profiling outside the agreed purpose. Conversely, a valid purpose does not authorize collecting every available attribute indiscriminately.

## 2. Why is purpose limitation critical in the identity lifecycle?

IAM commonly integrates with **HRIS**, partner management systems, **Identity Providers (IdP)**, **Single Sign-On (SSO)**, **SCIM provisioning**, entitlement management systems, tickets, logs, and analytics stores. These systems serve different purposes yet touch the same identity.

Data may traverse this chain:

```mermaid
flowchart LR
    HR["HRIS: employment status"] --> IAM["IAM lifecycle: JML and entitlements"]
    IAM --> IDP["IdP: authentication and status"]
    IAM --> SCIM["SCIM: account provisioning / revocation"]
    IAM --> PDP["PDP: RBAC/ABAC decisions"]
    IDP --> APP["Applications via SSO"]
    SCIM --> APP
    PDP --> APP
    IAM --> AUD["Audit: lifecycle evidence"]
    IDP --> SEC["Security monitoring: login investigation"]
    AUD -. "New purpose requires assessment" .-> ANALYTICS["HR / productivity analytics"]
```

Solid paths represent operational purposes already defined in the example. The dashed line illustrates **a data reuse request requiring separate evaluation**, not an automatically approved flow.

Without binding purposes to each flow, organizations easily encounter:

- **Function creep:** data gradually becomes used for many tasks beyond the original collection purpose.
- **Uncontrolled secondary use:** security logs turn into individual performance evaluation reports.
- **Over-sharing:** a task management app receives full HR profiles merely because the connector supports it.
- **Purpose drift:** product features change without updating claim usage rationales or retention.
- **Residual access:** post-Mover/Leaver, old data and permissions linger even though the authorization purpose ended.
- **Lack of explainability:** inability to tell which apps received which attributes, why, and until when.

## 3. Purposes must be specific enough to control

Labels like "improve service," "system operations," "business operations," or "ensure security" can be too vague unless concrete actions and scope are described. An IAM system can use a **purpose catalog** to standardize controllable purposes.

| Illustrative purpose code | Clearly described purpose | In-scope activities |
|---|---|---|
| `identity-proofing` | Verify identity to activate an account at an assurance level | Receive verification result, evaluate account eligibility |
| `account-provisioning` | Create/update accounts while a valid organizational relationship exists | Send minimal attributes and groups via SCIM |
| `authentication` | Authenticate, manage sessions, and recover account control | Process passkeys, MFA, sessions |
| `access-authorization` | Decide and enforce resource access permissions | Evaluate RBAC/ABAC, device posture, and status |
| `access-review` | Review access rights and approve exceptions per accountability | Display owner, entitlements, and necessary justification |
| `account-deprovisioning` | Revoke accounts, privileges, sessions, and credentials upon expiration | Block login, SCIM disable, check access paths |
| `security-monitoring` | Detect, analyze, and respond to anomalous access | Process risk signals, timestamps, access origins |
| `audit-evidence` | Prove access grant/revocation decisions and enforcement outcomes | Store events, policy versions, confirmation states |

The list above contains **example codes for internal design**. Each purpose still requires an owner, data categories, recipients, an appropriate processing basis, timeframe, protection level, and a way to honor subject rights.

### 3.1. Describe purpose by action, not department name

"IT may use HR data" does not specify what the data is used for.

Clearer description:

> "The IAM service uses `personId`, `employmentState`, `effectiveAt`, and `orgUnitId` issued by the HRIS to create accounts, compute baseline privileges, and revoke access throughout the working relationship lifecycle."

This description enables checking **which data**, **which source**, **which operations**, **when**, and **who is accountable**.

### 3.2. Purpose and lawful basis are separate questions

A specific purpose does not by itself create a **legal basis** for processing data. Organizations must assess processing bases and applicable obligations depending on data types, relationships between parties, contracts, and jurisdictions. "Consent" is **not** the default or always appropriate basis for every processing activity in an employment relationship. Conversely, having a security interest does not make every monitoring activity valid.

This content is system-design guidance and does not replace jurisdiction-specific legal review. When expanding purposes or processing sensitive data, involve privacy/legal owners per organizational policy.

## 4. Lifecycle of a purpose

Just as accounts follow Joiner–Mover–Leaver, a processing purpose must be managed at inception, change, and retirement.

```mermaid
stateDiagram-v2
    [*] --> Proposed: Business need arises
    Proposed --> Approved: Review purpose, data, basis, owner
    Proposed --> Rejected: Need unjustified
    Approved --> Active: Configure policies and releases
    Active --> UnderReview: Feature / app / law / risk change
    UnderReview --> Active: Re-approved or adjusted
    UnderReview --> Suspended: Risk or missing basis
    Active --> Retired: Purpose ended
    Suspended --> Retired: Processing stopped
    Retired --> [*]: Delete/restrict/retain evidence per policy
    Rejected --> [*]
```

Changes that should trigger re-evaluation:

1. Adding consumers or third-party recipients.
2. Adding new fields, claims, permission groups, or finer granularity.
3. Changing features, processing models, or feeding data into analytics/AI.
4. Extending retention, access levels, or tenant scope.
5. Using data to evaluate individuals instead of merely operating accounts.
6. Transferring data cross-border or to new processors when corresponding obligations apply.
7. Original purpose ends because the app is retired or the workflow is replaced.

A created purpose code must never become a **permanent license** for all future activities.

## 5. Binding purpose to an attribute contract

Rather than merely recording "is this field shared?", record "this field is shared **for which purpose, to which consumer, and under what conditions**?"

| Attribute | Authoritative source | Valid example purposes | Consumers | Constraints |
|---|---|---|---|---|
| `personId` | IAM identity registry | `account-provisioning`, `account-deprovisioning`, `audit-evidence` | Provisioning workers, audit linkage | Opaque ID; organization- and tenant-scoped |
| `employmentState` | HRIS | `account-provisioning`, `access-authorization`, `account-deprovisioning` | IAM/PDP | Do not send termination reason by default |
| `orgUnitId` | HRIS | `access-authorization` | IAM/PDP or apps needing unit scope | Effective version only; do not send raw HRIS record |
| `managerId` | HRIS | `access-review` | Approval workflows | Do not release to all SaaS apps |
| `proofingStatus` | Identity proofing provider | `identity-proofing` | IAM/IdP needing result | Exclude document images unless needed |
| `authenticatorMetadata` | IdP | `authentication`, `security-monitoring` | IdP, security services | Never expose seeds/recovery secrets |
| `loginEvent` | IdP | `security-monitoring`, `audit-evidence` | SOC, authorized audit services | Workforce monitoring requires separate assessment |
| `targetAccountId` | Target application | `account-deprovisioning`, `audit-evidence` | IAM/reconciliation | Restricted to authorized personnel and services |

A field may serve **multiple defined purposes**, yet cannot be used for arbitrary purposes simply because it already exists in the system.

### 5.1. Minimal purpose record

```yaml
purposeId: account-deprovisioning
description: "Revoke accounts and permissions when identity relationship expires"
ownerTeam: iam-platform
subjectTypes:
  - employee
  - contractor
allowedSources:
  - hris
  - iam-account-registry
allowedConsumers:
  - iam-lifecycle
  - approved-scim-connectors
allowedAttributes:
  - personId
  - lifecycleState
  - effectiveAt
  - targetAccountId
  - groupIds
disallowedExamples:
  - personalHealthDetails
  - terminationReasonDetail
retentionPolicyRef: jml-revocation-evidence
reviewTriggers:
  - new-target-application
  - field-contract-change
  - lifecycle-policy-change
```

This is an **illustrative YAML format**, not a specification of SCIM, OIDC, or any particular data protection law. Actual implementations must link versions, owners, processing bases, data classification, retention limits, approval workflows, and tests.

## 6. Joiner: proofing purpose differs from account creation purpose

When someone joins an organization, IAM typically verifies identity, creates an IdP profile, enrolls MFA, and grants baseline rights. These tasks are **related but do not share the same data purpose**.

### 6.1. Identity proofing

If a workflow requires checking documents or portrait matching, the `identity-proofing` purpose must specify:

- Identity assurance level required for the account type.
- Required evidence types, executing party, retention period, and access rights.
- Which services may receive verification results.
- When raw evidence is no longer needed and how copies are handled.

IAM can normally receive an assertion:

```json
{
  "personId": "person-42",
  "proofingStatus": "verified",
  "assurancePolicy": "workforce-standard",
  "verifiedAt": "2026-11-23T02:00:00Z",
  "evidenceReference": "proof-927"
}
```

There is no reason to automatically push document photos into Jira, source repository systems, or scheduling apps. `evidenceReference` should be resolvable only by authorized systems.

### 6.2. Account creation and baseline access

For `account-provisioning`, IAM needs a stable identity, status, start date, appropriate login details, and required roles/groups. Collecting these fields serves **account creation and granting proper access**, and does not confer authority to use the data for productivity profiling, sales, or marketing.

For example, `orgUnitId=engineering` is used to assign `engineering-reader`. An app that understands only entitlements can receive the group name instead of the actual department.

### 6.3. Support attributes have a distinct purpose

Helpdesk may need to know "is the account activated yet?" or "which manager owns this onboarding request?" That does not require helpdesk to view full proofing documents or HR dossiers. Support tools should receive check outcomes, status, and responsible contacts at a level sufficient for the ticket.

## 7. Mover: old access-granting purposes may have ended

When a user changes role or department, the organization must re-evaluate access rights and data flows tied to the old role.

Suppose Linh transfers from Support to Finance:

| Data or access | Before Mover | After Mover |
|---|---|---|
| `orgUnitId` | `support` | `finance` from effective date |
| Support access group | Used to handle tickets | Revoked when purpose ends |
| `finance-reader` group | Absent | Granted if policy/approval permits |
| Customer data in Support queues | Accessible for resolving tickets | Stop access; handle downloaded/cached data per policy |
| Historical access audit | Stored under control to prove decisions | Never used as current entitlement |

Purpose limitation requires asking **why access and data remain needed**, not just what the new role is. Once the "resolve Support tickets" purpose ends, keeping read access to the ticket store for "general work convenience" must be re-evaluated.

A Mover workflow:

1. Receive source event containing `personId`, role/unit change, and `effectiveAt`.
2. Compute current and expected access via RBAC/ABAC.
3. Revoke entitlements, groups, sessions, or attribute copies tied to the old role when no longer needed.
4. Grant new permissions per policy and approval, recording the grant rationale.
5. Reconcile target accounts and detect permissions granted directly outside IAM.
6. Bound handover exceptions with scope, approver, and expiration date.

### 7.1. A handover period does not mean indefinite access

During a handover, a user may need to read specific old Support tickets. That purpose must be concrete: **reading assigned tickets to complete handover until a specified date**. Exception rights require an expiration and owner; do not leave the entire Support role granted indefinitely.

### 7.2. Past data may be kept for audit, not for current authorization

History showing "Linh belonged to Support and approved ticket X" may be needed for auditing. Yet the policy engine deciding **current** access must use the latest effective state. Never let a historical snapshot silently become a live attribute source.

## 8. Leaver: revoking access purposes and managing remaining data

When an employee or partner departs, the purpose authorizing them to work on systems ends. IAM must execute:

- Disable IdP login and revoke sessions/refresh tokens per each system's capabilities.
- Disable or delete application accounts via SCIM, APIs, or manual runbooks.
- Revoke RBAC groups, ABAC conditions, VPN, SSH keys, local accounts, and personal API credentials.
- Verify outcomes across each app via reconciliation to avoid residual access.
- Resolve ownership of data, tickets, repositories, and dependent service identities.

However, **the purpose of stopping access** differs from **the purpose of retaining evidence**. Retaining `personId`, account mappings, approval decisions, deactivation timestamps, and confirmation results may be needed to satisfy audits or appropriate obligations. Evidence-retention requirements never authorize reusing the entire HR history for unrelated purposes.

### 8.1. Do not send detailed departure reasons to every target

To deactivate an account, a SCIM connector typically needs only the **account ID** and `active=false`. HR dossier items such as disciplinary grounds, medical info, or dispute details should not automatically copy into IT tickets, webhooks, or SaaS apps.

For urgent handling cases, systems can receive an operational label such as `deprovisionPriority=urgent`, paired with appropriate approval and scope, rather than detailed sensitive content.

### 8.2. When a former member returns

Rehiring requires verifying identity, the new relationship, and new entitlements. Having account mappings or historical data does not automatically authorize **restoring all old rights, groups, and past data access**. The new `account-provisioning` purpose must be evaluated from the new context.

## 9. IdP/SSO: claim-release purposes must be per application

The IdP may hold name, email, roles, MFA status, organizational details, and many other fields. A relying party should receive only the claims genuinely needed for its defined operation.

### 9.1. Example purpose mapping per client

| Relying party | Purpose | Potentially needed claims | Typically should not release |
|---|---|---|---|
| Document portal | Auth and read authorization | `iss`, `sub`, required protocol fields, scoped role | Document copies, termination reason |
| Reminder app | Auth and sending notifications | Subject, work email if truly needed | Admin privileges, proofing data |
| Support tool | Auth and ticket routing | Subject, approved Support groups | Sensitive groups outside scope |
| Access review tool | Authenticate reviewers | Subject, reviewer role, assignments | Recovery secrets, unrelated HR data |

In **OpenID Connect (OIDC)**, scopes like `profile`, `email`, `phone`, and `address` correspond to different claim groups; exact release also depends on the IdP and policy. Do not request the `profile` scope merely because the client can display a name.

ID tokens must retain mandatory protocol claims such as `iss`, `sub`, `aud`, `exp`, and `iat`; the objective is not stripping data required to validate the token. JWT signatures protect integrity and source authenticity, **they do not conceal the payload** from holders of the token. Tokens must carry an appropriate audience and avoid being forwarded mistakenly to other applications.

### 9.2. Application-scoped subjects

If the IdP supports **pairwise subject identifiers**, applications in different sectors can receive distinct `sub` values, reducing cross-linking when there is no valid purpose. IAM still holds a protected internal mapping to reconcile and revoke accounts during JML.

Email and display name are useful attributes yet mutable; do not use them as immutable linking keys when an appropriate subject ID exists.

### 9.3. SAML and token claims also have purposes

A signed SAML assertion does not mean attributes inside the assertion are confidential. Restrict attribute statements per service provider, identity-linking policy, and authorized purpose, avoiding dumping the entire user directory.

SSO solves federated authentication; it does not replace provisioning and deprovisioning. An app retaining local sessions after the IdP blocks login may allow continued access, so the `account-deprovisioning` purpose must cover those access paths as well.

## 10. SCIM: provisioning is not syncing the entire HR record

SCIM 2.0 supports managing Users and Groups—creating, updating, and deactivating accounts. A SCIM integration typically needs only attributes for **account creation and operation**, and does not by default need data on every HR event or relationship.

Example:

```http
POST /scim/v2/Users HTTP/1.1
Content-Type: application/scim+json
Authorization: Bearer <redacted-provisioning-token>

{
  "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
  "externalId": "person-42",
  "userName": "user-42",
  "active": true
}
```

`userName` is a mandatory User attribute in the SCIM Core Schema; `id` is issued by the service provider, while `externalId` can be supplied by the client to link to the source identity. Some real-world apps require email or extended schemas. Every extra field must explicitly document its **purpose, consumer, and handling**, rather than relying on "SCIM supports that field."

### 10.1. Purpose-bound SCIM mapping

A mapping can define:

```yaml
applicationId: work-tasks
tenantId: corp
purposeId: account-provisioning
fields:
  externalId:
    source: iam.personId
    reason: "Link account for updates/revocation"
  userName:
    source: iam.workAlias
    reason: "Login identifier required by app"
  active:
    source: iam.lifecycleState
    reason: "Manage account status"
excluded:
  - nationalId
  - medicalInfo
  - terminationReasonDetail
```

This is an internal data-contract artifact, not a SCIM standard format. It should further define authoritative sources, event-driven changes, retention, recipients, and missing-field handling.

### 10.2. Recipients must not unilaterally expand purpose

SaaS applications may have their own data processing terms, subprocessors, logs, and analytics features. Organizations must inspect commitments on usage purposes, vendor access, retention, and deletion upon account deactivation. **Restricting fields on the IAM side** is vital, yet does not replace contractual and recipient controls.

## 11. RBAC, ABAC, and purpose-aware access control

**Role-Based Access Control (RBAC)** decides access via roles; **Attribute-Based Access Control (ABAC)** uses attributes of subject, resource, action, and environment. **Purpose** can be added as a controlled contextual attribute when operations on data must be purpose-restricted.

For example, a support tool permitting customer contact reads only when an assigned ticket exists:

```text
permit(subject, action, resource, context) when:
    subject.lifecycleState == "active"
    AND subject.entitlements contains "support-contact-read"
    AND action == "read"
    AND context.purpose == "customer-ticket-resolution"
    AND context.ticketId belongs to a ticket currently assigned to subject
    AND resource.customerId == context.ticketCustomerId
```

**Important:** `context.purpose` must not be trusted simply because the frontend sends that string. The backend must verify relationships among user, ticket, resource, workflow, state, and timeframe. Merely accepting an `X-Purpose: support` header lets users self-declare purposes to bypass policy.

### 11.1. Purpose-Based Access Control

**Purpose-Based Access Control (PBAC)** commonly describes models bringing access purpose into policy decisions. Depending on architecture, it can be implemented within ABAC using attributes:

| Component | Examples |
|---|---|
| Subject | `personId`, role, group, lifecycle state |
| Action | `read`, `export`, `update`, `delete` |
| Resource | Data classification, owner, tenant |
| Purpose | `account-provisioning`, `security-monitoring` |
| Context | Ticket, request ID, time, approval, calling system |
| Obligation | Field masking, disallow export, log decision, enforce retention |

An "IAM admin" role should not turn into permission to use all data for any purpose. Separate account management permissions from reading proofing dossiers, and authorize data export separately.

### 11.2. Purpose does not replace least privilege

Even when a purpose is valid, grant only the needed actions and fields. For example, investigating a login incident may allow the SOC to read timestamps and IPs of the relevant subject, without automatically allowing the SOC to download full payroll records for every employee.

### 11.3. Attributes require authoritative sources and freshness

The `access-authorization` purpose depends on accurate data. If `orgUnitId` and `employmentState` turn stale after Mover/Leaver, the PDP may keep granting access for an expired purpose. Establish authoritative sources, versions, `effectiveAt`, appropriate TTLs, cache invalidation, and fail-safe handling for sensitive requests.

## 12. Data reuse: assessing secondary purposes

**Secondary use** means using existing data for a new purpose. Not all secondary uses are forbidden; the requirement is to **evaluate compatibility, legal basis, and safeguards under applicable rules**, rather than assuming permission by default.

Example scenarios:

| Existing data | Initial purpose | Proposed new purpose | Needs evaluation |
|---|---|---|---|
| IdP login logs | Authentication, anomaly detection | Individual time-attendance tracking | Compatibility, notice, necessity, basis, workforce/privacy impact |
| App groups and entitlements | Grant/revoke access | Employee performance ranking | Inference validity, bias, processing basis, and related rights |
| Proofing data | Identity verification | Training recognition models | New purpose, sensitivity, legal conditions, extra safeguards |
| JML audit | Prove access approvals | Aggregated workflow bottleneck analysis | Aggregated metrics may work with proper safeguards and valid purpose |
| SCIM failure timestamps | Fix provisioning | Measure connector reliability | Usually directly operational; still limit data, access, and retention |

### 12.1. Questions when assessing compatibility

Factors to analyze per applicable law and policy may include:

1. **Link** between the original and new purposes.
2. **Collection context**, reasonable expectations of the subject, and relationship between parties.
3. **Nature of the data**, especially sensitive data, credentials, and behavioral history.
4. **Consequences for the subject**, such as HR decisions, individual evaluation, or discrimination risks.
5. **Safeguards**, such as aggregation, coarsening granularity, pseudonymization, recipient limits, and retention limits.
6. **Processing basis, notice, and subject rights** under concrete legal requirements.

A conclusion that a "new purpose is compatible" requires accountable approval and evidence. It should not rest solely on a developer's choice or an ad-hoc ticket request.

### 12.2. Aggregated and statistical analysis

For example, the IAM team wants to measure **mean deprovisioning time** by application. Event timestamps and application IDs can be used in aggregated form, with safeguards against individual re-identification where needed. The team does not need full HR dossiers, termination reasons, or access tokens to compute this metric.

However, aggregation does not automatically ensure anonymity if cohorts are too small or joinable with other datasets. Purpose, privacy, and publication format still require assessment.

## 13. Security monitoring and auditing: legitimate purposes need clear boundaries

IAM requires auditing to prove who was granted what access, under which policy, who approved it, and whether it was revoked when conditions changed. Alongside that, security monitoring may process IPs, devices, login times, and failed events to detect anomalous behavior.

**These two purposes may overlap yet are not identical**:

- `security-monitoring` serves detection, alerting, and risk response.
- `audit-evidence` serves reconstructing decisions and proving enforcement outcomes.

A compact audit event:

```json
{
  "eventId": "evt-2082",
  "occurredAt": "2026-11-23T03:40:00Z",
  "subjectId": "person-42",
  "purposeId": "account-deprovisioning",
  "sourceEventId": "hr-evt-471",
  "policyVersion": "jml-v5",
  "action": "entitlement.revoked",
  "targetApplicationId": "docs-app",
  "outcome": "confirmed"
}
```

This log contains no refresh tokens, OTPs, ID numbers, or sensitive HR details. The `subjectId` identifier can still be personal data because reverse linking is possible, so read rights, queries, exports, and retention must be restricted.

### 13.1. Security purpose is not an unlimited surveillance license

An observability tool may validly measure failed login rates and alert on brute-forced accounts. Using that same tool to track every detailed employee activity for non-security purposes must be treated as a new processing request.

Do not lump all monitoring under the word "security" without distinguishing **incident investigation, risk detection, technical compliance, and workforce behavior analytics**.

### 13.2. Keeping evidence without storing raw source data

Audit can reference `sourceEventId`, `policyDecisionId`, `approvalId`, `targetConfirmationId`, and reconciliation outcomes. When deep investigation is required, systems resolve original evidence under separate authorization rather than replicating everything into operational logs.

## 14. Service accounts: operational purposes must not expand silently

Non-human identities include service accounts, workload identities, bots, pipelines, and integrations. They carry clear **purposes** such as "read reporting store nightly" or "push artifacts to registry," yet can persist long after services evolve.

A service identity record should state:

```json
{
  "serviceIdentityId": "svc-report-export-prod",
  "ownerTeamId": "platform-team",
  "purposeId": "scheduled-report-export",
  "environment": "production",
  "allowedResources": ["report-storage"],
  "allowedActions": ["read", "write"],
  "reviewDueAt": "2027-02-01T00:00:00Z",
  "credentialMode": "managed-workload-identity"
}
```

The "scheduled report export" purpose does not authorize the bot to read raw HR data or call account administration APIs.

- Credentials must be managed via appropriate mechanisms, favoring short-lived/managed identities when feasible.
- Service accounts need an accountable owner or owner team for reviews.
- Actual permissions must match resource, action, environment, and timing suited to the purpose.
- When the purpose ends, revoke permissions and credentials; when ownership transfers, re-evaluate permissions and secrets.
- Never use an employee's personal credentials as a workload's official identity.

**Purpose limitation** is why the account exists; **least privilege** bounds what the account may do. Both must be enforced.

## 15. Preventing purpose drift via partner and SaaS contracts

A target application may keep retaining data even after IAM stops using it. Therefore, purpose limitation must encompass **recipients and vendor-side data lifecycles**.

Items to stipulate and verify:

1. Permitted purposes for which the service may use IAM-sent attributes.
2. Data inventory and sync mechanisms, including custom SCIM extensions.
3. Access rights of the vendor, subprocessors, and technical support.
4. Retention limits and data-handling workflows after accounts are locked/deleted.
5. Exports, backups, logs, analytics, and secondary-feature usage.
6. Mechanisms for purpose changes, new recipients, service changes, and notifications.
7. Incident response, data subject request handling, and deletion-completion verification.

Crucially, **separate account state** (e.g., `active=false`) from **data processing state** at the recipient. A deactivated user does not mean the provider has deleted all copies per the applicable purpose and retention schedule.

## 16. Implementing purpose checks in APIs and policy layers

Purpose must be enforced where data is released or consumed, not merely written in documentation.

### 16.1. Policy by purpose, consumer, and field

Pseudocode:

```python
def authorize_attribute_release(request, policy, identity):
    # The following values must come from an authenticated client/workflow.
    consumer = request.authenticated_client_id
    purpose = request.verified_purpose_id

    if purpose not in policy.active_purposes:
        return "deny"

    allowed = policy.allowed_fields(
        consumer_id=consumer,
        purpose_id=purpose,
        tenant_id=request.tenant_id,
    )

    if not request.requested_fields.issubset(allowed):
        return "deny"

    if not policy.purpose_preconditions_met(request, identity):
        return "deny"

    audit_decision(
        consumer=consumer,
        purpose_id=purpose,
        fields=sorted(request.requested_fields),
        decision="allow",
    )
    return "allow"
```

This is **pseudocode**, not a complete policy engine. Real systems must add source authentication, token audience and scope checks, attribute provenance, anti-spoofing for purposes, resource-level permissions, effective timestamps, error handling, and exclusion of sensitive values from audit.

### 16.2. Never trust self-declared client purposes

A client must not be able to call an API with `purpose=security-monitoring` merely to obtain fields forbidden under other purposes. Options include:

- Bind client credentials and service identities to approved purposes.
- Verify workflow IDs, ticket IDs, approvals, or policy context on the server.
- For sensitive access, re-verify business conditions rather than checking a single claim.
- Monitor anomalous purpose requests and bulk export behavior.
- Deny when the purpose is unapproved or the context cannot be verified.

### 16.3. Purpose must also appear safely in observability

Logs can record purpose codes and policy versions, yet **must not record all evaluated sensitive attributes**. A `correlationId` can tie together decisions within a JML flow under segregated query permissions.

### 16.4. Technical controls do not guarantee absolute compliance

Recipients may copy data or act outside the intended purpose after receiving authorized access. Governance processes, contracts, audits, monitoring, training, and violation handling remain necessary. Never claim a header, policy engine, or purpose token "guarantees 100%" proper purpose compliance.

## 17. Retention and purpose expiry

Every record category must have a **purpose-termination rule**, even though specific retention periods vary by law, contract, and legitimate need.

| Data type | When does the operational purpose change? | Action required |
|---|---|---|
| Pending Joiner dossier | Onboarding canceled or account activated | Keep/delete evidence per policy; stop sharing unneeded fields |
| Account mapping | Account deprovisioned and reconciled | Retain minimally for defined audit/recovery period |
| Claim cache | Role/unit changed, token expired | Invalidate/refresh per risk level |
| Sessions/tokens | Logout, leaver, incident, expiration | Revoke or expire under control per applicable mechanism |
| Security events | Detection/investigation window closes | Delete, aggregate, or store restricted if obligated |
| Audit evidence | Audit timeframe and related obligations expire | Delete/anonymize or handle under approved exception |
| Target SaaS data | Account need ends or service contract terminates | Request processing at recipient and reconcile copies |

Purpose limitation and retention are linked yet distinct: data may have to **remain stored under control** to meet valid obligations while **ceasing all use** for the ended operational purpose.

### 17.1. Legal holds and retention exceptions

When obligations require retaining data for disputes or appropriate investigations, specify:

- Who approved and the legal/policy basis for the hold.
- Scope of records, hold purpose, and authorized readers.
- Re-evaluation timing or release conditions.
- Activities prohibited during the hold period.

A retention exception is never an authorization to re-enable accounts or export data for unrelated purposes.

### 17.2. Backups and restores

Backups can restore a revoked claim or account. After restoration, reconcile the latest lifecycle state, replay deprovisioning changes, and ensure invalidated tokens/credentials cannot be reused. Backup retention itself must have a defined purpose and lifecycle.

## 18. End-to-end example: one attribute, multiple purposes

Suppose employee Linh's `orgUnitId` attribute is `support` at the start of the month, then switches to `finance`.

| Activity | Can `orgUnitId` be used? | Rationale and limits |
|---|---|---|
| Compute Support ticket read rights while in Support | Yes | `access-authorization`, using effective value |
| Recompute access upon transfer to Finance | Yes | `access-authorization` and JML, revoking old rights |
| Aggregated report of account counts by unit | Possibly | Defined operational/control purpose; use aggregated data when sufficient |
| Display complete department transfer history to every SaaS | Not by default | SaaS must justify purpose and read permission |
| Measure individual productivity via access group history | Requires separate assessment | New purpose, personal impact, basis, notice |
| Record evidence that Support access was revoked | Yes | `audit-evidence`, retaining minimal controlled snapshot/decision ID |

### 18.1. Decision record with purpose traceability

```json
{
  "decisionId": "dec-182",
  "subjectId": "person-42",
  "purposeId": "access-authorization",
  "policyVersion": "rbac-abac-v6",
  "attributeSources": {
    "orgUnitId": "hris",
    "lifecycleState": "iam"
  },
  "effectiveAt": "2026-12-01T00:00:00Z",
  "requestedAction": "read",
  "resourceClass": "finance-report",
  "outcome": "permit"
}
```

Here the audit logs attribute provenance and decision outcome, without necessarily storing names, emails, or every field's value. The system needs authorized explainability for investigations. If value snapshots are stored to reconstruct decisions, govern their purpose and retention separately.

## 19. Testing: purposes must be enforced in practice

Test both **allow** and **deny** decisions, rather than merely checking that a purpose code appears in a payload.

| Test scenario | Expected outcome |
|---|---|
| Docs client requests `nationalId` despite needing SSO only | Claim release denied |
| Helpdesk queries account status inside an assigned ticket | Receives only required status |
| Helpdesk demands raw proofing evidence outside workflow | Denied or routed to separately authorized workflow |
| SCIM connector outputs extra field after HRIS adds new column | Allowlist blocks until approved |
| Mover changes `orgUnitId` while access cache holds old data | Policy evaluates new state; cache invalidated per design |
| Leaver retains active SaaS session | Deprovisioning and reconciliation catch the issue |
| Service identity's purpose expires yet retains write permission | Alerted, reviewed, and revoked per policy |
| Analytics team requests login logs for attendance tracking | Denied under `security-monitoring`; requires separate assessment |
| Consumer alters purpose string in request to fetch extra fields | Server verifies purpose against client/workflow; spoofing denied |
| Audit reports bulk-exported outside purpose | Export permissions restricted, audited, anomalies alerted |
| Old snapshot restored after user departed | Revoked permissions are not re-granted |
| Purpose marked `retired` | API rejects further use; data handled per retention |

### 19.1. Monitoring signals to track

- **Unapproved purpose usage:** count of consumers requesting out-of-contract purposes.
- **Purpose-field violations:** count of release requests for fields outside a purpose's allowlist.
- **Overdue purpose reviews:** purposes not reviewed after feature changes or due dates.
- **Unknown-purpose data flows:** flows lacking clear owners or purposes.
- **Retention exceptions:** data retained after purpose expiry without an explicit retention basis.
- **Deprovisioning completeness:** targets confirmed revoked versus total targets requiring action, reflecting residual risk.

Metrics should be grouped by sensitivity and risk level; do not treat raw purpose or field counts as a standalone compliance KPI.

## 20. Common misconceptions

**"Once data is collected, the organization can reuse it whenever needed."** New purposes require separate evaluation and may require updated notice, basis, or safeguards under applicable rules.

**"Limiting field counts automatically ensures valid purpose."** Even a single field can be misused; minimization and purpose limitation are complementary controls.

**"Security is broad enough to cover using any log."** Detection, investigation, and response tasks, reader restrictions, data scope, and retention limits must be clearly described.

**"If RBAC grants read access, the purpose is implicitly valid."** Technical role permission does not prove valid access purpose; sensitive actions need business-context verification.

**"If the frontend sends a purpose code, the backend can trust it."** Self-declared client purposes can be spoofed; bind them to client identity, workflow, and server-side policy.

**"SSO or SCIM is an internal channel, so recipients need no assessment."** Relying parties, SaaS tools, and processors have independent purposes, retention, export rights, and responsibilities.

**"Leaver requires immediately deleting all data, including evidence."** Audit/retention obligations may remain; restrict usage during retention rather than preserving old access rights.

**"Once a purpose is approved, it lasts forever."** Changes in features, apps, data, regulations, or subjects can invalidate a purpose and require re-review.

**"Service accounts do not relate to privacy."** Workloads can read human data; service identity purposes and scopes must be governed like any other access path.

## 21. Design and review checklist for purpose limitation

| Question | Recommended evidence |
|---|---|
| Is the purpose specific and legitimate? | Purpose catalog, owner, and operational description |
| Are processing basis and privacy obligations met? | Assessment results per applicable law/policy |
| Which data is needed for that purpose? | Attribute contract, authoritative sources |
| Who may receive it? | List of approved consumers/clients/tenants |
| Can lower-disclosure claims/derived attributes work? | Minimization evaluation |
| Is purpose verified at the point of access? | Backend policy, workflow context, audit decision |
| Do IdP/SSO release only valid claims? | Client-specific release policies and token tests |
| Does SCIM sync only valid fields? | Allowlist mappings and schema-change tests |
| Does JML update access and data flows? | Joiner/Mover/Leaver events, target reconciliation |
| Have secondary uses been assessed? | Compatibility reviews, approval decisions |
| Are retention and purpose-retirement workflows defined? | Retention schedules, deletion, legal holds, restore policies |
| Do vendors commit to purpose-bound processing? | Contracts, processing terms, deletion/export procedures |
| Are drift and misuse detected? | Alerts, log allowlists, access reviews |

## 22. Takeaways

**Purpose limitation** compels IAM systems to explain **why** each identity field is collected, used, shared, and retained. An identity may travel from HRIS through IdP, SSO, SCIM, and RBAC/ABAC to dozens of applications, yet each party may use data only for its defined and contextually authorized purpose.

In **Joiner**, identity proofing and account creation require distinct purposes, data types, and recipients. In **Mover**, old access-granting purposes may end, requiring updates to attributes, groups, caches, and entitlements. In **Leaver**, block access and reconcile every access path while retaining needed evidence under appropriate purposes and obligations. The same principles apply to **service accounts, auditing, and security monitoring**.

Sound design simultaneously governs a **purpose catalog**, **attribute contracts**, **data release policies**, **secondary-use approvals**, **retention**, and **enforcement verification**. The question to ask before every new feature is: *"What decision or action does this data support, who may receive it, on what basis, and what gets revoked or deleted when that purpose ends?"*

### References

- [GDPR, Article 5(1)(b) — Purpose limitation](https://gdpr-info.eu/art-5-gdpr/): reference for how one legal framework expresses purpose limitation; applicability depends on context.
- [GDPR, Article 6(4) — Further processing](https://gdpr-info.eu/art-6-gdpr/): assessment factors when considering certain further processing for another purpose under that framework.
- [IETF RFC 7643 — SCIM Core Schema](https://www.rfc-editor.org/rfc/rfc7643) and [RFC 7644 — SCIM Protocol](https://www.rfc-editor.org/rfc/rfc7644): data structures and account provisioning operations.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): federated authentication, claims, and subject identifiers.
- [NIST Digital Identity Guidelines](https://pages.nist.gov/800-63-4/): reference framework for proofing, authentication, and federation.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): operational logging while restricting sensitive data.
