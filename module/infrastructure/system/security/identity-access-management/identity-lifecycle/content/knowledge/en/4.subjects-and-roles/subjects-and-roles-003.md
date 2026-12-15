# Employee in IAM: Managing Employee Identity and Access Permissions

In Identity and Access Management (**IAM**), an **Employee** is a human subject with an employment relationship recognized by the organization. Employees are usually the largest identity group in an enterprise IAM system, and also the group that changes continuously: employees join, undergo probation, transfer departments, get appointed, take extended leave, depart, or get rehired. Each change can affect dozens of accounts and access permissions.

This lesson belongs to the **Subjects and Roles** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. The goal is to understand **Employee as an IAM subject type** and how to manage its lifecycle under **Joiner–Mover–Leaver (JML)**: verifying employees, creating identities and accounts, granting permissions, reviewing, modifying, and revoking permissions. The content connects the human resources system (**HRIS**), identity provider (**IdP**), single sign-on (**SSO**), account provisioning via **SCIM**, **RBAC/ABAC** authorization, service account management, and auditing to reduce residual access.

After this lesson, learners will be able to:

- Distinguish **Employee** from other subject types, as well as distinguish **subject type**, **job role**, and **authorization role**.
- Describe the relationship between an employee record in HRIS, a digital identity in IAM, an IdP account, and application accounts.
- Design key controls for employees at each stage: Joiner, Mover, and Leaver.
- Handle error-prone cases such as department transfers, extended leave, rehires, contract type changes, and privileged accounts.
- Evaluate residual access permissions, identity data quality, and audit evidence.

## 1. Who Is an Employee in the IAM Model?

**Employee** describes **a person's relationship with the organization**: that person is recorded by the organization as an employee for a defined period. In practice, the source confirming this relationship is usually the HRIS or an authorized HR process. Each organization may define full-time employees, seasonal workers, and probationary hires differently; the IAM system must use the agreed classification policy.

An important point is that **Employee is not a default access permission**. Being an employee does not automatically allow someone to read all internal documents or administer systems.

| Concept | Meaning | Example |
| --- | --- | --- |
| **Person** | A real-world individual. | Nguyen An. |
| **Employee** | Current employment relationship between a Person and the organization. | An is recorded in HRIS as an employee in the Accounting department. |
| **Digital identity** | Digital identifier record representing a Person or organizational relationship. | `subjectId=person-2041`, `workerType=employee`. |
| **Account** | Specific account in an IdP or application. | `idpAccountId=acc-771`, `erpAccountId=u-315`. |
| **Job role** | Job position/function. | Accountant, Accounting Team Lead. |
| **IAM role** | Set of permissions defined for access provisioning. | `role=finance-basic`, `role=invoice-approver`. |
| **Entitlement** | Specific permission on a group, function, or resource. | Read expense reports, approve invoices below a threshold. |

One Employee can have multiple accounts (a regular account, a separate administrative account, dedicated application accounts), multiple business roles, or multiple permissions. However, all must be **verifiably linked to the right subject** and have a valid justification.

### How Employee Differs from Contractor, Partner, and Service Account

| Subject Type | Relationship Basis | Example Lifecycle Controls |
| --- | --- | --- |
| **Employee** | Employment relationship confirmed by HRIS or an authoritative HR source. | Hire, job change, and termination events from HRIS. |
| **Contractor** | Contract or service order; has an accountable sponsoring unit/person. | Contract end date, sponsor reconfirmation, revocation upon expiration. |
| **Partner/Guest** | Partnership relationship or intentional access invitation. | Time limits, data scope, sponsor, and certification cycle. |
| **Service Account/Workload** | Non-human identity for an application, job, or machine. | Service owner, application lifecycle, keys/tokens, and machine permission policies. |

These subject types may share the same IdP or applications, yet require different verification, approval, and expiration processes. An employee can also be the **owner of a service account**; that **does not turn the service account into an Employee**.

## 2. The Employee Record as the Starting Point of Identity

### 2.1. Authoritative Source

For Employees, the **HRIS is typically the authoritative source** confirming that the person has an employment relationship, start date, end date, department, position, and direct manager. However, not all fields are necessarily owned by HRIS: an org chart may be managed by another system, while specific access needs may be approved by an application manager.

A commonly used attribute set in IAM:

| Attribute | Role in Lifecycle | Notes |
| --- | --- | --- |
| `personId` or `subjectId` | Link identity across systems. | Unique, stable, never reused for another person. |
| `employeeRecordId` | Trace back to the employment record at the source. | May change across hiring periods; maintain linking history. |
| `workerType` | Distinguish Employee from other relationship types. | Do not infer solely from email domain. |
| `employmentStatus` | Indicates pre-hire, active, suspended, terminated. | Requires explicit effective rules for each status. |
| `startDate`, `endDate` | Control when access is enabled and terminated. | Standardize time zones, effective timestamps, and off-hours cases. |
| `departmentId`, `jobCode`, `managerId` | Compute roles, approvers, and reviewers. | Avoid relying solely on free-text department names. |
| `location`, `costCenter` | Additional conditions for certain policies. | Use only if business-meaningful, verified, and permitted to process. |

Only synchronize attributes needed for identity management, authorization, and auditing; do not broadcast sensitive HR profiles to every application merely because they hold an Employee account.

### 2.2. Stable Identifiers and Account Linking

**Full name, email, and username** fields can collide, change, or be reassigned. They should not be the sole key used to assert that two accounts belong to the same person. Systems need a **stable subject ID** and must store mappings to the IDs issued by each application.

*Illustrative* identity record example:

~~~json
{
  "subjectId": "person-2041",
  "subjectType": "employee",
  "source": {
    "system": "HRIS",
    "employeeRecordId": "EMP-9031"
  },
  "employmentStatus": "ACTIVE",
  "departmentId": "FIN",
  "jobCode": "ACCOUNTANT",
  "managerId": "person-1012",
  "accounts": [
    {
      "system": "corporate-idp",
      "accountId": "acc-771"
    },
    {
      "system": "finance-erp",
      "accountId": "u-315"
    }
  ]
}
~~~

The IDs above are hypothetical data. If an application uses OpenID Connect (**OIDC**), identifying the subject from the IdP typically relies on the **`issuer` + `sub`** pair. Do not assume `sub` is identical across IdPs or use email as a substitute for a durable technical identifier. An employee may be rehired with a new employment record ID; policy must decide how to connect history while avoiding misassigning old accounts.

### 2.3. Verifying the Employee Before Granting Access

Verification (*identity proofing*) must align with the organization's risk level and hiring process:

1. Verify the existence and validity of the record from a trusted HR source.
2. Match the incoming hire against prior records and name collisions; route ambiguous cases to manual review.
3. Confirm start date, unit, manager, and mandatory prerequisites before activation.
4. Link the correct root identity to the IdP account; deliver activation details through a verified channel.
5. Enroll **MFA**, passkeys, or approved authentication methods; also protect the account recovery flow against impersonation risks.
6. Record the verification result, source, and approver/approving system to the extent required for audit.

**Strong authentication does not fix a misbound identity.** If An's account is issued to someone else, having that person sign in with MFA still does not make the access belong to the right person.

## 3. Employee in Enterprise IAM Architecture

~~~mermaid
flowchart LR
    HR["HRIS<br/>Employee records + JML events"] --> IGA["IGA / Lifecycle workflow<br/>Rules + approvals + controls"]
    IGA --> IDP["IdP / Directory<br/>Accounts + groups + MFA"]
    IDP -->|"SSO (OIDC/SAML)"| APP["Business applications"]
    IGA -->|"SCIM / API<br/>provision, update, lock"| APP
    IGA --> AUDIT["Audit / reconciliation"]
    IDP --> AUDIT
    APP --> AUDIT
    AUDIT -->|"Drift, alerts"| IGA
~~~

Components have distinct responsibilities:

- **HRIS** emits HR events and authoritative attributes. HRIS does not necessarily manage permissions directly inside each application.
- **IGA** (*Identity Governance and Administration*) or the lifecycle orchestration system determines required accounts and permissions, collects approvals, and tracks execution.
- **IdP/Directory** creates and authenticates Employee accounts and manages MFA, groups, and sign-in policies.
- **SSO** allows employees to use a centralized identity to sign in to integrated applications. SSO does not independently decide business permissions or disable every local account.
- **SCIM** standardizes user/group provisioning and updates in supported applications. Remaining applications may require custom APIs or controlled manual procedures.
- **Audit/reconciliation** connects HRIS events, authorization decisions, execution commands, and actual state inside applications.

The goal is to maintain consistency among **employees recognized by the organization**, **authenticatable identities**, and **permissions still required**.

## 4. Joiner: New Employee Onboarding

**Joiner** starts from a hiring event or decision to bring a worker into the organization. Not every new Employee should be granted access the moment the system learns of the hire: effective date, completed verification, and policy approval are the basis for activation.

### Reference Joiner Flow

1. **Receive record from HRIS:** includes record ID, worker type, start date, department, position, manager; verify the event source.
2. **Verify and deduplicate:** confirm valid employment relationship, search for prior identities, distinguish people with matching names, handle rehires.
3. **Create IAM identity:** generate or link `subjectId`, set `PENDING` state while awaiting start date.
4. **Compute initial permissions:** grant baseline permissions per approved rules; sensitive permissions require separate conditions/approvals.
5. **Provision accounts:** create accounts in the IdP and applications via SCIM/API; record target account IDs and results.
6. **Activate on schedule:** enable sign-in only when conditions are met; deliver activation details through a verified channel and set up MFA.
7. **Reconcile:** verify each application has the right account and right permissions, with no misbindings or unresolved provisioning errors.

For example, a new Employee in Customer Support may be granted email, calendar, general documents, and access to the support system. Permissions to bulk-export customer data or edit security policies usually require additional approval, even when the person is already a valid Employee.

### Joiner Risks to Prevent

| Situation | Common Mistake | Control |
| --- | --- | --- |
| Two employees with the same full name | Account attached to the wrong profile. | Match using stable ID and trusted source; hold ambiguous profiles for manual handling. |
| Employee has not reached start date | Account accesses resources prematurely. | Separate pre-creation from activation; enforce `effectiveAt`. |
| Provisioning based on inaccurate position | New Employee receives permissions from another department. | Validate source attributes, policy version, and reconciliation outcomes. |
| Employee has not enrolled authentication method | Vulnerable to account takeover via activation/recovery flows. | Deliver via verified channel, require MFA, control recovery. |

## 5. Mover: Employee Changes Position or Work Relationship

**Mover** covers more changes than "transferring departments": title change, promotion, location transfer, manager change, project rotation, secondment, duty change, or employment type change. These changes may **add**, **reduce**, or **retain** permissions.

Core principle: **worker identity generally remains stable, while attributes and permissions must reflect current work**.

### Department Transfer Example

Employee Binh transfers from **Sales** to **Finance**. Previously, Binh had permission to view customer lists and update quotes. The new role requires viewing the general ledger but no longer needs to edit quotes.

| Item | Before Transfer | After Valid Transfer |
| --- | --- | --- |
| Root identity `subjectId` | `person-317` | **Retained** if still the same person and under the same identity policy. |
| Department attribute | `SALES` | `FINANCE` as of effective date. |
| IAM role | `sales-basic` | Replaced with `finance-basic` after review. |
| Quote edit permission | Yes. | **Revoked**, unless an approved, time-bound exception exists. |
| Financial report view permission | No. | Granted per valid role and conditions. |
| Change log | Pre-transfer events. | Record approvals, before/after permissions, and results at each application. |

The Mover flow should:

1. Receive authenticated changes from the authoritative source, including effective timestamp.
2. Update Employee attributes in the identity governance system/IdP.
3. Compute **expected permission set** for the new position using RBAC/ABAC and approved exceptions.
4. Compare actual permissions against expected permissions: **revoke unneeded old permissions** and grant valid new ones.
5. Also inspect nested groups, local application permissions, secondary admin accounts, shared permissions, and direct grants that bypass the IdP.
6. Confirm actual state at each application; route errors to remediation and alerting workflows.

If only new permissions are added without revoking old ones, the Employee accumulates **residual access** (*privilege creep*). This can leave someone who changed jobs still able to access data from their previous department.

### Leave of Absence, Suspension, and Status Changes

Maternity leave, extended leave, temporary suspension, or unpaid leave **is not automatically synonymous with Leaver**. The employment relationship may still exist while sign-in access needs to change according to organizational policy and decisions.

- **Leave of absence**: identity and profile may be retained; access permissions are kept, restricted, or temporarily locked based on security and business requirements.
- **Suspension**: usually requires immediately locking or restricting designated access paths, accompanied by evidence of who made the decision and how.
- **Return to work**: restore permissions only after status is confirmed by the authoritative source; re-evaluate permissions and MFA rather than automatically restoring all old permissions.

Separating **employment status** from **account status** helps avoid confusing an employee on temporary leave with a terminated contract.

## 6. Leaver: Employee Departure and Access Termination

**Leaver** is a stage requiring strict control, because before leaving, an Employee may hold multiple accounts, groups, special privileges, and active login sessions. Revocation must be driven by the **effective termination time** and risk level, including abrupt terminations.

### Reference Leaver Flow

1. **Confirm source event:** HRIS or an authorized process supplies Employee ID, relationship end timestamp, and urgent lock cases.
2. **Block new sign-ins:** disable or lock the account in the IdP/Directory on time; update access policies if needed.
3. **Handle sessions and credentials:** revoke sessions, refresh tokens, API keys, certificates, authentication methods, and delegations where supported; evaluate issued tokens that remain unexpired.
4. **Sync target systems:** use SCIM/API to disable application accounts; handle local accounts, non-SSO tools, and secondary admin accounts.
5. **Revoke permissions:** remove groups, roles, exception grants, data repository access, shares, and related integrations.
6. **Transfer ownership:** hand over tasks, data, approval groups, and service accounts managed by the Employee to a new person/unit per policy.
7. **Reconcile and audit:** confirm outcomes in each application; alert on still-active accounts or failed revocation commands; retain evidence per policy.

**Key distinction:** locking an Employee in the IdP blocks many SSO flows, but does not automatically invalidate every application session, local account, or API token. The Leaver process is not technically complete until in-scope systems have been verified or managed under tracked exceptions.

### Special Cases

- **Abrupt or high-risk termination:** prioritize immediate lock per approved procedure and monitor ongoing operations.
- **Employees with privileged accounts:** also revoke separate admin accounts, infrastructure access, SSH keys, VPN, credentials, and security system privileges.
- **Employees who owned applications/services:** transfer ownership and ensure service accounts retain valid owners; rotate secrets if policy or circumstances require.
- **Shared accounts:** review how the departing employee used the account, revoke access mechanisms, or change credentials accordingly.
- **Work data:** preserve, transfer, and delete per law/policy; avoid deleting audit records before retention periods expire.

## 7. Rehire and Relationship Type Conversion: One Person Can Have Multiple Employment Periods

Someone who previously left may be rehired. There are also cases where a Contractor becomes an Employee or an Employee becomes a Contractor. If systems create a new account based solely on email or automatically reactivate the old account, it can cause **identity misbinding** or **restoration of unapproved permissions**.

A safe workflow separates three levels:

1. **Person**: the real individual who must be verified to confirm whether they match a prior profile.
2. **Employment engagement**: each employment period/relationship has its own ID, duration, and relationship type.
3. **Accounts & entitlements**: accounts and permissions are granted for the **current** relationship, safely reused or newly created per policy.

For example, Huong used to be an Employee in Marketing, left for a year, and returned in a Data Analyst role. The organization may link the new period to the same Person profile once verified with certainty; however, it **must not restore by default** Marketing permissions, old sessions, or old keys. Permissions must be recomputed from the new job data and the decision logged.

When changing relationship types, ensure one person does not inadvertently hold two independently active identities with cumulative permissions. Merging/unlinking must have evidence and preserve audit history.

## 8. How Are Employees Authorized? RBAC, ABAC, and Exceptions

### RBAC — Role-Based Access

**Role-Based Access Control (RBAC)** binds permissions to predefined roles. Employees receive roles matching their job duties.

Example:

~~~text
Employee An
  jobCode: ACCOUNTANT
  department: FINANCE
      |
      v
IAM role: finance-basic
      |
      +-- Read expense reports
      +-- Submit expense reconciliation
      +-- No production admin access
~~~

RBAC is convenient for common permissions, yet overly broad roles can over-provision and too many exception roles can become hard to maintain.

### ABAC — Attribute- and Context-Based Access

**Attribute-Based Access Control (ABAC)** uses attributes of the subject, resource, action, and environment. Example condition allowing an Employee to read an internal report:

~~~text
ALLOW if
  subject.workerType == "employee"
  AND subject.employmentStatus == "ACTIVE"
  AND subject.departmentId == resource.ownerDepartment
  AND action == "read"
  AND resource.classification <= subject.clearance
~~~

This is an **illustrative rule**, not a default policy or standard ABAC language. Real systems must clearly specify evaluation order, trusted attribute sources, default-deny behavior, and how missing or stale attributes are handled.

ABAC only makes accurate decisions if Employee attributes are **accurate and timely**. When an Employee transfers departments but the old `departmentId` is still used, a properly written policy can still allow unauthorized access.

### Provisioning and Review Principles

- **Least privilege:** grant the minimum scope required for the job; avoid granting every Employee access to all applications by default.
- **Separation of duties (SoD):** restrict a single person from holding conflicting permissions, such as creating a vendor and self-approving payments to that vendor.
- **Time-bound access:** special or project-based permissions should have an expiration time and automatic revocation mechanism.
- **Approval & recertification:** managers and application owners review permissions periodically or upon role-change events.
- **Privileged Access Management (PAM):** privileged accounts/sessions require enhanced controls, separated from the Employee's daily-use account when appropriate.

Access approvers need sufficient information about the role and access purpose; being a manager does not mean someone can self-approve all of their own permissions.

## 9. Employee State Model and Access Impact

Organizations may use different state names, but should define them clearly:

| Illustrative Lifecycle State | Meaning | Access Principle |
| --- | --- | --- |
| **PRE_HIRE / PENDING** | Record exists, start date not yet reached or verification incomplete. | Account may be pre-staged, but business permissions are not yet active. |
| **ACTIVE** | Employment relationship is valid and employee meets requirements. | Permissions per role, policy, and current approvals. |
| **ON_LEAVE** | Extended leave while relationship may remain active. | Retain, restrict, or temporarily lock per policy and situation. |
| **SUSPENDED** | Access temporarily suspended under a valid decision. | Lock or restrict designated access paths; track restoration. |
| **TERMINATED** | Relationship has ended. | Revoke permissions and credentials; reconcile target applications. |

Employee status in HRIS **does not necessarily correspond one-to-one** with account status in the IdP. For example, HRIS status may be `ACTIVE` while the account is temporarily locked due to a security incident. Therefore, separate **business status**, **identity status**, and the **technical status of each account**.

### Illustrative State Transition Diagram

~~~mermaid
stateDiagram-v2
    [*] --> PRE_HIRE: Hire recorded
    PRE_HIRE --> ACTIVE: Verified + start date reached
    ACTIVE --> ON_LEAVE: Extended leave begins
    ON_LEAVE --> ACTIVE: Confirmed return to work
    ACTIVE --> SUSPENDED: Suspension decision
    SUSPENDED --> ACTIVE: Restoration decision
    ACTIVE --> TERMINATED: Relationship ends
    ON_LEAVE --> TERMINATED: Relationship ends
    SUSPENDED --> TERMINATED: Relationship ends
    TERMINATED --> [*]
~~~

**Rehire** should be handled as a **new verified employment relationship**: depending on architecture it may link back to the same Person, but permissions must be granted based on the new context; do not treat a direct transition from `TERMINATED` back to `ACTIVE` as restoring all old permissions.

## 10. Technical Example: From HRIS Event to IAM Decision

Suppose HRIS emits an employee change event:

~~~json
{
  "eventId": "hr-evt-7215",
  "eventType": "EMPLOYEE_JOB_CHANGED",
  "personId": "person-2041",
  "employeeRecordId": "EMP-9031",
  "effectiveAt": "2026-11-25T00:00:00+07:00",
  "previous": {
    "departmentId": "SALES",
    "jobCode": "SALES_EXEC"
  },
  "current": {
    "departmentId": "FIN",
    "jobCode": "ACCOUNTANT"
  },
  "sourceSystem": "HRIS"
}
~~~

The data above is solely a design example. The processing flow can be expressed in pseudocode:

~~~text
onTrustedHrisEvent(event):
    validateSourceAndSchema(event)
    skipIfAlreadyProcessed(event.eventId)
    rejectIfStaleAgainstCurrentRecord(event)

    employee = resolveEmployeeByStableId(event.personId)
    if employee is ambiguous:
        createManualReviewCase(event)
        return

    verifyEmploymentStateAndEffectiveTime(employee, event)
    expectedAccess = calculatePolicyBasedEntitlements(employee)
    currentAccess = readAccountAndEntitlementInventory(employee)

    changes = diff(currentAccess, expectedAccess)
    enforceRequiredApprovals(changes)
    provisionAndRevoke(changes)
    verifyTargetSystems(changes)
    recordTraceableAuditResult(event, changes)
~~~

Implementation considerations:

- HRIS events may be delivered repeatedly or out of order. **Idempotency** and version/timestamp checks are required to avoid re-applying stale events.
- **`effectiveAt`** may be in the future; do not apply new permissions early if policy requires waiting for the effective date.
- Employee information in event payloads should be verified against the trusted source record when risk requires.
- `provisionAndRevoke` may partially succeed. Record results **per application**, retry safely, and reconcile state.
- The timestamp when the system sends a `disable` command does not by itself prove the application has revoked sessions or tokens.

## 11. Employee Auditing and Traceability

An Employee-related change should allow investigation from **HR event → authorization decision → change command → actual outcome**.

| Event | Evidence to Retain | Audit Value |
| --- | --- | --- |
| **Employee created/verified** | Source record, stable ID, timestamp, and verification result. | Proves the account belongs to the right person. |
| **Account activated** | Approver/approving source, effective date, IdP and application accounts. | Prevents premature activation or misprovisioning. |
| **Access granted** | Before/after permissions, role, policy, approver, and target application. | Explains why the Employee has access. |
| **Mover** | Old and new role/department, effective date, permissions granted and revoked. | Detects privilege accumulation. |
| **Leaver** | Termination event, lock timestamp, revocation results per application, sessions/tokens. | Proves actual access termination. |
| **Access review** | Reviewer, keep/revoke decision, deadline, and outcome. | Identifies permissions no longer needed. |
| **Exceptions** | Justification, accountable owner, approval, expiration, and re-evaluation. | Prevents exceptions from persisting indefinitely. |

With OIDC/SAML and SSO, IdP logs record an authentication or identity assertion issuance; to know **what the Employee did inside an application**, combine them with application logs. Do not log passwords, access tokens, refresh tokens, MFA codes, or other secrets in the audit store.

With SCIM/API, distinguish outcomes `REQUESTED`, `SENT`, `ACKNOWLEDGED`, `VERIFIED`, and `FAILED` so **command sent** is not confused with **verified state at the target**. Logs and evidence must be protected against unauthorized modification or deletion, while limiting personal data and retention periods per policy.

## 12. Employee Lifecycle Control Metrics

| Metric | Calculation / Observation | Problem Detected |
| --- | --- | --- |
| **Rate of Employees with valid linked identity** | Active Employees with verified `subjectId` and account mapping ÷ total Employees in scope. | Duplicate profiles, misbindings, or missing accounts. |
| **On-time Joiner readiness rate** | New hires with confirmed accounts/permissions on start date ÷ total tracked Joiners. | Provisioning delays or integration failures. |
| **Mover old-access revocation rate** | Mover events where invalid old permissions are verified revoked ÷ total Movers requiring revocation. | Privilege creep. |
| **Leaver latency** | Time from effective relationship end until accounts/permissions are verified revoked in target systems. | Residual access permissions. |
| **Orphaned Employee accounts** | Active accounts no longer linked to a valid Employee/relationship. | Forgotten accounts or unclosed secondary accounts. |
| **On-time Employee access review rate** | Permissions within review cycle with valid decision ÷ total permissions due for review. | Uncontrolled exception permissions. |
| **Failed or unconfirmed JML task rate** | Overdue tasks in error/unknown state ÷ total tasks in scope. | Synchronization drift with applications. |

Metrics should be segmented by system, permission type, and risk level. Do not treat `API 200 OK` or `provisioning completed` as full revocation without verifying permissions and accounts in the target system.

## 13. Integrated Scenario

**Context:** employee Ha works in the Operations department, with an SSO account, operations reporting access, and a secondary application admin account. Ha transfers to the QA department starting next month, then leaves the company two months later.

**Mover stage:**

1. HRIS emits a job transfer event with an effective date. IAM preserves the Person/Employee link and updates job attributes.
2. Policy re-evaluates permissions: grants QA application access, revokes unneeded operations permissions, and reviews secondary admin access.
3. The provisioning system sends commands to applications, then reads back actual permissions. Secondary admin access must not be overlooked simply because the SSO account changed groups.

**Leaver stage:**

1. HRIS emits an employment termination event; IdP locks the account on time.
2. The system disables application accounts and secondary admin accounts, and handles sessions/tokens per supported mechanisms.
3. If Ha is the owner of a service account for a reporting job, the system must transfer ownership or decommission the workload in a controlled manner.
4. Security reconciles final state and retains evidence. If the QA application does not accept SCIM commands, the request remains in an error state with an assignee until verified.

This scenario shows that managing Employees requires simultaneous attention to **right person**, **right permissions**, **right time**, **traceability**, and **actual access revocation**.

## 14. Employee Management Assessment Checklist

1. **Identification:** Does every Employee have an authoritative source, stable identifier, and verifiably linked accounts?
2. **Joiner:** Are start dates checked, new hires verified, activation secured, and least privilege enforced?
3. **Mover:** Do changes in department, role, manager, and extended leave update attributes properly and **revoke old permissions**?
4. **Leaver:** Are IdP, non-SSO apps, privileged accounts, sessions/tokens, and shared access checked before concluding revocation is complete?
5. **Authorization:** Do RBAC/ABAC rely on trusted, valid HR data and obtain approvals when needed?
6. **Special cases:** Are there clear procedures for rehires, Employee-to-Contractor transitions, unowned service accounts, and shared accounts?
7. **Auditing:** Can you trace from an HRIS event to the decision, SCIM/API command, and state in the target application?
8. **Reconciliation:** Are orphaned accounts, accumulated permissions, failed sync flows, and overdue exceptions detected?

**Key Takeaway:** **Employee is a subject type based on an employment relationship, not an access permission.** Managing Employees in IAM requires maintaining accurate links between the real person, HR record, digital identity, accounts, and permissions across every stage of **Joiner–Mover–Leaver**. Permissions must follow current job needs and be verified as revoked when relationships or roles change; this is the foundation for reducing residual access and maintaining auditability.
