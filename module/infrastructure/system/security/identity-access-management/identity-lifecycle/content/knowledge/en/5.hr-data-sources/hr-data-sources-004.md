# Department – department data in the IAM identity lifecycle

## Learning objectives

After this lesson, learners can:

1. Explain what **Department (department / organizational unit)** data is in HR sources and why IAM needs to use it.
2. Distinguish a **stable department code**, display name, parent level in the org chart, cost center, team, legal entity, and location.
3. Design mappings for Department data from an **HRIS / authoritative organizational source** into identities, IdP, applications, and access policies.
4. Describe the impact of Department across each **Joiner–Mover–Leaver (JML)** stage, especially when employees transfer units.
5. Apply Department in **RBAC/ABAC** in a controlled manner, avoiding inferring permissions solely from a department name.
6. Identify data issues such as renames, mergers, concurrent multiple departments, late events, and drift between HR and the IdP.
7. Design reconciliation, auditing, and revocation of residual access after Department changes.

## 1. What is Department and where does it sit in IAM?

In HR data source governance, **Department** is an attribute or reference entity representing the organizational unit to which a person is assigned in the organizational structure. Examples include Technology Division, Finance Department, Internal Accounting Unit, or Operations Team.

For **Identity and Access Management (IAM)**, Department is a **source of context for identity and access policies**. It helps determine accountable units, approval chains, typical permission groups, and authorized scopes for handling information. However, Department **is not an identity**, **is not a credential**, and **does not grant access by itself** if access policies have not authorized it.

For example:

- HRIS records employee Minh belonging to Department code `D-240`, display name "Finance."
- The identity system links Minh's `personId` with `departmentId = D-240`.
- IAM policy determines Minh *may be eligible* to request the `expense-reviewer` role in the expense application.
- Actual access appears only after satisfying additional conditions: active personnel status, appropriate job duties, approval, and Segregation of Duties checks.

A value `department = Finance` appearing in a token or IdP does not prove the user is authorized to approve every invoice.

### 1.1. Which organizational concepts differ from Department?

| Attribute | Primary meaning | Example | Risk if used instead of Department |
|---|---|---|---|
| **Department** | Directly accountable organizational unit or unit to which worker is assigned | `D-240`: Finance | Must know rules for determining primary when multiple assignments exist |
| **Business unit / Division** | Business block or broader organizational tier | Enterprise Services Division | May aggregate multiple departments with different permissions |
| **Team / Squad** | Execution group, often project-based | Collections Squad | Often changes rapidly; does not always align with HR org chart |
| **Cost center** | Cost accounting code | `CC-7105` | One cost center can span multiple units |
| **Legal entity** | Employing company / legal entity | Company A Vietnam | Insufficient to determine department and duties |
| **Location** | Site, workplace, or geographic unit | Ho Chi Minh City | People at the same location have different permissions |
| **Job title / Job code** | Job title / work role | Accounting Specialist | Same job title can exist in different departments |
| **Manager / Reporting line** | HR management relationship | `managerPersonId` | Does not necessarily correspond to department or access rights |

These terms may relate to one another, but **should not be collapsed into a single data field**. An organization may use "Department" for administrative or functional units depending on business operations; IAM must consume the definition recognized by the source system.

### 1.2. Department as reference data and as a personnel relationship

Two data types must be distinguished:

**Department master record (department catalog):**

- A Department has its own code, name, and active status.
- It may have a `parentDepartmentId`, upper unit, effective period, owner, and change history.
- It may be maintained by the HRIS or an organizational structure management system.

**Person–department assignment relationship:**

- A `personId` is assigned to a `departmentId`.
- The relationship has `effectiveFrom`, possibly `effectiveTo`, primary/secondary assignment type, and confirmation source.
- That person can transfer to another department while their **identityId remains unchanged**.

Separating these two data types ensures accurate handling when a department is merely **renamed** without any employee actually changing units.

## 2. Who is the authoritative data source?

In an enterprise, the **HRIS (Human Resource Information System)** is typically the authoritative source for which department an employee is assigned to. However, the department catalog may be managed by another org-structure system such as an HR organization master or ERP. Canonical source ownership must be defined **per attribute**.

Example responsibility allocation:

| Data | Common authoritative source | Consuming systems |
|---|---|---|
| `personId`, contract status, effective dates | HRIS or contractor management system | IAM/IGA, IdP |
| Department ID, name, and org structure | HR organization master / HRIS | IAM, reporting applications |
| Person–department assignment | HRIS / approved assignment management source | IAM, IGA, IdP |
| Internal Identity ID | Identity registry / IAM | Connected systems |
| Application Account ID | Target application itself or IdP | IAM correlation |
| Approved roles/entitlements | IGA/IAM, resource owners, policy owners | IdP and target applications |
| Actual grant/revoke state | IdP and target applications | Reconciliation, auditing |

A Department attribute in the IdP is usually a **synchronized copy** from the HR source. If a user self-edits Department in an application profile, that action must not become authoritative HR evidence for granting sensitive access.

**Key question:** When HR and the IdP disagree, which system decides? Typical design gives HRIS/organization master authority over structure and assignments, while IAM orchestrates synchronization and tracks drift; enterprise policy may designate separate sources for contractors or partner personnel.

## 3. Representing Department stably

### 3.1. Do not use display names as keys

Department names change easily:

- "Accounting" changes to "Finance Operations."
- "Southern Sales" changes to "Sales South."
- Two subsidiaries both have "IT," yet they are two independent departments.
- Merged companies have identical names across different legal entities.

If name strings are used as authorization keys, renames can cause unintended loss of access or erroneous grants. Prefer a **stable department ID**, managed by an authoritative system and not arbitrarily reused.

Example:

| Field | Illustrative value | Purpose |
|---|---|---|
| `departmentId` | `D-240` | Stable reference key within the defined organizational scope |
| `departmentName` | `Finance` | Display name for users |
| `departmentCode` | `FIN-HCM` | Business code if provided by source |
| `parentDepartmentId` | `D-200` | Parent organizational unit |
| `legalEntityId` | `LE-VN-01` | Distinguish units across legal entities |
| `active` | `true` | Whether Department is still active |
| `validFrom` / `validTo` | Effective dates | Trace structural changes |

**Note:** Department codes can also change when HR systems are replaced or during major reorganizations. IAM needs controlled mapping/migration mechanisms rather than assuming external codes are immutable forever.

### 3.2. Person, identity, and department keys must stay distinct

A typical linking model:

```mermaid
flowchart LR
    HR["HRIS: personId"]
    ASS["Assignment: personId + departmentId + effective time"]
    DEP["Department master: departmentId"]
    IDM["IAM: identityId"]
    IDP["IdP account: accountId"]
    APP["App account + entitlement"]

    HR --> ASS
    DEP --> ASS
    HR -->|"Reconcile by source key"| IDM
    ASS -->|"Effective attributes"| IDM
    IDM --> IDP
    IDM --> APP
```

Do not use `departmentId` as an identity ID: many people share one department. Do not use email as a key to link with Department: email can change or be reused.

### 3.3. Sample data schema

This JSON structure **illustrates the internal normalization layer**, not a standard schema of SCIM or a specific HRIS:

```json
{
  "department": {
    "departmentId": "D-240",
    "departmentCode": "FIN-HCM",
    "departmentName": "Finance",
    "parentDepartmentId": "D-200",
    "legalEntityId": "LE-VN-01",
    "active": true
  },
  "assignment": {
    "sourceSystem": "HRIS",
    "personId": "P-1042",
    "identityId": "IDN-9F72",
    "departmentId": "D-240",
    "assignmentType": "PRIMARY",
    "effectiveFrom": "2026-01-01",
    "effectiveTo": null,
    "sourceVersion": 17
  }
}
```

In systems with multiple assignments, a person may have an **array of assignments**, with one primary assignment for HR purposes and others for secondary duties. Do not grant all permissions from all assignments unless policy explicitly defines the conditions.

## 4. Department in the Joiner–Mover–Leaver model

The same Department may be used in all three identity lifecycle stages, with different purposes and risks.

| Stage | Department-related input | Identity/IAM processing | Access outcome to verify |
|---|---|---|---|
| **Joiner** | Which department the newcomer belongs to, effective date | Verify HR assignment, create/link identity, compute initial access | Account and least-privilege access per approved role |
| **Mover** | `departmentId` changes, role changes, or parent unit changes | Update authoritative attribute, recompute desired access | Old access revoked; new access granted only when eligible |
| **Leaver** | Person leaves organization or working rights end | Determine leaver status from HR source, **never infer from Department alone** | Disable account, tokens, sessions, entitlements, and related access paths |

An employee with an empty `departmentId` does not automatically mean they have left. It could be incomplete data, a record awaiting assignment, or a sync error. Leaver decisions must rely on **authoritative status and end milestones**, not solely on the Department attribute.

### 4.1. Joiner: department data must be ready before computing access

For example, a new employee starts on 01/08 in the Finance Department:

1. HR confirms the employee record and valid `departmentId`.
2. IAM creates or links the identity with a durable HR key.
3. Workflow determines baseline permissions and approved task-related permissions; Department is only **one condition**.
4. System provisions the IdP account, application accounts, and entitlements via connector/SCIM/API.
5. IAM reads back actual state at the target to confirm valid permissions were applied.
6. Sensitive permissions may require separate approval from managers, system owners, or control teams.

Do not automatically assign `Finance-Admin` to every newcomer in the Finance Department just because the unit name matches.

### 4.2. Mover: Department is a critical access-change signal

When `departmentId` changes from `D-110` (Sales) to `D-240` (Finance), IAM must evaluate **permissions to keep, permissions to remove, and permissions eligible to add**. General sequence:

```mermaid
flowchart TD
    E["HR: new assignment takes effect"]
    V{"Verify personId, departmentId,<br/>effective time, event order"}
    I["Update identity and assignment history"]
    D["Compute target access from role, department,<br/>approval, SoD, and exceptions"]
    R["Identify invalid old permissions"]
    G["Request/grant permitted new permissions"]
    X["Execute revocation, update groups/roles/accounts"]
    C["Readback + reconcile at target systems"]
    A["Audit, drift alerts, error handling"]
    Q["Quarantine / data verification"]
    E --> V
    V -->|"Valid"| I
    V -->|"Ambiguous"| Q
    I --> D
    D --> R
    R --> X
    D --> G
    G --> X
    X --> C
    C --> A
```

Actual execution order depends on business policy, effective time, and risk level. For sensitive permissions, cutting old permissions before activating new ones may be prioritized to avoid conflicts or **privilege accumulation**. Temporary access retention requests must have an explicit approver and expiration.

### 4.3. Leaver: do not use Department as the sole signal

Leavers can be missed if workflows only watch `departmentId`. HR may retain the departed person's department for historical reporting. Systems should combine termination events, effective dates, and access relationships:

- Lock or disable sign-in per policy.
- Revoke permissions in each application even if HR's Department field did not change.
- Check local accounts, privileged accounts, application groups, and non-IdP credentials.
- Check live tokens/sessions, personal access tokens, and shared permissions held by the person.
- Record evidence of execution and reconciliation, not just that an event was sent.

Department remains useful for identifying the manager or point of contact to take over resources when an employee departs, but it **does not replace account termination conditions**.

## 5. Normalizing and synchronizing Department from HRIS

The normalization flow may involve multiple sources:

```mermaid
sequenceDiagram
    participant H as HRIS / Organization Master
    participant N as HR Connector / Normalizer
    participant I as IAM / Identity Registry
    participant P as Policy / IGA
    participant D as IdP / Directory
    participant A as Target applications
    participant U as Audit / Reconciliation

    H->>N: Department master + assignment / effective event
    N->>N: Validate source, code, relation, time, version
    N->>I: Upsert assignment by personId / identityId
    I->>P: Verified attributes + changes
    P->>P: Compute target access, approval / SoD
    P->>D: Update attributes and groups if needed
    P->>A: Provision / deprovision permissions and accounts
    D-->>U: Actual state
    A-->>U: Actual state
    U->>I: Discrepancies, evidence, and alerts
```

### 5.1. Control steps during ingestion

1. **Source validation:** is the connection trustworthy, and can the event be traced to the HRIS/organization master?
2. **Identity validation:** does `personId` exist; is `departmentId` in the authorized catalog and within the right legal entity scope where applicable?
3. **Effective validation:** process `effectiveFrom` and `effectiveTo` per HR time zone/conventions; do not assume event receipt date is effective date.
4. **Version validation:** ignore stale records if a newer event already exists; handle duplicate event deliveries.
5. **Normalization:** map source department codes to internal/canonical IDs while preserving raw source IDs for reconciliation.
6. **Controlled output:** emit only necessary attributes to IdP/apps, determining access per approved policy.
7. **Readback:** read actual state from IdP/apps and log latency, errors, or exceptions.

### 5.2. Sample HR event

The following payload is a **business example**, not a standard HR protocol:

```json
{
  "eventId": "hr-evt-9812",
  "eventType": "EMPLOYEE_DEPARTMENT_CHANGED",
  "sourceSystem": "HRIS",
  "personId": "P-1042",
  "previousDepartmentId": "D-110",
  "newDepartmentId": "D-240",
  "effectiveAt": "2026-06-01T00:00:00+07:00",
  "sourceVersion": 18,
  "recordedAt": "2026-05-27T10:30:00+07:00"
}
```

The event is recorded **before** its effective date; IAM must understand the difference between `recordedAt` and `effectiveAt`. Some organizations allow preparing accounts/access ahead of the transfer date but activate them only at the authorized time. Policy must clearly define when old permissions expire, when new ones start, and how transfers occurring outside working hours are handled.

### 5.3. Idempotency and event ordering

Suppose the system receives:

- Event version 17: transfer to Sales Department.
- Event version 18: transfer to Finance Department.
- Subsequently, event 17 is redelivered due to a retry.

Without checking `sourceVersion` or effective time, the old event could overwrite newer data and re-grant Sales access. Systems should establish **idempotent upsert** rules, detect out-of-order events, log them, and route ambiguous cases to manual reconciliation.

Relying solely on event receipt clocks can also fail when sources have different latencies. A consistent ordering and trust rule is needed per the HR data contract.

## 6. How does Department flow through IdP, SSO, and SCIM?

Department is typically synced from HR to the IdP/directory as a user attribute. From there it may be passed to applications via **provisioning** or token/claim data. These two paths carry different meanings.

| Mechanism | How does Department appear? | Limitations to remember |
|---|---|---|
| **Directory / IdP profile** | User profile attribute synced from HR | Can become stale; must know source and update time |
| **SSO (SAML/OIDC)** | Attribute/claim in assertion or ID token if configured | Claims can be cached in sessions/tokens; does not automatically change target entitlements |
| **SCIM provisioning** | User or extension attribute field; updated via connector | Syncing an attribute does not mean roles/groups at the target changed |
| **Dynamic groups** | Rules compute membership from department attribute | Flawed rules or delayed mapping cause wrong membership |
| **App-local roles/ACL** | Application uses Department as condition or mapping | Must identify which permissions are app-managed and how to revoke them |

### 6.1. Department in the SCIM Enterprise User extension

**SCIM 2.0** defines the `User` resource in its core schema; the `department` field typically resides in the **Enterprise User extension** with URN:

`urn:ietf:params:scim:schemas:extension:enterprise:2.0:User`

Example sending user info to a system supporting the extension:

```http
POST /scim/v2/Users
Content-Type: application/scim+json

{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User",
    "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User"
  ],
  "externalId": "IDN-9F72",
  "userName": "minh@example.org",
  "active": true,
  "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User": {
    "department": "Finance"
  }
}
```

Points to note:

- `department` in this extension is a **string representing the department**, not containing a stable ID and assignment history by default like the internal model above.
- Synchronizing a separate `departmentId` may require a **custom schema, connector mapping, or dedicated API**, depending on target product capabilities.
- Applications may not support the Enterprise extension; do not assume every SCIM server accepts the payload.
- `externalId` here illustrates the client-managed mapping key for the user, **not the department ID**.
- When Department changes, update the attribute and simultaneously handle **Group membership/entitlements** if that is how the system authorizes access.

For SCIM, updating an attribute at the target only succeeds from an IAM standpoint when **readback reflects the desired value**. If the new department appears while the old role persists, the Mover workflow is incomplete.

### 6.2. Department in SSO claims

For example, an application token may carry a custom `department` or `department_id` claim. However, some deployments only send the department name; the IdP might not have received new info yet, and issued tokens remain valid for some duration.

For high-risk permissions, consider:

- Is the token signed by a trusted issuer with a valid audience?
- Does the department claim come from a verified HR source or allow user self-editing?
- Could the token/session be stale relative to a recent revocation decision?
- Does the application check authorization on every request or cache static permissions from initial login?
- Are revocation mechanisms, session invalidation, real-time policy evaluation, or short-lived tokens needed?

Do not put sensitive Department attributes into every token if applications have no need for them; **data minimization** reduces exposure of internal org structures.

## 7. Using Department in RBAC and ABAC

Department should only be **one governed input to policy**. Actual permissions must consider multiple factors: identity status, job function, approved roles, resource scope, SoD, effective time, and access context.

### 7.1. RBAC: Department participates in role assignment

**Role-Based Access Control (RBAC)** can use Department to determine baseline roles:

| Verified condition | Illustrative target role | Actual permissions |
|---|---|---|
| Active employee, `departmentId = D-240`, finance function | `finance-staff` | Basic access to finance business portal |
| `departmentId = D-240` with specific approval | `expense-reviewer` | View/process assigned vouchers |
| `departmentId = D-110`, sales function | `crm-sales-user` | CRM per region and responsibility |
| Department unknown or in transition | Do not auto-grant sensitive roles | Require data verification and approver |

These are **illustrative rules**, not standard roles of any specific system. Being in Finance does not automatically grant permission to adjust ledgers or transfer funds.

### 7.2. ABAC: Department scopes allowed actions

**Attribute-Based Access Control (ABAC)** uses principal, resource, action, and context attributes. For instance, an employee may only read reports belonging to their department if they also hold the right role.

```text
ALLOW(user, action, report) WHEN
    user.identityStatus == ACTIVE
    AND user.departmentAssignment.isVerified
    AND user.departmentAssignment.isEffectiveNow
    AND user.hasRole("department-report-reader")
    AND action == "report.read"
    AND report.ownerDepartmentId == user.departmentId
    AND NOT user.hasAccessRestriction(report)
```

This is illustrative pseudocode, not the syntax of a specific policy engine. `isVerified` must be computed by IAM from **authoritative source evidence**, not taken directly from self-asserted user data.

In this model, the Department ID of the **resource** must also be accurately established. If a document is assigned the wrong `ownerDepartmentId`, even a correctly written policy can yield wrong results.

### 7.3. Department does not replace Segregation of Duties

Someone in Finance might request both vendor creation and payment approval. **Segregation of Duties (SoD)** rules may prohibit one person from holding both permissions in the same scope even if their Department matches.

Access decisions should evaluate:

1. Organizational condition: effective Department.
2. Role condition: job function or approved duties.
3. Scope condition: legal entity, region, resource owner.
4. Security condition: SoD, MFA/authentication strength, risk status.
5. Time condition: start/end dates, temporary access, and exception expiration.

### 7.4. Do not inherit all permissions from parent departments by default

The organizational structure can be a tree:

```text
Enterprise Services Division (D-200)
├── Finance Department (D-240)
│   ├── Accounts Payable (D-241)
│   └── Accounts Receivable (D-242)
└── HR Department (D-250)
```

An employee in `D-241` should not automatically get **all permissions** of `D-240`, and certainly not those of sibling units under `D-200`. Permission inheritance along a department tree must be an **explicitly approved policy rule**, with exclusions and testing.

## 8. Detailed Mover scenario: transferring from Sales to Finance

Suppose employee Lan has:

- `identityId = IDN-LAN-01` and `personId = P-5310`.
- Previous department: `D-110` – Sales.
- New department: `D-240` – Finance, effective 01/07.
- Accounts: IdP, CRM, HR portal, and expense application.
- Existing permissions: `crm-sales-editor`, `employee-self-service`.

**Step 1 – HR emits event:** HR confirms the new assignment with Department ID, effective time, and personnel change approver.

**Step 2 – IAM resolves identity:** The system uses `personId` or verified mappings to update the **existing identity**. Do not create a new identity just because the department changed.

**Step 3 – Compute target access:** `employee-self-service` is still needed; `crm-sales-editor` must be revoked; role `finance-expense-entry` may be granted after confirming duties and approval.

**Step 4 – Safety checks:** If finance permissions require Segregation of Duties, the system checks for conflicts. If the effective date is in the future, the workflow queues the request to execute at the exact milestone.

**Step 5 – Provision/deprovision:** IAM updates Department in IdP/apps, revokes invalid CRM groups, and grants approved finance roles. Consider sessions/tokens if old permissions are sensitive or apps use cached claims.

**Step 6 – Reconciliation:** IAM reads actual group lists and entitlements directly. If CRM still lets Lan edit customers, that is **residual access**, even though the IdP shows the new Department.

**Step 7 – Audit:** Record source data, before/after permissions, reason, approval, connector results, and error info if any.

| Object | Before transfer | Desired state after transfer |
|---|---|---|
| Identity | `IDN-LAN-01`, active | Keep same identity ID and active status |
| Department assignment | `D-110` | `D-240` at effective milestone |
| IdP department | Sales | Finance |
| CRM entitlement | `crm-sales-editor` | Revoked if no valid duty remains |
| HR portal | `employee-self-service` | Retain baseline access |
| Expense app | No finance role | Add minimal role upon eligibility and approval |
| Sessions/tokens | May hold old claims | Handle per risk and system revocation capability |

**Key point:** Never adopt an "append new groups and keep old groups" approach indefinitely. Mover requires comparing **desired entitlements** with **actual entitlements** and resolving the delta.

## 9. Complex cases in Department data

### 9.1. Renaming a department

If `D-240` changes its name from "Finance" to "Finance and Planning" while keeping the same department ID and scope of responsibility, this is usually a **display label change**. IAM should update presentation data without automatically stripping/re-granting permissions by name.

If a policy uses the string name `Finance`, the policy can break upon renaming or translation. Use governed IDs with clear mapping mechanisms.

### 9.2. Merging, splitting, and dissolving departments

When `D-240` splits into `D-241` and `D-242`, this cannot be treated merely as a rename. It requires:

- An effective decision and HR-approved source–target mapping.
- Identifying which personnel move to each new department.
- Reviewing access policies on applications, data, and resources of the old department.
- Reviewing inherited permissions, service accounts, and shared mailboxes tied to the old unit.
- Preserving reference history for audits and historical reporting.

Mergers carry similar risks: two groups with different permissions must not automatically merge all entitlements.

### 9.3. One person working for multiple departments

Some personnel are seconded, work in a matrix structure, or hold concurrent roles:

```json
{
  "personId": "P-7411",
  "assignments": [
    {
      "departmentId": "D-240",
      "type": "PRIMARY",
      "allocationPercent": 70
    },
    {
      "departmentId": "D-310",
      "type": "SECONDARY",
      "allocationPercent": 30
    }
  ]
}
```

`allocationPercent` is business allocation data, **not synonymous with access ratio**. Do not concatenate department names into "Finance,IT" and do crude string matching in policies. Define which permissions derive from the primary assignment, which come from approved duties, and when assignments expire.

### 9.4. Contractors and partners without employee-like Departments

A contractor may not belong to an HRIS department like a regular employee. Substituting a self-declared contractor department can be wrong. Define a **sponsor department** or **business owner** as a separate relationship, accompanied by identity type, contract, and expiration date.

Contractor access requires dedicated policies rather than inheriting every employee right of the sponsoring department.

### 9.5. Empty, invalid, or not-yet-effective Department data

Possible situations:

- New employee not yet assigned by HR.
- Department ID sent before appearing in the org structure catalog.
- Department deactivated while assignments still point to it.
- Two sources both claiming authority send different values.
- Mover event effective tomorrow synced today.

Do not assign a default high-privilege Department or infer from email, manager name, or location. When data is untrusted, **block Department-dependent permissions and open a verification workflow**, while baseline permissions not dependent on Department may proceed per separate policy.

## 10. Data policy and auditing

Department is not always sensitive data, yet it can reveal organizational structure, job roles, or special business units. IAM must define **who can read, modify, sync, and view history**.

### 10.1. Data classification by purpose

| Information group | Needed for IAM | Notes |
|---|---|---|
| Current Department ID | Usually needed | Use canonical ID and authoritative source |
| Department name | UI and search support | Should not be sole policy key |
| Person–department relationship | Needed for access evaluation | Share only with systems having a purpose |
| Department transfer history | Needed for audit and access investigation | Limit retention per regulations |
| Detailed structure & cost allocation | May only be needed for HR/ERP | Do not broadcast everything to unused apps |
| Manager/approver | Supports access workflows | Verify active relationship and approval authority |

### 10.2. Audit evidence for a Department change

An audit record should help answer:

1. **Who** is the affected identity? What are `personId` and `identityId`?
2. **What changed?** Old/new Department, source, effective date, and version?
3. **Who confirmed?** HR source, business approver, policy owner, and exceptions?
4. **Which permissions changed?** Groups, roles, entitlements, resources, or scope?
5. **When and where was it executed?** IdP/app/connector, dispatch time, and response?
6. **Is it complete?** Readback results, discrepancies, and remediation tickets?

**Illustrative** log example without credentials:

```json
{
  "changeId": "iam-chg-4528",
  "identityId": "IDN-LAN-01",
  "personId": "P-5310",
  "sourceSystem": "HRIS",
  "sourceVersion": 18,
  "oldDepartmentId": "D-110",
  "newDepartmentId": "D-240",
  "effectiveAt": "2026-07-01T00:00:00+07:00",
  "policyVersion": "dept-access-v7",
  "accessChanges": [
    {
      "system": "CRM",
      "entitlement": "crm-sales-editor",
      "action": "REVOKE",
      "execution": "APPLIED",
      "readback": "VERIFIED"
    },
    {
      "system": "EXPENSE_APP",
      "entitlement": "finance-expense-entry",
      "action": "GRANT",
      "execution": "APPLIED",
      "readback": "VERIFIED"
    }
  ]
}
```

This example shows both **execution** and **verification** states. In practice, also record errors, approvals, and correlation IDs to join logs across systems; avoid storing tokens, passwords, or HR data beyond audit needs.

## 11. Reconciliation and quality measurement

Department easily drifts between HRIS, identity registry, IdP, and applications due to sync lag, mapping errors, or manual edits. **Reconciliation** checks both attributes and permissions derived from those attributes.

### 11.1. Sample reconciliation rules

| Finding | Risk | Suggested remediation |
|---|---|---|
| HR `D-240`, IdP `D-110` past effective date | Claims/policies may use old department | Check connector, resync, and read back |
| HR shows transfer to `D-240`, app still holds CRM role for `D-110` | Residual access after Mover | Revoke if no approved exception exists |
| Department ID missing from catalog | Wrong mapping or un-updated master | Verify source, block dependent access grants |
| Department inactive yet active assignments remain | Inconsistent org structure and assignment data | Clarify transition plan with HR |
| App self-edited `department` differs from HR | Source of truth bypassed | Restore accurate data and investigate wrong permissions |
| Person has two conflicting primary departments | Unclear authorization conditions | Resolve per HR rules, never pick randomly |
| Role REVOKED yet token/session still works | Not all access paths revoked | Inspect sessions/tokens, runtime policy, and logs |

### 11.2. Operational metrics

An IAM team can track:

- **Department assignment coverage:** percentage of in-scope identities holding a valid assignment from a trusted source.
- **Department mapping accuracy:** percentage of `departmentId` values in IAM/IdP matching source data after effective time and sync window.
- **Mover completion latency:** time from department transfer effective time until access changes are verified.
- **Residual access count:** permissions still existing though no longer in the Mover target access set.
- **Reconciliation exception age:** how long discrepancies remain unresolved.
- **Orphaned department references:** assignments or policies referencing invalid departments.
- **Approval exception rate:** percentage of permissions requiring exception handling because Department alone was insufficient.

Metrics must clearly state **system scope, denominator, allowed sync window, and "verified" criteria**. Measuring only the IdP while ignoring application accounts understates residual access risk.

## 12. Designing a safe Department-based access workflow

A good workflow does not start by mapping `departmentName → admin role`, but with a **desired-state model**.

### 12.1. Input data

- Properly linked identity and person ID.
- Employment status, worker type, and effective milestone.
- Valid Department ID and verified-source assignment.
- Job function, legal entity, data scope, and manager/sponsor if policy requires.
- RBAC/ABAC policies, SoD, approvals, and time-bound exceptions.

### 12.2. Computing desired access

The system computes valid permissions from verified data; valid manual grants and exceptions are modeled separately so they are neither accidentally deleted nor forgotten.

Pseudocode example:

```text
function desiredAccess(identity, assignment, approvals, policies):
    if identity.status != ACTIVE:
        return NO_ACTIVE_ACCESS

    if assignment.sourceNotVerified
       or assignment.departmentIdNotRecognized
       or assignment.notEffectiveNow:
        return BASELINE_ONLY_AND_REQUIRE_REVIEW

    base = policies.baselineFor(identity.workerType)
    candidate = policies.rolesFor(
        assignment.departmentId,
        identity.jobFunction,
        identity.legalEntityId
    )

    approved = policies.applyApprovalsAndSoD(candidate, approvals)
    scoped = policies.applyResourceAndTimeScope(approved)

    return base UNION scoped
```

This only describes logic. In production, clearly define policies for error states, transition periods, and exception rights. Never let an "unreadable Department" policy default to returning the highest privilege.

### 12.3. Comparing desired and actual access

```text
desired = access allowed by policy/approvals
actual  = access read back from target systems

toGrant  = desired - actual
toRevoke = actual - desired - approvedExceptions

Execute approved changes
→ read back permissions at target
→ record VERIFIED or EXCEPTION/FAILED
```

The formula is a conceptual model; direct permissions, group-inherited permissions, and privileged rights may require separate handling mechanisms. An access review is only valuable when "revoke" decisions are genuinely enforced.

## 13. Common design mistakes

### 13.1. Using Department name as a policy key

Rules like `if department == "IT" then Admin` are both ambiguous and dangerous. "IT" may cover multiple different units, and not every IT employee needs admin privileges. Use department IDs, job functions, approvals, and specific scopes; minimize privilege.

### 13.2. Syncing Department only in the IdP

The IdP displays the new Department, yet the SaaS app keeps old groups; API tokens issued before the transfer still carry old claims. IAM must know which apps use **provisioning attributes**, which use **token claims**, and which store **app-local permissions**.

### 13.3. Ignoring effective dates

A future-effective department change whose new permissions are granted immediately creates premature access. Conversely, delaying processing past the effective date lets users retain invalid permissions.

### 13.4. Equating department change with leaver

A person transferring departments remains the same identity. Unnecessarily deleting and recreating accounts can lose history, owned data, and linkages. Only valid leaver decisions trigger full identity revocation per policy.

### 13.5. Treating HR Department as the sole condition

For service accounts, department may reflect the **owner team or sponsoring unit**, but lacks an employee-like `personId`. Do not put service accounts into user-Department workflows without a dedicated ownership model. They need an owner, purpose, least privilege, credential lifecycle, and review schedule.

### 13.6. Trusting data without clear provenance

An HTTP request carrying a client-set `X-Department: Finance` header **is not proof** an employee belongs to Finance. Authorization must rely on attributes received from a trusted, authenticated IAM/IdP source or governed internal data.

## 14. Case study exercise

**Scenario:** Following a reorganization, the company merges the Accounting Department (code `D-310`) and Budget Department (code `D-320`) into the new Finance Department (code `D-400`). HR updates the catalog and moves assignments effective the first of next month. An accounting application still has a rule granting `ledger-admin` to everyone with `departmentName = Finance`. Employee Ha belonged to `D-310` and also holds data-adjustment rights from the legacy system.

Analyze:

1. What is the difference between **renaming a department** and **merging to create a new department**?
2. Why is auto-granting `ledger-admin` to all of `D-400` risky?
3. Which source data must be checked before changing Ha's permissions?
4. Which permissions must be reconciled after the merger milestone?
5. If the IdP displays `D-400` while the application still shows the old role, is the workflow complete?

**Solution hints:**

- Creating `D-400` requires HR-approved mappings for each assignment; do not treat it merely as changing the `departmentName` string.
- `ledger-admin` is a privileged right that must rely on job function, duties, ledger scope, approval, and SoD; Department alone is insufficient.
- Check `personId`, identity mapping, effective timestamp, new assignment, HR source, department catalog, and non-expired exceptions.
- Compare all Accounting/Budget roles, app-local entitlements, direct permissions, IdP groups, and remaining access paths; identify permissions no longer needed to revoke.
- If the application has not updated permissions per policy, it is **not complete**. Continue processing connectors, old permissions, and reading back target state.

### 14.1. Self-assessment questions

1. Why should `departmentId` be used rather than `departmentName` as a policy reference?
2. Can Department change while the identity ID remains unchanged? Why?
3. Does a Department field in the SCIM Enterprise extension automatically carry full assignment history?
4. Why is `department = Finance` insufficient for the `approve-payment` permission?
5. When an employee is a Leaver, if Department in HR still has a value, should login continue to be allowed?
6. If access was removed from an IdP group while tokens and app-local roles remain valid, can revocation be confirmed successful?

**Answer hints:** (1) Names easily change/collide; IDs have mappings and controls. (2) Yes, Mover changes attributes/assignments of the same identity. (3) No, `department` is a string attribute; history/ID data may need a separate source. (4) Function, approval, SoD, and scope are also required. (5) No; leaver relies on HR status and revocation policy. (6) Not yet; all related access paths must be reconciled.

## 15. Principles to remember

1. **Department is HR source data for IAM governance**, not an identity or access right.
2. **Distinguish Department master from a person's assignment to a Department**; the two have different lifecycles and authoritative sources.
3. **Use controlled Department keys and keep history**, avoiding reliance on mutable or colliding name strings.
4. **Authoritative sources must be clear per attribute**; IdP and applications typically receive copies for consumption.
5. **Joiner** uses Department to assist initial access calculation; **Mover** recalculates and revokes old access; **Leaver** must rely on valid termination status and revoke all access.
6. **SSO/SCIM attribute sync does not automatically guarantee correct authorization**. Review groups, roles, app-local accounts, tokens, and sessions at relevant targets.
7. **RBAC/ABAC must combine Department with duties, approvals, SoD, and resource scope**; never auto-assign sensitive permissions from department names.
8. **Reconcile and audit lifecycle completion**: measure executed and verified outcomes at target systems, especially after reorganizations or bulk Movers.

When Department is normalized from the HRIS, stably linked to identities, and properly applied in access policies, enterprises can automate JML more reliably, reduce IdP/application drift, and curb **residual access** after organizational changes.
