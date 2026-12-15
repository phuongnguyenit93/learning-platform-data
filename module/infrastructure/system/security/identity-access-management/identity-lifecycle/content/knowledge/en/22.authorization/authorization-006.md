# Action in Authorization: Permitted Operations on a Resource

## 1. What Is an Action in an Authorization System?

In **Authorization**, an **action** is **the operation a subject requests to perform on a resource**. An authorization system's question does not stop at "who is signed in?" but rather: **is this subject allowed to perform this specific action on this specific resource in the current context?**

For example, in an expense management application:

- Employees can **view** their own expense claims.
- Team leads can **approve** team members' expense claims if workflow rules pass.
- Accountants can **export reports** within their assigned scope.
- Application admins can **manage configuration**, yet do not necessarily hold permission to **approve payments**.
- Departed employees can no longer perform business actions tied to their ended employment relationship.

Operations like *view*, *create*, *edit*, *approve*, *export*, *delete*, and *assignRole* differ in impact, so **all actions cannot be collapsed into a single "logged in" or "has application access" flag**.

This lesson belongs to the **Authorization** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, covering **Joiner–Mover–Leaver (JML)**, verification and enrollment, access provisioning/revocation, **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and preventing **residual access**.

### Learning Objectives

After this lesson, learners can:

1. Distinguish action from subject, resource, permission, role, HTTP method, and OAuth scope.
2. Design an action catalog with clear names, semantics, and risk levels.
3. Express authorization decisions as **subject – action – resource – context**.
4. Apply RBAC, ABAC, and relationship conditions to per-action decisions.
5. Check actions at the **server and business layers**, not only in the UI.
6. Handle actions and execution rights as identities go through **Joiner–Mover–Leaver**.
7. Audit, test, and reconcile allow/deny decisions.

## 2. The Authorization Formula: Subject, Action, Resource, Context

A general model can express an authorization request as:

\[
Decision = Policy(Subject,\ Action,\ Resource,\ Context)
\]

Where:

| Component | Answers | Example |
|---|---|---|
| **Subject** | Which person or workload is requesting? | Lan, identityId=person-2046 |
| **Action** | What do they want to do? | invoice.approve |
| **Resource** | Which object is targeted? | Invoice INV-873 in Finance |
| **Context** | Which conditions are in effect? | Active account, strong MFA session, unexpired transaction |
| **Policy** | Which rules apply? | Authorized approvers only, no self-approving own invoice |
| **Decision** | Decision outcome | PERMIT, DENY, or intermediate system outcome |

Example:

~~~json
{
  "subject": {
    "identityId": "person-2046",
    "lifecycleState": "ACTIVE",
    "roles": ["FINANCE_APPROVER"],
    "department": "Finance"
  },
  "action": "invoice.approve",
  "resource": {
    "id": "INV-873",
    "department": "Finance",
    "createdBy": "person-7812",
    "state": "PENDING_APPROVAL",
    "amount": 8500000
  },
  "context": {
    "authenticationAssurance": "PHISHING_RESISTANT_MFA",
    "requestTime": "2026-11-23T09:00:00+07:00"
  }
}
~~~

This is **illustrative data**, not a standard schema for a specific policy engine. Specifying a role in the request **does not make that role trustworthy**; subject, resource, and context must be retrieved or verified from governed sources.

### Distinguishing Authentication and Authorization

- **Authentication:** verifying the subject operating the session or credential.
- **Authorization:** deciding whether that subject is allowed to perform the **action** on the **resource** per policy.
- **Audit:** recording the request, decision, applicable policy, and execution outcome.

**A successful login does not mean being permitted to approve transactions, download data, or assign roles.** Even a subject authenticated with a FIDO2 security key still requires checking permitted actions.

## 3. How Action Differs from Permission, Role, Scope, and HTTP Method

These concepts are related yet not synonymous.

| Concept | Nature | Example | What Not to Confuse |
|---|---|---|---|
| **Action** | Operation requested on a resource | document.publish | Does not by itself say who is allowed |
| **Permission** | Right allowing one or more actions on a resource scope | Allow publishing documents in team A | Not necessarily just a bare action string |
| **Role** | Collection of duties/rights tied to a function | CONTENT_EDITOR | Having a role does not imply all actions on all objects |
| **Attribute** | Trait of subject/resource/context | department=Finance | Attributes do not issue decisions alone |
| **OAuth scope** | Client delegation boundary toward an API per contract | reports:read | Does not replace object-level authorization |
| **HTTP method** | Protocol verb when calling an API | GET, POST, PATCH, DELETE | A POST might be approve, export, or reset |
| **Business event** | Event describing something that occurred | InvoiceApproved | Not a permission request to do that thing |
| **API endpoint** | Request-receiving interface | POST /invoices/{id}/approve | Endpoints do not always map 1:1 with actions |

Example endpoint:

~~~http
POST /api/invoices/INV-873/approve HTTP/1.1
Host: finance.example.org
Authorization: Bearer <REDACTED_ACCESS_TOKEN>
Content-Type: application/json
~~~

The HTTP method is **POST**, the business action is **invoice.approve**, and the resource is **INV-873**. If a policy only says "Finance members may send POST requests," an attacker could exploit other POSTs like **invoice.refund** or **user.assignRole** if controls lack granularity.

**Action is business semantics; HTTP method only describes how to talk to the API.**

## 4. Classifying Actions by Function and Risk Level

Not every action needs the same approval or authentication strength.

| Category | Example Actions | Primary Risk |
|---|---|---|
| **Read** | document.view, invoice.read | Out-of-scope data exposure |
| **Search/List** | employee.search, customer.list | Bulk data enumeration even without knowing IDs |
| **Create** | invoice.create, project.create | Unauthorized resource creation, fraud, or cost inflation |
| **Update** | invoice.edit, profile.update | Modifying content or attributes without authority |
| **Delete/Archive** | document.delete, account.archive | Data loss, business disruption |
| **Approve/Reject** | invoice.approve, payment.reject | Fraud or bypassing four-eyes controls |
| **Publish/Release** | content.publish, deployment.release | Pushing data or code to public/production environments |
| **Export/Download** | customer.export, report.download | Large-scale data exfiltration |
| **Share/Delegate** | document.share, access.delegate | Extending access to other subjects |
| **Manage permissions** | role.assign, group.manage | Privilege escalation |
| **Execute/Operate** | job.run, deployment.rollback | Impact on systems and availability |
| **Impersonate/Support** | user.impersonate, account.unlock | Abuse of identity and support workflows |
| **Security actions** | credential.reset, token.revoke | Account takeover or unauthorized access blocking |

**Read is not always low-risk**: reading medical records, configuration keys, HR data, or exporting 100,000 customers can be more sensitive than a minor update. Classification must weigh **resource, scope, volume, and impact**.

### Destructive and Revocation Actions

Actions like **account.disable**, **credential.revoke**, or **user.delete** serve security yet risk disruption if granted too broadly. Systems must restrict them to appropriate **IAM operators**, log audits, and guard against disabling the wrong subject.

## 5. Designing an Action Catalog

For manageability, organizations should maintain an **action catalog** with unique names, stable meanings, owners, and risk tiers.

### Naming Conventions

One common approach is **resource.action**, for example:

~~~text
invoice.read
invoice.create
invoice.edit
invoice.submit
invoice.approve
invoice.reject
invoice.cancel
invoice.export

user.read
user.suspend
user.reactivate
user.assignRole

report.view
report.export
report.schedule

deployment.deploy
deployment.rollback
~~~

This is an **illustrative internal convention**, not mandatory syntax for OAuth, RBAC, or ABAC. A **verb:resource** format like **read:invoice** works equally well if standardized organization-wide.

### Recommended Metadata

| Field | Meaning |
|---|---|
| **actionId** | Stable identifier, e.g., invoice.approve |
| **description** | Actual business operation performed |
| **resourceType** | Applicable resource category |
| **owner** | Accountable product/process owner |
| **riskTier** | Sensitivity level of the action |
| **defaultPolicy** | Default rule when no policy matches |
| **requiredAssurance** | MFA/step-up conditions if any |
| **approvalRequirement** | Whether approval or SoD is required |
| **auditLevel** | Logging and evidence depth |
| **version/deprecation** | Governance for changing action semantics |

### Naming Principles

1. **Reflect business semantics**: use *invoice.approve*, not *postEndpoint42*.
2. **Avoid bundling differing risk tiers** into one *invoice.manage* permission unless justified with compensating controls.
3. **Avoid identical names with different meanings** across applications without namespaces.
4. **Never automatically grant new actions to old roles**; new actions need dedicated policies and testing.
5. **Define resource boundaries**: `invoice.read` in tenant A does not grant viewing tenant B's invoices.
6. **Version changes** when splitting or redefining actions to prevent unintended privilege grants.

**A catalog does not replace enforcement.** If the API skips policy checks, clean action names in documentation provide zero security.

## 6. CRUD Actions and Limits of the CRUD Model

CRUD (*Create, Read, Update, Delete*) is a useful starting point, yet many systems have **business actions far beyond CRUD**.

Example invoice lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT: invoice.create
    DRAFT --> DRAFT: invoice.edit
    DRAFT --> SUBMITTED: invoice.submit
    SUBMITTED --> APPROVED: invoice.approve
    SUBMITTED --> REJECTED: invoice.reject
    REJECTED --> DRAFT: invoice.reopen
    APPROVED --> PAID: payment.execute
    DRAFT --> CANCELED: invoice.cancel
~~~

In this diagram:

- **invoice.edit** may be permitted in **DRAFT**, yet denied once **APPROVED**.
- **invoice.approve** is not merely an UPDATE of the status field; it creates legal/financial effect and requires independent approval.
- **payment.execute** carries higher risk than **invoice.read** and typically belongs to a different workflow/role.
- **invoice.cancel** differs from **invoice.delete**, because business cancellation may still require retaining the record for auditing.

### Why Not Use a Generic Update Permission for All State Transitions?

If a client holds **invoice.update** and can submit **status=APPROVED**, the client bypasses the **invoice.approve** policy. Therefore:

1. Design dedicated business actions for critical state transitions.
2. Block direct updates to state/owner/role control fields via generic APIs.
3. Verify the action is valid for the **current state**.
4. Ensure updates and condition checks sit within an appropriate **transaction boundary**.

A resource may have dozens of attributes, yet not all attributes may be edited under the same permission.

## 7. Action and Resource State

Authorization can depend on a resource's **state machine**, not only the user's role.

| Action | Allowed States | Additional Conditions |
|---|---|---|
| **invoice.edit** | DRAFT, REJECTED | Creator or authorized editor |
| **invoice.submit** | DRAFT | Required fields populated, valid subject |
| **invoice.approve** | SUBMITTED | Appropriate role, no self-approval, active limit |
| **invoice.reject** | SUBMITTED | Assigned approver with valid reason |
| **invoice.pay** | APPROVED | Payment operator role, SoD, and budget controls |
| **invoice.cancel** | DRAFT or policy-defined states | May require re-authentication |
| **invoice.export** | Depends on state and sensitivity | Data scope, volume, output protection |

Distinguish two questions:

- **Is the user authorized to request the action?** E.g., Lan holds `invoice.approve` on the Finance group.
- **Is the action valid for business state right now?** An already-paid invoice cannot be re-approved even by a valid approver.

The application should return an appropriate error and **never treat authorization outcomes as a substitute for business-state validation**. Both must be enforced securely.

## 8. Action in RBAC: Role → Permission → Action

**Role-Based Access Control (RBAC)** assigns permissions to roles, and users are assigned appropriate roles. In a common design:

~~~mermaid
flowchart LR
    H[HRIS / JML] --> I[IAM / IGA]
    I --> R[Role assignment]
    R --> P[Permissions]
    P --> A[Actions]
    A --> X[Specific resource]
    X --> D[Policy decision + enforcement]
~~~

Example role matrix:

| Role | invoice.read | invoice.create | invoice.approve | payment.execute | user.assignRole |
|---|---:|---:|---:|---:|---:|
| **EMPLOYEE** | Scoped | Scoped | No | No | No |
| **FINANCE_APPROVER** | Yes | Scope-dependent | Conditional | No | No |
| **PAYMENT_OPERATOR** | Yes | No | No | Conditional | No |
| **IAM_ADMIN** | Not by default | Not by default | No | No | Conditional |
| **AUDITOR** | Read-only in scope | No | No | No | No |

**Holding a role does not automatically grant access to every resource.** For example, `FINANCE_APPROVER` may approve invoices for **their department**, under **their limit**, when not created by themselves.

### Avoiding an "Admin Does Everything" Role

A single enterprise-wide ADMIN role easily causes **privilege creep** and violates **least privilege**. Identity admins may need **user.disable** without needing **payment.execute**. For sensitive actions, separate operational, audit, approval, and emergency roles as needed.

### Role Hierarchy

If roles inherit permissions, verify **effective permissions after inheritance**. A higher role should not automatically allow every high-risk action: some actions require **separation of duties** or mandatory context rather than relying solely on role rank.

## 9. Action in ABAC: Attribute-Based Policies

**Attribute-Based Access Control (ABAC)** evaluates attributes of subject, resource, action, and context rather than relying purely on roles.

Natural-language policy example:

> Allow **report.export** when the user is active, belongs to the same department as the report, the report's sensitivity does not exceed the user's clearance, the session is strongly authenticated, and no export hold applies.

Illustrative policy:

~~~text
permit if
    subject.lifecycleState == ACTIVE
    and action == "report.export"
    and subject.department == resource.department
    and subject.clearance >= resource.classification
    and context.authenticationAssurance >= REQUIRED_FOR_EXPORT
    and context.exportVolume <= policy.allowedExportVolume
    and resource.exportHold != true
else deny
~~~

Comparison operators in pseudocode represent **policy-defined comparison functions**; do not assume assurance or clearance are strings safely compared alphabetically.

### Commonly Used Attribute Groups

| Group | Examples | Notes |
|---|---|---|
| **Subject** | identityId, department, employmentStatus, assignedRoles | Retrieved from authoritative sources |
| **Resource** | ownerId, tenantId, classification, recordState | Never trust client-supplied attributes when DB is authoritative |
| **Action** | report.export, invoice.approve | Governed names/definitions |
| **Environment** | requestTime, deviceTrust, locationRisk, sessionAssurance | From verified channels and trusted risk engines |
| **Relationship** | managerOf, memberOfProject, delegatedBy | Relationships must be active and unspoofed |

**ABAC increases flexibility while raising attribute-governance requirements.** A "correct" evaluation over wrong department data or stale sources still produces unintended access. Reconciliation and attribute-source governance matter just as much as policy expressions.

## 10. Action in ReBAC and Relationship-Based Permissions

In document-sharing, project, or enterprise collaboration apps, permissions often depend on **relationships** (*Relationship-Based Access Control – ReBAC*):

- Document owners can **document.edit**.
- Shared viewers can **document.read**.
- Project managers can **project.member.add** inside projects they own.
- Temporary delegates can **invoice.approve** within an approved window.
- Someone removed from a project can no longer **artifact.download**, even with a valid IdP account.

Illustrative relationship graph:

~~~mermaid
flowchart LR
    U[User Lan] -->|member_of| TEAM[Project Alpha]
    TEAM -->|owner_of| DOC[Document D-42]
    U -->|approved_delegation| DEL[Delegation record]
    DEL -->|grants: document.publish| DOC
    DOC -->|tenant| TEN[Tenant A]
~~~

ReBAC does not replace RBAC/ABAC in every scenario. Many systems combine them:

\[
Permit = RoleAllows \land RelationshipAllows \land AttributeConstraints
\]

This formula is just **one illustrative way to combine policies**; not every product uses simple conjunction. Formal decisions must define precedence, **deny/permit** rules, exceptions, and mandatory conditions.

### Sharing Permissions Must Not Exceed Original Permissions

If Lan has `document.read` without `document.share`, Lan must not invite external readers. Even someone allowed to share should not grant **stronger permissions than they themselves are authorized for** without an explicit policy allowing it.

## 11. Enforcement: Where Should Actions Be Checked?

An authorization architecture commonly distinguishes:

- **Policy Enforcement Point (PEP):** intercepts requests and enforces decisions.
- **Policy Decision Point (PDP):** evaluates policies and returns decisions.
- **Policy Information Point (PIP):** retrieves trusted attributes.
- **Policy Administration Point (PAP):** governs and publishes policies.

This is a common conceptual separation in policy-based access control architectures; small systems may implement them within a single application.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant PEP as API / PEP
    participant PIP as Trusted attributes
    participant PDP as PDP / Policy engine
    participant DB as Business resource store
    C->>PEP: Action invoice.approve with resourceId
    PEP->>DB: Load invoice within verified tenant
    PEP->>PIP: Fetch subject lifecycle, roles, MFA context
    PIP-->>PEP: Trusted attributes
    PEP->>PDP: Subject + action + resource + context
    PDP-->>PEP: PERMIT / DENY + obligations
    PEP->>PEP: Validate state and transaction constraints
    PEP->>DB: Mutate only if PERMIT and valid
    PEP-->>C: Result + audit
~~~

### The "Deny by Default" Rule

When no policy covers an action, the safe default outcome is **DENY**. If data is missing or the decision service fails, sensitive actions must not be auto-permitted.

Distinguish:

- **PERMIT:** sufficient evidence and satisfied conditions exist to proceed.
- **DENY:** a rule or status explicitly rejects the request.
- **NOT_APPLICABLE:** no matching rule applies; the system needs proper combining and safe defaults.
- **INDETERMINATE:** unable to produce a trustworthy result due to missing data/evaluation error; must not become PERMIT by default.

### Decision and Execution Are Two Separate Steps

A PDP returning "PERMIT" while the API ignores constraints or updates the wrong object is still insecure. Conversely, an API gateway blocking a route while the backend exposes role editing via another endpoint creates an **authorization bypass**.

**Every path executing the same action must be protected**: REST APIs, GraphQL, batch jobs, admin portals, message consumers, and directly callable internal paths.

## 12. Route-Level Authorization Is Insufficient for Object-Level Authorization

A REST endpoint may require **invoice.read**, yet the user should still see only specific invoices within their granted scope.

Example:

~~~http
GET /api/invoices/INV-873 HTTP/1.1
Host: finance.example.org
Authorization: Bearer <REDACTED_ACCESS_TOKEN>
~~~

If a controller checks only "has permission `invoice.read`" and returns whatever invoice ID the client supplies, a user can swap **INV-873** for another department's invoice. This is **Broken Object Level Authorization (BOLA)** or **Insecure Direct Object Reference (IDOR)** in applicable contexts.

### Prevention

1. Validate tokens/sessions from trusted sources.
2. Bind the subject to current identity and tenant.
3. Load the resource by ID **with trusted scope constraints**, avoiding cross-tenant lookups.
4. Check the action against the **actual resource**, not merely the route name.
5. If unauthorized, deny and ensure the response leaks no out-of-scope data.
6. For lists or searches, apply authorization filters to **every record or result set**, not just the route.
7. Protect exports, CSVs, downloads, bulk endpoints, and background jobs as well.

**Hiding buttons in the frontend improves UX only; it is not an authorization control.** Attackers can send direct requests or call APIs from another client.

## 13. Field-Level Actions and Preventing Mass Assignment

An action like **profile.update** may permit changing a display name while **forbidding** edits to roles, tenant, employment status, or account balance.

Example malicious request:

~~~json
{
  "displayName": "Lan Nguyen",
  "department": "Finance",
  "roles": ["SUPER_ADMIN"],
  "active": true
}
~~~

If the server binds the entire JSON directly onto an entity and persists it without **field-level authorization**, someone holding only profile-update rights could grant themselves roles or reactivate a locked account.

### Controls

- Use **DTOs/allowlists** for fields writable by that action.
- Split **profile.update**, **user.assignRole**, and **identity.changeDepartment** into separate actions.
- Never treat client-submitted fields like `lifecycleState` or `createdBy` as trusted sources.
- Check permissions at **field**, **resource**, and **state-transition** levels before committing.
- For bulk-update APIs, verify **each object and each change** or use an equivalent set-evaluation mechanism.
- Audit changes to security-sensitive fields and the approving subject.

**A single PATCH endpoint can hide multiple business actions beneath JSON fields.** Design clear boundaries so one overly broad permission is never granted.

## 14. Actions and OAuth Scopes: Two Layers of Control

A valid access token may carry scopes such as **invoices:read** or **invoices:approve**. Scopes represent **client delegation toward the API**, yet do not guarantee the subject holds permission on every invoice.

Example:

- Token has audience **invoices-api** and scope **invoices:approve**.
- Subject is active with role **FINANCE_APPROVER**.
- Resource **INV-873** belongs to tenant B, whereas the subject belongs only to tenant A.

The outcome must be **DENY** because the user lacks permission on that resource, even though the token carries a scope matching the operation type.

### Evaluation Flow

~~~mermaid
flowchart TD
    REQ[Request with access token] --> TOK{Valid token for API?}
    TOK -->|No| UNAUTH[401 / invalid authentication]
    TOK -->|Yes| SCP{Scope/client allows action type?}
    SCP -->|No| FORB[403 / denied]
    SCP -->|Yes| ID{Subject and relationship active?}
    ID -->|No| FORB
    ID -->|Yes| RES{Resource in right tenant/scope?}
    RES -->|No| FORB
    RES -->|Yes| POL{RBAC/ABAC/ReBAC and context pass?}
    POL -->|No| FORB
    POL -->|Yes| EXEC[Execute action + record audit]
~~~

HTTP 401/403 in the diagram illustrates common response categorization, not a requirement that every policy error use the exact same code. Responses may also depend on hiding nonexistent resources, stealth access policies, or indeterminate handling per API design.

### Scopes Are Not a Mirror of Every Permission

Avoid creating thousands of per-object OAuth scopes if unneeded and operationally unwieldy. Scopes serve as a **coarse API gate**, while the **policy engine** handles record-level and point-in-time context. Conversely, privileged APIs may need narrower scopes to limit blast radius if a token leaks.

## 15. SSO and SCIM Do Not Decide Business Actions on Their Own

- **IdP/SSO** authenticates the subject and relays login results via SAML/OIDC.
- **SCIM** creates/updates/disables accounts and groups in target applications.
- **RBAC/ABAC/ReBAC** plus the policy engine decide **which action may run on which resource**.
- **Reconciliation** verifies whether actual target accounts/permissions match desired state.

For instance, SCIM synced Lan into group **FINANCE_APPROVER**. When Lan logs in via SSO, the API must still check **invoice.approve** on the specific invoice, including **no self-approval** and **limits**. Group membership can be one policy input, **not sufficient proof for every request**.

### Lifecycle Differences

| Event | IdP/SSO | SCIM/Provisioning | Authorization Action |
|---|---|---|---|
| **Joiner** | Enable valid sign-in, MFA | Create account/groups | Permit only actions within new role scope |
| **Mover** | May keep authenticator, raise MFA requirement | Update groups/roles, revoke old rights | Recompute permitted actions per new role/context |
| **Leaver** | Disable sign-in and handle sessions | Deactivate account, strip groups/rights | **DENY** actions lacking authority |
| **Rejoiner** | Verify new enrollment/credentials | Create or link account via new workflow | Never auto-restore previous role's actions |

**Successful SSO and successful SCIM do not guarantee authorization is right** if the application still trusts stale roles/tokens or skips resource-level checks.

## 16. Action in the Joiner Lifecycle

When a person joins, the organization must build the **minimal action set** aligned with their role and effective time.

### Sample Flow

1. **HRIS/authoritative source** creates identity and employment relationship with `effectiveAt`.
2. **Identity proofing/enrollment** verifies the user and binds required authenticators.
3. **IAM/IGA** computes valid roles/permissions and catalog actions for the position.
4. **SCIM/API connector** creates accounts and groups/entitlements at relevant targets.
5. **IdP/SSO** permits authentication once start date and security conditions are met.
6. **Applications** check subject–action–resource–context at every enforcement point.
7. **Reconciliation** compares expected against actual permissions and fixes drift.

### Avoiding Granting Actions Before `effectiveAt`

An account may be pre-created for onboarding. However, actions like **payment.execute**, **customer.export**, or **role.assign** must not activate before the approved time unless policy allows.

**Creating an account does not mean granting every action.** Every new action must stem from roles, attributes, relationships, approvals, or grounded exceptions—never from overly broad app defaults.

## 17. Action in the Mover Lifecycle: Revoke Old Rights Before Accumulating

**Mover** is a frequent source of **privilege accumulation**: someone switches departments while retaining actions from their previous role.

Example: Lan transfers from **Sales** to **Finance**:

| Action | Before Mover | Desired After Mover | Risk if Synced Wrongly |
|---|---|---|---|
| customer.export | Allowed in Sales | Revoked | Exporting customer data out of scope |
| opportunity.edit | Allowed in Sales | Revoked | Continuing to alter Sales pipeline |
| invoice.read | Not granted | Granted per Finance | Unable to perform work if missing |
| invoice.approve | Not granted | Only after approval and conditions | Privilege grant without SoD |
| user.assignRole | No | No | Privilege escalation if mapping is too broad |

### Mandatory Steps

1. Receive the **latest Mover event** from an authoritative source.
2. Recompute desired actions per current roles, attributes, and relationships.
3. **Remove old actions** no longer valid, including direct grants and expired exceptions.
4. Grant new actions after approval/SoD.
5. Sync target groups/roles via SCIM/API, handling errors and latency.
6. Update or invalidate caches/tokens carrying stale entitlements when required by policy.
7. Verify reality: **customer.export** must be denied; **invoice.read** within Finance must succeed.

**An unexpired JWT access token can preserve old roles** if the resource server trusts claims from issuance time alone. Sensitive actions require bounded token lifetimes, current-state checks, revocation, or equivalent mechanisms to revoke on schedule.

## 18. Action in the Leaver Lifecycle: Blocking Execution After Relationship Ends

When an employee leaves, the goal is not merely making "the IdP account disabled" but **preventing unauthorized actions across all in-scope systems**.

### Layers to Address

| Layer | Residual Risk | Defensive Action |
|---|---|---|
| IdP/SSO | Blocks only new logins | Disable and handle IdP sessions |
| SCIM User/Group | Target account and groups stay active | Deactivate, remove entitlements, read back |
| App session | Application cookies remain usable | Revocation/logout per RP capabilities |
| OAuth access token | Unexpired JWT or stale introspection cache | Check lifecycle/revocation status at RS |
| API key/SSH key | Credential independent of SSO | Revoke or rotate secrets |
| Local account | Outside IdP policy | Lock directly inside the application |
| Background job | Task continues using old rights | Strip task rights, transfer owner, or halt per policy |
| Policy cache | Roles/actions remain cached | Invalidate or set appropriate TTL |
| Audit/reconciliation | No proof blocking actually worked | Probe/read back critical actions at targets |

### Leaver Example

- **17:00:** Leaver event takes effect.
- **17:00:05:** IdP disables account.
- **17:01:** API receives an old access token with valid `exp`.
- **17:01:02:** If the API checks only signature/exp and old role, `customer.export` may still run.
- **17:01:05:** Once the RS applies updated lifecycle policy or revocation, the action is denied.
- **17:03:** A legacy app still has a local account; IAM must handle it separately and reconcile.

Timestamps are **hypothetical examples**. For high-risk actions, residual access until token expiry cannot be passively accepted if policy requires immediate cut-off.

**Leaver is complete when no unauthorized action can execute within the defined scope**, backed by evidence from target systems or approved verification mechanisms. Distinguish terminating access from **retaining business records under retention policies**.

## 19. Actions for Service Accounts, Bots, and Devices

Not every subject is an employee. **Service accounts, workload identities, device identities, CI/CD bots, and API clients** also have permitted actions, such as:

- **job.run** for batch periodic tasks.
- **report.generate** for reporting services.
- **deployment.deploy** for CI/CD targeting a specific environment.
- **secret.read** only for required secrets.
- **message.publish** on authorized topics.
- **artifact.upload** into specific buckets.

### Never Grant Full Permissions Merely Because a Bot Is Internal

Bots should have:

1. **Technical owner** and trusted workload/application ID.
2. **Action catalog and minimal scope** per task, never a shared Admin role.
3. **Specific audience/resource** when using OAuth to prevent token misuse across APIs.
4. **Centrally managed credentials** like workload federation, managed identities, or secret managers.
5. **Environment bounds** separating production/test and time limits where suitable.
6. **Logging and access reviews** to catch unused actions.
7. **Deprovisioning workflow** when workloads retire or change roles.

When a bot's human owner leaves, **do not blindly delete the bot** if the workload remains valid. Transfer ownership, review actions, rotate secrets the departed owner knew, and check target grants.

### Machine-to-Machine Rights Differ from Human Rights

An access token from OAuth **client credentials** usually represents a client/workload. Never let a bot execute **invoice.approve** like a human if business rules require an accountable independent approver. If a system requires a bot to run a special action, establish explicit policy, owner, and control evidence.

## 20. Sensitive Actions: Approvals, SoD, and Temporary Privileges

### Separation of Duties (SoD)

A financial system may forbid the person who **created** an invoice from **approving** that same invoice, even if they hold the approver role. This is **dynamic SoD** tied to the resource and business history—unsolvable purely by toggling roles at the account level.

Example:

~~~text
permit(invoice.approve) only if
    subject.hasRole("FINANCE_APPROVER")
    and subject.id != invoice.createdBy
    and invoice.state == SUBMITTED
    and invoice.amount <= subject.approvalLimit
    and approvalDelegationIsCurrent(subject, invoice)
    and authenticationMeetsPolicy(subject, context)
~~~

**Limits** and **delegations** must come from authoritative data; never trust client-submitted amount/approverId fields if modifiable.

### Just-in-Time (JIT) Privilege

Sensitive actions such as **user.assignRole** or **production.deploy** can be granted for a **short time window** after approval, with strong MFA, auditing, and automatic expiry revocation.

Fields to govern:

| Field | Example |
|---|---|
| Subject | iam-2046 |
| Action | production.deploy |
| Resource scope | service-payments, environment=production |
| Approved by | Separate authoritative approver |
| Valid from/until | Approved deployment window |
| Authentication | Phishing-resistant MFA where required |
| Justification | Owner-backed change request |
| Review/revoke | Auto-expires and reconciled post-change |

**Having JIT approval does not allow skipping other conditions** such as tenant, SoD, change freeze, or resource state checks.

### Break-Glass Actions

Emergency privileges may bypass normal approval paths under strictly defined rules. Require an owner, scope, justification, time limit, alerts, monitoring, and post-incident review. Never turn "break-glass" into a permanent role bypassing all policies.

## 21. Java Example: Checking Actions at the Business Layer

The Java snippet below is an **illustrative design pattern**, not a complete security library. It demonstrates why services must not check only a controller role and then mutate data unconditionally.

~~~java
import java.time.Instant;

record SubjectContext(
        String identityId,
        String tenantId,
        boolean active,
        boolean strongAuthentication
) {}

record Invoice(
        String id,
        String tenantId,
        String createdBy,
        String state,
        long amountInMinorUnits
) {}

record AuthorizationRequest(
        SubjectContext subject,
        String action,
        Invoice resource,
        Instant now
) {}

interface PolicyEngine {
    boolean isAllowed(AuthorizationRequest request);
}

interface InvoiceRepository {
    Invoice getForUpdate(String id, String tenantId);
    void markApproved(String invoiceId, String approvedBy);
}

public final class InvoiceService {
    private final PolicyEngine policy;
    private final InvoiceRepository repository;

    public InvoiceService(PolicyEngine policy, InvoiceRepository repository) {
        this.policy = policy;
        this.repository = repository;
    }

    // Caller must ensure proper transaction/locking around the entire operation.
    public void approve(String invoiceId, SubjectContext subject) {
        if (!subject.active()) {
            throw new SecurityException("Inactive identity");
        }

        // Never take tenantId/subjectId from client-supplied JSON.
        Invoice invoice = repository.getForUpdate(invoiceId, subject.tenantId());

        if (!invoice.tenantId().equals(subject.tenantId())) {
            throw new SecurityException("Cross-tenant access denied");
        }

        AuthorizationRequest request = new AuthorizationRequest(
                subject, "invoice.approve", invoice, Instant.now()
        );

        if (!policy.isAllowed(request)) {
            throw new SecurityException("Action not permitted");
        }

        if (!"SUBMITTED".equals(invoice.state())) {
            throw new IllegalStateException("Invalid invoice state");
        }

        if (subject.identityId().equals(invoice.createdBy())) {
            throw new SecurityException("Self-approval denied");
        }

        repository.markApproved(invoice.id(), subject.identityId());
    }
}
~~~

### Key Points

- **SubjectContext** must be built from verified sessions/tokens and trusted lifecycle sources, never client-supplied role/tenant/active values.
- **getForUpdate** highlights the need for locking/concurrency control. Production systems must wrap operations inside proper transactions and handle races when multiple approvers act concurrently.
- The policy engine must check **role, department, tenant, limit, delegation expiry, assurance, and SoD** as required rather than returning true arbitrarily.
- Checking **resource.state** and creator prevents workflow bypasses.
- If an action spans multiple systems, use transactional outbox/saga or consistency patterns rather than assuming multiple API calls form an ACID transaction.
- Audit **decisions** and **business outcomes** without logging tokens, passwords, or excessive sensitive payloads.

This example does not fully cover exception handling, idempotency, auditing, DB transactions, authorization caching, tenant isolation, or subject anti-spoofing. In production, use vetted frameworks and libraries rather than copying snippets directly.

## 22. Testing Actions: Verifying Both Permitted and Denied Cases

A solid authorization system tests **action + resource + context**, especially edge cases during role transitions or state mutations.

| Test Case | Condition | Expected Outcome |
|---|---|---|
| Valid grant | Active approver, same tenant, SUBMITTED invoice, within limit | PERMIT |
| Missing role | Active user lacking approve permission | DENY |
| Self-approval | createdBy matches subject | DENY |
| Different tenant | Invoice in tenant B, subject in A | DENY |
| Leaver account | identity lifecycleState=TERMINATED | DENY |
| Stale role after Mover | Cache retains Sales role while current source says Finance | DENY revoked Sales action |
| Insufficient MFA | Action requires step-up, yet session lacks it | REQUIRE_STEP_UP or deny per contract |
| Already approved invoice | resource.state=APPROVED | Reject redundant transition |
| Wrong-audience token | Token meant for a different API | Reject authentication/authorization |
| Scope only | Access token has invoices:approve, yet user lacks approval role | DENY |
| Mass assignment update | Client submits roles in profile.update | Reject or ignore disallowed fields per design |
| Direct group sync gap | SCIM role not synced at app despite successful IdP login | Do not grant action when condition missing |
| Expired JIT right | Action production.deploy after approved window | DENY |
| PDP unavailable | Policy engine errors evaluating sensitive action | Do not allow by default |
| Bulk export | User has single-record read, not full export | DENY out-of-scope export |
| Ownerless machine job | Workload continues broad action after contract ends | Deny/alert per workload lifecycle |

### Recommended Test Layers

1. **Policy unit tests:** focus on condition truth tables and conflicts.
2. **Integration tests:** verify identity, resource, groups, and claims load properly.
3. **API tests:** send direct requests regardless of hidden UI buttons.
4. **Multi-tenant tests:** attempt to access another tenant's IDs.
5. **Workflow tests:** test invalid state transitions, self-approvals, and race conditions.
6. **JML tests:** role changes, relationship termination, temporary grant expiry, and old tokens.
7. **Negative/adversarial tests:** tamper with resource IDs, JSON fields, scopes, and client grants.
8. **Audit tests:** verify logs capture enough metadata without leaking secrets.

**Do not only verify "valid users can succeed."** Negative paths are what prove least privilege.

## 23. Common Design Flaws Leading to Authorization Bypass

| Flaw | Consequence | Prevention |
|---|---|---|
| Checking only login state | Any authenticated user can execute the action | Server-side policy by action/resource |
| Hiding buttons only in UI | Users call API directly | Backend/server PEP |
| Checking only HTTP GET/POST | Misses approve/export/assignRole inside same method | Business-level action catalog |
| Checking role without resource | BOLA/IDOR, cross-tenant access | Object-level and tenant policies |
| Trusting client-sent role/tenant | Privilege escalation | Attributes from trusted sources |
| Checking scope without ABAC | Broad-scope token accesses others' data | Object and context authorization |
| Unbounded entity field binding | Mass assignment, self-granting admin | DTO allowlists and field-level actions |
| Ignoring workflow state | Repeated approve/undo violating workflow | State machine and transactions |
| Omitting SoD | Creator self-approves | Resource-scoped duty-separation rules |
| Caching rights too long | Mover/Leaver keeps old permissions | TTL, invalidation, and lifecycle checks |
| Revoking only at IdP | API tokens/local accounts still execute actions | Deprovision + session/token revoke + readback |
| Allowing on PDP error | Executing actions without a trusted decision | Risk-based fail-closed defaults |
| Auto-adding new actions to old roles | Unapproved privileges appear | Default deny and policy reviews |
| Sharing admin rights across people | Loss of accountability | Individual identities, PAM/JIT, and audits |
| Audits omitting resource/action | Cannot explain post-incident decisions | Log subject-action-resource-policy |

**Never evaluate authorization solely from IdP settings.** An app with solid SSO yet missing backend object/action checks still harbors critical flaws.

## 24. Auditing and Monitoring Actions

A good audit record should answer:

> Who requested which action, on which resource, at what time, under which policy, what did the system decide, and did the actual operation succeed?

### Example Metadata Log, Containing No Raw Tokens

~~~json
{
  "eventId": "authz-20261123-0189",
  "correlationId": "req-7af20",
  "subjectId": "person-2046",
  "tenantId": "org-vn",
  "action": "invoice.approve",
  "resourceType": "Invoice",
  "resourceId": "INV-873",
  "decision": "DENY",
  "reasonCode": "SELF_APPROVAL_FORBIDDEN",
  "policyVersion": "invoice-authz-v6",
  "authenticationAssurance": "PHISHING_RESISTANT_MFA",
  "decisionAt": "2026-11-23T09:16:00+07:00",
  "execution": "NOT_EXECUTED"
}
~~~

This is an **illustrative schema**, not a mandatory format. Audit data can contain sensitive info; store only what is necessary, restrict access, and enforce retention policies. **Never log access tokens, passwords, private keys, or sensitive business payloads unnecessary for investigation.**

### Distinguishing Decision from Execution

- **Decision = PERMIT:** policy allowed the request given evaluated inputs.
- **Execution = FAILED:** the real operation may still fail due to DB, timeout, or business conditions.
- **Decision = DENY:** the denied action must produce zero side effects.
- **Policy engine error:** needs a distinct status rather than being logged as permit or business success.

### Metrics to Track

| Metric | Meaning |
|---|---|
| **Denied actions by reason** | Denial rates by action, policy, tenant, and reason |
| **Unexpected permit findings** | Cases where policy permits an action beyond desired rights |
| **Privileged action usage** | Frequency of deploy, assignRole, export, reset, impersonate |
| **Separation-of-duties violations** | Self-approval or conflicting approval attempts |
| **Policy decision latency** | PDP/PEP latency and timeout risk |
| **Policy coverage** | Whether actions/APIs/resources enforce decision checks |
| **Stale-role access** | Actions executed after roles/relationships changed |
| **Leaver action-block latency** | Time from effectiveAt until unauthorized actions are blocked |
| **JIT privilege expiration** | Whether temporary privileges were removed on time |
| **Orphan privilege findings** | Permissions lacking valid owners/approvals |
| **Unauthorized export attempts** | Indicators of out-of-scope data exfiltration |
| **Reconciliation coverage** | Share of actual permissions readable/reconcilable |

A **0-denials** metric does not prove safety; policies might not be invoked or logs might lack coverage. Monitor **enforcement point coverage** and run active testing.

## 25. End-to-End Scenario: Joiner → Mover → Leaver

Suppose **Minh** joins the organization in Sales, transfers to Finance, and later leaves. The system uses IdP SSO and SCIM provisioning for CRM and an invoicing app.

### Stage 1 — Joiner

HRIS verifies identity and start date; IAM/IGA creates the IdP account and enrolls MFA per policy. SCIM creates the User in CRM and assigns the `Sales-Reader` group. Action **customer.read** is allowed only for Sales-unit customers; **customer.export** is withheld pending separate approval.

Minh logs in via SSO successfully and tries calling **POST /customers/export**. The API checks **customer.export** and denies it. Signing in grants no privileges beyond the baseline role.

### Stage 2 — Mover

Minh transfers to Finance. IAM receives the new Mover event, strips out-of-scope **customer.read**, grants **invoice.read** under the new role, and permits **invoice.approve** only after approval and SoD checks.

An earlier access token still carries the Sales group claim. If the CRM API trusts old tokens until expiry, Minh could keep **customer.read** against policy. The organization mitigates this with current lifecycle/role checks and appropriate revocation/token lifetimes; reconciliation confirms the old action is blocked.

### Stage 3 — Invoice Approval

Minh requests approval of invoice **INV-873**. The API validates **invoice.approve**, tenant, role, SUBMITTED state, limit, MFA, and creator. If Minh created the invoice, policy returns **DENY** per SoD despite the Finance-Approver role.

### Stage 4 — Leaver

Upon the effective departure date, IAM disables the IdP account, revokes sessions/tokens, and deprovisions entitlements in CRM, the invoicing app, and related systems. When Minh uses an old API key, the resource server must reject **report.export** once rights expire. Any unlocked legacy local account must be tracked as an exception and remediated rather than treating IdP disablement as completion.

### Stage 5 — Rejoiner

Later, Minh is rehired into an audit position. The old identity record may link history per policy, yet **old Sales/Finance actions are not auto-restored**. New actions like **report.read** are computed from the new relationship without defaulting to **invoice.approve**.

**Lesson:** Actions determine **actual operations**, not merely app entry. JML must alter which actions APIs allow on specific data at the right time.

## 26. Checklist for Designing and Governing Safe Actions

1. **Definitions:** Does each action have a clear name, meaning, resource type, owner, and risk tier?
2. **Distinction:** Are business actions separated from HTTP methods, OAuth scopes, roles, and events?
3. **Granularity:** Are read/export, edit/approve, and identity admin/business admin split when risk differs?
4. **Subject:** Are identity and lifecycle status sourced from the IdP/authoritative store rather than client claims?
5. **Resource:** Are tenant, owner, classification, and state read/verified before decisions?
6. **Context:** Are MFA/step-up, expiry, risk, and device trust verified from trusted sources?
7. **Policy:** Are deny-by-default, versioning, approvals, and conflict/error handling clear?
8. **RBAC/ABAC:** Are roles and attributes combined properly with relationships and resource scopes?
9. **Object-level:** Do controllers/services block IDOR/BOLA, list/search/export, and cross-tenant access?
10. **Field-level:** Is `profile.update` prevented from modifying roles, account active flags, tenant, or approval state?
11. **Workflow:** Do approve/publish/pay/rollback verify state, limits, and SoD?
12. **Enforcement:** Are all REST/GraphQL/batch/consumer/admin paths protected server-side?
13. **OAuth:** Do APIs validate tokens/audiences/scopes without treating scopes as full object rights?
14. **Joiner:** Are actions granted only when sources, roles, approvals, and effective dates align?
15. **Mover:** Are old actions and stale role caches/tokens revoked or rechecked on time?
16. **Leaver:** Have IdP, SCIM, local sessions, API keys, tokens, and standalone credentials stopped permitting disallowed actions?
17. **Non-human:** Do bots/workloads have owners, minimal actions, and separate lifecycles without using employee identities?
18. **Privileged access:** Do sensitive actions enforce JIT, MFA, SoD, approvals, auditing, and time limits where needed?
19. **Observability:** Are subject, action, resource, policy, decision, and outcome logged without leaking secrets?
20. **Verification:** Have negative tests and effective-access reconciliations run after JML events?

### Key Takeaways

**An Action is the business operation a subject requests to perform on a resource within a context.** Authorization must evaluate **the right action, right object, right time, and right policy**, rather than checking only login state, generic roles, HTTP methods, or OAuth scopes. In a **Joiner–Mover–Leaver** IAM system, permitted action sets must be granted per current roles, approvals, and relationships; **recomputed on Mover**; and **blocked from execution on Leaver** across every access path. Enforcing checks at **PEP/PDP and the business layer**, combining RBAC/ABAC/ReBAC, SoD, auditing, and reconciliation, forms the foundation for reducing **privilege escalation, cross-resource access, and residual access**.
