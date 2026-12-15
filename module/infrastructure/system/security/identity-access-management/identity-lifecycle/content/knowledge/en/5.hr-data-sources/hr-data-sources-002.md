# Employee record: personnel records as a data source for the IAM identity lifecycle

## 1. What is an employee record and why does IAM need it?

An **employee record** is a structured record about a worker or working relationship maintained by a Human Resource Information System (**HRIS**). Depending on the organization, this record may describe the person, employment contract/relationship, position, organizational unit, manager, start date, work transfers, and termination status.

In **Identity and Access Management (IAM)**, HR information is a critical input for deciding **when to create a digital identity, who is eligible for an account, which permissions are needed, and when they must be revoked**. For instance, if HR confirms an employee leaves at a specified time, IAM must terminate permissions derived from that employment relationship, even if the username still exists in an application.

An employee record is **not synonymous** with:

- **Person:** a real human being, who may have multiple contract periods or working relationships.
- **Identity:** a digital identity record managed by IAM/IdP, with identifiers, status, and links needed for authentication/authorization.
- **Account:** a technical account in an IdP, operating system, SaaS service, database, or application.
- **Entitlement:** a specific permission to access a resource or perform an action; it does not appear automatically merely because an HR record exists.

For example: an employee has one person record in the HRIS, two hires across different periods, and multiple accounts in the IdP, Git, and ERP systems. IAM must distinguish **who the person is**, **which working relationship is currently active**, and **which accounts/permissions are tied to that relationship**.

The goal of this lesson is to understand how to use employee records as a reliable signal source in the **Joiner–Mover–Leaver (JML)** cycle, combining identity verification, account provisioning, RBAC/ABAC, IdP, SSO, SCIM, auditing, and residual access detection.

## 2. Distinguishing person records, employment records, and accounts

HRIS platforms across organizations do not share a single unified data model. Some store everything in one "employee" record; others separate person, employment relationship, contract, and work assignment.

| Component | Primary question | Characteristics |
| --- | --- | --- |
| **Person record** | Who is this individual? | Personal identifying data, may persist across multiple employment stints |
| **Employment / worker record** | What working relationship does this person have with the organization? | Worker type, start/end dates, status, hiring unit |
| **Assignment / position record** | What does this person currently do, where, and who manages them? | Position, department, project, manager, change history |
| **IAM identity** | Which digital identity represents the verified subject? | Central identifier, IAM status, governance rules |
| **Application account** | Which systems does the subject use? | Local username and ID in the application, provisioning status |
| **Access assignment** | Why is the subject permitted to access which resources? | Role, group, entitlement, policy, approval, and expiration |

Relationships between entities can be visualized as follows:

~~~mermaid
flowchart TD
    P["Person<br/>Human individual"] -->|"has one or more"| E["Employment / Worker record<br/>Working relationship"]
    E -->|"has over time"| A["Assignment<br/>Work assignment"]
    P -->|"verified, linked"| I["IAM identity<br/>Digital identity"]
    E -->|"provides status / conditions"| I
    A -->|"provides attributes / policy"| G["Group / Role<br/>Groups and roles"]
    I -->|"provisioned to"| C["Application account<br/>Application account"]
    G -->|"mapped to"| R["Entitlement<br/>Access right"]
    R -->|"applied on"| T["Resource<br/>Resource"]
~~~

This diagram is a conceptual model. In practice, provisioning decisions must pass through appropriate policies and checks; an arrow connecting data does not mean the system automatically allows access.

**Key takeaway:** an employee record is **the authoritative source of truth for personnel attributes that the organization delegates to HR to manage**. It is not by default the sole source of truth for every permission, project, service account, or operational assignment.

## 3. Data fields to understand in an employee record

There is no mandatory field set applicable to every HRIS. The table below describes fields **commonly useful for IAM integration**, not a requirement to copy the entire personnel file:

| Data group | Example fields | Usefulness to IAM | Notes |
| --- | --- | --- | --- |
| **Identifiers** | `personId`, `workerId`, `employmentId` | Accurately link person, working relationship, and digital identity | Must understand uniqueness scope and reuse behavior of each ID |
| **Worker type** | `workerType`, `employmentType` | Distinguish employees, contractors, interns per policy | Do not infer permissions from a label alone |
| **Status** | `employmentStatus` | Trigger Joiner, Mover, Leaver, or reviews | HRIS values must be mapped to specific IAM statuses |
| **Effective dates** | `startDate`, `endDate`, `effectiveFrom` | Schedule activation/revocation at the right time | Use consistent time zones and time conventions |
| **Organization** | `legalEntity`, `departmentId`, `costCenter` | Route governance, assign appropriate organizational scope | Department updates may alter permissions |
| **Job role** | `jobCode`, `positionId`, `jobTitle` | Basis for evaluating baseline roles and access reviews | Prefer standard codes; free-text titles are often unstable |
| **Management** | `managerWorkerId` | Determine approval routing, accountability, and exception handling | Must verify the manager is still active |
| **Location** | `workLocation`, `region` | ABAC conditions, scope-based data restrictions | Not synonymous with physical location or access rights |
| **Assignment** | `assignmentId`, `projectId`, `assignmentEnd` | Compute resource scope and access expiration | Authoritative source may be a project system |
| **Contact** | `workEmail`, `displayName` | Communication, account naming hints, UI display | Email and name can change; avoid using as sole linking key |
| **Operational data** | `recordVersion`, `updatedAt`, `sourceSystem` | Reconciliation, stale-record handling, change traceability | Record edit time differs from business effective time |

Data such as compensation, national ID numbers, home family addresses, or medical records **generally do not need to be copied into the IdP to make access decisions**. Forward only fields serving defined IAM purposes, with appropriate personal data protection controls.

### Identifier keys: the most important part of integration

A design should clearly answer:

1. Does `personId` identify a **human individual** or a **single hire**?
2. Is `workerId` preserved when someone leaves and is rehired?
3. Can there be multiple concurrent `employmentId`s or contracts for the same person?
4. Is ID uniqueness global across the organization or only per subsidiary/tenant?
5. During corporate mergers or HRIS migrations, how are old IDs mapped to new IDs?

Do not automatically merge accounts based on **matching full names or emails**. Incorrect linking can cause one person to inherit another's permissions. If rehires are possible, mechanisms are needed to reconcile the real person, old/new contract records, and account re-issuance policies.

## 4. Which employee records are considered trustworthy?

An **authoritative source** is a system or process designated by the organization as having authority to create and update a type of data. The HRIS usually has authority over official personnel status; a project system may have authority over project membership; resource owners and access provisioning systems have authority over approved entitlements.

| Event / information | Designated authoritative source (example) | IAM usage |
| --- | --- | --- |
| Employee signs contract, start date | HRIS | Create Joiner workflow; schedule activation |
| Employment termination | HRIS / authorized HR process | Initiate revocation and verify related accounts |
| Department / title / manager change | HRIS | Evaluate Mover, recompute permissions per policy |
| Assigned to special project | Designated project management system | Grant or revoke project-based permissions |
| Approved to read sensitive data | Resource owner / approval workflow | Record specific entitlement, limit scope and duration |
| Account actually present in app | Target application / IdP | Reconcile provisioning state and effective access |

If two sources disagree, do not arbitrarily pick the "newest" record. Resolution rules must be defined **per data field**, authority, and effective timestamp. For example, a SaaS account in `active` status does not refute HR information confirming an employee left; it may be evidence that an orphaned account still needs revocation.

**Data trustworthiness** also depends on how the employee record was created. Verified data, draft hiring plans, unapproved requests, and official updates must be distinguished. A planned hire record for next month should not immediately create access to production systems.

## 5. Employee record lifecycle and IAM status

HR statuses do not necessarily match technical identity statuses. For example, `pre-hire` may allow reserving an account without allowing sign-in; `on leave` does not always mean deleting every permission. Organizations need a **policy mapping table** rather than assuming every status code has the same meaning.

| Business situation (illustrative) | Meaning | Applicable IAM action |
| --- | --- | --- |
| **Planned / pre-hire** | Planned record exists, start date not yet reached | Reconcile identity, prepare account in unused state |
| **Active** | Employment relationship is in effect | Activate subject to verification conditions and approved roles |
| **Leave / suspended** | Long-term leave or suspension | Adjust access per policy, sensitivity level, and leave type |
| **Transfer / assignment change** | Change of role, department, or project | Compute old/new access diff, revoke access lacking basis |
| **Terminated / ended** | Employment relationship ended | Disable/revoke access paths arising from that relationship |
| **Rehire** | Former worker returns under a new relationship | Verify, link to right person, re-evaluate access from scratch |

The labels above are **examples**, not a universal standard vocabulary across HRIS platforms. For someone with **multiple active employment relationships**, ending one contract may require revoking only the permissions tied to that contract; whether to lock the shared identity depends on policy and remaining active relationships. Do not mechanically turn every `termination` event into complete deletion of identity information if audit retention obligations or other valid work remain.

### Effective date differs from record entry date

Suppose HR enters an event on 10/11 announcing an employee transfers departments starting 18/11:

- **Recorded/updated time:** 10/11 — the system learns of the change.
- **Effective time:** 18/11 — from this point onward, the new access policy applies.
- **Processed time:** when IAM actually receives, computes, and synchronizes the event.

If timestamps are mishandled, old access may be cut off too early or remain after the employee switches roles. Time zone conventions must be agreed upon, defining when a calendar date corresponds to a technical timestamp, and handling **backdated** changes. For urgent terminations, workflows may require immediate revocation via an approved channel instead of waiting for a periodic batch.

## 6. Data flow from HRIS to access systems

A common integration flow consists of **HRIS → synchronization/normalization layer → IAM governance → IdP → target applications**. Each system holds different responsibilities:

~~~mermaid
flowchart TD
    H["HRIS<br/>Employee record, effective events"] --> X["Connector / Integration<br/>Filter fields, validate, normalize"]
    X --> I["IAM governance<br/>Identity linking, policy evaluation"]
    I --> P["IdP<br/>Status, attributes, groups"]
    P -->|"SCIM / API if supported"| A["Target application<br/>Account, group, role"]
    P -->|"SSO / claims"| S["Login authentication"]
    I --> C["Resource owner / Approval workflow"]
    C --> I
    A --> V["Reconcile actual access<br/>and account state"]
    V --> I
    I --> L["Logs / audit"]
~~~

- **HRIS** provides authoritative personnel data and confirmed changes.
- **Connector/integration** authenticates the source, validates schemas, filters unnecessary PII, normalizes field codes, handles duplicate records, and forwards events.
- **IAM governance** links the right person/worker/identity/account; determines permissions per policy and requires approvals.
- **IdP** manages login identities, authentication, status, groups, and attributes required by applications.
- **SSO (Single Sign-On)** provides unified sign-in; it does not independently decide permissions across all internal application resources.
- **SCIM (System for Cross-domain Identity Management)** supports provisioning/updating/disabling accounts and groups in supported applications; entitlement scope depends on each system's capabilities.
- **Target applications** are where **actual effective permissions** must be checked, including local roles, ACLs, inherited permissions, and still-valid tokens.

Do not treat an "HR event sent" notification as proof that the user has gained or lost access. Results must be verified at the final enforcement points.

## 7. Employee records across the three Joiner–Mover–Leaver stages

### 7.1. Joiner: creating the identity for the right person at the right time

For example, HRIS creates an employee record for An with a stable `workerId`, a `startDate` next week, engineering department, and a verified manager. Typical workflow:

1. Check that the record is in a trustworthy enough status to begin onboarding; verify identity and policies applicable to An's worker type.
2. Locate any existing person/identity using **reliable IDs and linking processes**, avoiding duplicate creation or wrong account attachment.
3. Create the identity, IdP account, and required accounts per policy; accounts may be pre-created but activation delayed until the right milestone.
4. Derive baseline groups and roles from department, job code, and worker type; sensitive or project-specific access requires additional justification/approval.
5. Set review periods and appropriate expiration dates, confirm successful account provisioning, and record audit trails.

Having `departmentId = engineering` only proves membership in a unit; it **does not mean** the employee should be granted admin rights over all engineering infrastructure.

### 7.2. Mover: changing assignments and removing residual access

If the employee record changes `departmentId`, `jobCode`, `managerWorkerId`, or assignment, IAM must compare **current access state** with **required access state at the effective time**:

| Step | Task |
| --- | --- |
| Detection | Receive authenticated update event, identify changed fields affecting authorization |
| Evaluation | Determine which groups, roles, and entitlements to keep, add, or revoke |
| Approval | Require resource owners to confirm additional access or handover exceptions when needed |
| Execution | Revoke old permissions lacking basis; grant new permissions in appropriate business order |
| Verification | Reconcile IdP, applications, and actual access; address direct grants or nested groups |

Only adding new permissions without subtracting old ones causes **privilege accumulation**. For handover periods, temporary permissions must have a clear scope, approver, and **expiration time**.

### 7.3. Leaver: revoking access derived from the working relationship

When HR confirms employment termination, the Leaver workflow must:

1. Accurately identify the identity and **all accounts** linked to that working relationship.
2. Execute disabling/revocation at the right time, prioritizing emergency measures if risk or policy requires.
3. Revoke groups, roles, direct permissions, API permissions, sessions, and tokens per target system capabilities.
4. Check unsynchronized application accounts, local accounts, and permissions derived from nested groups.
5. Transfer ownership of resources, automated processes, and service accounts managed by the departing person.
6. Reconcile effective permissions; retain events and outcomes in audit records for the appropriate retention period.

**Service accounts/workload identities** require separate lifecycle management. The employee record may show the current accountable person has left, but a service account serving production should not be automatically deleted if its function remains valid. IAM must transfer ownership, review entitlements/credentials, and provide safe handover options.

## 8. Sample employee record data and change event

The JSON examples below are for educational purposes only and do not represent a specific HRIS API standard. All values are illustrative; real fields must be based on the data contract between HRIS and IAM.

~~~json
{
  "schemaVersion": "1",
  "sourceSystem": "example-hris",
  "personId": "person-482",
  "workerId": "worker-910",
  "employmentId": "employment-2026-18",
  "workerType": "employee",
  "employmentStatus": "active",
  "startDate": "2026-05-04",
  "endDate": null,
  "departmentId": "sales",
  "jobCode": "SALES_ANALYST",
  "managerWorkerId": "worker-117",
  "effectiveFrom": "2026-11-18T00:00:00+07:00",
  "recordVersion": 17,
  "updatedAt": "2026-11-10T08:30:00+07:00"
}
~~~

Example of a confirmed HR department transfer event, also illustrative:

~~~json
{
  "eventId": "hr-event-8231",
  "eventType": "employment.assignment_changed",
  "workerId": "worker-910",
  "employmentId": "employment-2026-18",
  "before": {
    "departmentId": "sales",
    "jobCode": "SALES_ANALYST"
  },
  "after": {
    "departmentId": "finance",
    "jobCode": "FINANCE_ANALYST"
  },
  "effectiveAt": "2026-11-18T00:00:00+07:00",
  "publishedAt": "2026-11-10T08:31:00+07:00",
  "sourceVersion": 18
}
~~~

Do not rely solely on `eventType` to grant or revoke. IAM must evaluate the **current effective snapshot**, version sequence, and policies. A late-arriving event may already have been superseded by a subsequent decision.

### Controlling duplicate, late, and out-of-order events

Event-driven connections can redeliver messages, time out, or deliver events out of order. The integration needs:

- **Idempotency:** reprocessing the same event does not create duplicate accounts/permissions or cause improper revocations.
- **Versioning:** use version numbers, sequences, or authoritative current-state checks so old data does not overwrite new data.
- **Correlation:** map `workerId` / `employmentId` to the right identity and target accounts.
- **Reconciliation:** periodically reconcile HRIS snapshots with IAM/IdP/application states to catch lost events.
- **Exception handling:** log missing managers, duplicate IDs, conflicting records, failed transactions, and assign owners to resolve them.
- **Auditability:** record event IDs, source, version, policy decision, update result, and execution timestamp; avoid logging unnecessary sensitive PII.

## 9. From HR fields to RBAC and ABAC

**RBAC (Role-Based Access Control)** uses roles defined by job function. The employee record can provide `jobCode` or `departmentId` to identify a baseline role, but each role must be governed with an owner and specifically approved permissions.

**ABAC (Attribute-Based Access Control)** evaluates attributes of the subject, resource, and context at request time. The employee record often supplies subject attributes such as employment status or business region; resource systems may supply classification or project attributes.

**Pseudocode** policy example:

~~~text
ALLOW identity READ sales_report IF:
    employment_status(identity) = ACTIVE
    AND verified_employment(identity) = true
    AND job_role(identity) permits READ_SALES_REPORT
    AND assignment_region(identity) = sales_report.region
    AND policy_permission(identity, sales_report).not_expired
    AND no higher-priority DENY rule exists
ELSE DENY
~~~

Here status and job code may come from the employee record, while `assignment_region` may come from another authoritative system. Having the "Sales Analyst" role is not sufficient to read **all sales reports**; the policy must also specify the **exact resource, action, and conditions**.

Two principles:

1. **HR attribute changes do not directly grant special privileges:** mapping rules and required approvals must exist.
2. **Enforce at target systems:** merely hiding a UI dashboard or modifying an SSO claim does not replace backend/API and underlying data controls.

## 10. IdP, SSO, SCIM sync: same data, different responsibilities

The employee record is typically normalized and then **only necessary fields** are provided to the IdP. Subsequently:

| Mechanism | What does the employee record contribute? | What not to confuse |
| --- | --- | --- |
| **IdP** | Subject status, linking identifier, groups/attributes for control | The IdP does not inherently hold all resource data and application ACLs |
| **SSO** | Identity attributes permitted in claims at sign-in | Successful authentication does not mean permission to access all data |
| **SCIM** | Identity changes, account status, group membership when supported by apps | SCIM does not automatically handle all entitlements/ACLs, API keys, or active sessions |
| **IAM governance** | Work basis, JML changes to evaluate access and require approvals | Target access must be reconciled against executed access |

For example, HRIS changes `departmentId` to `finance`. The IdP may update groups, and SCIM may move the group in an application, yet the account still holds **direct share permissions** to a Sales folder. Reviewing and revoking residual access must examine **effective permissions**, not just group sync results.

For service accounts, the accountable person from the employee record may be the owner, while workload identity, credentials, API permissions, and deployment state come from appropriate operational sources. These sources must connect to resolve owner departures without disrupting systems.

## 11. Data quality and handling difficult scenarios

### 11.1. Missing or conflicting data

Suppose HRIS has `employmentStatus = active` but is missing `workerId`, or two people share an identifier meant to be unique. The integration must block or quarantine risky records for procedural handling rather than mistakenly attaching them to an existing identity. For secondary fields that do not affect access, ingestion with warnings may be permitted per policy.

### 11.2. Rehires

Rehire does not automatically mean "re-enable all old access." The person must be re-verified, along with the new working relationship and currently required permissions. If reusing the old account is allowed by organizational policy, entitlements, authentication methods, old sessions/credentials, and leftover application links must still be reviewed.

### 11.3. Multiple employment relationships or organizations

A person may simultaneously be an employee of company A and a contractor for unit B. Ending contract B may require revoking only access tied to B; legitimate permissions for relationship A must not be accidentally locked. Rules for managing shared identities, tenants, separate accounts, and legal entity scopes must be defined upfront.

### 11.4. Contractors and non-HRIS sources

Not every identity has an employee record in the HRIS. Contractors, partners, collaborators, or machine identities may be managed by vendor management, project management, or service catalog systems. **Sources of truth per identity type**, sponsors, and mandatory expiration dates must be defined where appropriate. Do not fabricate fake employee records to fill source gaps just to make provisioning workflows run.

### 11.5. Timing errors and retroactive updates

A late-entered Leaver event must be processed under the revocation policy matching its risk level, recording the **actual latency**; technical timestamps must not be backdated as if the account had been locked earlier. For retroactively entered changes, determine what permissions existed during the gap and whether access during that window requires investigation.

## 12. Security, privacy, and auditing of employee records

Employee records may contain sensitive personal data; therefore, the HRIS → IAM pipeline requires **data minimization**. IAM typically needs only stable identifiers, employment status, role, unit, effective dates, and attributes proven necessary for access decisions.

Core practices:

- **Limit fields and purpose:** do not push entire HR files to the IdP, SSO tokens, message buses, or logs.
- **Least privilege for connectors:** integrations may read only required fields and update only approved target systems.
- **Protect in transit and at rest:** authenticate sources, apply appropriate encryption, manage credentials/secrets, control data access, and maintain key rotation procedures.
- **Separation of duties:** HR manages personnel files; IAM manages mappings and access governance; resource owners approve access to sensitive resources.
- **Evidence-based auditing:** record source, event, timestamp, record version, decision, approver where required, and execution status.
- **Appropriate retention:** retain history needed for audits, investigations, or legal obligations per organizational policy and applicable law; do not keep PII copies indefinitely for operational convenience.
- **Log access control:** HR sync logs can reveal termination statuses, departments, or personal details; restrict who can view them.

An illustrative audit record:

~~~text
source_event: hr-event-8231
subject_reference: iam-identity-482
decision: REVOKE_ROLE
role: sales-region-a-reader
reason: assignment_changed
effective_at: 2026-11-18T00:00:00+07:00
executed_at: 2026-11-18T00:00:08+07:00
target_system: reporting-app
result: CONFIRMED
~~~

The example uses reference identifiers and change types rather than placing unrelated personal data into logs.

## 13. Operational checks and tracking metrics

To prove employee records truly control the IAM lifecycle, track **both input data and output access**:

| Check | Evaluation question |
| --- | --- |
| **Data completeness** | Are identifier, status, effective time, and source fields complete and valid? |
| **Linking uniqueness** | Are any accounts or identities mislinked, duplicated, or ownerless? |
| **Ingestion/processing latency** | When did HR make the change, when did IAM receive it, and when did actual access change? |
| **HR–IAM discrepancy** | Are there terminated identities still active due to processing errors? |
| **IAM–application discrepancy** | Do target access and actual entitlements in applications match? |
| **Post-Mover residue** | Do accounts retain old project/department permissions without valid exceptions? |
| **Service account permissions** | Has a workload owner left, or is no operations team accountable? |
| **Error recovery capability** | Are there retries, snapshot reconciliation, and manual handling for failed records? |

Useful metrics include: percentage of employee records mapped to accurate identities; count of orphan accounts; count of overdue Leaver events lacking confirmed revocation; time until old access disappears after Mover; sync failure rate; count of residual permissions lacking HR or resource owner basis. Acceptable thresholds must be defined by the organization based on risk, sensitivity, and automation level.

## 14. Practical scenario: from HR record to access revocation

**Context:** Binh is currently a sales analyst working in the Sales department with access to Northern region customer data. HR announces Binh transfers to Finance on 18/11.

**Confirmed data:**

| Field | Before 18/11 | From 18/11 |
| --- | --- | --- |
| `employmentStatus` | `active` | `active` |
| `departmentId` | `sales` | `finance` |
| `jobCode` | `SALES_ANALYST` | `FINANCE_ANALYST` |
| `managerWorkerId` | Sales Manager | Finance Manager |
| `effectiveFrom` | Old assignment version | 18/11, per defined time zone |

**Required workflow:**

1. Receive the approved record from HRIS and confirm `workerId` links to Binh's exact identity.
2. Determine policies for the new role; retrieve existing permissions from IAM and target systems.
3. Revoke groups, ACLs, and Northern region data access that are no longer needed; address permissions sitting outside the IdP.
4. Grant Finance access within the scope approved by the resource owner; do not infer that Binh may view every financial data table.
5. If a Sales handover period is needed, record an exception approval and specific expiration time.
6. Reconcile login, groups, entitlements, and actual API access; check tokens/sessions if the access change must take effect immediately.
7. Record HR decision time, effective time, target confirmation time, and any errors or exceptions.

**Exercise:** Suppose IAM removed Binh from the `sales-analysts` group, yet Binh can still open old customer files. Identify at least three possible causes and how to verify them.

**Solution hints:** Direct sharing permissions inside the application; inherited permissions via another group; unsynchronized application role; still-valid token/session; caching errors or provisioning failure. You must read **effective permissions at the target application** and provisioning trails rather than relying solely on the employee record or IdP group list.

## 15. Summary

**Employee records** are a crucial HR data source for IAM to understand **who holds a valid working relationship, in what role, and at what time**. Their greatest value lies in stable identifiers, authoritative sources, employment status, assignments, and confirmed effective timestamps. Connecting employee records with **Joiner–Mover–Leaver** enables provisioning accounts to the right person, re-evaluating access upon role changes, and revoking permissions when working relationships end.

Effective implementation requires coordinating **HRIS, IAM governance, IdP, SSO, SCIM, RBAC/ABAC, and resource systems**, while handling linked accounts, duplicate/late events, exceptions, service accounts, privacy, and auditing. Success must be proven through **actual access at target systems** and the ability to detect and eliminate residual access, not merely by an `active` or `terminated` status in HR files.
