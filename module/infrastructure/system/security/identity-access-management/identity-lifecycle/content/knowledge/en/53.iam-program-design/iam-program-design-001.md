# Defining the Identity Source in IAM Program Design

In an Identity and Access Management (IAM) program, the first question when creating, updating, or revoking an account is not "which application should grant permissions?", but **"which system is authorized to confirm that this identity exists, belongs to the organization, and has which attributes?"**. The system that answers that question is the *identity source* — the identity data source recognized by the organization for a specific scope.

Choosing the wrong source can allow former employees to continue signing in, contractors with expired contracts to retain permissions, or a single department change to create two identity profiles. For the **Joiner–Mover–Leaver (JML)** lifecycle, identifying the right source is a prerequisite for IdP, SSO, SCIM, RBAC/ABAC, auditing, and entitlement revocation workflows to operate consistently.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between an *identity source*, an identity registry, an Identity Provider (IdP), and target systems receiving accounts.
2. Designate authoritative sources by **identity type, attribute, and lifecycle event**, rather than defaulting to a single system owning all data.
3. Design a source governance matrix, identifier keys, conflict resolution rules, and synchronization contracts.
4. Identify the sources emitting JML signals to grant, change, and revoke access on time and in an auditable manner.
5. Recognize special cases: contractors, partners, service accounts, machine identities, and emergency lock states.

## 2. What Is an Identity Source?

An **identity source** is a system or process assigned the responsibility of providing trustworthy records or events so IAM can identify an identity entity and the attributes under that source's authority. In practice, the term *authoritative source* emphasizes that the system **has authority** over a defined set of information—for example, HRIS has authority over an employee's employment status.

There is no rule stating that all information about a person must belong to one source. HRIS may own the employee ID and termination date; a self-service profile portal may own the preferred display name; an access approval system may own the decision to grant a special privilege. IAM must know which source is accepted for each fact and why.

| Component | Question Answered | Example Responsibility |
|---|---|---|
| **Identity source / system of record** | "Who is this entity? What is their relationship with the organization and effective baseline facts?" | HRIS confirms the employee is currently employed; contractor management system confirms contract expiration date. |
| **Identity registry / IGA** | "How do we correlate records, apply lifecycle policies, and orchestrate approvals?" | Normalize sources, build identity profiles, track entitlements, and execute JML. |
| **Directory / IdP** | "Who can authenticate and receive a sign-in session?" | Entra ID, Okta, or a directory service controlling accounts and authentication sessions. |
| **SSO** | "How do users sign in to applications?" | SAML/OIDC for federated sign-in, transmitting authentication information or claims. |
| **SCIM / provisioning API** | "How are accounts and groups created/updated/disabled in target systems?" | Synchronize accounts from the IAM/IdP platform down to SaaS applications. |
| **Applications and PAM tools** | "Which specific permissions exist within resources?" | Administrative privileges, application groups, privileged access, or session-based access. |

For example, an IdP may show a user as **Active**, but that status does not prove the person is still an employee. If HRIS indicates the contract has been terminated, IAM must process entitlement revocation even if the directory has not yet synchronized. Conversely, if the security team has proactively locked an account, an HRIS **Active** event must not automatically lift the security lock.

> **Design Principle:** "Having a record in the IdP" is not equivalent to "being eligible for access"; "being eligible for access" is also not automatically equivalent to "being granted all permissions." Identity source, authentication eligibility, and authorization decisions are three related but distinct responsibilities.

## 3. Selecting Sources by Identity Group

Before designing synchronization, list every identity group that has access to systems, including both humans and machines. A company may need to use multiple sources simultaneously:

| Identity Group | Common Authoritative Source | Critical Lifecycle Facts | Risk if Chosen Incorrectly |
|---|---|---|---|
| **Employees** | HRIS / HR system | Employee ID, start date, employment status, department, manager, termination date | Creating accounts before the allowed time, failing to revoke on termination, retaining permissions after team transfer. |
| **Contractors / temps** | Vendor Management System, contract records with sponsor | Contract ID, vendor company, sponsor, expiration date, contract status | No clear end date; accounts remain active after the contract has expired. |
| **B2B partners** | Partner portal / CRM combined with sponsor registration and approval | Partner organization, point of contact, collaboration scope, relationship termination date | Business relationship expires while partner accounts retain permissions. |
| **B2C customers** | CIAM / user registration and corresponding verification system | Customer ID, account status, email/phone verification, lock/deletion requests | Misidentifying account ownership, relying on unverified data, mishandling deletion requests. |
| **Service accounts** | Service catalog / CMDB, workload management platform, and technical owner | Service ID, environment, workload, owner, expiration date or review milestone | Ownerless accounts, residual credentials, unreviewed high privileges. |
| **Machine / workload identities** | Cloud IAM, orchestration, workload inventory, or runtime identity issuance mechanism | Workload ID, environment, trust boundary, deployment and decommissioning lifecycle | Reusing static credentials, identities persisting after the workload is deleted. |

The sources above are **reference patterns**, not mandatory configurations. For instance, a small company might not yet have a VMS; in that case, a contract management process with an accountable person, identifier, and approval controls can still serve as a temporary authoritative source. What matters is explicitly recording **who is responsible for data accuracy and who is allowed to change it**.

### When One Person Appears in Multiple Sources

An individual can simultaneously be a former employee, a contractor, or hold a personal customer account. You should not merge all records merely because they share an email, full name, or phone number. These values can change, collide, or be reused.

Three layers should be separated:

- **Source record key:** the pair `(sourceSystem, sourceRecordId)`, such as `(HRIS, EMP-1042)`; must be unique within the source scope.
- **Internal Identity ID:** a stable key for the IAM profile, independent of email or username.
- **Link to a human person:** created only after sufficient correlation evidence and a mismatch-resolution process; one person can still own multiple identities corresponding to multiple relationships.

If a source reuses employee IDs or changes its primary key, a verified key-change procedure is required. Never treat email as the primary key of the access lifecycle.

## 4. Establishing a Data Authority Matrix

"HRIS is the source for employees" is still too generic. An IAM program might receive display names from an HR portal, work groups from HRIS, additional access requests from an approval system, and emergency lock status from the security team. Therefore, create an **attribute-level authority matrix**.

Example for an employee identity:

| Attribute or Decision | Source Authorized to Modify | How IAM Uses the Information |
|---|---|---|
| `employeeId`, employment relationship, start/end dates | HRIS | Identify the record and determine lifecycle eligibility. |
| `departmentId`, `managerId`, work location | HRIS or designated organizational system | Recalculate ABAC attributes, baseline roles, and approvers. |
| Preferred display name | Verified employee profile portal | Display and synchronize to appropriate systems; do not use as correlation key. |
| Account locked due to security incident | SOC / IdP per security procedure | Block access until the lock is lifted by an authorized subject. |
| Baseline permissions for a job role | Approved IAM policy set | Determine entitlements via RBAC/ABAC; do not directly copy department names into arbitrary permissions. |
| Special permissions, administrative privileges | Application manager / PAM and approval workflow | Grant conditionally, with expiration, owner, and approval history. |
| `lastLoginAt`, MFA status | IdP | Observe authentication behavior and evaluate security posture; do not replace HR facts. |

The matrix should also record: **business owner, technical owner, data type, sensitivity, override rules, effective time, target latency, and handling when data is missing**. Each critical attribute needs a primary authority and clear exception rules.

### Conflict Resolution Rules

Suppose the IdP receives `department=Finance` while HRIS has already changed to `Engineering`. If HRIS is the authoritative source for department, IAM must update the canonical profile according to HRIS and orchestrate data correction in target systems, while logging the conflict. Do not apply a "last write wins" rule between two systems with different authorities.

Common practices:

1. **Specify precedence order per attribute**, rather than using a single global priority order for all facts.
2. **Accept updates only from a valid source**, with an identifiable source key and appropriate version/timestamp.
3. **Distinguish baseline facts from security decisions:** HRIS `ACTIVE` is a necessary condition for an employee to access systems, but it does not override `securityHold=true`.
4. **Emergency overrides must have an expiration**, reason, approver, history, and a reconciliation process back to the source.
5. **Missing data does not mean deleted data:** losing connection to a source must not automatically be interpreted as all employees having terminated.

## 5. Connecting Sources to Joiner–Mover–Leaver

A useful source for IAM must provide **business-meaningful events**, not just a current list of accounts.

### Joiner — Starting a Relationship

HRIS creates an employee record with a valid status, identifier, and start date. IAM validates required fields, computes the access activation time, creates the internal identity, and only then orchestrates the IdP account and baseline permissions. The HR record creation date can be **earlier than the date access is permitted**; these two timestamps should not be conflated.

For example: the record is entered on 01/06, but the start date is 15/06. The workflow may prepare the account before 15/06 per policy, but sign-in status and system permissions only take effect at the approved time.

### Mover — Changing Relationship or Role

When the authoritative source changes `departmentId`, `managerId`, location, contract type, or work group, IAM must recalculate RBAC/ABAC conditions. Mover is not just "adding new permissions": old permissions that are no longer valid must be revoked, and special privileges may require re-approval.

For example: an employee transfers from Accounting to Engineering. Employment status remains `ACTIVE`, but financial data access groups may need to be removed. Evaluate the permission diff before and after the change, process high-risk permissions in the appropriate control order, and then reconcile actual permissions in target applications.

### Leaver — Ending or Losing Eligibility

When HRIS confirms termination, or the contract management system confirms a contractor's contract has expired, IAM issues requests to revoke sign-in, active sessions/tokens, and application entitlements per policy. Disabling access must be **separated from deleting the profile**, because the profile may need to be retained for auditing, legal, or rehire handling.

Leaver messages must distinguish:

- **Planned termination:** clear effective time, allowing preparation of revocation actions.
- **Immediate termination:** high-priority event requiring an expedited processing channel and completion evidence.
- **Long-term leave or temporary suspension:** may require a separate access state; do not automatically equate with termination.
- **Change in relationship type:** an employee becoming a contractor may require ending one relationship profile and initiating another with appropriate permissions.

Even when an IdP prevents successful sign-in, old session tokens, API keys, local accounts, or direct application permissions may still exist. Therefore, **locking sign-in does not prove all access has been revoked**. Entitlements and sessions/credentials must be reconciled across target systems.

### Source Status Differs from Access Status

A minimalist model can compute employee access eligibility as follows:

~~~text
eligibleForAccess =
    employmentStatus == ACTIVE
    AND effectiveStart <= now
    AND (effectiveEnd is null OR now < effectiveEnd)
    AND securityHold == false
    AND mandatoryChecksPassed == true
~~~

This is a **policy illustration**, not a formula to copy verbatim for every organization. An account may also require MFA, approvals, risk evaluation, time limits, and resource-specific policies. Source conditions are only one part of the access decision.

## 6. Reference Architecture for the Identity Source Flow

~~~mermaid
flowchart LR
    H["HRIS<br/>Employees"] --> N["Ingestion, validation,<br/>and normalization"]
    V["VMS / partner portal<br/>Contractors, partners"] --> N
    C["CIAM / registration<br/>Customers"] --> N
    W["Service catalog / Cloud<br/>Workloads, service accounts"] --> N
    N --> R["Identity registry<br/>Source keys + attribute provenance"]
    R --> L["Lifecycle / IGA<br/>JML, policies, approvals"]
    L --> I["IdP / Directory<br/>Sign-in, MFA"]
    I --> S["SSO<br/>OIDC / SAML"]
    L --> P["Provisioning<br/>SCIM / API"]
    P --> A["Applications / resources"]
    L --> D["Audit & reconciliation"]
    I --> D
    A --> D
~~~

This flow shows that data sources **do not have to create accounts directly in every application**. Sources emit facts; the normalization layer records provenance and authority; the lifecycle orchestrator evaluates policies; the IdP authenticates; SCIM/APIs provision and revoke accounts at targets; and auditing verifies results. A real-world product may combine several components into one platform, yet logical responsibilities still need to be described separately.

SSO reduces the number of sign-ins; SCIM synchronizes accounts. Neither **autonomously decides** whether a person has left or a contractor's contract has expired. That decision must originate from authoritative lifecycle facts and IAM policies.

## 7. Designing the Source Data Contract

To connect an identity source, the IAM team needs to agree on a data contract with the source system owner. At a minimum, the contract includes:

- **Source identity:** system name, business/technical owner, allowed identity types to emit, and organizational scope.
- **Keys and correlation:** stable source record ID, non-reuse rule, mapping to internal identity ID, and procedure for fixing duplicates/mis-correlations.
- **Attributes:** schema, data types, required fields, authoritative source per field, and validation requirements.
- **Events and timing:** Joiner/Mover/Leaver, version or sequence, occurrence time, effective time, timezone, and delete/lock events.
- **Operations:** source authentication mechanism, event emission frequency, delivery and processing SLAs, retries, error handling channel, and full reconciliation.
- **Audit and privacy:** correlation ID, change logs, data minimization for personal data, access restrictions, and retention policy.

Example configuration contract for discussion between HRIS and IAM:

~~~yaml
# Illustrative example, not a mandatory schema for a specific product
identityType: EMPLOYEE
source:
  system: HRIS
  ownerTeam: PeopleOperations
  recordKey: employeeId
  eventKey: eventId
  versionField: version
  effectiveAtField: effectiveAt
attributes:
  employeeId: HRIS
  employmentStatus: HRIS
  departmentId: HRIS
  managerId: HRIS
  preferredDisplayName: EmployeeProfile
controls:
  requireAuthenticatedSender: true
  rejectMissingRecordKey: true
  reconcileEvery: PT24H
  targetLeaverProcessing: PT15M
~~~

The values `PT24H` and `PT15M` here only illustrate how to express intervals/SLAs; actual deadlines must come from risk assessment and system capabilities. In particular, emergency terminations may require a faster priority flow than periodic synchronization.

### Normalized Identity Profile

A normalized event might look like:

~~~json
{
  "identityId": "idn-7f1e",
  "identityType": "EMPLOYEE",
  "sourceRef": {
    "system": "HRIS",
    "recordId": "EMP-1042",
    "version": 17
  },
  "lifecycle": {
    "employmentStatus": "ACTIVE",
    "effectiveAt": "2026-06-15T00:00:00+07:00",
    "effectiveEnd": null
  },
  "attributes": {
    "departmentId": "ENG",
    "managerId": "EMP-1001"
  },
  "audit": {
    "correlationId": "evt-8b3d"
  }
}
~~~

Here `identityId` is the internal identifier, while `sourceRef` preserves traceability to the original record. The data uses department/manager codes to avoid depending on display name strings that can change. Target systems may map to their own usernames, emails, or group names; those values do not replace the canonical identity key.

## 8. Reliable Synchronization and Quality Controls

Even a correct identity source can introduce risk if events arrive late, are duplicated, or are lost. Therefore, data ingestion must be designed as a recoverable process.

**Versioned event processing and idempotency:**

~~~text
receive(event):
    verifySenderAndSchema(event)
    identity = lookupBySourceKey(event.sourceSystem, event.sourceRecordId)
    if event.id already processed:
        return ACK
    if event.version is stale relative to accepted source version:
        recordStaleEvent(event)
        return ACK
    validateAuthoritativeFields(event)
    updateOnlyFieldsOwnedBySource(identity, event)
    calculateLifecycleAndEntitlementChanges(identity)
    persistStateAndOutboxAtomically()
    deliverProvisioningActionsWithRetry()
    recordAuditAndCompletionStatus()
~~~

This is pseudocode illustrating the required controls. If the source does not provide a monotonically increasing version, an alternative mechanism such as snapshot sequences or guaranteed event ordering must be agreed upon. You cannot rely solely on the receiver's clock to decide which event is effective in business terms; a change may be scheduled for the future.

**Event-driven synchronization** enables fast response when employees leave or change roles; **periodic reconciliation** detects missed records/events and drift between IAM, the IdP, and applications. The two mechanisms complement each other:

| Scenario | Required Handling |
|---|---|
| A Joiner event is sent twice | Do not create two identities; identify via source key and event ID. |
| An older Mover event arrives after a newer event | Do not overwrite the newer state if version/sequence is stale. |
| HRIS connection is interrupted | Log delay and alert; restrict new permission grants while unverified; do not mass-disable merely due to feed loss. |
| SCIM target system returns an error | Retry with controls, monitor queue and exception ticket; consider revocation incomplete until confirmed at target. |
| Application has an account unlinked to any source | Classify as orphan account, verify owner, and handle per policy; do not auto-merge based on matching email. |
| Emergency termination while regular feed is slow | Allow an authenticated, authorized, and audited emergency command channel; reconcile later with the source of record. |

For sensitive data, the synchronization pipeline should use authenticated connections, restrict access scope, and avoid logging unnecessary PII/credentials. Audit records must answer: who or which system issued the change, which attributes changed, when it took effect, which systems executed it, and which steps remain incomplete.

## 9. Three Design Scenarios Requiring Clear Decisions

### Scenario A — HRIS Says "Active", IdP Has Security Lock

The employee still has a valid contract, but the SOC locked sign-in due to suspected account compromise. An HRIS department update event arrives afterward.

**Decision:** HRIS updates only the facts owned by HRIS. IAM can recalculate permission groups by department, but must not clear `securityHold` or automatically re-enable sign-in. Only the security workflow is permitted to lift the lock. This is why *source of employment status* must be separated from *source of security restriction*.

### Scenario B — Contractor Contract Expires, SaaS Account Remains

VMS records the contract ending at 18:00 on 30/09, but a SaaS application still lists the contractor as active the next day.

**Decision:** the contract end time and status from VMS trigger Leaver; the IAM layer issues disable and entitlement revocation requests to the SaaS app, verifies the outcome, and routes errors to a remediation queue. The active state in SaaS is **drift requiring reconciliation**, not grounds to extend the contract.

### Scenario C — Ownerless Service Account

A service account used for a data sync job remains active after the responsible engineer leaves the company. HRIS only shows that the person has terminated, not whether the workload still needs the account.

**Decision:** the service catalog or workload management system must own service account metadata, purpose, owner, environment, and review date. When the owner leaves, IAM creates an **owner review/transfer** event; depending on risk, it may quarantine or revoke privileges, rather than assuming the machine account is no longer needed. Credentials tied to the departed person must be rotated or replaced per policy.

## 10. How to Determine Identity Sources for an IAM Program

This can be rolled out in six steps, with concrete outputs at each step:

1. **Build an identity inventory:** inventory applications, directories, local accounts, privileged accounts, external users, and workloads. Output is a catalog of identity types, systems currently holding records, and corresponding owners.
2. **Find business sources of truth:** interview HR, contractor management, partner management, product teams, and service owners. Check who is authorized to confirm a relationship starting/ending, not just who stores a copy of the data.
3. **Finalize the authority matrix:** build the identity type × attribute × source × owner × rule table. Resolve conflicts between HRIS, IdP, and applications before automating.
4. **Define identifier keys and event contracts:** stable IDs, mapping/correlation, versions, effective dates, source authentication, SLAs, required fields, and invalid data handling.
5. **Pilot one measurable JML flow:** use an employee group and an auditable target application to rehearse Joiner, department transfer, termination, and emergency lock. Measure the difference between "request sent" and "target revoked."
6. **Expand and continuously reconcile:** add contractors, partners, and service accounts; operate alerts, drift reports, owner reviews, and orphan account remediation workflows.

### Source Decision Records to Maintain

For each identity source, the design team should maintain a record containing at least: source name and scope, business/technical owners, identity types, record key, authoritative attributes, JML events, allowable latency, conflict rules, error handling path, reconciliation plan, approval rationale, and next review date. This serves as the baseline document for the IAM team and application owners when discrepancies arise.

### Post-Launch Verification Metrics

| Metric | What to Observe |
|---|---|
| **Authoritative coverage** | Percentage of identities with a valid source, source key, and owner. |
| **Orphan identity count** | Accounts in IdP/applications that cannot be linked to a recognized identity or source. |
| **Leaver deprovision latency** | Time from effective termination milestone until required entitlements are revoked at targets; track percentiles and SLA breaches. |
| **Attribute conflict / stale event rate** | Frequency of data conflicts, unauthorized updates, or stale events. |
| **Reconciliation drift** | Number of discrepancies between desired state per IAM and actual state in IdP/applications. |
| **Ownerless service account count** | Non-human accounts lacking an owner, purpose, or review schedule. |

These metrics evaluate the **quality of source decisions** through operational outcomes. A high provisioning success rate is insufficient if Leaver cases or privilege revocations still linger in applications.

## 11. Common Pitfalls

- **Choosing the IdP as the source for all employees because "the IdP has all usernames."** Directories typically hold copies of HR data and may lag behind when employment relationships change.
- **Using email as the primary identifier.** Emails can change, collide, or be reassigned; use a stable source key and internal identity ID.
- **Designating one source for all attributes.** HR status, security holds, and authorization decisions have different owners.
- **Syncing only additions without handling Mover/Leaver.** Systems accumulate stale permissions even though accounts still sign in validly.
- **Believing SCIM success completes all revocations.** Local permissions, tokens, sessions, and secondary accounts require separate revocation/reconciliation paths.
- **Forgetting machine identities and service accounts.** These identities have their own lifecycle and must have owners and expiration/rotation policies.
- **Failing to record execution status and drift.** You cannot prove revocation with only event-dispatch logs lacking target confirmation.

## 12. Applied Exercise

Suppose an enterprise has: HRIS for employees, a contract management portal for contractors, an IdP supporting SSO, a SaaS application supporting SCIM, and a service account running nightly integrations.

Build an **authority matrix** with five attributes: `employmentStatus`, `contractEndAt`, `departmentId`, `securityHold`, and `serviceOwnerId`. Then answer:

1. Which system is authorized to modify each attribute? Who is responsible for confirming when data is incorrect?
2. Which events trigger Joiner, Mover, and Leaver for employees and contractors? Where is the effective timestamp defined?
3. When HRIS returns `ACTIVE` but the IdP has `securityHold=true`, how should the final access eligibility be handled?
4. After the SaaS app receives an account disable request, what evidence do you need before concluding the Leaver process is complete?
5. When the owner of the service account leaves, which source indicates whether the service is still active and who is authorized to approve ownership transfer?

**Completion criteria:** every identity type has a clear source and owner; every sensitive attribute has defined authority; every JML event has keys, effective timestamps, and conflict rules; access status is distinguished from relationship status; every grant/revoke action has a target verification path.

Only when these decisions are clear does the organization have the foundation to design SCIM/API provisioning, RBAC/ABAC policies, privilege controls, and JML auditing without residual access arising from an ambiguous identity source.
