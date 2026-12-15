# Group-Based Provisioning in IAM

> **Chapter:** Account provisioning  
> **Lesson:** Group-based provisioning  
> **Module:** `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`  
> **Context:** Identity lifecycle management along **Joiner–Mover–Leaver (JML)**, from provisioning accounts and access to adjustment, revocation, and review. The content connects **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and reducing residual access.

## 1. What Problem Does Group-Based Provisioning Solve?

A company uses email, CRM, HR systems, document repositories, accounting systems, and multiple SaaS applications. When a new employee joins, administrators could create accounts in each application and assign permissions manually. That approach easily leads to under-provisioning, misassignment, difficult revocation, and uncertainty over which source granted the access.

**Group-based provisioning** is the method of using **group membership** as a signal to automatically create or activate accounts, assign roles/permissions in target applications, and update or revoke them when membership changes. Groups may be assigned by administrators through a workflow, or computed from trusted identity attributes according to policy.

For example, employee Mai belongs to customer support at the Hanoi branch:

- Group `app-crm-users` represents who needs a CRM account provisioned.
- Group `crm-support-hanoi` represents who can act on customer support operations in Hanoi.
- Group `crm-export-approvers` is reserved only for people approved to export sensitive data.

When Mai is added to the appropriate groups, IAM can synchronize the account and memberships to CRM. When Mai changes positions, old memberships are re-evaluated. If Mai no longer needs CRM, the system must revoke permissions/access capabilities per policy. Decisions are recorded from **events, policies, group sources, and actual state at target systems**.

Group-based provisioning reduces repetitive work but **does not automatically guarantee** accurate authorization. Effectiveness depends on who manages groups, what groups signify, which permissions groups map to, and whether connectors execute/reconcile accurately.

## 2. Distinguishing Group, Role, Entitlement, and Account

| Object | Role in Provisioning | Example |
|---|---|---|
| **Identity** | Root identity requiring lifecycle governance | Employee Mai, contractor Nam, workload `invoice-worker` |
| **Account** | Identity representation at a target system | Mai's account in CRM |
| **Group** | Managed set of subjects with membership | `app-crm-users`, `crm-support-hanoi` |
| **Role** | Set of capabilities defined by a system | `crm.viewer`, `crm.editor` |
| **Entitlement** | Specific permission unit or grant | `customer.read` permission on tenant `hanoi` |
| **Attribute** | Data describing subject/resource to evaluate policy | `department=support`, `region=north` |
| **Provisioning rule** | Rule connecting event/membership to target task | Group `app-crm-users` → create CRM account |
| **Target mapping** | Rule mapping group to role/group/permission inside app | Source group `crm-support-hanoi` → `support` role with matching region scope |
| **Approval** | Decision of an authorized person for sensitive rights | Data owner approves exporting all customers |

A **group is not a role** by nature. A group is a collection of members; a role is a representation of capability or responsibility in a system. In a concrete implementation, group membership can lead to role assignment, but an explicit mapping rule is required.

Similarly, **having an account does not mean having entitlements**. CRM may have created the user without assigning a role yet; the user can sign in yet cannot view documents. Conversely, a user removed from an IdP group might still retain a local role manually assigned inside SaaS.

### 2.1. Two Common Uses of Groups

Groups can be used across two layers:

1. **Groups to decide provisioning:** who gets an account created or enters the management scope of an application.
2. **Groups to grant business permissions:** which roles/permissions or data scopes a user holds inside the application.

Do not force these two layers to be identical. For example, `app-crm-users` is the condition to create an account, whereas `crm-support-hanoi` restricts features and region. Having a CRM account does not automatically allow exporting customer lists.

### 2.2. IdP Groups and SaaS Groups Are Not Necessarily One and the Same

An enterprise may have group `crm-support-hanoi` in the IdP, while SaaS uses internal group `SupportNorth`. IAM needs a **governed mapping**, avoiding total reliance on matching display names.

In particular, stable group IDs are generally more reliable than mutable group names. When a group is renamed or moved, the system must check impact on connectors and active mappings.

## 3. Reference Architecture for Group-Based Provisioning

~~~mermaid
flowchart TD
    HR[HRIS / contract: authoritative identity source] --> EV[Joiner, Mover, Leaver events]
    EV --> IAM[IAM lifecycle / Identity Governance]
    IAM --> RULE[Group computation policy and exception approval]
    OWNER[Data owner / application owner] --> RULE
    RULE --> IDP[IdP / Directory: membership, user, group]
    IDP --> CONN[Provisioning connector: SCIM / API / manual task]
    CONN --> APP[SaaS / internal systems]
    APP --> CHECK[Readback account, group, role state]
    CHECK -->|Matches| AUDIT[Audit / closure evidence]
    CHECK -->|Drift or error| REPAIR[Ticket, alert, controlled retry]
    REPAIR --> CONN
~~~

> In the diagram, each block represents a **function**, not necessarily a separate product. Some organizations compute memberships directly inside the IdP, while others use a dedicated governance engine. Target systems may support SCIM or only custom APIs.

A typical flow includes these steps:

1. The authoritative source emits an event or new identity attributes.
2. Policies determine which groups the identity is eligible to join; exceptions are approved separately.
3. IAM/IdP computes membership and emits member addition or removal events.
4. The provisioning engine determines which apps need accounts and which roles/groups must change.
5. Connectors execute against target systems; operations may be asynchronous.
6. IAM reconciles accounts, memberships, and effective permissions, detecting missing items or residual access.
7. Every decision is tied to an event ID, owner, approval, outcome, and timestamp.

**Key takeaway:** changing a group in the IdP is one step, while **granting/revoking actual permissions at the application** is the outcome that must be proven.

## 4. Group Types and Membership Management

### 4.1. Static Groups Managed by Authorized People

An administrator or application owner approves who enters `crm-export-approvers`. This group type fits sensitive permissions requiring individual decisions that cannot be inferred solely from job titles.

Governance conditions:

- Has an owner, purpose, target system, sensitivity level, and review schedule.
- Add/remove members via justified tickets or workflows.
- Record requester, approver, executor, and effective date.
- Temporary members have expiration dates and are revoked upon expiry.
- Mechanism exists to handle an owner leaving the organization or a group becoming obsolete.

### 4.2. Attribute-Based Dynamic Groups

A group can compute members from conditions:

~~~text
group: crm-support-hanoi

include if:
  identity.type == "employee"
  AND identity.status == "ACTIVE"
  AND identity.department == "customer-support"
  AND identity.region == "HN"

exclude if:
  identity.suspended == true
~~~

This is **illustrative pseudocode**, not policy syntax supported out of the box by every IdP. Attributes must come from trusted sources; users should not be able to self-edit `department` or `region` to gain permissions.

The risk of dynamic groups lies in data quality. If HRIS updates regions slowly, membership updates lag. If an attribute is mistyped, many permissions may be misgranted simultaneously. Check source quality, effective time, and exclusion rules.

### 4.3. Nested Groups

Suppose:

~~~text
all-customer-support
  ├─ customer-support-hanoi
  └─ customer-support-danang
~~~

If an application is provisioned by the parent group, child-group members **may** inherit permissions, but only if the IAM/connector/target system truly supports appropriate nested membership semantics. Do not assume SCIM or every SaaS automatically flattens nested groups.

Nested groups complicate auditing: an employee lacks direct membership in a high-privilege group yet receives permissions via inheritance. Compute **effective membership**, identify permission provenance, and limit depth or circular references if required by the platform.

### 4.4. Hybrid or Exception Groups

Dynamic groups may exclude certain members or support approved exceptions. When designing:

- Define precedence among dynamic rules, manual assignments, deny policies, and exceptions.
- Do not let an automated sync overwrite an emergency revocation decision.
- Require exceptions to have an owner, duration, and auditable reason.
- If a group originates from HR data, evaluate source changes before broad application.

## 5. Joiner: Provisioning Accounts and Entitlements from Membership

Suppose the enterprise hires Lan into customer support in Hanoi. The Joiner event begins when the HR source confirms a valid record, status, and start date.

### 5.1. Standard Joiner Flow

1. **Verify identity:** stable identity ID, no duplicates, owner and effective date present.
2. **Compute baseline groups:** determine `employee-base` and groups for required applications based on position.
3. **Evaluate sensitive access:** `crm-export-approvers` is not auto-granted merely because Lan belongs to the support department.
4. **Create account/register SSO:** the provisioning engine handles the CRM account, assigning or syncing required groups.
5. **Grant permissions:** connector maps groups to actual roles or entitlements per CRM capabilities.
6. **Enforce effective date:** accounts may be pre-created, but access is only permitted per policy and valid timing.
7. **Verify:** valid sign-in and authorized operations succeed; out-of-scope functions are denied.
8. **Persist evidence:** event, account status, roles, timestamps, approvals, and readback results.

### 5.2. Example Mapping for Account and Permission Provisioning

| Source Group | Membership Condition | Provisioning Action | Target Permissions |
|---|---|---|---|
| `app-crm-users` | Job requires CRM | Create/activate CRM account | Access to enter app; does not imply elevated rights |
| `crm-support-hanoi` | Support employee in Hanoi | Update membership/role in CRM | Handle customer tickets strictly within Hanoi scope |
| `crm-report-viewer` | Approved reporting request | Assign report-viewing role | Read appropriate reports only |
| `crm-export-approvers` | Data owner time-bound approval | Assign sensitive export permission | Export data within approved scope and duration |

This is a business model. The connector might only sync Users/Groups; the target app needs separate role mapping configuration to turn membership into permissions. Systems lacking automatic group-to-role mapping may need dedicated APIs or verified manual tasks.

### 5.3. Where Is SCIM Used?

**SCIM (System for Cross-domain Identity Management)** supports exchanging identity data between compatible systems. A typical deployment uses `/Users` and `/Groups` resource endpoints to create/update users, groups, and memberships per provider capabilities.

A SCIM Group can be conceptually represented as:

~~~json
{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:Group"
  ],
  "displayName": "crm-support-hanoi",
  "members": [
    {
      "value": "user-scim-218",
      "type": "User"
    }
  ]
}
~~~

This JSON only illustrates the Group resource structure; `value` must be the appropriate identifier of the user in the target system. In practice, adding members typically uses create/update/PATCH APIs per provider capability, with specific sync and error-handling rules.

**SCIM does not equal SSO.** SCIM can create/disable accounts or update memberships, whereas SSO helps users authenticate into applications. An app with SSO yet lacking provisioning may still retain local accounts or separate groups requiring additional management.

## 6. Mover: Group Changes Must Remove Old Permissions Accurately

Mover occurs when Lan changes departments, regions, projects, roles, or contract duration. With group-based provisioning, the system must recalculate memberships and **effective permissions** after the event.

### 6.1. Branch Transfer Scenario

Lan transfers from Hanoi to Da Nang:

| State | Hanoi Group | Da Nang Group | Expected Effective Permissions |
|---|---|---|---:|
| Before Mover | Yes | No | View and handle data belonging to Hanoi |
| Proper post-Mover | No | Yes | Only permissions appropriate for Da Nang |
| Faulty post-Mover | Yes | Yes | Capable of accessing data in both regions |

An engine that only *adds* new groups without *removing* old ones accumulates permissions. This is **residual access**.

When genuine handover is needed, old permissions may be temporarily retained only with **justification, approval, narrow scope, and an expiration date**. Never leave `crm-support-hanoi` indefinitely out of fear of work disruption.

### 6.2. Groups Are Not the Sole Source of Permissions

Suppose Lan no longer belongs to the data-export group, yet a CRM administrator once granted her `export-all` directly. After Mover, removing membership is not enough: the direct grant can keep effective permission alive.

IAM must check:

- Direct memberships and memberships from nested groups.
- Whether a dynamic rule re-adds Lan to the group after manual removal.
- Local roles or other role mappings granting equivalent permissions.
- Groups/permissions from another tenant or integrated application.
- Tokens, sessions, or caches still reflecting old permissions.
- Active exceptions or JIT permissions.

Good reconciliation must identify **entitlement provenance**, not merely the group list in the IdP.

### 6.3. Segregation of Duties (SoD) Checks

Suppose the old role gave Lan permission to create payment requests, and the new role gives Lan approval rights. If policy requires separating these two duties, the workflow should not simply add `finance-approver` to Lan. *Segregation of Duties (SoD)* must be evaluated and resolved before conflicting permissions take effect.

Note: for some workflows, SoD must be enforced **at the transaction level**, e.g., a person cannot approve a request they created themselves, even if they hold both roles under an approved compensating control policy.

### 6.4. Application Ordering During Mover

There is no single grant/revoke ordering for every situation:

- Sensitive permissions with SoD conflicts: prioritize handling old permissions first or simultaneously per policy.
- Handovers needing operational continuity: a short overlap window with TTL and approval may be used.
- Connector fails mid-way: status must be **PARTIAL**, recording which app is out of sync and the handler.

Events must carry effective timestamps; changing groups immediately upon receiving a future Mover notice could allow data access before the new duties start.

## 7. Leaver: Disabling Identity and Revoking Related Access Paths

When Lan leaves employment, the system may remove Lan from `employee-base` and application groups or mark the identity inactive. However, **removing memberships does not automatically terminate all access capabilities**.

A Leaver process requires:

1. Verify the termination event and effective time from the authoritative source.
2. Block new sign-ins at IdP/SSO per policy.
3. Remove group rights, roles, and entitlements in applications; adjust accounts via SCIM/API if supported by the provider.
4. Locate direct grants, local accounts, and unsynchronized groups.
5. Revoke sessions, refresh tokens, API keys, and related credentials per each system's capabilities.
6. Transfer ownership of documents, workflows, and groups if Lan held an owner role.
7. Read back account state and effective permissions at each target; handle unconfirmed connectors.
8. Record evidence, final state, and open exceptions.

**Blocking the IdP account does not guarantee** all SaaS apps automatically kill active sessions. SCIM `active=false` (if implemented by the provider) usually represents disabling the account in the API sense, yet how sessions/tokens are affected still depends on the application.

Distinguish **disable** to block access from **delete** per data retention and dependency policies. Do not delete an account when data handover or evidence preservation is still required, unless governing policies and requirements dictate otherwise.

## 8. RBAC, ABAC, and Group-Based Provisioning

### 8.1. Groups as a Role-Assignment Vehicle for RBAC

**Role-Based Access Control (RBAC)** defines roles and permission sets; group membership can orchestrate role assignments.

~~~text
Group: crm-support-hanoi
  -> Target role: crm.support-agent
  -> Target scope: region=HN
  -> Allowed actions: ticket.read, ticket.update

Group: crm-report-viewer
  -> Target role: crm.report-reader
  -> Allowed actions: report.read
~~~

Values are examples; group names do not prove actual role mappings. IAM must own mapping configurations, govern updates, and detect obsolete mappings.

### 8.2. ABAC Is Not Merely Another Type of Dynamic Group

**Attribute-Based Access Control (ABAC)** decides based on subject, resource, action, and environment attributes. Example:

~~~text
ALLOW if:
  subject.status == "ACTIVE"
  AND subject.department == "customer-support"
  AND subject.region == resource.region
  AND action IN ["ticket.read", "ticket.update"]
  AND resource.classification != "restricted"

DENY if the above conditions are not satisfied
~~~

Important difference:

- **Dynamic group:** computes membership from attribute data at a point in time; membership may sync to SaaS and lag behind updates.
- **ABAC at API:** can evaluate the freshest attributes on every request if designed to do so, without necessarily needing a corresponding group for every data region.

The same organization may use dynamic groups to **provision accounts** and ABAC to **restrict data by tenant**. Do not create thousands of groups merely to replace data-level permission checks that can be enforced directly at the API.

### 8.3. Group-Based Authorization Does Not Skip API Checks

Suppose an employee is in group `crm-support-hanoi`. The API receives a request to view `customerId=987`, yet that record belongs to a different branch. If the API only checks group membership without checking the branch on the actual data, the employee can view out-of-scope information.

Thus, **groups/roles only supply part of the information**; the authorization enforcement point must check the actual action and resource along with applicable conditions.

## 9. Secure Design for Groups and Mappings

### 9.1. Naming Groups by Purpose and Permission Boundaries

Practical principles:

- Use names indicating application, environment, privilege level, and scope where appropriate.
- Maintain stable IDs; do not use display names as the sole key.
- Do not use a single `all-users-admin` group across multiple systems with different risk profiles.
- Separate **app-access-eligibility** groups from **sensitive-privilege** groups.
- Separate production and staging if trust/permission boundaries differ.
- Every mapping needs an owner, effective date, justification, and change process.

### 9.2. Avoiding Group Sprawl

**Group sprawl** is the rapid proliferation of groups with overlapping or ungoverned meanings. For example, a project creates `sales-read-2024`, `sales-read-v2`, and `sales-read-temp`, yet all three continue granting access after the project ends.

To reduce risk:

- Maintain a group and mapping catalog with owner, purpose, target, and review date.
- Apply a process for creating/changing/deleting groups; disallow arbitrary near-duplicate naming.
- Separate permanent job-function groups from TTL-bound exceptions.
- Detect empty groups, targetless groups, ownerless groups, or inactive groups.
- Before deleting a group, verify whether any application/dependency still uses it.

### 9.3. Controlling High-Privilege Groups

For groups granting admin rights, consider **Privileged Access Management (PAM)** or **Just-In-Time (JIT)**:

- Requester specifies task and usage duration.
- Access is approved per policy and specific scope.
- Add time-bound membership or activate the corresponding role only at the needed moment.
- Upon expiry, remove from group and revoke/verify actual sessions and permissions.
- Audit logs record who activated, when, which resources, and related actions.

Removing someone from a JIT group **does not prove** the privileged session has terminated at the target system.

### 9.4. Separating Duties in Group Management

Group creators, sensitive-group approvers, mapping configurators, and auditors may require separate roles. An admin with technical ability to edit memberships should not implicitly be allowed to grant themselves every privilege without controls.

## 10. SCIM and Target Applications: Limits to Design For Upfront

Not all connectors support groups in the same way.

| Scenario | Potential Issue | Handling |
|---|---|---|
| App accepts User but lacks Group support | Account created, membership out of sync | Use another role/API mapping or verified task |
| App only accepts designated groups | People in out-of-scope groups are not synced | Verify group/assignment list and users lacking accounts |
| Nested groups do not auto-flatten | Indirect members do not receive permissions | Compute effective membership at source if model and connector allow |
| Group is renamed | Name-based mapping drifts | Use stable IDs or govern mapping changes with readback |
| Local grants unmanaged by connector | Source group removed yet SaaS permissions remain | Review actual entitlements and handle out-of-connector rights |
| Tokens/sessions unrevoked | Account/role changed yet old sessions still work | Review revocation capability, token age, session controls, and verify |
| Provider applies asynchronously | API accepts command yet permissions haven't updated | Use pending state, retry/backoff, and reconciliation |
| Connector rate/batch limits | Errors during bulk updates | Queues, batching, quota control, bounded retries, and alerts |

Some systems use "group push" as a group-object sync flow, while others use **assignment groups** solely to select users for provisioning. These two mechanisms are not automatically equivalent. Verify explicitly **which groups create accounts, which sync to targets, and which actually assign roles**.

### 10.1. Do Not Sync Permissions When the Source Is Unreliable

When HRIS changes an attribute from `region=HN` to empty, do not immediately default to `ALL` regions. A missing value may require holding `PENDING_REVIEW`, applying a deny policy for sensitive rights, or demanding source verification. Behavior must be designed upfront and consistently, especially for dynamic groups governing large data access.

### 10.2. Handling Duplicate and Out-of-Order Events

Suppose a Mover event transferring Lan to Da Nang arrives after a Leaver event due to queue delay. If the system runs the stale Mover to add `crm-support-danang`, the revoked account might be re-granted access.

Requirements:

- Event ID, effective time, and identity state version.
- Rule forbidding granting access to a terminated identity unless a valid reinstatement workflow exists.
- Idempotency so duplicate events do not double-add groups or create duplicate accounts.
- Check current state before retrying stale requests.
- Readback at target after each sync wave.

## 11. End-to-End Example: An Employee Moving Through Joiner–Mover–Leaver

Suppose the company has three groups:

~~~text
app-crm-users
crm-support-hanoi
crm-support-danang
~~~

Rule: support staff use CRM; data permissions depend on the assigned branch.

### 11.1. Joiner

**Event:** On December 1, Lan starts working at the Hanoi branch.

- HR source emits identity `emp-0218`, `department=support`, `region=HN`, `status=active` on the effective date.
- Policy places Lan into `app-crm-users` and `crm-support-hanoi`.
- Connector creates CRM account if absent, syncing groups/roles per app capability.
- IAM reconciles that Lan can handle Hanoi tickets and cannot read Da Nang tickets.

### 11.2. Mover

**Event:** On March 1, Lan transfers to Da Nang.

| Phase | app-crm-users | crm-support-hanoi | crm-support-danang |
|---|---|---|---|
| Before Mover | Yes | Yes | No |
| Target state | Yes | No | Yes |
| If error handling fails | Yes | Yes | Yes |

The correct process removes Hanoi membership, grants Da Nang, verifies permissions via API, and resolves caches/tokens carrying old permission data if any. The CRM account persists because Lan continues needing the application.

### 11.3. Leaver

**Event:** On May 15, Lan's contract ends.

- Identity transitions to an invalid/terminated state.
- System revokes memberships, disables the CRM account per policy and connector.
- Verify no local grants, sessions, or tokens preserve out-of-policy access paths.
- Reconcile all applications Lan previously used, not just CRM.
- Persist evidence keyed by event ID and accountable handler.

### 11.4. Verification Results Matrix

| Check | Expected | What to Verify |
|---|---|---|
| Post-Joiner | Has CRM account | Exactly one account bound to `emp-0218` exists |
| Post-Joiner | Only Hanoi regional rights | API permissions do not cross tenant/region |
| Post-Mover | No Hanoi rights remaining | Membership and related direct grants removed |
| Post-Mover | Has Da Nang rights | New rights granted and permit valid operations |
| Post-Leaver | No CRM access remaining | Account, sessions/tokens, and local permissions per system capabilities |
| Post-Leaver | Audit trail exists | Event, commands, approver, results, and readback |

## 12. Group-Based Account Provisioning for Applications and Service Accounts

Groups are commonly associated with human users, yet some systems also manage service accounts or workload principals using groups/roles to grant permissions. Authoritative sources must be clearly defined:

- Employees get lifecycle events from HRIS.
- Service principals get events from application catalogs, deployments, CI/CD, or workload-owning systems.
- Users and service principals should not arbitrarily share high-privilege groups.
- Each service account needs a technical/business owner, purpose, and review date.
- When a service promotes from staging to production, evaluate groups/roles and trust along environment boundaries.
- When a service is decommissioned, revoke groups, API keys, secrets, certificates, and remaining target permissions.

Groups granting permissions to workloads should restrict resources and durations to actual needs. A **service account** without human sign-in can still accumulate permissions and become a target if credentials leak.

## 13. Auditing and Reconciling Group-Based Permissions

### 13.1. Permission Sources Must Be Traceable

When an auditor asks "Why does Lan have the `crm.export` permission?", an ideal system can answer:

- Which identity Lan is and whether she is currently in a valid state.
- From which group, attribute, or approval the permission was granted.
- Who manages that group and which mapping rule produced the entitlement.
- When the permission originated and whether it expires.
- Which target system confirmed the permission was granted.
- Whether alternative grant paths exist, such as direct assignments or nested memberships.

Do not store raw secrets, raw tokens, or unnecessary personal data in logs solely for audit purposes.

### 13.2. Example Group Change Record

~~~json
{
  "eventId": "iam-group-2026-0251",
  "identityId": "emp-0218",
  "eventType": "GROUP_MEMBERSHIP_REMOVED",
  "groupId": "grp-crm-support-hanoi",
  "trigger": "MOVER_REGION_CHANGE",
  "effectiveAt": "2026-12-01T08:00:00+07:00",
  "policyVersion": "crm-group-policy-v4",
  "targetApplication": "crm",
  "executionStatus": "SUCCESS",
  "verificationStatus": "PENDING_TARGET_READBACK",
  "correlationId": "CHG-6219"
}
~~~

This is an **illustrative schema**. `executionStatus=SUCCESS` only reflects that the operation ran; `verificationStatus` remains pending until evidence of actual permissions at CRM is obtained. Do not mark `CONFIRMED_REVOKED` without reconciling.

### 13.3. Effectiveness Metrics

| Metric | Meaning | Measurement Mistake |
|---|---|---|
| On-time user provisioning rate | Joiners have needed accounts/rights by effective date | Measuring only "request sent" without checking app |
| Group permission revocation time | From Mover/Leaver effective time until verified | Using source group deletion time as completion time |
| Residual entitlements count | Target permissions lacking current justification | Ignoring direct grants, nested groups, local accounts |
| Ownered mapping rate | Group-to-target mappings under governance | Counting named groups without checking owners |
| Unresolved expired exceptions | Temporary grants persisting past expiry | Failing to distinguish approved from actually revoked |
| Sync rate with readback | Connector changed successfully and target verified | Counting API response as final state |
| Purposeless/ownerless groups | Sign of group sprawl | Deleting immediately without checking dependencies |

Set timing targets according to resource sensitivity and organizational regulations, rather than assuming one SLA fits all permission types.

## 14. Common Failure Scenarios

### 14.1. User Removed from Group Yet Still Views Data

**Possible causes:** nested membership, direct grant, local role, stale token, or cache.  
**Handling:** identify permission provenance, compute effective membership, query permissions at the application, handle sessions, and verify actions are denied when no longer valid.

### 14.2. Group Member Created Without an Account

**Possible causes:** group only assigns roles and is outside application assignment scope; connector failed or app does not support user provisioning.  
**Handling:** check group mappings, assignment scope, SCIM/API responses, and target user status. Do not equate group membership with an account having been created.

### 14.3. Re-Added to Old Group After Branch Transfer

**Possible causes:** dynamic rule reading un-updated HRIS data, attribute cache, or another membership assignment source remains.  
**Handling:** investigate source of truth and event ordering; fix rule and reconcile permissions once source data stabilizes.

### 14.4. Permissions Re-Granted After User Left

**Possible causes:** job retried stale Joiner/Mover event, events arrived out of order, or rule ignores Leaver state.  
**Handling:** use event versions, policy blocking grants to terminated identities, and target account readback.

### 14.5. Group Granting App Admin Rights Lacks Clear Ownership

**Cause:** group created ad hoc, owner changed roles, or project ended.  
**Handling:** verify purpose and owner, review members, apply least privilege, apply PAM/JIT if appropriate, and decommission unneeded groups.

## 15. Self-Check Exercises

**Scenario A:** A new employee is in the `app-finance-users` group yet cannot read reports. Has provisioning completely failed?

**Hint:** Not necessarily. The account may have been created properly while the report-reader role/entitlement was not yet granted or synced. Check both account and permissions at the target system.

**Scenario B:** After transferring departments, a user was removed from the `sales` group yet can still export sales reports.

**Hint:** Check nested groups, direct grants, internal roles, tokens, and sessions. Concluding revocation solely from the source group is insufficient.

**Scenario C:** A dynamic group pulls `department=finance` from an attribute users can update themselves.

**Hint:** This is an attribute-source vulnerability: sensitive permissions can be self-granted. Attributes serving as IAM grounds require authoritative sources and change controls.

**Scenario D:** IAM sends a SCIM group-addition command successfully, yet the app does not show membership after two minutes.

**Hint:** Do not mark complete from the command-dispatch response. Check asynchronous behavior, retry appropriately, read back target state, and accurately reflect PENDING/PARTIAL.

**Scenario E:** A bot exercises production permissions based on a group originally meant for employees.

**Hint:** Evaluate separating groups and principals by workload, owner, environment, TTL/credentials, auditing, and dedicated lifecycle triggers.

## 16. Group-Based Provisioning Deployment Checklist

Before deploying a new flow, check the following questions:

1. **Identity sources:** Which HRIS/contract/workload catalog is authoritative and supplies stable IDs?
2. **Group semantics:** Is the group used to create accounts, sync memberships, or grant roles? Are they clearly distinguished?
3. **Ownership:** Who owns groups, mappings, and target entitlements; who approves sensitive permissions?
4. **Membership:** How are static/dynamic/nested groups computed and are attributes trustworthy?
5. **Effective dates:** Do Joiner, Mover, and Leaver update memberships at the exact effective times?
6. **RBAC/ABAC:** Where are roles/permissions and resource conditions enforced?
7. **Least privilege/SoD:** Do groups over-grant permissions or create segregation-of-duties conflicts?
8. **SSO/SCIM:** Are authentication, user provisioning, and group sync properly separated by function?
9. **Connectors:** Does the target system support required groups, nested memberships, and role mappings?
10. **Residual access:** Have direct grants, local roles, credentials, tokens, sessions, and alternative grant paths been checked?
11. **Sync errors:** Are idempotency, event ordering, retries, PENDING/PARTIAL states, and escalation in place?
12. **Readback:** Have actual account states and permissions at each target been verified?
13. **Audit:** Can events, policies, approvals, groups, connectors, and final outcomes be traced?
14. **Reviews:** Is there a schedule to review groups/mappings, owners, and expired exceptions?

**Remember:** Group-based provisioning uses **membership as an orchestration signal for accounts and permissions**, automating IAM along the **Joiner–Mover–Leaver** lifecycle. Security relies on authoritative identity sources, clearly defined groups/mappings, properly scoped RBAC/ABAC, coordination across IdP–SCIM–applications, and **actual-permission reconciliation**. Every group addition requires justification; every role change or relationship termination must locate and revoke residual access outside groups as well.
