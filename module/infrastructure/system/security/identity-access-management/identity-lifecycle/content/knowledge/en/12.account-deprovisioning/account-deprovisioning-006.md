# Revoking Group Membership in Account Deprovisioning

In **Identity and Access Management (IAM)**, **revoking group membership** is the operation of removing the membership relationship between a subject or account and a group when that relationship is no longer valid. Groups can be used to organize users, grant application access, map to roles, or apply policies. Therefore, leaving a group is often a critical step of **account deprovisioning**, especially when an employee changes roles or resigns.

For example, an employee belonging to the `prod-deployers` group is permitted to deploy applications to the production environment. When transferring from operations to analytics, that person must be removed from the deployment group. If the system only updates their title in the HRIS while forgetting to revoke membership in the directory, application, or cloud platform, deployment access may persist. Conversely, accidentally removing the shared `all-employees` group may cause active employees to lose essential services.

This lesson belongs to the **Account deprovisioning** chapter of the identity lifecycle management module under **Joiner–Mover–Leaver (JML)**. It focuses on determining **which group to remove, which source is authoritative, where to perform removal, how to verify actual permissions were lost**, and how to store evidence. The workflow connects HRIS, IdP/Directory, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and the goal of reducing **residual access**.

## 1. Understanding Group Membership Relationships

A group membership is a relationship where **a member belongs to a group**. The member may be a user account, directory object, or sometimes another group, depending on system capabilities. This relationship is commonly used to simplify administration, yet **membership does not equal permission**: permissions may be mapped from groups to roles, policies, or resources across multiple layers.

| Term | Meaning | Example |
| --- | --- | --- |
| **Identity** | Record representing an IAM-managed subject. | `person-2048` represents employee Minh. |
| **Account** | Object in a specific directory/application. | `idp-user-581`, `git-user-902`. |
| **Group** | Collection of members per system governance rules. | `ops-prod-deployers`. |
| **Direct membership** | Member assigned directly to the group. | User Minh is added to `ops-prod-deployers`. |
| **Nested / Indirect membership** | Membership effective through a parent/child group, if supported. | Minh belongs to `ops-team`; that group belongs to `prod-deployers`. |
| **Dynamic group** | Membership computed from rules or attributes rather than updated via direct lists. | Anyone with `department=Finance` automatically belongs to `finance-users`. |
| **Entitlement** | Unit of access grantable/revocable in an application or platform. | Role `production-deployer`. |
| **Group-to-role mapping** | Rule mapping a group to roles or permissions. | `ops-prod-deployers` → `cloud:deploy`. |
| **Effective access** | Actual effective permissions after evaluating all grant paths and policy checks. | Minh can still deploy via a direct role despite leaving the group. |

**Revoking membership** removes a specific membership relationship. It differs from **deleting a group**, **deleting an account**, **disabling an account**, or **revoking all sessions/tokens**. Those measures may need coordination during Leaver or high-risk cases, but each action has its own object, scope, and evidence.

### 1.1. Four Outcomes to Distinguish

Suppose IAM decides to remove Minh from `prod-deployers`:

1. **Decision:** policy/owner determines membership is no longer valid.
2. **Execution:** the system sends the remove-membership command to the right directory or application.
3. **Observed membership:** read back and confirm Minh is no longer a member under the relationship type to remove.
4. **Effective access:** verify Minh can no longer deploy to production via other permission paths within revocation scope.

A successful API response in step 2 **does not automatically prove** steps 3 and 4 are met. If only the IdP group is updated while the target stores roles separately, revocation must continue at the application. If permissions are embedded in a time-bound token or session, access may remain valid for some duration even after membership disappears.

## 2. Which Groups May Require Revocation?

Groups are not just "groups of people in a directory." Each type can carry different governance authority and consequences:

| Group Type | Example | Common Impact on Member Removal |
| --- | --- | --- |
| **Organizational/unit group** | `department-operations` | Updates distribution lists, app groups, or internal departmental permissions. |
| **App-granting group** | `crm-sales-users` | May remove CRM access or group-assigned licenses. |
| **Privileged group** | `production-admins` | May revoke administrative/deploy rights or sensitive functions. |
| **Resource group** | `data-finance-readers` | May remove read permissions on scoped data. |
| **Project group** | `project-alpha-members` | Ends access to project repositories, environments, or data. |
| **Security/conditional-access group** | `high-assurance-users` | May affect authentication or other policies; do not assume it is merely a business role. |
| **Cloud IAM group** | `cloud-platform-operators` | May stop policy inheritance in an account/project/subscription. |
| **Service account group** | `etl-readers` | May alter workload permissions; assess operational impact. |

**Principle:** do not judge risk solely by group name. Know the **group ID, owning system, members, granted permissions, nested groups, and dependent applications**. Two identically named groups across two tenants can be completely different.

### 2.1. Direct Relationships and Indirect Permissions

~~~mermaid
flowchart LR
    U["Account Minh"] -->|Direct member| T["ops-team"]
    T -->|Nested member| P["prod-deployers"]
    P -->|Maps to| R["Role production-deploy"]
    U -->|Other direct grant| X["Role production-deploy"]
    R --> A["Production Application"]
    X --> A
~~~

In the diagram, **removing Minh from `ops-team`** may cut the permission path through the nested group, yet the **direct grant** remains. **Removing Minh from `prod-deployers`** may have no effect if Minh was never directly assigned to that group and instead inherited membership via `ops-team`. Operators must locate the exact relationship edges creating the permissions.

Some platforms do not support nested groups, or do not propagate nested memberships to applications during SSO/provisioning. Before writing revocation logic, verify **each system's actual membership semantics**, including whether nested groups affect authorization or are merely for display.

### 2.2. Dynamic Groups Require Changing Attribute Sources

For **dynamic** groups based on a condition like `department == "Operations"`, directly clicking "remove member" in the UI may not be supported, or membership will reappear after the next recalculation. When a Mover transfers to Finance, the correct flow is usually:

1. HRIS or the authoritative business source updates `department` at the effective event.
2. Directory/IdP receives the new attribute over a trusted sync channel.
3. The dynamic-group engine re-evaluates and drops the member from the old group.
4. IAM verifies membership and effective permissions at dependent applications.

If the dynamic group uses other conditions that still qualify the person, investigate the **group policy** rather than creating ad-hoc exceptions conflicting with the attribute source. In emergencies, an access path may need immediate blocking via a supported mechanism while addressing the root cause of membership regeneration.

## 3. Revoking Group Membership Across Joiner–Mover–Leaver

### 3.1. Joiner: Fixing Misprovisioning or Canceling Pre-Start Requests

During Joiner, the system may prepare group memberships before an employee's start date. If the HR record is canceled, the effective date changes, or permissions were approved by mistake, IAM must **remove invalid memberships** and verify no entitlements remain active. The fact that a new account has never logged in does not guarantee a group has not granted access.

For repeated provisioning events, the system must prevent adding/removing memberships wrongly due to race conditions: for example, an old workflow granting `app-users` after the request was canceled. Compare against the latest desired state and source version rather than blindly re-running tasks from stale events.

### 3.2. Mover: Removing Groups Tied to the Old Role

Mover is typically the clearest scenario of membership change:

- Employee moves from **Operations** to **Finance**.
- Identity and login account may remain unchanged.
- Common group `all-employees` remains valid.
- Group `ops-prod-deployers` must be removed if duties ended.
- Group `finance-report-readers` may be granted if eligible.

The process must explicitly classify groups into **KEEP**, **REMOVE**, and **GRANT**, including memberships granted from projects or still-valid time-bound exceptions. If a person holds **two valid concurrent assignments**, do not automatically remove groups needed by the remaining assignment.

**SoD (Segregation of Duties)** is especially critical when old and new groups form conflicting permission combinations. For instance, someone gaining **payment approval** rights should not simultaneously hold **payment creation** rights in the same scope if policy prohibits it. Verifying revocation of the old group before activating the new group may be required.

### 3.3. Leaver: Group Revocation Must Accompany Access Blocking

When a user leaves the organization, removing group memberships reduces residual access and cleans up account state. However, for risky Leavers, **waiting to remove every group before disabling login paths** may be inappropriate. Processes typically prioritize blocking required access methods per policy timing, then handling detailed entitlements and memberships at each target.

| Action | Goal | What to Verify |
| --- | --- | --- |
| **Disable / block account** | Stop access capability via account per supported mechanism. | Account is disabled in every relevant system; local accounts are not missed. |
| **Remove group membership** | Remove roles and permissions inherited from groups. | Membership edge is genuinely gone; effective access re-evaluated. |
| **Revoke token/credential/session** | Reduce remaining valid access paths after account/group changes. | Tokens, sessions, or credentials handled per target mechanism and policy. |
| **Delete / retain account data** | Clean up and retain records per regulations. | Critical data handed over/retained/deleted under proper authority. |

**SSO does not automatically revoke group memberships across all applications.** The IdP may block new logins, yet an app with its own established sessions, API keys, or local passwords may continue working. Offboarding completion must rely on **actual state and verified access paths**, not just the count of updated groups.

### 3.4. Partners and Temporary Access

Contractors, vendors, and collaborators may belong to sponsor-backed groups with **expiration dates** different from full-time employees. When a contract or project ends, IAM must remove corresponding memberships even if the partner account remains active for another valid relationship.

For time-bound access, store expiration timestamps and have revocation/reconciliation jobs. If a user needs an extension, a new decision must be approved; never keep group memberships forever merely because operators have not received a removal ticket.

## 4. Identifying the Exact Membership to Revoke

An operation targeting the wrong object can cause a user to lose needed permissions or retain sensitive access. Before removal, distinguish four identifiers:

| Component | Example | Why It Is Needed |
| --- | --- | --- |
| **IAM identity ID** | `person-2048` | Links JML events to the right subject over time. |
| **Target account ID** | `idp-user-581` | Identifies the exact account in the group-managing system. |
| **Target group ID** | `group-ops-deploy-12` | Identifies the exact group; display names can change or collide. |
| **Relationship / grant source** | `HR_ROLE`, `PROJECT`, `APPROVED_EXCEPTION` | Explains why the account belongs to the group and whether other relationships remain valid. |

**Employee number, username, and email** can assist lookup, but should not be the sole execution key without a data contract guaranteeing stability and unique scope. Across multiple tenants or applications, use the tuple **provider/tenant + account ID + group ID** to avoid wrong removals.

### 4.1. Desired State vs. Observed State

Suppose at Mover time there are:

- `C`: actual memberships discovered on a target within management scope.
- `D`: desired memberships based on roles, active projects, and approved exceptions.
- `R = C − D`: memberships no longer valid that must be evaluated for removal.
- `K = C ∩ D`: memberships to retain.
- `G = D − C`: valid missing memberships that may need granting.

This is a **conceptual model**, not an unconditional "delete all differences" rule. Evaluate **ownership, grant source, data trustworthiness, mandatory system groups, and effective permissions from multiple engagements**. Groups outside IAM control or justified emergency permissions must enter a policy review workflow before modification.

| Group | Observed Membership | Desired State After Mover | Handling Approach |
| --- | --- | --- | --- |
| `all-employees` | Yes | Yes | Keep. |
| `ops-prod-deployers` | Yes | No | Remove and verify deploy rights are lost. |
| `finance-readers` | No | Yes after approval/policy | Grant at the proper time. |
| `incident-response` | Yes via temporary assignment | Valid until expiration date | Keep until deadline, then revoke with evidence. |
| `cloud-admins` | Yes via another nested group | No remaining basis | Locate and remove the actual membership path creating the permission. |

### 4.2. Preflight Questions Before Execution

1. **Is the source event effective yet?** Is the decision from HRIS/IGA, access review, or application owner authoritative?
2. **Is it the right account?** Are there duplicate usernames, changed emails, new accounts, or unlinked multi-accounts?
3. **Is it the right group?** Have Group ID, tenant, application, and group type been verified?
4. **Why does this membership exist?** Did it come from an old business role, project, direct permission, or dynamic-group rule?
5. **Is there any reason to keep it?** Another assignment, exception request, or approved temporary permission?
6. **What permissions does the group grant?** Does it involve administrative rights, financial rights, SoD, or critical resources?
7. **Who has authority to remove it?** Are there an owner, change process, and accountable party for outcomes?
8. **How does the target application behave?** Does it have SCIM, directory APIs, manual UI, nested groups, or propagation delay?

Do not interpret **Leaver-driven membership removal** as a request that must wait for provisioning-style access approvals like Joiner; the process must be fast enough to block risk while still authenticating the source event and logging the decision trail.

## 5. End-to-End Group Membership Revocation Process

~~~mermaid
flowchart TD
    SRC["HRIS / access review / approved request"] --> CHECK["Verify identity, effective time, source"]
    CHECK --> DESIRED["Compute desired membership from roles, assignments, exceptions"]
    DESIRED --> GRAPH["Inspect direct/nested/dynamic memberships and effective access"]
    GRAPH --> DEC{"Any permissions to revoke?"}
    DEC -->|No| NOOP["Record justified NO_CHANGE"]
    DEC -->|Yes| PLAN["Select exact target, group ID, and edge to remove"]
    PLAN --> EXEC["SCIM / API / Directory / Manual UI"]
    EXEC --> OBS["Read back membership and effective access"]
    OBS --> MATCH{"Desired and observed match?"}
    MATCH -->|No| FIX["Alert, owner, retry/remediate"]
    FIX --> OBS
    MATCH -->|Yes| DONE["Store evidence and complete workflow"]
~~~

### Step 1 — Receive Request and Determine Effective Time

Sources may be a **Leaver event** from HRIS, a **Mover event**, **access review/recertification** results, an application owner request, or temporary-access expiration. Record **event ID, version, effectiveAt, subject identity, reason, and authority**.

If HR announces an employee role change on 01/12 while recording the decision on 25/11, removing groups for the old role must follow the **effective timestamp** and policy conditions. For high risk, supplemental controls may apply per valid decision; do not arbitrarily use event-received date as the enforcement date.

### Step 2 — Resolve Account and Group by ID

Query **identity–account binding** to locate accounts in directory/IdP and relevant applications. Identify groups by ID within the exact system. Do not match merely on the name `Operations`: multiple tenants may share that name, or the group may have been renamed.

If an ownerless, misassigned, or unlinked account is detected, route it into **account reconciliation / identity correlation**. For Leaver cases requiring rapid locking, apply access-blocking measures per policy while resolving correlation.

### Step 3 — Analyze Membership Source and Grant Path

Check whether the account is assigned directly, via nested groups, dynamic groups, groups synced from another system, or application-level permissions. For dynamic groups, the process usually needs to **fix the source attribute or rule** and wait for membership recalculation. For nested groups, locate the exact relationship creating the permission path to remove.

Also check **direct grants** or roles assigned outside groups. Access governance aims to ensure **no out-of-policy permissions remain**, not merely a clean-looking group list on one screen.

### Step 4 — Plan Revocation and SoD Controls

The plan should state:

- Account ID, group ID, target system/tenant, and operation to execute.
- Memberships to remove, effective timestamp, and fast-removal requirements if risky.
- Other permissions to keep due to valid assignments, approved exceptions, or system conditions.
- Executor/owner, method (SCIM/API/UI), expected state, and verification method.
- Coordination steps if the group affects sessions, application roles, cloud policies, or privileged access.

If Mover creates an **SoD conflict** between old/new roles, sequence execution per policy—for example, removing and verifying old payment-creation rights before activating new payment-approval rights.

### Step 5 — Remove Membership at the Authoritative Location

Execute via **directory API**, **SCIM**, **custom API**, IdP UI, or application admin UI per actual support. If a group is managed by a sync source system, deleting directly on the target may get overwritten; update the **authoritative source**.

Avoid sweeping actions like "delete entire group" when the target is a single member. Do not replace the entire member list to remove one relationship without concurrency control, as it may accidentally overwrite someone else's updates.

### Step 6 — Readback and Verify Effective Permissions

After the tool returns a response:

1. **Read back the group** or membership relationship at the authoritative control source.
2. Check whether **nested/dynamic memberships** still place the person into the same permission.
3. Verify the **target application** received the change and removed the corresponding role, if the app maintains its own membership copy.
4. Evaluate whether existing **sessions/tokens/credentials** can continue exercising old permissions.
5. Compare **desired state** and **observed/effective access**, recording verification timestamp.

If some systems process asynchronously, mark **PENDING_VERIFICATION** and track until convergence or deadline expiration. Never declare revocation complete immediately simply because the request returned HTTP success.

### Step 7 — Handle Discrepancies and Store Evidence

If membership persists, access remains effective, or the API errors, the workflow must have an accountable assignee and deadline commensurate with risk. Retry tasks must be safe against replay while preventing stale grant events from restoring removed memberships.

Upon completion, retain auditable data: **who/which source decided, who executed, which group, which account, when, what response, whether effective permissions remain, and who verified**.

## 6. Revoking Membership via SCIM 2.0

**SCIM (System for Cross-domain Identity Management)** provides a standard protocol and resource model for user/group provisioning. For **Group**, the `members` attribute represents the member list per schema/provider capability. When the target application supports **PATCH Group** and `members` filtering, IAM can send a **Remove** operation to that group.

### 6.1. SCIM PATCH: Removing Exactly One Member

Illustrative example: IdP/IAM has identified the SCIM user at the app with **User.id = `u-2819`**, and the group to modify has **Group.id = `g-ops-42`**. A request may look like:

~~~http
PATCH /scim/v2/Groups/g-ops-42 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/scim+json

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "remove",
      "path": "members[value eq \"u-2819\"]"
    }
  ]
}
~~~

The example uses the member **SCIM PATCH filter** syntax. Actual IDs are managed by the service provider, and endpoints/PATCH capabilities are advertised per provider. Some services have implementation limits or require different membership update methods; clients must verify schemas, capabilities, and error behavior before integrating.

**Do not confuse three ID types:**

- `identityId` in IAM identifies the internal person/workload.
- `User.id` at the SCIM provider identifies the User resource of **that specific provider**.
- `Group.id` at the SCIM provider identifies the Group resource to update.

Do not substitute email or employee number for `User.id` in the filter if the provider stores member values by SCIM resource ID. If the client has only `externalId` or username, resolve the exact **account mapping** before PATCHing.

### 6.2. Reading Back the Group After PATCH

When the provider accepts PATCH, the result may be a standard success response depending on how resource representation is configured. A subsequent verification step is calling **GET Group** and inspecting `members`:

~~~http
GET /scim/v2/Groups/g-ops-42 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/scim+json
~~~

An illustrative response when the group retains one other member:

~~~json
{
  "schemas": ["urn:ietf:params:scim:schemas:core:2.0:Group"],
  "id": "g-ops-42",
  "displayName": "ops-prod-deployers",
  "members": [
    {
      "value": "u-9100",
      "type": "User"
    }
  ]
}
~~~

Here user `u-2819` is absent from the list. **This is a readback of one group relationship**; it does not yet prove the user has lost all production access: there may be another group, a directly granted role, an old token, or an entitlement in a system outside SCIM.

### 6.3. Caution When Using PUT / Replacing the List

Some APIs require sending the entire new member list. If two administrators edit a group concurrently and one sends a stale snapshot, they may accidentally **re-add a just-removed member** or **remove someone else's newly added member**. When replacement is required:

1. Read the current version and membership.
2. Compute the new list on that exact version.
3. Use conditional write mechanisms such as **ETag/`If-Match` if supported by the provider**, or equivalent locking/coordination.
4. Upon detecting concurrent modification, re-read and recompute the operation rather than blindly overwriting.
5. Read back and reconcile after writing.

Do not assume every SCIM provider supports PATCH operations, ETag, member filtering, or pagination in the same way. An integration must include **actual capability testing** and fallback handling when the API lacks features.

### 6.4. SCIM and SSO Solve Two Different Problems

**SCIM** controls User/Group resource state in target applications. **SSO** via SAML/OIDC lets applications rely on IdP authentication results. When membership changes, SSO may emit updated group claims at the next authentication/token issuance, yet **SSO by itself does not guarantee groups inside the application have been removed**.

For systems relying purely on group claims in tokens, understand **token lifetime**, how the application checks permissions, and when claims are refreshed. For systems storing local groups via SCIM, ensure Group membership synchronization actually succeeds. Both patterns can coexist and introduce different propagation latencies and permission paths.

## 7. Manual Member Removal When SCIM Is Unavailable

Many legacy systems allow removing group membership only via UI or proprietary admin tools. Manual workflows still require **consistency with desired state** and evidence:

| Step | Content | Evidence |
| --- | --- | --- |
| **1. Ticket** | Receive verified Mover/Leaver/review request; know account, group, and effective date. | Request ID, identity ID, approval/policy, effective time. |
| **2. Confirm target** | Look up exact tenant, group ID, and account ID; distinguish direct vs. nested membership. | Pre-action account/group lookup snapshot or record. |
| **3. Execute** | Authorized admin removes the right member; does not delete whole group. | Admin actor, audit event, timestamp, UI/API result. |
| **4. Verify** | Re-read actual member list/permissions from a trusted source. | Post-action snapshot, target account/group ID, reviewer if needed. |
| **5. Complete** | Update IAM inventory, close ticket once mandatory permissions are revoked. | Workflow status, verification timestamp, owner. |

For sensitive permissions, **separation of duties** between requester/decider, operator, and verifier may be needed. Do not accept a chat message saying "removed from group" without account/group IDs and readback evidence as proof of completion.

If the UI returns a network error after clicking Save, **check target state before retrying**. Retrying must not alter a different group or inadvertently drop valid permissions. If interrupted mid-way, save state of completed items and pending targets.

## 8. Sync Lag, Sessions, Tokens, and Residual Access

For someone removed from a group at the IdP, multiple states may exist simultaneously:

| Layer | Possible Remaining State | How to Check / Remediate |
| --- | --- | --- |
| **HRIS/IGA** | New role is effective, but desired groups have not recalculated. | Check event processing, role/attributes, and policy version. |
| **Directory/IdP** | Group membership still stored or dynamic rule miscalculated. | Read back group/attributes, inspect direct/indirect membership. |
| **Provisioning connector** | Event queued, retry failing, wrong group mapping. | Monitor queues/jobs, responses, dead-letter, and remediation owner. |
| **Target application** | Local group/role unchanged or direct grant remains. | Re-read entitlements and account binding in app. |
| **SSO/token** | Old token/claim remains valid until expiration or revocation. | Evaluate token TTL, session revocation, and enforcement capability. |
| **Access policy/PDP** | Policy relies on cache, stale group data, or alternate permission path. | Verify how decisions refresh and check effective permissions. |
| **Independent credentials** | Personal access tokens, API keys, local passwords still make requests. | Manage credentials/login paths separately per risk level. |

**A group membership gone from the directory** does not mean every request carrying an old token will be rejected immediately. If the system uses JWTs containing scopes/claims from issuance time, access may persist depending on how the resource server checks. For apps with server-side sessions, group removal may take effect only at the next access or next login, depending on the product.

When revoking **privileged** access, IAM must determine whether to:

- Force re-authentication or terminate administrative sessions?
- Revoke/shorten lifetimes of tokens and refresh tokens where mechanisms support?
- Also remove direct roles, local accounts, or grants on target resources?
- Rotate keys/secrets the subject still controls or knows?

These actions must reflect **policy, risk, and technical capabilities of the target system**. Never claim they happen automatically merely because one group was updated.

## 9. Service Accounts, Privileged Groups, and Shared Groups

### 9.1. Service Accounts Have Their Own Lifecycles

A workload like `etl-exporter` may belong to the `report-readers` group to call an API. This account does not receive HRIS JML events directly, so it **must not be removed from all groups merely because its human owner resigns**. When the owner experiences Mover/Leaver:

1. Hand over owner or team accountable for operating the workload.
2. Review who has administrative access to the service account and its secrets.
3. Revoke personal permissions, tokens, or credentials the former person still controls if needed.
4. Determine which memberships the workload still requires based on purpose, resources, and least privilege.
5. When the workload retires, deprovision the account and group memberships per service lifecycle, then verify.

This avoids both mistakes: leaving an **orphaned service account** without an owner and accidentally disrupting services by removing valid technical permissions.

### 9.2. Privileged Groups Require Stricter Criteria

For groups like `cloud-admins`, `db-owners`, `production-deployers`, `security-operators`:

- Clear permission owner and grant/revocation conditions.
- Record history of who changed membership, approvals, and rationale.
- Search nested groups, inherited permissions, and direct grants outside groups.
- Inspect **PAM/JIT** (temporary privileged access), active sessions, and issued credentials.
- Check actual permissions on critical resources after removal.
- Track revocation latency by risk tier.

For **break-glass** or emergency accounts, do not arbitrarily remove memberships in ways that destroy system recovery capability if policy requires that account to exist. Dedicated procedures are required with owners, credential protection, usage limits, auditing, and post-event review.

### 9.3. Shared Groups and Shared Accounts Are Not the Same

A group having many members is normal. A **shared account** is a single account used jointly by multiple people, making it difficult to attribute actions to the right person. If a shared account belongs to a sensitive group, removing one individual from IAM may **not suffice** to prevent them from continuing to use the shared credential.

Prefer individual accounts; if a shared account must remain, a PAM broker, session checkout logging, time limits, and secret rotation when employment/delegation changes may be needed.

## 10. Auditing and Accountability for Group Revocation

An accountable workflow must distinguish **requester**, **decision authority**, **executor**, and **verifier**. If a SCIM connector uses a service account to send PATCH, the service account is the *technical actor*, not necessarily the authority that decided permissions.

| Evidence | Question Answered |
| --- | --- |
| Identity/account/group ID with tenant/target | Was the right person removed from the right group and where? |
| HR event, access review, or request ID | Why is the permission no longer valid? |
| Policy/version, approval/exception reference | Who or which policy made the decision? |
| `effectiveAt`, `attemptedAt`, `verifiedAt` | When was access supposed to end, when attempted, and when verified? |
| Connector job/API/UI audit event | Who/which tool executed it and with what result? |
| Direct/nested/dynamic membership path | Was the true membership source creating the permission found? |
| Target readback, entitlement snapshot, access check | Was effective access removed at the necessary layer? |
| Remediation ticket, owner, and completion evidence | Who fixed errors and what evidence supports closure? |

### 10.1. Example Revocation Event Data

The JSON below is an **internal illustrative schema**, not a mandatory SCIM or standard audit format:

~~~json
{
  "workflowId": "iam-revoke-group-2048",
  "sourceEventId": "hr-mover-2026-0142",
  "reason": "MOVER_ROLE_NO_LONGER_REQUIRES_GROUP",
  "identityId": "person-2048",
  "target": {
    "system": "CorporateIdP",
    "tenant": "company",
    "accountId": "idp-user-581",
    "groupId": "group-ops-deploy-12"
  },
  "authority": {
    "policyRef": "role-access-policy-v5",
    "desiredMember": false,
    "effectiveAt": "2026-09-01T00:00:00+07:00"
  },
  "execution": {
    "actor": "provisioning-connector",
    "operationId": "scim-patch-910",
    "result": "SUCCEEDED"
  },
  "verification": {
    "checkedAt": "2026-09-01T00:00:25+07:00",
    "directMembershipPresent": false,
    "effectivePrivilegedAccess": "NOT_PRESENT",
    "status": "VERIFIED"
  }
}
~~~

**Do not equate** `execution.result = SUCCEEDED` with `verification.status = VERIFIED`. Where permissions via nested groups or valid tokens have not yet been verified, represent the appropriate state—such as `PENDING_VERIFICATION` or `PENDING_REMEDIATION`—instead of recording `VERIFIED` without basis.

### 10.2. Protecting Audit Logs and Personal Data

The audit trail needs enough information to correlate events by **event ID, request ID, and target account/group ID** while minimizing copied personal data. Never log passwords, secrets, full access tokens, or refresh tokens. Synchronize clocks across systems, restrict read/edit permissions on logs, protect integrity, and apply retention per policy/law.

When investigating an incorrect group change, retain **before/after** history, actor, and rationale, even if the group or account is later renamed or deleted.

## 11. Handling Errors, Late Events, and Reappearing Permissions

### 11.1. Typical Failures

| Scenario | Possible Cause | Remediation |
| --- | --- | --- |
| API reports success, yet membership remains. | Reading cache, slow sync, wrong target updated, dynamic rule, or nested membership. | Inspect authoritative source, target ID, effective state, and convergence time. |
| Just-removed membership reappears automatically. | Old HR role still active or old provisioning job replayed. | Check desired state, event version, source/ownership, and idempotency. |
| Removed from IdP, yet app still has role. | Scheduled app sync, wrong mapping, or direct grant exists. | Read back app, execute deprovisioning at target, and check entitlements. |
| One member has multiple paths into the group. | Direct + nested or multiple assignments granting same access. | Find all valid paths; remove only permission sources no longer justified. |
| Worker/UI lacks permission to edit group. | Different group owner, limited admin scope. | Assign proper owner/operator and track SLA; do not use unapproved admin accounts. |
| HTTP timeout after PATCH. | Request may have executed while response was lost. | Read back state before retrying; avoid acting on assumed failure. |
| PUT overwrites another member's changes. | Writing list from stale snapshot, lacking concurrency control. | Use targeted PATCH or `If-Match`/ETag if available, then reconcile. |
| Leaver still uses old tokens/sessions. | Cached claims, unexpired tokens, or local credentials exist. | Inspect access paths and perform supplemental revocation per capability. |
| Shared group mistakenly removed on Mover. | Policy ignored another assignment or wrong group ID. | Restore via approved process, fix policy, and assess impact. |

### 11.2. Idempotency and Ordering

Suppose HRIS emits:

- **Event 41:** employee moves from Operations to Finance; must remove `ops-prod-deployers`.
- **Event 42:** employee gets a temporary operations assignment with log-read rights but no production deploy rights.

If a queue redelivers **Event 40** (old role) after Events 41/42 were applied, a connector processing purely in arrival order might re-grant the deploy group. IAM must:

1. Validate source, event identifier, and version/effective time.
2. Guard against duplicate execution while still allowing valid adjustments.
3. Before applying permissions, compute or verify **current desired state** for that assignment.
4. Prevent stale grant commands from overwriting newer revocation decisions.
5. When reconciliation detects a reappearing membership, alert and fix at the **source causing re-granting**.

**Idempotency** means repeating the same operation does not alter the desired outcome or cause erroneous side effects; **ordering** resolves the chronological sequence of business changes. Both properties are necessary, yet not synonymous.

### 11.3. A Stateful Workflow

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED: Mover / Leaver / Review
    REQUESTED --> VALIDATING
    VALIDATING --> NEEDS_REVIEW: Conflicting identity/group/source
    VALIDATING --> PLANNED: Valid decision
    NEEDS_REVIEW --> PLANNED: Resolved
    PLANNED --> EXECUTING: Effective time reached
    EXECUTING --> VERIFYING: Command sent/executed
    EXECUTING --> REMEDIATION: Error or unclear outcome
    VERIFYING --> VERIFIED: Membership and access compliant
    VERIFYING --> REMEDIATION: Unresolved discrepancy
    REMEDIATION --> VERIFYING: Retry/remediate + readback
    VERIFIED --> [*]
~~~

This is a **reference operational model**; individual products are not required to use these exact state names. Cases requiring no removal should record **NO_CHANGE_VERIFIED** or equivalent with justification, to avoid confusing "did not run" with "checked and no change needed."

## 12. End-to-End Scenario: Revoking Production Deployment Group

**Context:** Minh has identity `person-2048`, IdP account `idp-user-581`, and linked Git and cloud accounts. HRIS confirms Minh transfers from Operations Engineer to Analyst on 01/09. The old `ops-prod-deployers` permission must expire; Minh retains `all-employees` and will receive new report-reading permissions per policy.

### 12.1. Before and After State

| Permission / Grant Path | Before Mover | Desired After Mover | Action |
| --- | --- | --- | --- |
| `all-employees` in IdP | Member | Member | Keep. |
| `ops-prod-deployers` in IdP | Direct member | No | Remove membership. |
| `ops-team` → deploy group in cloud | Indirect member | No deploy permission | Locate and remove remaining active permission path via owner. |
| `git-release-maintainer` directly in Git | Yes | No | Revoke entitlement in Git. |
| `finance-report-readers` | No | Yes when eligible | Grant separately per policy/approval. |
| Refresh tokens or Git sessions | May exist | Must not sustain old permissions past allowed time | Check revocation capability and session policy. |

### 12.2. Execution Sequence

1. **25/08:** HRIS records Mover effective 01/09. IAM links exact identity and computes desired memberships.
2. **01/09:** IAM sends command to remove user from `ops-prod-deployers` via API/SCIM; IdP confirms group no longer contains user.
3. **01/09:** Cloud reconciliation discovers Minh still sits inside a nested group granting deploy permissions. Task is not yet treated as complete.
4. **01/09:** Cloud group owner removes the invalid membership path, checks actual role, and handles related sessions/tokens per policy.
5. **01/09:** Git still has a manually granted direct `release-maintainer` grant. IAM creates a deprovisioning ticket for the application owner to revoke it.
6. **After remediation:** IAM reads back IdP, cloud, and Git. Once old deployment permissions are no longer effective across known paths, workflow records `VERIFIED` and stores evidence.

**Lesson:** "Left one group" is an outcome at **one layer**. The final goal is ensuring **permissions without remaining basis are genuinely unusable** on resources within control scope.

### 12.3. Desired-State Implementation Pseudocode

~~~text
revokeGroupAccess(event):
    require authoritativeSourceAndValidEvent(event)
    identity = resolveVerifiedIdentity(event.subject)
    require correctEffectiveTimeAndVersion(event)

    if eventAlreadyApplied(event.id):
        return existingRecordedOutcome(event.id)

    desired = calculateApprovedMemberships(
        identity,
        allActiveAssignments(identity),
        validExceptions(identity),
        policyVersionFor(event)
    )

    observed = discoverRelevantMembershipsAndAccess(identity)
    candidates = findMembershipsNoLongerJustified(observed, desired)

    plan = resolveTargetsAndMembershipPaths(candidates)
    require noUnresolvedIdentityOrGroupConflict(plan)
    persistDecisionAndPlan(event, plan)

    for each targetAction in plan:
        executeSafeRemovalAtAuthoritativeTarget(targetAction)
        recordResultAndRetryIfNeeded(targetAction)

    latest = readbackMembershipsAndEffectiveAccess(plan)
    if latest conflicts with approvedDesiredAccess(identity):
        createAlertAndAssignRemediationOwner(event, latest)
        return PENDING_REMEDIATION

    recordVerifiedResult(event, latest)
    return VERIFIED
~~~

This is **pseudocode**, not production-ready code. Source/version semantics, multi-source memberships, nested/dynamic-group permissions, eventual consistency, retries, privileged access conditions, and verification depth per target must be explicitly defined. If a system cannot directly read effective permissions, the outcome must reflect **verification limitations** and approved compensating controls.

## 13. Measuring Group Membership Revocation Quality

| Metric | Suggested Definition | Common Measurement Pitfall |
| --- | --- | --- |
| **Revocation coverage** | Removable memberships with identified target owner and plan ÷ total memberships needing removal in scope. | Counting only IAM-visible groups, omitting unintegrated targets. |
| **Verified membership removal rate** | Removals confirmed by readback ÷ total due removals. | Treating HTTP success or ticket closure as verified. |
| **Effective access closure rate** | Cases where actual permissions are verified gone ÷ total cases needing verification in scope. | Ignoring nested groups, direct grants, sessions/tokens. |
| **Revocation latency** | Duration from policy-mandated revocation milestone until actual access is blocked. | Using ticket creation time instead of effective time. |
| **Membership reappearance rate** | Percentage of memberships re-granted after verified removal. | Failing to distinguish valid re-grants from stale events or drift. |
| **Stale privileged membership** | Privileged memberships lacking basis or past review due date. | Judging by group name rather than actual permissions. |
| **Remediation SLA** | Percentage of revocation errors resolved and verified within defined deadline. | Closing tickets as soon as retry starts. |

No single threshold fits every organization. For groups with production, financial, or sensitive-secret access, the risk of one residual membership can outweigh many ordinary memberships. Tier priority and monitoring scope by **actual permissions**.

## 14. Common Design Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Removing groups by display name instead of tenant-specific group ID. | Wrong group or wrong application affected. | Bind identity/account/group by ID and source. |
| Removing only direct membership when permissions come from nested group. | User still retains permissions. | Discover inheritance paths and remove the exact membership source granting permissions. |
| Manually deleting user from dynamic group. | User automatically reappears. | Update authoritative attributes/policies, then reconcile. |
| Assuming IdP group change means all apps changed. | Local roles, slow-syncing groups, or direct grants remain. | Read back each target and effective access. |
| Removing all groups on Mover without checking other assignments. | Breaks still-valid job access. | Compute desired state from all active engagements and exceptions. |
| Using PUT with stale member list without concurrency control. | Overwrites another admin's changes. | Targeted PATCH, version/ETag/`If-Match` if supported. |
| Not checking tokens/sessions when removing privileged groups. | Access may continue via old sessions. | Add session/token controls per risk and target capability. |
| Revoking service account permissions on HR owner event. | Disrupts valid workloads or orphans identities. | Separate human lifecycle, service lifecycle, and owner handover. |
| Connector fails yet workflow marks success. | Residual access goes unhandled. | Pending status, retry, owner, and verification. |
| Just-removed permission re-granted by old provisioning job. | Recurring residual access. | Idempotency, source event ordering, and reconciliation. |
| Logging only "remove succeeded." | Cannot prove effective access ended. | Log decision, execution, readback, and resource state. |

## 15. Operational Checklist and Exercises

### 15.1. Checklist Before Closing a Group Removal Task

- [ ] Valid JML/review/request event exists, with source and `effectiveAt` verified.
- [ ] Exact IAM identity, account ID, group ID, target, and tenant identified.
- [ ] Known whether membership is **direct, nested, or dynamic**, and where editing authority lies.
- [ ] Desired state computed from roles, projects, assignments, and active exceptions.
- [ ] Permissions needed by other engagements were not removed; SoD conflicts evaluated for Mover.
- [ ] Removal plan has owner, timeline, and privileged/emergency handling if needed.
- [ ] SCIM/API/UI executes against the exact relationship to remove; errors or timeouts handled safely.
- [ ] Readback verifies group membership at source and dependent applications.
- [ ] **Effective access** checked, including nested groups, direct grants, and tokens/sessions where relevant.
- [ ] Risk of membership reappearing via dynamic rules or old provisioning events addressed.
- [ ] Remaining errors have a remediation owner and deadline; no fake closures.
- [ ] Audit evidence stores decision, executor, target, timestamps, and verification outcome.

### 15.2. Scenario A — Nested Groups

An employee was removed directly from `cloud-admins` yet still holds cloud admin permissions through `platform-team`. Identify **which membership path still creates permissions**, what data to read in directory/cloud, and what evidence is required to confirm permission loss.

### 15.3. Scenario B — Department-Based Dynamic Group

HR confirms an employee transferred to Finance, yet `operations-users` still contains the account. An admin tries removing via UI, after which the account automatically reappears. Analyze **attribute source, rule, sync, and effective time**; propose a fix that avoids re-granting.

### 15.4. Scenario C — SCIM PATCH Succeeds, App Still Allows Deploy

SCIM returns success removing a user from a Group, and GET Group no longer lists the user. Yet the application still permits deployment. List possibilities such as **direct roles, nested memberships, local accounts, or old sessions/tokens** and how to check layer by layer.

### 15.5. Scenario D — Two Assignments

An engineer transferred out of Operations yet still supports an operations project for two weeks per approval. Determine which groups must be removed immediately, which may stay time-bound, and how to ensure SoD, owner, expiration, and readback after expiration.

### 15.6. Scenario E — Service Account Owner Resigns

A service account `etl-exporter` belongs to `analytics-readers`; the accountable employee just resigned. Should the workload's `analytics-readers` group be removed immediately? Distinguish **blocking personal access**, **owner handover**, **secret handling**, and **actual service permission lifecycle**.

**Key takeaway:** **Revoking group membership** modifies a permission-granting relationship that can span multiple IAM layers. Proper workflows start from a **valid decision source**, identify the **exact user/account, group, membership path, and effective timestamp**, execute via system-supported mechanisms, and then **read back the group and actual access rights**. Especially for Mover and Leaver, inspect **direct permissions, nested groups, dynamic groups, sessions/tokens, and non-IdP accounts** to minimize residual access, while maintaining complete audit evidence and accountable owners for discrepancy resolution.
