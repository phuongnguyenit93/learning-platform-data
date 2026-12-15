# Action Attributes in ABAC and IAM Identity Lifecycle Management

## 1. What Is an Action Attribute?

In **Attribute-Based Access Control (ABAC)**, the decision to permit or deny access is formed from **attributes of the subject, resource, action, and environment**, combined with approved policy rules.

**Action attributes** describe **what the subject is asking the system to perform**. This component enables the authorization checker to distinguish requests that appear similar on the surface yet carry vastly different meanings or risk levels.

For example, for a financial report:

- `report:read`: view report contents.
- `report:export`: export data to a file.
- `report:update`: edit contents.
- `report:delete`: delete the report.
- `report:approve`: approve the report.

Someone granted `report:read` does **not automatically** have `report:export` or `report:approve`. ABAC examines the **requested action** alongside other information to make a decision.

In the **Identity and Access Management (IAM)** identity lifecycle module, action attributes are also used when the system performs sensitive operations:

- Joiner: `identity:create`, `account:activate`, `role:assign`.
- Mover: `role:revoke`, `role:assign`, `identity:update_department`.
- Leaver: `account:disable`, `session:revoke`, `credential:revoke`.
- Operational administration: `group:add_member`, `group:remove_member`, `policy:update`.

**Key point:** an action attribute is neither an already-held permission nor the outcome of an operation. It is **input data interpreted and protected by the system** to determine whether the requested action is permitted to execute.

## 2. Place of Action Attributes in the ABAC Model

An access request can be modeled as:

```text
Request = {
  subject_attributes,
  resource_attributes,
  action_attributes,
  environment_attributes
}

Decision =
  evaluate(policy, Request)
  -> PERMIT | DENY | INDETERMINATE | NOT_APPLICABLE
```

The four attribute groups play distinct roles.

| Group | Question | Examples |
|---|---|---|
| **Subject** | Who is requesting? | `identity_id`, roles, department, employment status, tenant |
| **Resource / object** | Which object is affected? | `report_id`, owner, project, state, sensitivity |
| **Action** | What do they want to do with the object? | `report:read`, `report:export`, `invoice:approve` |
| **Environment** | Under what conditions? | Time, authentication level, device, network source, risk signals |

Example of employee An requesting to export report P1:

```text
Subject:
  id = I-1042
  status = ACTIVE
  roles = [project_report_viewer]
  assigned_project = P1

Resource:
  type = report
  project = P1
  classification = INTERNAL

Action:
  id = report:export
  effect = DATA_EGRESS

Environment:
  authn_assurance = MFA
  device_trusted = true
```

Even though An is a `project_report_viewer` and can read the report, the **data export** request may still be denied because the role lacks `report:export` or data policies prohibit taking content outside.

### 2.1. Action Attributes Do Not Stand Alone

An action like `delete` lacks full meaning without knowing **what object is being deleted**. Deleting a project tag versus deleting an entire project differ in risk, approval conditions, and blast radius.

The system must identify the **normalized action**, resource type, scope, and related constraints; it should not check only a `"delete"` string without knowing the business domain.

## 3. Distinguishing Action, Action Attribute, and Permission

Three concepts are frequently conflated.

| Concept | Meaning | Example |
|---|---|---|
| **Action** | The concrete operation being requested | Approving invoice 123 |
| **Action attribute** | Data describing that operation for policy evaluation | `action.id=invoice:approve`, `action.scope=single` |
| **Permission** | Allowed ability to perform a type of operation on a resource scope | `invoice:approve` for tenant A |
| **Entitlement** | Permission or assignment managed by a target system | Role `finance_approver` in SaaS |
| **Role** | Set of responsibilities, typically mapped to multiple permissions | `finance_approver` |
| **Policy** | Rule deciding PERMIT/DENY from attributes | Only an approver who did not create the invoice may approve |

A permission may share a similar name with an action ID, yet **holding a permission** is still insufficient when ABAC enforces further conditions on the requester, specific invoice, environment, and Separation of Duties (SoD).

Example:

```text
User has permission: invoice:approve

Requested action: invoice:approve
Resource: invoice-123

Additional constraints:
  user.tenant_id == invoice.tenant_id
  invoice.status == PENDING_APPROVAL
  invoice.created_by != user.id
  user.employment_status == ACTIVE
```

If the invoice was created by that same user, the final decision is **DENY** even though the role has been granted `invoice:approve`.

## 4. Common Action Attributes

Depending on the system, an action can be described by many fields. **There is no single mandatory set of fields for all ABAC systems**; this is a reference design.

| Attribute | Example | Purpose |
|---|---|---|
| `action.id` | `report:export` | Normalized business action identifier |
| `action.domain` | `report` | Partitions action groups |
| `action.operation` | `export` | Verb or operation type |
| `action.category` | `DATA_EGRESS` | Risk control category |
| `action.scope_type` | `SINGLE_RESOURCE` / `BULK` | Distinguishes single-item from bulk operations |
| `action.changes_entitlements` | `true` | Marks actions that can alter access rights |
| `action.is_privileged` | `true` | Identifies privileged operations per policy classification |
| `action.requires_approval` | `true` | Policy metadata on approval conditions |
| `action.is_reversible` | `false` | Assists control planning for hard-to-reverse operations |

**Not all of these fields are facts decided by the caller.** For example, `is_privileged`, `requires_approval`, and `is_reversible` must be determined from a **trusted catalogue/policy**, never accepting a `false` flag from the browser to bypass controls.

### 4.1. Action ID Is the Core Field

An action ID should:

- Carry **specific business meaning**, such as `customer:read` or `account:disable`.
- Be stable for use in policies, audits, and tests.
- Distinguish operations that carry different permission conditions.
- Not depend entirely on UI button names or function names in code.
- Be versioned or have compatibility rules when meaning changes.
- Have a clear policy owner and resource scope.

### 4.2. Risk Metadata Does Not Replace Evaluation Results

`action.category=PRIVILEGED` can prompt policies to require strong MFA or approval, yet that field alone **does not permit the operation**. The final decision must rely on **subject, resource, action, environment, and deny rules**.

## 5. Business Actions Are Not Synonymous with HTTP Methods

A common mistake is mapping:

- `GET = read`
- `POST = create`
- `PUT/PATCH = update`
- `DELETE = delete`

This mapping is only an HTTP protocol-level hint; it **is not sufficient for ABAC decisions**.

| API Request | HTTP Method | More Accurate Business Action |
|---|---|---|
| `GET /reports/42` | GET | `report:read` |
| `GET /reports/42/export` | GET | `report:export` |
| `POST /invoices/123/approve` | POST | `invoice:approve` |
| `POST /accounts/1042/disable` | POST | `account:disable` |
| `PATCH /scim/v2/Users/1042` with `active=false` | PATCH | `account:disable` or equivalent action |
| `PATCH /scim/v2/Users/1042` changing `nickName` | PATCH | `account:update_profile` |
| `PATCH /scim/v2/Groups/G1` adding member | PATCH | `group:add_member` |
| `PATCH /scim/v2/Groups/G1` removing member | PATCH | `group:remove_member` |
| `POST /users/bulk-import` | POST | `identity:bulk_create` |
| `DELETE /reports/42` | DELETE | `report:delete` |

**Two requests using the same HTTP PATCH can carry opposite security actions**: adding someone to a privileged group **grants access**; removing someone from a group **revokes access**. If the system checks only `method == PATCH`, someone authorized only to update profiles could inadvertently grant themselves admin rights.

### 5.1. GET Can Also Expose Data

A CSV download endpoint may use GET yet actually perform a **data export**. Policies may require a dedicated role, trusted device, or data-leakage controls. Never classify every GET into a `read_low_risk` bucket.

### 5.2. POST Does Not Always Create Data

Many operations such as **approve, submit, execute, cancel, transfer, restore** are implemented via POST. Action attributes must describe **meaning and impact**, not just how the API is invoked.

## 6. Designing an Action Catalogue

An **action catalogue** is the directory of business operations supported by a system and the metadata needed for authorization.

Example:

| Action ID | Meaning | Classification | Additional Protections |
|---|---|---|---|
| `report:read` | Read a report | READ | Project scope and data classification |
| `report:export` | Export data | DATA_EGRESS | Export right, tenant and environment limits |
| `invoice:create` | Create an invoice | WRITE | Role and financial scope |
| `invoice:approve` | Approve an invoice | APPROVAL | SoD, invoice state, fresh MFA when needed |
| `identity:update_profile` | Update permitted profile fields | IDENTITY_WRITE | Field ownership and audit |
| `role:assign` | Assign a role | ENTITLEMENT_GRANT | Approval, SoD, role governance rights |
| `role:revoke` | Revoke a role | ENTITLEMENT_REVOKE | Right target, scope, and authoritative basis |
| `account:disable` | Disable an account | ACCOUNT_CONTROL | Accurate subject/tenant, JML event |
| `policy:modify` | Change authorization policy | SECURITY_ADMIN | Independent approval, audit, and impact review |
| `credential:rotate` | Rotate secrets | CREDENTIAL_CONTROL | Owner, workload impact, secret lifecycle |

These classifications are **design patterns** only. Organizations may require different approvals depending on data and systems; do not use the table directly as production policy without validation.

### 6.1. Consistent Naming

The `resource:verb` convention aids readability, yet must answer:

- Is `resource` an object type or a specific instance?
- Does `verb` denote the actual operation or include multiple side effects?
- Does the action alter permissions, account states, or data?
- Is a `tenant/project/environment` scope required?
- Do bulk operations have separate IDs?
- Who approves adding or changing an action's meaning?

Avoid overly generic names like `manage_all`, `update_anything`, or `admin` used across unrelated sensitive changes.

## 7. Trusted Data Sources for Action Attributes

**The requested action must be derived by the server-side enforcement layer from the verified endpoint and payload**, rather than trusting an `action` string declared by the client.

For example, client sends:

```json
{
  "invoiceId": "invoice-123",
  "action": "invoice:read",
  "approve": true
}
```

If the backend actually approves the invoice while the policy engine receives `invoice:read` from the client, an attacker can declare a low-risk action to gain permission. This is an **action spoofing** flaw.

### 7.1. Proper Model

1. Router/server identifies the invoked endpoint and behavior.
2. Business handler determines the **actual operation** from the parsed request.
3. Action ID is obtained from the **trusted action catalogue**.
4. Resource and scope are loaded from server-side sources or verified mappings.
5. PEP sends that context to PDP for evaluation.
6. Only when PDP PERMITS and all enforcement conditions pass does the backend apply the effect.

### 7.2. When Payloads Change the Action

An API can accept the same HTTP PATCH for multiple change types. The server must **parse and classify each change**, for example:

- `active=false` → `account:disable`.
- `active=true` → `account:activate`.
- Writing `department` → `identity:update_department`.
- Adding group member → `group:add_member`.
- Removing group member → `group:remove_member`.

Avoid collapsing all of them into `scim:patch` and granting unnecessary broad permissions to connectors.

## 8. Normalizing ABAC Requests

A normalized request can use fields with clear sources and meanings.

```json
{
  "subject": {
    "identityId": "I-1042",
    "status": "ACTIVE",
    "roles": ["finance_approver"],
    "tenantId": "tenant-a"
  },
  "resource": {
    "type": "invoice",
    "id": "invoice-123",
    "tenantId": "tenant-a",
    "createdBy": "I-2201",
    "status": "PENDING_APPROVAL",
    "amount": 75000000
  },
  "action": {
    "id": "invoice:approve",
    "domain": "invoice",
    "operation": "approve",
    "category": "APPROVAL",
    "requiresApproval": true
  },
  "environment": {
    "authenticationAssurance": "PHISHING_RESISTANT_MFA",
    "authAgeSeconds": 120,
    "requestTime": "2026-11-23T09:15:00Z"
  }
}
```

This is an **illustrative schema for authorization context**, not a mandatory format of XACML or an IAM product. Attributes like `roles`, `resource.status`, `action.category`, `authAgeSeconds` must come from **trusted sources with appropriate freshness**.

### 8.1. Data Type Design

Use verifiable data types:

- Action ID: code from an allowed catalogue.
- Operation/category: enum with an explicit schema.
- Bulk count: non-negative integer.
- Scope: resource/tenant IDs, not display names alone.
- Risk metadata: server-side classification from policy/catalogue.
- Time: timezone-aware timestamps, not ambiguous string comparisons.
- Boolean: true boolean type, not `"false"` strings.

**Consistent types and semantics** prevent situations where one service interprets `"approve"` differently from another.

## 9. PEP, PDP, PIP, and PAP Handling Action Attributes

An authorization architecture typically separates:

- **PEP (Policy Enforcement Point):** intercepts requests and executes only when permitted.
- **PDP (Policy Decision Point):** evaluates policies and returns decisions.
- **PIP (Policy Information Point):** supplies attributes such as user status, resource owner, session assurance.
- **PAP (Policy Administration Point):** manages policies and the action catalogue.

```mermaid
flowchart TD
    C["Client calls API"] --> PEP["PEP: identify real action, subject, and resource"]
    PEP --> PIP["PIP: HR/IAM, resource store, IdP context"]
    PIP --> PDP["PDP: policy + action catalogue"]
    PEP --> PDP
    PAP["PAP: manage policy, SoD, version"] --> PDP
    PDP --> D{"Decision"}
    D -->|"PERMIT and obligations met"| EXE["Perform exact approved action"]
    D -->|"DENY / INDETERMINATE / not applicable"| STOP["Block, handle error safely"]
    EXE --> LOG["Audit affected action and resource"]
    STOP --> LOG
```

### 9.1. Do Not Omit PEPs on Alternate Paths

If the UI hides the `Approve` button yet the API does not check `invoice:approve`, users can invoke the API directly. PEPs must exist at **points of effect**:

- HTTP controllers / services.
- GraphQL mutations and sensitive field resolvers.
- gRPC endpoints.
- Message consumers.
- Batch jobs and scheduled tasks.
- Admin consoles and CLIs.

A system with multiple interfaces still needs **consistent action semantics**, even if PEP technologies differ.

### 9.2. The PDP Does Not Execute Actions Directly

The PDP returns a **decision and potentially obligations/advice** depending on engine capabilities. The PEP or related components must enforce policy obligations, such as extra audit logging or requiring re-authentication. Never treat `PERMIT` as sufficient if a mandatory obligation has not been fulfilled.

## 10. Policy Modeling: Combining Actions with Multiple Attributes

An ABAC policy typically uses the action as a primary condition and adds further attributes.

Illustrative policy example:

```text
PERMIT report:read IF
    subject.status == ACTIVE
    AND subject.tenant_id == resource.tenant_id
    AND subject.project_id == resource.project_id
    AND report_viewer IN subject.effective_roles

PERMIT report:export IF
    subject.status == ACTIVE
    AND subject.tenant_id == resource.tenant_id
    AND subject.project_id == resource.project_id
    AND report_exporter IN subject.effective_roles
    AND resource.classification != RESTRICTED
    AND environment.device_trusted == true

DENY OTHERWISE
```

**`report:export` needs its own policy** even with the same resource and user. The goal is not merely distinguishing actions by string, but **binding the right conditions to the actual impact**.

### 10.1. High-Priority Deny Rules for Dangerous Actions

Example:

```text
DENY IF subject.status IN {TERMINATED, SUSPENDED}

DENY IF action.id == invoice:approve
    AND subject.id == resource.created_by

DENY IF action.changes_entitlements == true
    AND subject.tenant_id != resource.tenant_id
```

Combining multiple policies requires an explicit **combining algorithm** (deny-overrides, permit-overrides, first-applicable, or others if supported by the engine). Never assume every ABAC engine combines decisions with the same default.

### 10.2. Missing Attributes Must Be Handled Safely

If `resource.created_by` is missing in an invoice approval request, the system must not assume the creator differs from the approver. Missing decisive attributes can result in **INDETERMINATE** or denial under fail-closed strategy; log attribute errors and fix the source rather than granting access to avoid impacting UX.

## 11. Action Attributes in XACML Policies

**XACML (eXtensible Access Control Markup Language)** is a prominent ABAC policy model/language. XACML groups attributes into categories, including **subject, resource, action, environment**.

Common XACML identifier examples:

- Action category: `urn:oasis:names:tc:xacml:3.0:attribute-category:action`.
- Action ID attribute: `urn:oasis:names:tc:xacml:1.0:action:action-id`.

An XACML request can carry an action ID value such as `invoice:approve` for the PDP to compare against policies. Action names and remaining custom attributes must adhere to the system contract.

**Note:** these are **examples of structure and identifiers**, not a requirement that every ABAC engine use XACML or that all action attributes are predefined in XACML.

### 11.1. Do Not Confuse XACML with OAuth Scope

An OAuth access token can carry `scope=report.read`. That scope is an authorization signal under the **token/API contract**, not a substitute for per-resource/action ABAC decisions. The API still must check the actual action, audience, tenant, resource owner, and other policies.

## 12. Actions and CRUD: A Starting Point, Not a Complete Model

CRUD classification is useful for simple data operations:

| CRUD | Illustrative Action ID |
|---|---|
| Create | `document:create` |
| Read | `document:read` |
| Update | `document:update` |
| Delete | `document:delete` |

However, many business operations **cannot be safely collapsed into CRUD**:

- `invoice:approve`: approval carrying accountability and SoD.
- `payment:execute`: executing payment.
- `report:export`: moving data outside.
- `user:impersonate`: special security impact.
- `policy:publish`: alters how many people's permissions are checked.
- `role:assign`: grants additional access capability.
- `token:revoke`: invalidates a credential.
- `account:reactivate`: reopens access after lockout.

Two operations both labeled `UPDATE` can demand different policies, so action attributes must **carry sufficient business specificity**.

## 13. Action Attributes and Operational Risk

Actions can be classified by impact to select appropriate protective layers:

| Impact Type | Example | Typical Controls |
|---|---|---|
| **Standard Read** | Reading internal guidelines | Read permission + tenant |
| **Sensitive Read** | Viewing personal data | Data permission, classification, audit |
| **Data egress** | Exporting customer dataset | Separate export right, quotas, compliant device |
| **Modification** | Editing a record | Edit role, ownership, state |
| **Business approval** | Approving payment | SoD, approval limits, authentication freshness |
| **Entitlement grant** | Granting admin role | Approval, SoD, PAM/JIT, audit |
| **Entitlement revoke** | Removing role | Verify right subject/target and basis |
| **Security configuration** | Changing ABAC policy | Privileged permission, peer review, change control |
| **Destructive/bulk** | Deleting many accounts | Dry-run, scale limit, extra approval |

### 13.1. Risk Classification Must Be System-Controlled

Do not let clients send `action.risk_level="LOW"` and have the PDP trust it. Risk values can be set by the **PAP/action catalogue** combined with transaction value, resource sensitivity, and batch object count.

### 13.2. Authentication Level Is an Environment or Session Attribute

If `invoice:approve` requires strong MFA and recent authentication, policy can compare:

- Requested action: `invoice:approve`.
- Login condition: `environment.authentication_assurance`.
- Authentication age: `environment.auth_age_seconds`.

**Do not treat “MFA enrolled” as proof that the current authentication meets the required level.** The IdP must provide a trusted and still-valid authentication outcome.

## 14. Action Attributes and Separation of Duties

**Separation of Duties (SoD)** prevents one person from executing an entire sensitive chain of actions without independent oversight.

### 14.1. Creating and Approving an Invoice Example

Suppose Mai holds the `invoice_approver` role. Request:

```text
subject.id = I-1042
action.id = invoice:approve
resource.id = invoice-123
resource.created_by = I-1042
resource.status = PENDING_APPROVAL
```

Policy:

```text
DENY IF
    action.id == invoice:approve
    AND resource.created_by == subject.id
```

Even though Mai has the approver role, she **must not approve the very invoice she created**.

### 14.2. Static and Dynamic SoD

- **Static SoD (SSD):** prevents a subject from being assigned conflicting roles simultaneously.
- **Dynamic SoD (DSD):** prevents activating conflicting roles simultaneously where the platform supports it.
- **Transaction-level SoD:** compares the **requested action** against history/attributes of the specific resource.

Action attributes are especially valuable in transaction-level SoD because **create, edit, approve, disburse, and cancel** are distinct actions requiring actor comparison across steps.

### 14.3. Do Not Check Only Roles in a JWT

A token containing the `invoice_approver` role does not carry the history of who created invoice 123. PEP/PDP must read trusted resource attributes to enforce SoD rather than guessing from roles.

## 15. Action Attributes When Handling Data Fields

A `PATCH /users/{id}` API may modify multiple fields, yet **must not grant permission to update every field** solely due to holding `user:update`.

Examples:

| Field to Change | Business Action | Subjects Potentially Permitted |
|---|---|---|
| Display name | `profile:update_display_name` | User or appropriate admin |
| Department | `identity:update_department` | Authorized HR/IAM sync workflow |
| Active status | `account:activate` / `account:disable` | IAM lifecycle or authorized admin |
| Manager | `identity:update_manager` | Corresponding HR/delegated source |
| Admin group | `group:add_privileged_member` | Privileged identity admin, with approval |
| MFA recovery method | `authenticator:update_recovery` | Sufficiently trusted account recovery flow |

### 15.1. Protecting Against Mass Assignment

If an endpoint automatically writes every JSON field onto an entity without **per-action/attribute** authorization checks, a client could send:

```json
{
  "displayName": "Linh",
  "active": true,
  "roles": ["super_admin"]
}
```

The system must **allowlist editable fields**, determine the actual action for each sensitive field, and evaluate corresponding policies. Never let `profile:update` become `account:activate` or `role:assign`.

## 16. Action Attributes in the Joiner Lifecycle

**Joiner** involves multiple actions to distinguish instead of one generic `manage_identity` permission.

| Joiner Step | Action | Typical Conditions |
|---|---|---|
| Record intake | `identity:create_record` | Trusted HRIS/VMS source |
| Account linking | `account:link` | Solid identity proofing and mapping |
| Application account creation | `account:provision` | Approved relationship and scope |
| Login activation | `account:activate` | Effective date reached, MFA/policy met |
| Baseline role assignment | `role:assign` | RBAC/ABAC, least privilege, SoD |
| Group addition | `group:add_member` | Group matches tenant and valid entitlement |

### 16.1. Joiner Example

Linh is hired for project P1 starting 01/12. Before that date, IAM may be allowed `account:provision` to prepare accounts yet **must not `account:activate` or `group:add_member` into data-bearing groups** if policy permits access only after the effective date.

A policy might be written as:

```text
PERMIT account:provision IF
    source_event == APPROVED_JOINER
    AND target_identity_mapping == VERIFIED

PERMIT account:activate IF
    subject_action_actor == AUTHORIZED_IAM_WORKFLOW
    AND worker.effective_at <= environment.now
    AND worker.relationship_status == ACTIVE
    AND required_security_controls == SATISFIED
```

These fields are illustrative, not a standard API. **Actions clarify the difference between “pre-create” and “permit access.”**

### 16.2. Do Not Assume Event-Sending Systems Can Execute All Actions

An HRIS may have authority to emit **hiring events**, yet must not automatically be permitted to call endpoints granting `production_admin`. IAM/IGA must evaluate connector permissions and separate approval conditions for role-granting actions.

## 17. Action Attributes in the Mover Lifecycle

**Mover** is when someone changes role, department, project, or scope of responsibility. Action attributes distinguish **attribute changes** from **granting** and **revoking** permissions.

Example of an employee transferring P1 → P2:

1. `identity:update_assignment`: update valid assignment.
2. `role:revoke`: revoke P1 roles no longer justified.
3. `group:remove_member`: remove P1 membership.
4. `role:assign`: assign approved P2 roles.
5. `group:add_member`: sync P2 membership.
6. `session:reassess`: evaluate old sessions/claims as needed.

### 17.1. Preventing Privilege Creep

If a workflow permits only `role:assign` without processing `role:revoke`, users can accumulate rights across multiple job positions. IAM should compute **desired state** and emit specific actions to **remove unjustified old permissions** and grant new ones at the right time.

### 17.2. Conflicting Permissions and Execution Order

If a department transferee must have `invoice_creator` removed before receiving `invoice_approver`, SoD may require **ensuring revoke precedes grant**. These actions often execute via different APIs, requiring state management and per-target verification.

### 17.3. Do Not Modify Permissions Based on Stale Events

A `group:add_member` request created by a previous Mover might be retried after the employee already moved to another group or became a Leaver. Before executing, check HR/policy version and current desired access; mark obsolete jobs `SUPERSEDED` if no longer valid.

## 18. Action Attributes in the Leaver Lifecycle

**Leaver** requires revoking multiple access paths, each with distinct actions and governance rights.

| Action | Target | Risk If Missed |
|---|---|---|
| `account:disable` | IdP or app account | Account can still sign in |
| `session:revoke` | IdP and supporting apps | Old sessions continue to be used |
| `token:revoke` | Authorization server/app | Refresh/API tokens remain valid |
| `group:remove_member` | Directory/SCIM Group | Departed user keeps membership |
| `role:revoke` | IGA/SaaS | Direct permissions still exist |
| `credential:revoke` | Vault/PAM/app | Personal PATs/SSH keys/secrets still work |
| `account:delete` | Target system | Data-destructive action, needs separate retention policy |

### 18.1. Disable Differs from Delete

`account:disable` is normally to **block access**; `account:delete` is a resource-destructive action that can impact data, legal compliance, audits, and linked objects. Do not reuse a shared action ID `account:remove` for both when governance policies differ.

### 18.2. Revocation Actions Also Require Authorization

Just because `role:revoke` aims to reduce access does not mean **any caller should be allowed to revoke anyone's roles**. An attacker could abuse revocation APIs to cause service disruption or disable admin accounts.

The system must verify:

- Does the caller have authority to change that exact target?
- Is the target account accurately linked to the requested identity?
- Are other active relationships present that must retain the permission?
- Does the role/group fall within the workflow's management scope?
- Is a machine/break-glass account or shared group being impacted?

### 18.3. Actual State Remains the Final Standard

Sending `account:disable` successfully does not prove all application sessions and tokens have been invalidated. IAM must track each action and perform **readback/reconciliation** on target systems.

## 19. IdP, SSO, SCIM, and Action Attributes

IAM components have distinct functional boundaries:

| Component | Relation to Actions |
|---|---|
| **IdP** | Authenticates requester, supplies session/assurance; has account management APIs |
| **SSO/OIDC/SAML** | Conveys authentication results to apps; does not independently decide all business actions |
| **SCIM** | Sends user/group create, update, disable operations; PATCH impacts must be distinguished |
| **IGA** | Evaluates grant/revoke requests, approvals, SoD, JML |
| **RBAC** | Supplies candidate permissions based on roles |
| **ABAC** | Combines action with subject/resource/environment to make decisions |
| **Target application** | Executes actions and checks permissions on real resources |
| **Audit/Reconciliation** | Traces requested actions, executed actions, and effective states |

### 19.1. OIDC ID Token Is Not an Action Permission

An ID token normally conveys identity authentication results to an OIDC client. Never use a validly signed ID token as a reason to skip authorization for `invoice:approve` or `role:assign`.

If an API uses OAuth access tokens, it must verify **issuer, audience, scope, expiration, and trust conditions**, then check the real action on the specific resource per policy. Broad scopes do not automatically guarantee per-object permissions.

### 19.2. Distinguishing SCIM PATCH Operations

A SCIM PATCH request can include multiple operations:

```json
{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    { "op": "replace", "path": "active", "value": false },
    { "op": "replace", "path": "nickName", "value": "archived" }
  ]
}
```

The client is requesting **two distinct logical actions** (`account:disable` and profile update). Gateways/connectors must ensure **every field/operation is authorized**. Never grant profile-update rights and let the caller disable or activate accounts.

### 19.3. Group Membership Carries Special Semantics

`PATCH /Groups/G1` can contain:

- `add` member → `group:add_member`.
- `remove` member → `group:remove_member`.
- `replace` entire `members` → broader action replacing the group's membership list.

If the group grants admin rights, the action policy must evaluate **group sensitivity** and the permissions granted/revoked, not only the HTTP operation.

## 20. PEP Design with a Java/Spring Example

In a Java application, a controller can dispatch requests to a service, yet **authorization must be checked before side-effecting operations** rather than relying solely on UI visibility.

**Java pseudocode** example using illustrative class names:

```java
@PostMapping("/invoices/{invoiceId}/approve")
public ResponseEntity<?> approveInvoice(
        @PathVariable String invoiceId,
        Authentication authentication) {

    Subject subject = trustedSubjectFrom(authentication);
    Invoice invoice = invoiceRepository.findOrThrow(invoiceId);

    Action action = actionCatalog.require("invoice:approve");
    Environment env = trustedEnvironmentFromRequest();

    AuthorizationRequest request = new AuthorizationRequest(
        subject,
        invoice.toPolicyResource(),
        action,
        env
    );

    Decision decision = policyDecisionPoint.evaluate(request);
    if (!decision.isPermit()) {
        throw new AccessDeniedException("Not authorized");
    }

    // In real implementation: TOCTOU protection and transaction state
    invoiceService.approveWithRecheck(
        invoiceId,
        subject.identityId(),
        decision.policyVersion()
    );

    return ResponseEntity.noContent().build();
}
```

**This is not ready-to-compile production code.** Real implementations must handle authentication, repository ownership, race conditions, exception mapping, and policy recheck. In particular, if the invoice is modified after the PDP reads it yet before commit, the business logic must **recheck state inside the transaction**.

### 20.1. Do Not Let Clients Choose Actions to Evade Checks

Wrong:

```text
action = request.body.action
if PDP.permit(action):
    invoiceService.approve(invoiceId)
```

Right in principle:

```text
action = ActionCatalog.INVOICE_APPROVE
resource = loadInvoiceFromTrustedStore(invoiceId)
if PDP.permit(subject, action, resource, environment):
    approveWithBusinessChecksAndTransaction()
```

### 20.2. Protect Asynchronous Paths Too

If the controller checks `invoice:approve` and then pushes a job onto a queue, the worker must ensure:

- The job originated from an authorized request/flow.
- The requester and action are recorded explicitly and cannot be tampered with in the queue.
- Whether policy requires **re-evaluation at execution time**.
- Account and resource states still satisfy conditions.
- No execution occurs if the job was canceled, superseded, or expired.

## 21. Actions in GraphQL, gRPC, CLI, and Batch Jobs

Not every system uses one-to-one REST endpoints.

| Execution Surface | Risk | Control |
|---|---|---|
| **GraphQL query** | One query reads multiple fields of varying sensitivity | Check appropriate action/field/resource |
| **GraphQL mutation** | One mutation may produce multiple side effects | Identify true action and all affected changes |
| **gRPC** | Technical method names do not express full permissions | Map method + payload to business action |
| **Admin CLI** | CLI can bypass UI permissions | PEP at service/API, not solely in UI |
| **Message consumer** | Spoofed events or stale jobs trigger side effects | Verify source, authorizing subject, action, and version |
| **Batch import** | One request impacts many users | Separate bulk action, scale limits, per-item audit |
| **Automation/workflow** | Combines multiple actions across differing sources and permissions | Per-step authorization, avoid overly broad connector rights |

### 21.1. A Bulk Action Is Not N Equivalent Single Actions

An account allowed `user:disable_one` should not automatically have `user:disable_bulk` for 10,000 people. Bulk actions have a different **blast radius**, so the action catalogue can define separate permissions, quotas, two-person approval, dry-run, and kill switches.

### 21.2. Check Every Action of a Composite Request

If a batch has 100 items, do not check only the first item or look only at a generic `BULK_UPDATE` action. Determine the **set of actual operations and objects**, applying appropriate policy to each part or rejecting the whole per transaction contract.

## 22. Action Attributes for Service Accounts and Workload Identities

**Service accounts, bots, CI/CD runners, and workload identities** also request actions such as reading secrets, deploying systems, or updating resources.

Example workload `svc-report-sync`:

```text
subject.type = WORKLOAD
subject.id = svc-report-sync
subject.environment = production

action.id = report_sink:write

resource.type = report_bucket
resource.tenant = tenant-a

environment.workload_attestation = VERIFIED
```

Policy can permit writing to the right report bucket while denying:

- `identity:manage_users`.
- `secret:read_all`.
- `production:admin`.
- `invoice:approve`.

### 22.1. Do Not Use Owner Permissions in Place of Workload Permissions

A workload administrator may hold an admin role to configure the service. That **does not mean the workload inherits all of the administrator's permissions**. Workloads require separate identities, action permissions, and scopes.

### 22.2. Owner Leaver

When the employee owning a bot leaves, IAM must revoke the **individual's action permissions**, hand over the owner, and review credential rotation. Do not automatically disable a valid bot without grounds from the service catalog/CMDB and production dependency assessment.

## 23. Caching, Freshness, and Concurrency Control

To reduce latency, systems can cache roles, resource attributes, or PDP results. However, a `PERMIT` decision can **become wrong** when identity or resource changes.

### 23.1. Why Are Stale Results Dangerous?

1. An is granted `report:export` while on project P1.
2. Mover transfers An to P2.
3. Cache retains PERMIT for `report:export` on P1.
4. An continues exporting P1 data after permission was revoked.

A safe cache must bind to **subject, action, resource, tenant, policy version, and critical context**, with appropriate TTL, invalidation capability, and re-checking when risk is high.

### 23.2. For Privileged Actions

For `role:assign`, `policy:modify`, `account:reactivate`, or `invoice:approve`:

- Restrict decision caching or require fresh authorization per policy.
- Check **latest account and resource state** upon execution.
- Use transactions/optimistic concurrency to prevent **time-of-check/time-of-use (TOCTOU)**.
- Re-check policy if jobs wait too long.
- Never use expired/outdated tokens/claims to keep removed permissions.

### 23.3. When PDP/PIP Is Unavailable

If attributes needed to evaluate an action cannot be fetched, the system should **fail-closed for sensitive operations** per approved policy; never turn failures into PERMIT automatically. Break-glass mechanisms must be designed separately, with scope, MFA/approval, and audit—not an `allow=true` branch inside an exception handler.

## 24. Reconciliation: Have Action Permissions Actually Changed?

In IAM, there is a difference between **sending a revocation command**, **changing a role/group**, and **the application actually denying the action**.

For example, HRIS confirms a Leaver; IAM sends a SCIM PATCH removing the user from `finance-approvers`. If an old SaaS token still holds the `finance_approver` role, the app might still allow `invoice:approve` if it does not check fresh status.

### 24.1. Three Levels of Evidence

| State | What Can Be Asserted |
|---|---|
| `REQUESTED` | IAM requested permission revocation |
| `APPLIED` | Target confirmed account/group/role update |
| `VERIFIED` | Actual permission tested within appropriate evidence scope |

**VERIFY scope must be explicit:** verifying group-membership absence does not prove sessions/tokens were revoked. For sensitive actions, testing corresponding API authorization via safe verification procedures or reading the real entitlement source may be required.

### 24.2. Desired State vs. Observed State

```text
Desired:
  identity I-1042 has no invoice:approve permission

Observed:
  IGA role removed
  SCIM group membership absent
  SaaS local role finance_approver still present

Result:
  DRIFT_DETECTED
  invoice:approve may remain permitted
  open remediation, do not mark full Leaver closure
```

If observability is lacking, mark `UNVERIFIED` with an exception owner rather than guessing the outcome.

## 25. Logging and Auditing Action Attributes

Audits must answer: **who requested what on which object, under what conditions, and how did the system decide/execute?**

| Field | Meaning |
|---|---|
| `request_id` / `correlation_id` | Links request, PDP, and execution task |
| `subject_id` / `initiator_type` | Person or workload requesting |
| `action_id` / `action_catalog_version` | Action identified per which catalogue |
| `resource_type` / `resource_id` | Target object affected |
| `tenant_id` / `scope` | Governance boundary |
| `policy_id` / `policy_version` | Decision basis |
| `decision` / `deny_reason_code` | PERMIT/DENY/INDETERMINATE and reason at appropriate level |
| `authn_context` | Needed authentication level, containing no secrets |
| `source_event_id` / `source_version` | JML basis if applicable |
| `executed_at` / `execution_result` | Whether action executed |
| `verified_at` / `observed_state` | Evidence of actual state |

An example **containing no tokens, session cookies, or unnecessary sensitive data**:

```json
{
  "correlation_id": "req-2026-0171",
  "subject_id": "I-1042",
  "action_id": "invoice:approve",
  "resource_type": "invoice",
  "resource_id": "invoice-123",
  "tenant_id": "tenant-a",
  "policy_version": "FINANCE-ABAC-V5",
  "decision": "DENY",
  "deny_reason_code": "CREATOR_CANNOT_APPROVE",
  "evaluated_at": "2026-11-23T09:16:00Z",
  "executed": false
}
```

Do not log full invoice contents, personal data, passwords, or access tokens merely to prove a policy checked `invoice:approve`.

### 25.1. Meaningful Operational Metrics

- **Action authorization denial rate:** denial rate per action.
- **Privileged action attempts:** attempts at `role:assign`, `policy:modify`, and privileged operations.
- **Cross-tenant denial count:** requests blocked for wrong tenant/scope.
- **SoD violations prevented:** approval operations blocked due to conflict.
- **Stale-permission incidents:** actions still allowed after Mover/Leaver against policy.
- **PDP latency/error rate:** evaluation latency and errors, especially for sensitive actions.
- **Missing-attribute decisions:** decisions failing due to incomplete data.
- **Unauthorized bulk action attempts:** out-of-bounds bulk requests.
- **Action catalogue coverage:** percentage of endpoints/mutations with verified action mappings.
- **Revocation verification latency:** time from revocation event until the corresponding action is no longer permitted.

## 26. End-to-End Example: Accountant and Approval System

Suppose an enterprise has:

- **HRIS** tracking employees and assignments.
- **IdP** authenticating via SSO/MFA.
- **IGA** approving roles and tracking JML.
- **Accounting API** handling invoice creation, approval, and cancellation.
- **PDP** checking ABAC at operation time.

Employee **Mai** has `identity_id=I-1042`.

### 26.1. Phase A — Joiner

Mai joins in the `invoice_creator` role. IGA assigns `invoice:create` but not `invoice:approve`.

Mai calls:

```text
POST /invoices
Derived action.id = invoice:create
Subject.role = invoice_creator
Decision = PERMIT (if all other conditions pass)
```

If Mai calls `POST /invoices/123/approve`, the server maps it to `invoice:approve` and returns DENY. Mai's successful SSO sign-in **does not alter the outcome**.

### 26.2. Phase B — Mover to Approver Role

HRIS confirms Mai moves to a control position. IGA removes `invoice_creator` and grants `invoice_approver` after approval/SoD.

When Mai requests to approve `invoice-123`:

```text
Subject:
  id=I-1042
  status=ACTIVE
  role=invoice_approver

Action:
  id=invoice:approve

Resource:
  id=invoice-123
  created_by=I-2201
  status=PENDING_APPROVAL

Environment:
  authentication_freshness=VALID

Decision:
  PERMIT (if all policy conditions pass)
```

If Mai herself created the invoice, **transaction-level SoD** still DENIES.

### 26.3. Phase C — Leaver

Mai leaves the company. HRIS emits a Leaver event. IAM disables the account, revokes roles, and handles sessions/tokens. The Accounting API must not keep permitting `invoice:approve` solely because an old token retains the `finance_approver` claim.

IAM reconciles and discovers a local role remaining in SaaS. Revocation status at this system stays **not fully verified** and must continue to be remediated.

### 26.4. What This Scenario Demonstrates

Good action attributes separate **create – view – approve – revoke – disable**. Yet accurate permissions ultimately require **correct identity, current HR status, authoritative roles/attributes, policies, backend enforcement, and reconciliation**.

## 27. Testing Action Attributes in ABAC

| Scenario | Expected Result |
|---|---|
| User with `report:read` requests `report:read` on right project | PERMIT if other conditions pass |
| User with `report:read` requests `report:export` | DENY if lacking export right |
| Client sends `action=read` while endpoint executes approve | Server uses real action `invoice:approve`, ignores client |
| POST performs approve | Policy checks `invoice:approve`, does not treat POST as generic create |
| PATCH updates `nickName` | Checks only allowed field-update action |
| PATCH `active=true` | Checks separate `account:activate` action |
| PATCH Group adds admin user | Requires matching `group:add_member` permission and approval |
| PATCH Group removes one member | Does not permit deleting whole Group or other members |
| PATCH contains two different operations | All sensitive operations/fields are authorized |
| Batch disable 10,000 users | Bulk permission, scale limit, and approval per policy |
| Tenant mismatch between subject and resource | DENY even if role matches |
| `resource.created_by` field missing | Do not auto-PERMIT approval operation |
| Invoice creator attempts to approve own invoice | DENY per SoD |
| Token has read scope yet calls export | API denies if scope/action inappropriate |
| Resource changes state after PDP PERMIT | Check inside transaction before commit |
| PIP unavailable for sensitive action | Fail-closed/route to safe handling |
| Role revoked after Mover while cache holds PERMIT | Invalidate/recheck per policy, prevent stale access |
| Joiner grant retried after Leaver | Ignore stale action, reconcile desired state |
| Service account wants `identity:manage_users` | DENY if workload lacks permission |
| Client sends `risk_level=LOW` for admin action | Ignore untrusted flag, take action catalogue classification |
| UI hides Delete button yet API remains callable | Backend still DENIES without permission |
| Audit for denied decision | Has action ID, resource ID, policy version, no secrets |
| Application has direct role outside IAM | Reconciliation detects anomalous effective permission |
| Leaver IdP logout yet app session still alive | Do not assume all actions blocked without evidence |
| MFA level insufficient for sensitive action | Step-up or DENY per policy |
| Same person holds two valid assignments | Permissions computed per active relationship, no wrong revocation |
| Action ID changes meaning after deploy | Versioning and tests prevent PEP/PDP mismatch |

## 28. Common Mistakes

| Mistake | Risk | How to Avoid |
|---|---|---|
| Using HTTP method as sole action | GET export or POST approve checked with wrong permissions | Define business actions |
| Trusting client-sent action/risk | Action spoofing, policy bypass | Server derivation and trusted catalogue |
| Overbroad `update_all` permission | Unintended status/role edits | Field-level, action-specific authorization |
| Checking only role, ignoring action | Viewer can approve/export/delete | Check permission for actual operation |
| Ignoring resource/tenant | BOLA/IDOR, cross-tenant access | ABAC with resource scope |
| Skipping SoD on approve | One person creates and self-approves | Compare action against resource history |
| Using `mfa_enabled` instead of current authentication proof | Privileged actions insufficiently protected | Check authn context/freshness |
| Assuming roles in JWT are always fresh | Permissions persist after Mover/Leaver | TTL, revocation, PDP/resource recheck |
| Authorizing only controller without protecting worker | Stale/spoofed job can execute action | Protect message consumers and job metadata |
| Applying single PERMIT across heterogeneous batch | Incorrect grants/revokes across objects | Check each operation/scope and batch policy |
| Not versioning action catalogue | PEP and PDP interpret actions differently | Manage schema/version, compatibility tests |
| Fail-open on missing PIP | Allows high-risk action without evidence | Fail-closed and controlled exceptions |
| Treating `role:revoke` as always harmless | Critical accounts improperly locked | Govern revoke rights, exact target and scope |
| Not checking TOCTOU | Approving old state then committing new state | Transactions, optimistic locking, recheck |
| Auditing only HTTP 200 | Unclear which actions were approved and which rights remain | Log action/decision/execution/verification |
| Treating SCIM PATCH success as all tokens revoked | Residual tokens, sessions, or local roles | Reconciliation and session/token management |

## 29. Key Principles to Remember

**Action attributes describe the requested operation in an ABAC decision.** They enable systems to apply policies **matching actual impact**, rather than relying solely on user, role, or HTTP method.

Core principles:

1. **Define actions by business semantics:** distinguish read, export, approve, assign, revoke, disable, and delete.
2. **Keep boundaries clear:** action is what is requested; permission is what may be granted; decision is the policy evaluation result.
3. **Combine four attribute groups:** subject, resource, action, environment from trusted sources.
4. **Do not trust client-declared actions:** derive action from the actual endpoint/operation; cross-check server-side action catalogue.
5. **Do not treat HTTP method as enough:** PATCH/POST/GET can carry vastly different impacts and risks.
6. **Check scope and SoD:** a nominally sufficient role can still be denied due to tenant, owner, state, or transaction history.
7. **Govern sensitive actions:** step-up MFA, approval, PAM/JIT, bulk limits, and risk-appropriate auditing.
8. **Authorize all enforcement points:** API, GraphQL, gRPC, CLI, batch, and async jobs.
9. **Align properly with JML:** Joiner creates/grants at right time; Mover removes old/grants new; Leaver disables/revokes and verifies.
10. **Connect IdP/SSO/SCIM without conflating functions:** authentication does not replace authorization; provisioning does not guarantee tokens/sessions expired.
11. **Prevent stale permissions and TOCTOU:** recheck source, version, policy, and resource before high-risk actions.
12. **Measure real outcomes:** log action/decision/execution, read back, and reconcile to detect residual access.

**Conclusion:** for accurate access control, a system must know **who is doing what, on which resource, under what conditions**. Action attributes supply the **“doing what”** part of ABAC. When designed accurately and tied to the IAM lifecycle, they support **granting exact operations, revoking permissions promptly, and curbing residual access** when identities or duties change.
