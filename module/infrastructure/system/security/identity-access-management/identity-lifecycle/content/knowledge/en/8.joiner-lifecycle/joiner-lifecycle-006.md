# Default Group Assignment in the IAM Joiner Lifecycle

## Learning Objectives

After this lesson, learners can:

1. Explain **default groups** and **birthright access** during the Joiner phase of identity lifecycle management.
2. Distinguish group, group membership, role, entitlement, IdP account, and actual permissions in applications.
3. Build conditions for automatic group assignment based on authoritative HRIS data, identity status, identity proofing, and effective dates.
4. Implement group provisioning workflows across IAM/IGA, IdP, directory, SCIM, or connectors while complying with least privilege, RBAC/ABAC, and Segregation of Duties (SoD).
5. Design idempotent workflows, sync error handling, readback, auditing, and membership reconciliation.
6. Determine when to retain, adjust, or revoke groups when someone undergoes Mover, Leaver, or rehire.
7. Identify risks from overly broad general groups, nested groups, service accounts, stale tokens, and residual access.

## 1. What Is Default Group Assignment?

In **Identity and Access Management (IAM)**, **default group assignment** is the step of placing an **eligible** identity or account into one or more groups according to approved rules. This step typically happens when a user joins the organization (**Joiner**) so they gain the baseline permissions needed as soon as they start work.

For example: a new employee has completed identity verification, their employment relationship is active, and their IdP account is properly linked to the HR record. IAM may add that account to the following groups:

- `employees-active`: identifies eligible active employees.
- `employee-self-service`: allows access to certain self-service HR functions.
- `security-training`: supports information security training tasks.

These are **illustrative names** only. There is no universal default group catalog across all IdPs. Nor should you assume an "all users" or "everyone" group contains only employees, as many platforms include guests, bots, and other account types.

**Default does not mean unconditional.** Membership must come from an audited policy, and resulting permissions must correspond to the identity's needs and trust level.

### 1.1. Distinguishing Identity, Account, Group, and Permission

| Concept | Meaning | Example |
|---|---|---|
| **Identity** | Object governed by IAM across systems | `identityId=IDN-1042` |
| **Account** | User record at the IdP or application | `accountId=USR-8382` |
| **Group** | Set of subjects/accounts or members defined by policy | `employee-self-service` |
| **Membership** | Relationship where an account/principal belongs to a group | `USR-8382` is a group member |
| **Role** | Set of duties/permissions under RBAC | `EmployeePortalReader` |
| **Entitlement** | Specific permission or capability at a target | `hr.profile.read` |
| **Birthright access** | Baseline access automatically granted when eligible | Reading onboarding documentation |
| **Dynamic group** | Group determining membership from attributes and rules | Active employees with the right contract type |

A group may serve purely for classification without granting permissions. Or it may be assigned directly to apps by the IdP, mapped to a role, passed in an SSO token, or synced as a group inside an application. **Inspect the relationship from membership to effective permissions**, including permissions inherited from other groups.

### 1.2. Why Does Joiner Need Default Groups?

If every newcomer had to submit a ticket for every baseline permission, onboarding would easily lag and become inconsistent. Appropriate group automation helps:

- Reduce repetitive access-granting tasks.
- Enable newcomers to use needed features on their effective date.
- Standardize policies across individuals sharing the same business conditions.
- Separate **birthright** groups from groups requiring separate approvals.
- Create a clear trail of initial permissions, data sources, and policy versions.

The benefits hold only when the HR source is trustworthy, account correlation is accurate, and group-to-permission mappings are reviewed. If a default group gains overly broad admin privileges, an incident will impact every new Joiner and potentially existing users.

## 2. Group Categories and Applicability Scope

Avoid putting every new account into the same group, because each identity type has different needs.

| Group Type | Common Conditions | Purpose | Caveats |
|---|---|---|---|
| **All-employee baseline group** | `workerType=EMPLOYEE`, active, proofing met | Access HR portal, general docs | Exclude guests or service accounts unless covered by separate policy |
| **Contractor baseline group** | `workerType=CONTRACTOR`, valid sponsor and contract | Contractor portal, permitted docs | Duration tied to contract |
| **Intern group** | Valid internship relationship | Training materials and activities | Restrict sensitive data |
| **Department group** | Authoritative and active `departmentId` | Common business resources | Not synonymous with special privilege grants |
| **Functional group** | Verified job role | Duty-specific app permissions | May require approvals/SoD |
| **Privileged group** | Explicit mandate and approval granted | Administration, sensitive finance | Should not sit in normal birthright |

**Birthright access** is access policy deems a user eligible to receive automatically based on trusted attributes. Those permissions **still have revocation conditions** and must be reviewed. An employee converting to contractor, being suspended, or leaving the organization may no longer qualify for prior birthright groups.

### 2.1. Static Groups, Dynamic Groups, and Group Provisioning

Two operating models are common:

**Dynamic group:** a rule in the IdP determines members from attributes, e.g., `workerType == EMPLOYEE AND lifecycleState == ACTIVE`. When attributes change, the platform re-evaluates membership according to its mechanism and latency.

**Static group auto-managed by IAM:** IAM/IGA computes desired membership and sends add/remove member requests via API, directory connectors, or SCIM.

| Aspect | Dynamic Group | Static Group + Workflow |
|---|---|---|
| Condition | Rule evaluated inside the group platform | Policy engine/workflow computing from data sources |
| Updates | Per platform evaluation mechanism | Per events and grant/revoke workflows |
| Common drift points | Stale attributes, overly broad rules, evaluation lag | Connector errors, lost events, non-idempotent operations |
| Verification | Read actual group membership | Read back after API/connector calls |
| On Mover/Leaver | Rule must auto-remove ineligible subjects | Workflow must recompute and send revoke operations |

Never assume updating HR or an IdP profile means applications immediately receive updated permissions. Some apps read roles from SCIM, while others keep sessions/tokens from the previous login.

## 3. Data to Check Before Assigning Groups

To avoid granting permissions to the wrong person, the Joiner workflow must ingest data from authoritative sources and link to the target account.

| Field | Common Source | Meaning for Group Assignment |
|---|---|---|
| `personId` / `contractorId` | HRIS or contractor system | Identifying key for the source entity |
| `identityId` | IAM / identity registry | Cross-system identity key |
| `accountId` | IdP or target app | Object actually added to the group |
| `workerType` | HR or contract source | Distinguishes employee, contractor, intern |
| `employmentStatus` | Employment relationship source | Conditions like active/suspended/terminated |
| `effectiveStart` / `effectiveEnd` | HR/contract | Determines when permissions may operate |
| `departmentId` / `jobCode` | HR org structure source | Conditions for unit/functional groups |
| `proofingStatus` | Identity proofing system | Trust level before activating verified access |
| `sponsor` / `manager` | HR/contractor owner | Accountability and exception approval |
| `policyVersion` | IAM/IGA | Traces the rule deciding membership |

**An attribute in the IdP is not necessarily the source of truth.** For instance, HRIS may decide worker type and department, while the IdP holds a copy to issue tokens and evaluate groups. IAM must know which fields can be modified where.

### 3.1. Account Correlation and Identity Proofing

Users can change names, emails, or phone numbers. Two people can share names or an email address can be recycled. Therefore:

1. Verify the Joiner event from a trusted source.
2. Link the source record to a stable `identityId`.
3. Identify `targetAccountId` in the IdP/application via evidenced mapping.
4. Check for duplicate records, rehires, and pre-existing accounts.
5. Check identity proofing status matching the permissions about to be activated.
6. Only assign groups to an account once mapping confidence is sufficient.

Never use matching emails or full names as grounds to auto-create identity–account links.

### 3.2. Create Account First and Activate Access Later

Enterprises can **pre-provision** accounts to prepare devices, mailboxes, and software before the start date. However, an existing account does not mean immediate resource access is allowed.

```text
HR approves Joiner
    → create/link identity
    → create pending or disabled account (per policy)
    → verify proofing and access conditions
    → effective time arrives
    → assign/activate eligible groups
    → read back permissions at IdP and target apps
```

If groups are assigned early for system preparation, ensure resulting permissions **cannot be used outside the effective date**. A disabled IdP account does not necessarily cut access to apps with local logins or independent tokens/API keys.

## 4. Designing Default Group Policies Under Least Privilege

Each group eligible as a default must be evaluated as an **owned access object** with attributes: eligible subjects, scope, resulting permissions, target systems, duration, revocation conditions, and exception rules.

Illustrative matrix example:

| Verified Data | Target Groups | Permissions Not Auto-Granted |
|---|---|---|
| Active employee, proofing passed, effective date reached | `employees-active`, `employee-self-service` | `global-admin`, `payment-approver` |
| Active contractor, valid sponsor, contract unexpired | `contractors-active`, `contractor-portal` | Employee-specific access |
| Active and eligible intern | `interns-active`, `training-portal` | Sensitive customer data |
| Record pending proofing per policy | Withhold proofing-dependent access | Groups with production access paths |
| Person before start date | Pending activation or permitted prep access | Tool usage outside effective window |
| Leaver or expired contract | No active access-granting groups remaining | Re-granting from stale Joiner events |

This is a **hypothetical policy for the lesson**, not a built-in IAM product configuration.

### 4.1. Mandatory Questions Before Marking a Group "Default"

- Which actions does the group permit: read, write, delete, approve, or admin?
- Is the group mapped to app assignments, roles, or directory privileges?
- Are there nested groups or inherited permissions?
- Does the group hold guests and service principals, or strictly employee accounts?
- Who owns the group and who is authorized to change its mappings?
- Which permissions require approvals, elevated MFA, or **Separation of Duties (SoD)** checks?
- When removing the group, does the target system revoke associated roles and sessions/tokens?
- Can evidence of grants and removals be read back?

A group named `all-employees` might only grant read access to an employee handbook today, but if an app owner later grants it read access to financial reports, every current member is affected. Hence **changes to group–permission mappings also need change review and impact checks**.

### 4.2. Stable Naming and ID Rules

Do not rely on display names to decide group additions or removals. Groups can be renamed and different tenants can have duplicate names.

Example internal mapping model:

```json
{
  "canonicalGroupId": "GRP-EMPLOYEE-SELF-SERVICE",
  "displayName": "employee-self-service",
  "idpGroupId": "IDP-GRP-889",
  "targetSystem": "HR_PORTAL",
  "targetGroupId": "HR-GRP-204",
  "groupOwner": "HR-PLATFORM",
  "eligibilityPolicyId": "birthright-v4",
  "reviewIntervalDays": 90
}
```

`canonicalGroupId` is the governance key in the example. `idpGroupId` and `targetGroupId` must come from actual systems; IDs should never be guessed from name strings.

## 5. Group Assignment Workflow During Joiner

A typical architecture includes HRIS, IAM/IGA, IdP, SCIM/connectors, applications, and reconciliation:

```mermaid
sequenceDiagram
    participant HR as HRIS / HR Source
    participant IAM as IAM / IGA
    participant IDP as IdP / Directory
    participant SC as SCIM / Connector
    participant APP as Application
    participant AUD as Audit / Reconciliation

    HR->>IAM: Joiner event + source ID + effective date
    IAM->>IAM: Proofing, identity/account correlation
    IAM->>IAM: Compute desired membership from policy
    IAM->>IDP: Create or update account and groups
    IDP-->>IAM: Actual status + IDs
    IAM->>SC: Provision user/group if app requires
    SC->>APP: Execute account/membership grant
    APP-->>SC: Result
    SC-->>IAM: Execution details
    IAM->>IDP: Read back membership
    IAM->>APP: Reconcile actual role/entitlements
    IAM->>AUD: Results, errors, evidence, owner
```

In practice, only some components may be used, or the IdP itself may sync groups. Defining **the decision source, execution system, and verification method** remains mandatory.

### 5.1. Joiner Data Example

```json
{
  "sourceSystem": "HRIS",
  "eventId": "hr-joiner-4182",
  "sourceVersion": 6,
  "personId": "P-1042",
  "eventType": "JOINER",
  "workerType": "EMPLOYEE",
  "employmentStatus": "ACTIVE",
  "departmentId": "D-240",
  "effectiveAt": "2026-12-01T00:00:00+07:00"
}
```

This example is a business event, **not a universal standard HRIS schema**. HR provides authoritative statuses and attributes; IAM determines target groups based on its own policies.

```json
{
  "identityId": "IDN-1042",
  "sourcePersonId": "P-1042",
  "idpAccountId": "USR-8382",
  "proofingState": "VERIFIED",
  "lifecycleState": "ACTIVE",
  "policyVersion": "birthright-v4",
  "desiredGroups": [
    "GRP-EMPLOYEES-ACTIVE",
    "GRP-EMPLOYEE-SELF-SERVICE"
  ],
  "membershipState": "READY_TO_APPLY"
}
```

This is an **illustrative orchestrator schema**, not a SCIM schema or standard IdP state. Accurately determining permissions requires understanding account status and per-group status at the target.

### 5.2. Effective Conditions Must Account for Time

For instance, an event is received on 25/11 while the employee starts on 01/12. The workflow may prepare the account ahead of time, while permissions must activate per policy and time milestones.

Scenarios to handle:

- Start date changes or Joiner is cancelled before the start date.
- Timezone differences between HR source and applications.
- Account not ready on the start date.
- Proofing or MFA/passkey enrollment incomplete.
- Late event arriving after the user has changed roles or left.

Do not check `employmentStatus=ACTIVE` alone; also inspect `effectiveStart`, `effectiveEnd`, and the latest lifecycle state.

## 6. Computing Desired Membership and Actual Membership

To prevent over-granting, IAM must calculate the **desired** group set and compare it against the **actual** groups read from target systems.

```text
function desiredDefaultGroups(identity, employment, policy, now):
    if not identity.accountCorrelationVerified:
        return HOLD("ACCOUNT_CORRELATION_REQUIRED")

    if policy.requiresProofing and identity.proofingState != VERIFIED:
        return HOLD("PROOFING_REQUIRED")

    if employment.status != ACTIVE:
        return EMPTY_MANAGED_GROUP_SET

    if now < employment.startAt:
        return HOLD("NOT_EFFECTIVE_YET")

    if employment.endAt != null and now >= employment.endAt:
        return EMPTY_MANAGED_GROUP_SET

    if employment.workerType == EMPLOYEE:
        return {
            "GRP-EMPLOYEES-ACTIVE",
            "GRP-EMPLOYEE-SELF-SERVICE"
        }

    if employment.workerType == CONTRACTOR and employment.sponsorIsValid:
        return {
            "GRP-CONTRACTORS-ACTIVE",
            "GRP-CONTRACTOR-PORTAL"
        }

    return HOLD("REVIEW_REQUIRED")
```

Pseudocode is illustrative only. Production systems must account for suspensions, assurance levels, time-bound exceptions, legal entities, and applicability scopes. A `HOLD` state upon missing data should not default to wiping all existing permissions to empty; currently valid access should be evaluated under organizational risk policy.

### 6.1. Only Self-Manage Membership Within Owned Scope

```text
desired = evaluatePolicy(identity, authoritativeData)
actual = readMembershipFromTarget(identity)

toAdd = desired - actual
toRemove = (actual INTERSECT groupsManagedByBirthrightWorkflow) - desired

applyAuthorizedChanges(toAdd, toRemove)
verifyFromTarget()
```

If an account holds a project group or privileged group approved through another workflow, **do not delete that group simply because it is absent from the birthright list**. Group governance requires clear ownership: which groups are owned by the birthright workflow versus manager/IGA/PAM or other applications.

For Mover/Leaver, the system must coordinate all related workflows so no residual access remains.

### 6.2. Incorrect or Missing Data

| Detected Condition | Appropriate Handling |
|---|---|
| Unable to find trustworthy `personId` | Halt assignment, investigate source |
| One identity ambiguously maps to multiple accounts | Route to account correlation review |
| Proofing unmet for high-assurance access | Do not activate that access |
| Unrecognized worker type | Do not auto-assign employee groups |
| Start date in the future | Wait for permitted timestamp |
| IdP/connector timeout | Safe retry and state remains un-VERIFIED |
| Group mapping unexpectedly grants admin rights | Block privilege escalation and escalate |
| User already Leaver when old Joiner event arrives | Ignore stale event per version and current state |

## 7. IdP, SSO, and SCIM in Default Group Assignment

### 7.1. IdP Groups Are Not Always Application Groups

Applications can derive permissions from one of several mechanisms:

1. **IdP app assignment:** IdP groups decide who is permitted to initiate SSO login into the application.
2. **Group claims in SAML/OIDC:** groups are placed in assertions/tokens and used by the app to map roles.
3. **SCIM group provisioning:** connectors create/update users and memberships inside target apps.
4. **App-local authorization:** the app maintains its own roles/permissions not automatically inferred from IdP groups.

SSO authenticates login; it **does not automatically guarantee proper group or entitlement provisioning** inside the application. A token issued before group removal may retain old claims until expiry; application sessions or local logins may also persist.

### 7.2. Example Updating Group Membership via SCIM

Under SCIM 2.0, the `Group` resource has a `members` attribute; if the target server supports it, a client can add members using PATCH:

```http
PATCH /scim/v2/Groups/{targetGroupId}
Content-Type: application/scim+json
Authorization: Bearer <redacted>

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "add",
      "path": "members",
      "value": [
        { "value": "target-user-8382" }
      ]
    }
  ]
}
```

`target-user-8382` must be the **User resource ID on the target SCIM server**, not an arbitrary email or internal `identityId`. `targetGroupId` is also the real target ID.

Example request removing membership via SCIM PATCH:

```http
PATCH /scim/v2/Groups/{targetGroupId}
Content-Type: application/scim+json
Authorization: Bearer <redacted>

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "remove",
      "path": "members[value eq \"target-user-8382\"]"
    }
  ]
}
```

Syntax is illustrative per SCIM 2.0; verify whether the server supports filters/PATCH and the target's member types. After PATCH, read back `GET /Groups/{targetGroupId}` or equivalent. If the group matches yet app roles remain wrong, the permission update is **not verified complete**.

### 7.3. Consistency Across SSO, Provisioning, and Target Permissions

Some apps create accounts via **JIT (Just-in-Time) provisioning** on first login. They may lack an account before the user starts, or fail to auto-remove the account when that person leaves. Inspect how the app ingests attributes, groups, and post-Leaver revocation.

For apps holding sensitive data, consider per-request policy checks, short token lifetimes, or proper session invalidation mechanisms; do not rely solely on group claim updates at next login.

## 8. RBAC, ABAC, SoD, and Inherited Permissions

Groups are common inputs to **RBAC**. For example, `employee-self-service` maps to role `ProfileReader`. Yet reading another employee's profile can still be blocked via **ABAC**, based on the resource owner's identity:

```text
ALLOW(subject, action, resource) WHEN
    subject.lifecycleState == ACTIVE
    AND subject.accountState == ENABLED
    AND subject.groups CONTAINS "employee-self-service"
    AND action == "profile.read"
    AND resource.ownerIdentityId == subject.identityId
    AND request.securityContext.isAcceptable
```

This is a hypothetical policy. Groups grant functional access; ABAC constrains **exact target objects and conditions**.

### 8.1. Nested Groups and Transitive Permissions

One group can belong to another group and inherit roles depending on product configuration:

```mermaid
flowchart LR
    U["Joiner Account"] --> A["employees-active"]
    A --> B["all-staff"]
    B --> C["portal-reader"]
    B --> D["misassigned role"]
    D --> E["Sensitive resource"]
```

If parent group `all-staff` receives a sensitive role, all indirect members may gain unintended permissions. **Evaluating effective permissions** is mandatory, not just checking direct memberships. Some products do not support nested groups, so actual behavior must be verified.

### 8.2. Separation of Duties

Someone in Finance may have permission to create a payment request, yet not implicitly to approve that request. Conflicting roles must be prevented or approved under SoD.

Thus, good default groups should have small, easily explainable baseline permissions. Rights like `payment.approve`, `production.admin`, or `security.policy.edit` should go through specialized workflows with approvals, least privilege, time bounds, and potentially PAM/JIT access.

### 8.3. Avoid Confusing "Everyone" with "Employees"

Guests, contractors, service accounts, and admin accounts may coexist in the same tenant. An `everyone` group on one product may mean something different from `all-employees` on another.

Policies must evaluate **identity type, state, management authority, and purpose**, not merely having a login-capable account.

## 9. Integration Errors, Retries, and Idempotency

A Joiner event may be redelivered, a connector may time out, or an API response may arrive after the user has changed roles. Calculate state and event ordering to prevent duplicating accounts or re-granting groups.

| Illustrative Internal State | Meaning |
|---|---|
| `ELIGIBILITY_PENDING` | Conditions unmet or effective date not yet reached |
| `READY_TO_APPLY` | Policy evaluated and account verified |
| `APPLYING` | Sending updates to IdP/apps |
| `APPLIED_UNVERIFIED` | API returned success but not yet read back |
| `VERIFIED` | Membership and target permissions match |
| `RETRYABLE_ERROR` | Transient error eligible for retry |
| `REVIEW_REQUIRED` | Data or policy conflict |
| `FAILED` | Unfinished after workflow handling |

These states are not a standard SCIM schema.

### 9.1. Retries Must Be Idempotent

Use `sourceEventId`, `sourceVersion`, `identityId`, `targetAccountId`, and `groupId` to:

- Avoid creating duplicate accounts when receiving the same Joiner event again.
- Avoid adding memberships repeatedly or treating "already a member" errors as endless change retries.
- Avoid using stale HR data to overwrite newer attributes.
- Distinguish submitted requests from readback results.
- Avoid re-granting permissions from a stale Joiner event after a Leaver event.

```text
onJoinerEvent(event):
    validateTrustedSource(event)

    if event.version < currentLifecycleVersion(event.personId):
        auditStaleEvent(event)
        return

    identity = correlateByStableSourceId(event.personId)
    if identity is ambiguous:
        openManualReview()
        return

    groups = evaluateDefaultGroupPolicy(identity, event)
    if groups require review or are not effective yet:
        keepPendingState()
        return

    persistDesiredMembership(identity, groups, event.version)
    reconcileOnlyOwnedGroups(identity)
    readBackMembershipAndAppEntitlements()
    auditFinalOutcome()
```

This is pseudocode, not a complete implementation. Real apps need transactions/optimistic locking, callback controls, retry backoff, and API authorization. **Never mark success merely for sending a request.**

### 9.2. Distinguish Applied from Verified

```text
REQUESTED → APPLIED → VERIFIED
              ↘ FAILED / RETRY / REVIEW
```

`APPLIED` may indicate the target API returned success. `VERIFIED` requires reading back membership and related roles/entitlements from the enforcing system. Some systems sync asynchronously and need reconciliation after an appropriate interval, though misgranted sensitive permissions require immediate escalation.

## 10. End-to-End Example: Onboarding a New Employee

**Context:** Lan joins Operations on 01/12. HRIS verified the record and Lan's identity proofing passed; systems must supply the HR portal, training content, and internal messaging tools. Lan **does not need infrastructure administration rights**.

| Step | Action | Completion Evidence |
|---|---|---|
| 1. Receive event | HR notifies Joiner, personId, effective date | Valid source event |
| 2. Link identity | Correlate identity with personId, check duplicates | ID and mapping verified |
| 3. Create account | Provision IdP account, configure auth | Account readable for right subject |
| 4. Check eligibility | Proofing, worker type, status, timeframe | Valid policy decision |
| 5. Compute groups | `employees-active`, `employee-self-service`, `security-training` | Desired groups and policy version |
| 6. Execute | Assign groups in IdP, sync apps if needed | Connector status |
| 7. Reconcile | Read back groups, roles, and actual access | No missing or excess permissions |
| 8. Audit | Record source, request, policy, outcome, owner | Traceable audit trail |

Even though Lan belongs to Operations, `prod-dashboard-editor` may require role/job function, owner approval, SoD, and separate authentication levels. **Department alone is insufficient grounds for auto-granting privileges.**

### 10.1. When the Start Date Changes

If HR moves the effective date from 01/12 to 05/12, IAM must:

1. Check the latest event version.
2. Adjust the access schedule and notify the operational contact.
3. If permissions were already activated early, evaluate appropriate revocation/suspension.
4. Check created app accounts and independent login paths.
5. Record the discrepancy and verify the new target state.

This shows default group assignment is **managing effective state**, not a single add-group call upon account creation.

## 11. How Do Mover and Leaver Impact Default Groups?

Although this lesson focuses on Joiner, default policies are complete only when **loss-of-access conditions** are also defined.

### 11.1. Mover: Keep Eligible Baseline Groups, Revoke Unfit Groups

For example, an employee moves from Sales to Finance. Identity ID stays unchanged; that person remains an active employee, so `employees-active` may stay. However, `sales-crm-user` may need revocation while `finance-expense-reader` requires verifying new duties/approvals.

```text
Before Mover:
  employees-active
  employee-self-service
  sales-crm-user

After Mover (per illustrative policy):
  employees-active
  employee-self-service
  finance-expense-reader

Must evaluate revoking:
  sales-crm-user
```

Only adding new groups without removing old ones causes **privilege accumulation**. IAM must clarify who owns each membership type, handle approved exceptions, and reconcile in-app permissions.

When relationship type changes from contractor to employee, birthright groups by worker type must update accordingly. Never leave contractor groups indefinitely simply because the account still exists.

### 11.2. Leaver: Removing Groups Is Not Enough to Block All Access

When authoritative HR confirms Leaver, execute per policy:

- Block login at the IdP and handle local accounts in applications.
- Revoke default groups, business groups, roles, and no-longer-valid entitlements.
- Revoke or curtail tokens/sessions/API keys/credentials where supported by platforms.
- Inspect directly assigned permissions and permissions inherited through other groups.
- Handle resource, mailbox, owner handover, and retention per policy.
- Read back actual permissions at targets and flag residual cases.

**Never treat "removed from default groups" as Leaver complete** when local accounts, issued tokens, or permissions in systems not synced through the IdP remain.

### 11.3. Rehire: Do Not Restore All Old Groups

For returning workers, IAM must verify identity mapping, current HR data, contract validity, and proofing requirements before granting access. Avoid re-attaching every prior group based merely on matching email or username. Permissions must be recomputed from **current status and new duties**, not copied verbatim from the prior engagement snapshot.

## 12. Exceptions for Contractors, Privileged Accounts, and Service Accounts

### 12.1. Contractors and Guests

Contractors may have sponsors and contract expiration dates, falling outside employee birthright policies. A `contractors-active` group needs resource limits, duration, external sharing limits, and revocation workflows.

Guests may be invited by others without having an HR personId. Do not grant employee groups merely because an email matches the org domain or an account was created in the tenant.

### 12.2. Service Accounts and Workload Identities

A bot, CI/CD job, or microservice created in the same directory remains a **non-human identity**. Do not apply employee groups to service accounts by default. Workloads need a team owner, purpose, trust, short-lived credentials or federation, dedicated RBAC/ABAC, and review schedules.

A job author resigning does not automatically mean the job should shut down immediately; the organization must transfer ownership and review that principal's permissions, never binding production runtime permissions to personal accounts.

### 12.3. Privileged Accounts

An admin may have a regular account and a separate privileged account. Do not auto-assign all standard interactive birthright groups to the privileged account unless required by duty. Elevated privileges should pass through PAM/JIT, approvals, strong MFA, and appropriate audits.

### 12.4. Memberships Owned by Other Systems

A manually added group may reflect a valid decision, or it may be out-of-band access. The birthright workflow must:

- Modify only groups within its granted ownership scope.
- Record the source and owner of the membership.
- Route out-of-policy groups into access reviews.
- Never blindly wipe all memberships managed by other workflows.
- Never allow out-of-policy manual groups to persist indefinitely without review/expiry.

## 13. Auditing and Reconciliation

An illustrative audit record:

```json
{
  "eventType": "DEFAULT_GROUP_ASSIGNMENT",
  "identityId": "IDN-1042",
  "targetAccountId": "USR-8382",
  "targetSystem": "CORPORATE_IDP",
  "targetGroupId": "GRP-EMPLOYEE-SELF-SERVICE",
  "action": "ADD_MEMBER",
  "sourceEventId": "hr-joiner-4182",
  "policyVersion": "birthright-v4",
  "decision": "ELIGIBLE",
  "execution": "APPLIED",
  "readback": "VERIFIED",
  "correlationId": "iam-job-4402"
}
```

In production, add timestamps, owner, actor, identity/account mappings, and errors. Never put passwords, secrets, or access tokens in logs.

### 13.1. Cases to Reconcile

| Finding | Risk | Remediation |
|---|---|---|
| Eligible employee missing birthright group | Delayed onboarding | Check connector, policy, and add via idempotent workflow |
| Contractor inside `employees-active` | Over-scoped grants | Revoke wrong group and check inherited permissions |
| Account has right IdP group but app lacks role | Broken SCIM/role mapping sync | Check app state and retry |
| Mover retains Sales group past deadline | Residual access | Recompute desired access, revoke permissions |
| Leaver still has active groups | Failed deprovisioning | Block access and remediate urgently per policy |
| Default group assigned a new sensitive permission | Mass impact | Halt/intervene on mapping change, review effective permissions |
| Group removed yet token still works | Session-based residual access | Check invalidation, TTL, and runtime policy |
| Stale Joiner event recreates membership | Race condition/replay | Check version and latest lifecycle state |

### 13.2. Operational Metrics

Suggested metrics:

- **Joiner baseline provisioning latency:** from eligibility milestone to verified baseline access readiness.
- **Default membership accuracy:** percentage of actual memberships matching policy conditions.
- **Missing birthright membership:** count of eligible accounts not yet added to groups.
- **Unauthorized membership:** count of accounts inside groups while ineligible.
- **Inherited privilege anomalies:** count of cases where baseline groups yield unexpected entitlements.
- **Reconciliation exception age:** how long discrepancies remain unresolved.
- **Mover/Leaver revocation latency:** time from losing eligibility to verified permission revocation.
- **Group ownership coverage:** percentage of groups with an owner, policy, and review cadence.

When reporting, clarify the denominator, application scope, sync window, and meaning of **VERIFIED**. IdP group assignment success alone does not reflect full app permissions without reconciliation.

## 14. Practical Scenario: Overly Broad Default Group Assignment

**Context:** An organization has a rule: "every newly created account is placed into `all-users`." Initially the group only read onboarding docs. Later, a finance app granted this group read access to internal reports. Next week three new accounts arrive: employee Lan, contractor An, and service account `backup-job`. All three automatically join `all-users`.

**Analysis questions:**

1. Why is "new account" insufficient grounds for assigning the same group?
2. Which subjects do not automatically need to read financial reports?
3. Which groups and rules need changing?
4. After removing `backup-job` from `all-users`, is that enough to prove it lost all financial permissions?
5. What controls are needed before adding a new permission to a default group?

**Solution hints:**

- "New account" does not indicate identity type, effective milestone, owner, proofing, or access need.
- Contractors and service accounts need separate policies; employees also do not automatically need financial report access.
- Separate general onboarding groups from sensitive business groups; enforce conditions on `workerType`, lifecycle state, sponsor/expiry, and approval.
- Removing the group is only one step. Must read back app roles, nested groups, direct entitlements, and active tokens/sessions/credentials.
- Add group owners, approval on mapping changes, policy testing, periodic access reviews, audits, and alerts when default groups receive elevated permissions.

### 14.1. Self-Check Questions

Evaluate true/false and explain:

1. "A default group must always contain every account in a tenant."
2. "Birthright access must still be revoked when conditions are no longer met."
3. "IdP creating an account means identity proofing is complete."
4. "Groups may be assigned based on an account reliably linked to an identity."
5. "SSO success guarantees all app memberships via SCIM are accurate."
6. "Nested groups can cause a baseline group to yield unintended permissions."
7. "Mover only needs to add new groups, not remove old ones."
8. "Leaver must inspect local accounts, tokens, and direct permissions too."
9. "A stale Joiner event redelivered after Leaver must be checked against version and lifecycle."
10. "SCIM Group members can safely use email instead of user resource IDs without checking the server."
11. "Service accounts should automatically receive employee default groups."
12. "API add-group results still require readback to verify actual state."

**Answers:** 1 False; 2 True; 3 False; 4 True; 5 False; 6 True; 7 False; 8 True; 9 True; 10 False; 11 False; 12 True.

## 15. Principles to Remember

1. **Default group assignment is a policy- and condition-driven decision**, not an operation applied to every new account.
2. **Identity, account, and group are distinct layers**; grant membership only after confirming the account belongs to the right subject with sufficient verification.
3. **Birthright must stay small, clearly owned, and revocable**. Special business access needs RBAC/ABAC, approvals, SoD, and risk-appropriate controls.
4. **Examine effective permissions**, including nested groups, app role mappings, and direct grants.
5. **IdP groups, SSO, and SCIM provisioning are not identical**; know how each application actually receives and enforces permissions.
6. **Design Mover and Leaver alongside Joiner** to curb privilege accumulation, orphan accounts, and residual access.
7. **Idempotent retries, event order checks, readback, and auditing** are prerequisites for reliable automation.
8. **Employees, contractors, guests, and workload identities need separate policies**, never sharing default groups unconditionally.

Proper default group assignment enables newcomers to work on time with least privilege and auditability. Connecting HR, identity proofing, IdP, SSO, SCIM, and RBAC/ABAC makes default groups a safe part of the Joiner–Mover–Leaver lifecycle rather than a source of residual access.
