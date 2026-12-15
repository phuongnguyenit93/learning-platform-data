# Requirements Design in the Authorization Lifecycle

## 1. Why Must Authorization Requirements Be Designed Before Writing Code?

In the **authorization lifecycle**, **requirements design** is the phase that translates business needs and security risks into rules specifying **who can do what, on which object, when, and under what conditions**. The output of this phase must be clear enough for the development team to implement, the testing team to verify behavior, and the business owner to approve.

For example, the requirement "support agents can edit tickets" is missing a great deal of information:

- Which agents: everyone, the assignee, or the team lead?
- Which fields can be edited: description, status, assignee, or sensitivity level?
- Which tickets: only tickets belonging to their tenant, or tickets assigned to them?
- In what ticket state: open, closed, deleted?
- What happens when a user loses permissions or the authorization check service is down?

A more concrete requirement statement is:

> An agent with an active membership in the current tenant may edit the **description** of a ticket **belonging to the same tenant**, **assigned to themselves**, **not yet closed**, and **not classified as restricted data**. The agent may not change the assignee, tenant, data classification, or approve closing the ticket through the same action.

This is the starting point for designing policies, server-side policy enforcement points, data to be loaded, and the test suite. In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, the requirements design step connects the **subject – action – resource – context** model with RBAC, ABAC, object-level permissions, tenant boundaries, policy management, auditing, and preventing access flaws such as BOLA/IDOR.

### Learning Objectives

After this lesson, learners can:

1. Turn a vague business description into verifiable authorization requirements.
2. Inventory **subject, action, resource, context**, and build a permission decision matrix.
3. Design authorization conditions at the **tenant, object, field, and business state** levels.
4. Identify trusted attribute sources, exception handling, default deny, and server-side policy enforcement locations.
5. Write acceptance criteria, a test matrix, and traceability links from requirements to policies, endpoints, and tests.

## 2. Distinguishing Business, Authentication, and Authorization Requirements

Proper design starts with identifying the **requirement category**, avoiding using a blanket statement like "once logged in, the user is allowed" to replace all authorization checks.

| Requirement Group | Question | Example |
| --- | --- | --- |
| **Business** | What work does the system need to support? | Agents can update the description of their own tickets |
| **Authentication** | Who is calling the API, and is the session valid? | Session belongs to user `u17`, not yet expired |
| **Authorization** | Can the authenticated subject perform the action on this specific resource? | Whether `u17` is allowed to update ticket `K9` in `T1` |
| **Data Constraints** | Are the values and state transitions valid? | Description does not exceed the limit; ticket is not `closed` |
| **Auditing** | Who made the request, what was the decision, and what changed? | Record subject, action, resource, outcome, policy version |
| **Operability** | How are evaluation errors or permission revocations handled? | A PIP timeout must never turn into `ALLOW` |

These layers are related but **do not replace one another**. A validly logged-in user may still be denied from editing someone else's document. A schema-valid payload may still contain an unauthorized action. And hiding the edit button in the frontend does not prevent an API request sent directly.

**Output principle:** every authorization requirement must describe both **`PERMIT` conditions** and **cases that must not be executed**. If you only write the happy path without designing the denial path, vulnerabilities typically appear where developers fill in the gaps by guessing.

## 3. First Step of the Lifecycle: Defining Scope and Accountable Owners

Before building a permission matrix, the design team should align on:

1. **System boundaries:** which services, APIs, resources, background jobs, and data stores are in design scope?
2. **Stakeholders:** who owns the business domain, who administers tenants, who is accountable for security, and who operates policies?
3. **Key threats:** cross-tenant access, viewing/editing someone else's objects, privilege escalation via API, data leakage through lists/exports, and stale permissions after revocation.
4. **Sources of truth:** where are roles, memberships, ownership relationships, ACLs, resource states, and MFA verified?
5. **Acceptance definition:** which decisions are permitted, which decisions must be blocked, and who provides test evidence and sign-off?

Not every stakeholder needs to edit policies directly, but decisions such as "can a team lead read confidential tickets of all members?" are **business decisions with security impact** and must not be left for developers to decide ad hoc.

### Distinguishing Subjects

| Subject Type | Example | Special Design Questions |
| --- | --- | --- |
| End user | `agent`, `lead`, `auditor` | In which tenant is the role valid, and is the membership still active? |
| Tenant administrator | `tenant_admin` of `T1` | Are administrative privileges strictly scoped to `T1`? |
| Platform administrator | Authorized operations staff | Are there separate emergency access, approval, and audit mechanisms? |
| Service account | Reporting job | Which actions can the service perform, for which tenant, and on whose behalf? |
| External application | Webhook with valid credentials | Do the source authentication credentials cover the required action/resource scope? |
| Delegate | Representative shared on a document | What are the scope, duration, and revocation mechanics of the delegation? |

Do not lump everything into a single `admin` role. The **technical privileges** of a service account or operator must also be constrained and audited just like end-user privileges.

## 4. Decomposing Requirements into Subject – Action – Resource – Context

An authorization check requirement can be modeled as:

```text
decision = evaluate(policy, subject, action, resource, context)
```

| Component | Must Specify in the Spec | Example in the Ticket System |
| --- | --- | --- |
| **Subject** | ID, tenant-scoped membership, role, group/relationships, validity | `user=u17`, `role=agent`, membership in `T1` is active |
| **Action** | Exact business operation, not just HTTP method | `ticket:read`, `ticket:update-description`, `ticket:assign` |
| **Resource** | Type, object ID, scope, state, owner/assignee, sensitivity level | Ticket `K9`, `tenantId=T1`, `assigneeId=u17`, `status=open` |
| **Context** | Verified active tenant, MFA level, timestamp, session conditions | `activeTenantId=T1`, `mfaVerified=true/false` |
| **Policy** | Allow/deny conditions, default, precedence, error handling | Only `agent` may edit description of an assigned ticket when `open` |

Every value can affect the decision. **The same subject** may be able to read ticket `K9` but not `K10`; **the same ticket** may be editable when `open` and not editable when `closed`.

### Attention to Trusted Data Sources

| Data | Recommended Source | Must Not Assume |
| --- | --- | --- |
| `subject.id` | Server-verified session/token | Client-asserted `userId` is the true identity |
| `membership.role`, `active` | IAM or tenant-scoped membership store | A role cached in the UI is still valid |
| `resource.tenantId` | Server-side resource record/relationship | `tenantId` in the URL proves the resource belongs to that tenant |
| `resource.assigneeId`, `status` | Business database | JSON body reflects current state |
| `context.mfaVerified` | Verified session authentication mechanism | Client sending `mfaVerified=true` means MFA was passed |
| Effective policy | Approved policy store/pipeline | A newly saved draft is the running policy |

In the specification, for every attribute that can determine access, state **its source, data type, whether it is required, tenant scope, freshness, and behavior when unavailable**. If `membership` is missing because the query succeeded with no record found, access can be denied; if the membership store does not respond, that is an **evaluation error** and must never turn into an allow.

## 5. Designing the Resource and Action Catalog

### 5.1. Resources Must Be Protected at Multiple Granularities

| Resource Level | Example | Risk If Omitted from Requirements |
| --- | --- | --- |
| Resource type | `ticket`, `attachment`, `report` | Granting overly broad permissions for an entire type |
| Specific object | `ticket:K9` | BOLA/IDOR: changing IDs to read/modify another object |
| Tenant scope | `T1`, `T2` | Users in `T1` accessing resources belonging to `T2` |
| Parent/child relationship | Workspace → project → ticket → attachment | Using parent permissions to access children despite no inheritance rule |
| Collection | Ticket list, search results | Data leakage before permission filtering/pagination |
| Field | `ticket.description`, `ticket.containsSensitiveData` | Modifying sensitive metadata or viewing restricted data |
| Exported data | PDF, CSV, object-storage file | Export/download endpoints bypassing read/export policies |

The specification must state **whether permissions on a parent resource are inherited**. If a ticket belongs to a project, the server must verify that `ticket.projectId` actually matches the project in use; do not blindly trust an ID string in the URL.

### 5.2. Actions Are Business Operations, Not HTTP Verbs

| Proposed Action | Purpose | Must Not Infer |
| --- | --- | --- |
| `ticket:read` | View permitted ticket contents | Does not automatically grant export or viewing secret fields |
| `ticket:update-description` | Edit the description section | Does not automatically allow changing assignee or sensitivity level |
| `ticket:assign` | Assign an owner/assignee | Does not automatically allow changing tenant or granting admin rights |
| `ticket:close` | Transition ticket to `closed` | Not an ordinary update permission |
| `ticket:read-attachment` | Download a file attached to a ticket | Not automatically inherited from knowing the file ID |
| `ticket:export` | Export data outside the application | Not inferred from `ticket:read` |

For example, `PATCH /tickets/K9` might contain `description` or `assigneeId`, yet these are **two actions with separate conditions**. Merging both into a `ticket:update` permission can open up **mass assignment** or unintended privilege escalation.

For each action, the specification should document: **semantics, resource type, modifiable fields, pre/post states, side effects, reversibility, risk level, and required PEP**.

## 6. Running Example: Designing Requirements for a Multi-Tenant Ticket System

Suppose a customer support product has two tenants `T1` and `T2`. Each ticket has:

```text
Ticket {
  id, tenantId, projectId, assigneeId,
  status: open | closed | deleted,
  classification: internal | restricted,
  description, version
}
```

The tenant-scoped roles are `agent`, `lead`, and `auditor`. A user may be a `lead` in `T1` but only an `agent` in `T2`; roles must never be merged into a single highest system-wide role.

The business team agrees on the following **sample requirements**:

| ID | Testable Requirement | Scope |
| --- | --- | --- |
| **AUTH-001** | Every ticket operation requires an active membership in the verified current tenant | All actions |
| **AUTH-002** | The ticket must belong to the current tenant; block cross-tenant access | All actions |
| **AUTH-003** | `deleted` tickets cannot be accessed via normal actions | All actions in the example |
| **AUTH-004** | `agent` may read `internal` tickets assigned to themselves | `ticket:read` |
| **AUTH-005** | `lead` or `auditor` may read `internal` tickets in the same tenant | `ticket:read` |
| **AUTH-006** | `restricted` tickets may only be read by `lead` or `auditor` with valid MFA | `ticket:read` |
| **AUTH-007** | `agent` may edit **only the `description` field** of `internal`, `open` tickets assigned to themselves | `ticket:update-description` |
| **AUTH-008** | `lead` may reassign `open` tickets; the new assignee must have an active membership in the same tenant; `restricted` tickets require MFA | `ticket:assign` |
| **AUTH-009** | Nobody is granted `ticket:export` or `ticket:close` in this requirement set | Default deny |
| **AUTH-010** | If required data cannot be verified or policy evaluation fails, do not execute the action | Error handling/fail-closed |

These are **illustrative requirements**, not a safe default policy for every product. For instance, a real system might need an `agent` to read assigned restricted tickets, in which case the corresponding rule must be added and its risk evaluated before approval.

### Overview Permission Matrix

| Action | `agent` | `lead` | `auditor` |
| --- | --- | --- | --- |
| `ticket:read` on `internal` | Assigned tickets only | Same tenant | Same tenant |
| `ticket:read` on `restricted` | Not allowed | Same tenant and MFA | Same tenant and MFA |
| `ticket:update-description` | `open`, `internal`, assigned ticket | Not allowed per example | Not allowed |
| `ticket:assign` | Not allowed | `open` ticket; valid recipient; MFA if restricted | Not allowed |
| `ticket:export` | Not allowed | Not allowed | Not allowed |
| `ticket:close` | Not allowed | Not allowed | Not allowed |

**Every allowed cell in the table still depends on AUTH-001, AUTH-002, and AUTH-003.** A role matrix is only an overview; to ship policies, object-level and state-level conditions are still required. Roles do not override tenant guardrails.

### Quick Test Scenario Set

| Subject and Request | Resource/Context | Expected Decision |
| --- | --- | --- |
| Agent `u17` reads ticket `K9` | `internal`, `T1`, `assigneeId=u17`, active membership | `PERMIT` |
| Agent `u17` reads ticket `K10` | `internal`, `T1`, assignee is someone else | Not allowed |
| Agent `u17` reads ticket `K11` | `restricted`, `T1`, even if assignee | Not allowed |
| Lead `u31` reads ticket `K11` | `restricted`, `T1`, without MFA | Not allowed |
| Auditor `u40` reads ticket `K11` | `restricted`, `T1`, valid MFA | `PERMIT` |
| Agent `u17` edits description of ticket `K9` | `internal`, `open`, `T1`, matching assignee | `PERMIT` |
| Agent `u17` edits description of ticket `K9` | Ticket is already `closed` | Not allowed |
| Lead `u31` assigns ticket in `T1` to user in `T2` | Recipient has no valid membership in `T1` | Not allowed |
| Lead `u31` reads ticket `K50` belonging to `T2` | Lead's membership is only in `T1` | Not allowed |
| Any role calls `ticket:export` | No granting rule exists yet | Not allowed |

## 7. Writing Policy Conditions from the Matrix

For consistent implementation and testing, conditions should be expressed explicitly, consisting of **common guardrails** and **per-action rules**.

```text
COMMON PRECONDITIONS:
  membership.active == true
  AND membership.tenantId == verifiedActiveTenantId
  AND ticket.tenantId == verifiedActiveTenantId
  AND ticket.status != deleted

PERMIT ticket:read WHEN:
  (ticket.classification == internal AND (
    (role == agent AND ticket.assigneeId == subject.id)
    OR role IN [lead, auditor]
  ))
  OR
  (ticket.classification == restricted
    AND role IN [lead, auditor]
    AND context.mfaVerified == true)

PERMIT ticket:update-description WHEN:
  role == agent
  AND ticket.assigneeId == subject.id
  AND ticket.status == open
  AND ticket.classification == internal
  AND proposedChange.fields == [description]

PERMIT ticket:assign WHEN:
  role == lead
  AND ticket.status == open
  AND targetAssignee.membership.active == true
  AND targetAssignee.membership.tenantId == verifiedActiveTenantId
  AND proposedChange.fields == [assigneeId]
  AND (
    ticket.classification == internal
    OR (ticket.classification == restricted AND context.mfaVerified == true)
  )

DEFAULT: DENY / do not execute when there is no valid final PERMIT.
```

The expression above is **specification pseudocode**, not the implementation language of a specific engine. `proposedChange.fields` must reflect the actual set of fields after JSON parsing; the API must not ignore extra fields a client tries to send. If a resource or membership fails to load due to an error, do not evaluate them as favorable placeholder values.

### Default Deny and Conflict Resolution

The requirements document must explicitly state:

- **Default deny:** an action or resource without a `PERMIT` rule must not be executed.
- **Explicit deny/common guardrails:** cross-tenant cases, inactive memberships, and deleted resources must be blocked regardless of role.
- **Combining rules:** if multiple policies apply, specify how `PERMIT`, `DENY`, `NOT_APPLICABLE`, and `INDETERMINATE` combine; never assume a broad `PERMIT` overrides tenant guardrails.
- **Evaluation errors:** without a valid final `PERMIT`, the PEP must not execute. Record the accurate `DENY` reason or `INDETERMINATE` error for auditing and incident response.

A policy can use RBAC (`agent`/`lead` roles), ABAC (status, classification, MFA), object relationships (`assigneeId`), and tenant controls simultaneously. **Do not choose RBAC or ABAC as an abstract label before knowing the exact business conditions.**

## 8. Designing Requirements for Data, Relationships, and State

### Point-in-Time Permissions and Resource Lifecycle

Permissions can change when a ticket moves from `open` to `closed`, when the assignee changes, or when a membership is revoked. Requirements design must address:

1. Which **current state** permits the action?
2. Is the action allowed to **transition state**, and from which state to which state?
3. Who is allowed to perform the state transition?
4. If the state changes **between check time and write time**, must the operation fail or be re-evaluated?
5. How do role, owner, tenant, or classification change events affect permission caches?

For example, `ticket:update-description` is only valid when `status=open`. If the ticket becomes `closed` after the PEP check but before the DB write, the update statement must re-check `status` and `version` at write time rather than trusting a stale snapshot.

### Field-Level Read and Write Permissions

Permission to read a ticket does not implicitly grant permission to read attachments or fields containing personal data. Permission to edit the description does not implicitly allow changing `tenantId`, `assigneeId`, `classification`, or `status`.

A good requirement must clearly specify:

- **Field-level read:** which fields appear in the response for each subject?
- **Field-level write:** which fields may the action modify; are additional fields rejected or ignored? For sensitive fields, they should be **explicitly rejected**.
- **Transition policy:** do value changes require source/target conditions or separate approval?
- **Side effects:** does an update trigger notifications, exports, webhooks, or ACL changes, and do those effects require separate actions/authorization?

### Inherited and Shared Permissions

If a ticket belongs to a project, determine whether `project:read` is inherited as `ticket:read`. **Parent/child relationships do not automatically create permissions.** If cross-tenant sharing is supported, the design must describe the share relationship type, authorized actors, scope, expiration, revocation, and logging; never silently drop the tenant check.

## 9. Designing Enforcement Points and Data Flows

Authorization requirements are only trustworthy when **enforced across real access paths**, not just in the UI. Architectures typically distinguish:

| Component | Responsibility in Design Requirements |
| --- | --- |
| **PEP – Policy Enforcement Point** | Blocks or allows at API/service/job/file gateway; executes only when the final decision is `PERMIT` |
| **PDP – Policy Decision Point** | Evaluates policy by subject/action/resource/context, returning decision and relevant metadata |
| **PIP – Policy Information Point** | Returns membership, ACL, resource attributes, relationships, and MFA from trusted sources |
| **PAP – Policy Administration Point** | Manages policy ID/version, review, approval, publishing, and rollback |

```mermaid
flowchart TD
    A["Client/API calls action on resource"] --> B["PEP verifies session + tenant"]
    B --> C["PIP fetches scoped membership and resource"]
    C --> D{"Required data trustworthy?"}
    D -->|No| E["Block / safe evaluation failure"]
    D -->|Yes| F["PDP evaluates active policy"]
    F --> G{"Final decision = PERMIT?"}
    G -->|No| H["PEP denies; do not execute"]
    G -->|Yes| I["Execute with matching tenant and preconditions"]
    I --> J["Audit execution outcome"]
    E --> K["Audit evaluation error"]
    H --> L["Audit deny decision"]
```

### Enforcement Point Checklist

| Access Path | What Must Be Decided? | Risk If Omitted |
| --- | --- | --- |
| `GET /tickets/{id}` | `ticket:read` on target object | BOLA/IDOR |
| `GET /tickets?filter=...` | Permission on **returned object set**; filter before pagination and counts | Metadata leakage, cross-tenant tickets |
| `PATCH /tickets/{id}` | Field-specific action, current state, write-time preconditions | Mass assignment, TOCTOU |
| `POST /tickets/{id}/assign` | `ticket:assign`, target assignee belongs to tenant | Assigning wrong person/wrong tenant |
| `/attachments/{fileId}/download` | Read permission on file and parent resource per policy | Unauthorized file download |
| `/tickets/bulk-update` | Every ticket and every change must be authorized | One permitted object dragging in the whole list |
| Export/background job | Permission at enqueue time and execute time per business rules | Revoked permission still allows job to export data |
| GraphQL resolver/webhook/import | Same policy as equivalent API | Side channels bypassing PEP |

**Implementation requirements must identify the PEP owner**, check location, and direct data protection mechanism, rather than just writing "backend has middleware".

## 10. Acceptance Criteria: From Requirement Statement to Tests

A good requirement can be translated into concrete **acceptance criteria**. For example, for AUTH-007:

> When an agent has a valid membership in `T1`, is assigned ticket `K9` belonging to `T1`, and the ticket is `open` and `internal`, then `ticket:update-description` with a payload containing only `description` is allowed. When any of these conditions is false, or the payload contains disallowed fields, no update may occur.

### Illustrative Gherkin

```gherkin
Feature: Edit ticket description within granted scope

  Scenario: Assigned agent edits an open ticket
    Given user u17 has an active agent membership in T1
    And ticket K9 belongs to T1, assigneeId is u17, status is open
    And ticket K9 has classification internal
    When u17 sends ticket:update-description with only the description field
    Then authorization permits the request
    And only the description field is updated

  Scenario: Agent attempts to edit someone else's ticket
    Given user u17 has an active agent membership in T1
    And ticket K10 belongs to T1 but assigneeId is u18
    When u17 sends ticket:update-description for K10
    Then authorization denies
    And ticket K10 remains unchanged

  Scenario: Agent attempts to edit a sensitive field
    Given user u17 has permission to edit description of K9
    When u17 sends a payload containing description and tenantId
    Then validation or field-level authorization rejects
    And tenantId of K9 remains unchanged
```

These criteria avoid the mistake of **only checking HTTP status**: an API that returns `403` after mutating data still fails. For write operations, **re-read the data** after a blocked request to confirm no side effects occurred.

### Minimum Test Matrix

| Test ID | Traces to Requirement | Scenario | Expectation |
| --- | --- | --- | --- |
| `AT-001` | AUTH-001 | Revoked membership (`active=false`) | No action executed |
| `AT-002` | AUTH-002 | Agent in `T1` uses ticket ID from `T2` | Cannot read/edit; no data leaked |
| `AT-003` | AUTH-003 | `deleted` ticket | Inaccessible via normal APIs |
| `AT-004` | AUTH-004 | Agent reads assigned, `internal` ticket | `PERMIT` |
| `AT-005` | AUTH-004 | Agent reads someone else's ticket | Not allowed |
| `AT-006` | AUTH-006 | Lead reads `restricted` without MFA | Not allowed |
| `AT-007` | AUTH-006 | Auditor reads `restricted` with MFA | `PERMIT` |
| `AT-008` | AUTH-007 | Agent edits description of own `open` ticket | `PERMIT`; only description changes |
| `AT-009` | AUTH-007 | Agent edits `closed` ticket | Not updated |
| `AT-010` | AUTH-007 | Payload adds `ownerId` or `tenantId` | Reject payload, no mass assignment |
| `AT-011` | AUTH-008 | Lead assigns to user outside tenant | Assignee not updated |
| `AT-012` | AUTH-008 | Lead assigns `restricted` ticket without MFA | Not updated |
| `AT-013` | AUTH-009 | Unassigned `ticket:export` action | Default deny |
| `AT-014` | AUTH-010 | PIP membership timeout | No `PERMIT`; not executed |
| `AT-015` | AUTH-010 | PDP error or policy failed to load | Not executed; log evaluation error |
| `AT-016` | AUTH-007 | Ticket changes to `closed` right after check | Conditional UPDATE fails |
| `AT-017` | AUTH-002 | Search/list tickets with arbitrary filter `tenantId=T2` | Results/totalCount contain no `T2` data |
| `AT-018` | AUTH-001, AUTH-002 | Background job runs after membership revoked | Does not export/modify beyond active permissions |

Beyond row-by-row tests, define **security invariants**:

```text
1. No valid final PERMIT decision
   => do not execute the protected action.

2. Membership belongs only to T1 and no valid cross-tenant share exists
   => cannot read, modify, or export resources belonging only to T2.

3. Action ticket:update-description
   => must never modify tenantId, assigneeId, status, classification.
```

Table-driven tests or property-based testing can generate combinations of roles, IDs, tenants, statuses, and payloads to verify invariants, rather than picking just one unauthorized ID.

## 11. Non-Functional and Operational Requirements Are Also Part of Design

A policy that is correct on paper can still fail if permissions are not revoked in time, APIs bypass PDP failures, or logs cannot support investigations. The specification must address:

| Property | Must Decide Before Implementation |
| --- | --- |
| **Default deny / fail-safe** | How missing rules, missing attributes, or PDP/PIP errors are handled; PEP does not execute without `PERMIT` |
| **Permission revocation** | When membership/ACL is removed, within what bounds must sessions, caches, and pending jobs update? |
| **Consistency** | Is re-checking/transaction needed when state, owner, tenant, or role changes between check and write? |
| **Performance** | Latency budget per decision and timeout/circuit breaker handling; never weaken security to meet SLA |
| **Audit** | Record subject, action, resource, tenant, decision, reasonCode, policy version, timestamp, and operation outcome |
| **Anti-information disclosure** | When to return `403`/`404`, what details stay internal-only, never log tokens or sensitive data |
| **Sharing/delegation** | What scope, duration, grantor, and revocation mechanics apply to object-level grants? |
| **Multi-environment/versioning** | Policy governance, approval, release, rollout, and rollback process; which version does the PDP use? |
| **Testability** | How permission matrices, PIP/PDP failures, side routes, stale caches, and cross-tenant invariants are tested |

If the business requires permission revocation to take effect within a specific timeframe, **state explicit numbers and acceptance conditions** in the requirement instead of writing a vague "revoke immediately". This affects token TTLs, caches, change subscriptions, execution-time rechecks, and job cancellation mechanics.

Especially for asynchronous requests, decide **whether permissions are evaluated at job creation time, job execution time, or both**. This is a business policy with security consequences; never let a background worker silently use higher system privileges.

## 12. Traceability: Linking Requirements, Policies, Code, and Tests

A specification is valuable when every authorization decision is traceable from need to operations:

```mermaid
flowchart LR
    A["Business need + risk"] --> B["Requirement with ID"]
    B --> C["Matrix / policy spec"]
    C --> D["PDP + PIP data"]
    D --> E["PEP at API / job / file"]
    B --> F["Acceptance test / security test"]
    E --> F
    F --> G["Review + approval + release"]
    G --> H["Audit / monitoring / improvement"]
    H --> B
```

An illustrative traceability row:

| Requirement | Policy Rule | Enforcement Point | PIP Data | Tests | Accountable Owner |
| --- | --- | --- | --- | --- | --- |
| `AUTH-007` | `allow-agent-edit-own-open-internal` | `PATCH /tickets/{id}` / update service | Active membership, tenant, assignee, status, classification | `AT-008`, `AT-009`, `AT-010`, `AT-016` | Ticket business owner and security team |
| `AUTH-002` | `deny-cross-tenant` / mandatory scope condition | API, list, export, background job | Membership tenant and resource tenant | `AT-002`, `AT-017`, `AT-018` | Data platform owner |
| `AUTH-010` | Fail-closed rule at PEP | All access points | PIP/PDP status and policy source | `AT-014`, `AT-015` | Backend and security teams |

When changing a policy, this table helps answer **which endpoints, users, and test cases** may be affected. A change allowing `DENY → PERMIT` must be treated as an intentional privilege change with review evidence.

## 13. Common Mistakes at the Design Stage

| Missing/Flawed Design | Risk Created at Implementation | How to Fix the Spec |
| --- | --- | --- |
| "Admins can do everything" | Cross-tenant bypass, uncontrolled sensitive actions | Bind privileges to scope, action, resource, and exceptions |
| Listing only roles, omitting objects | BOLA/IDOR when swapping resource IDs | Document owner/assignee/ACL relationships and check data sources |
| Writing only `update`, omitting fields | Mass assignment, unauthorized owner/tenant change | Split actions by business intent, allowlist fields, validate new values |
| Omitting resource state | Editing locked/published records | Specify preconditions, state transitions, version checks |
| Omitting permissions on list/export/files | Data leakage through secondary endpoints | List every access path, filter permissions before pagination |
| Trusting attributes in request body | Client spoofing role, tenant, or MFA | Explicitly specify attribute sources and trust boundaries |
| Ignoring policy/PIP errors | Fallback `ALLOW` or unexplainable logs | Specify `INDETERMINATE`, fail-closed, response, and audit |
| Omitting service account permissions | Background jobs read/modify all tenants | Action scope, delegation, recheck timing |
| No negative criteria | Testing only happy path, missing denial cases | `DENY` matrix, invariants, integration fault tests |
| No approver for permission changes | Developers unilaterally opening permissions | Business owner and security sign-off, version control |

## 14. Practice Exercise: Designing Requirements for a Report Management App

A report management product has tenants `A` and `B`. The roles are `analyst`, `manager`, and `auditor`. A report has these fields:

```text
Report {
  id, tenantId, ownerId, status,
  classification, data, createdAt, version
}

status: draft | published | archived
classification: internal | restricted
```

Initial business requirement: "Analysts edit their own reports; managers approve reports; auditors view reports; confidential reports require MFA."

**Design the specification before writing code:**

1. List the subjects, resource types, explicit actions (`report:read`, `report:update`, `report:publish`, `report:export`), and required context.
2. Identify which statements are still ambiguous: in which states can an analyst edit? Can a manager approve reports of another tenant? Can an auditor export data?
3. Propose requirement IDs and a role/action/resource/status/tenant matrix. Any undescribed permission must default to deny.
4. Define trusted sources for `ownerId`, `tenantId`, `classification`, and `mfaVerified`; handle missing data separately from unloadable data.
5. Place PEPs at read, update, publish, list, and export APIs; propose update preconditions to prevent TOCTOU.
6. Write at least eight acceptance tests, including: swapping object ID, role in another tenant, already-published report, missing MFA, payload changing `ownerId`, ungranted export, and PIP timeout.
7. Create a traceability table linking requirements to policy rules, APIs, attributes to load, and tests; name who must review/approve.

**Self-check hints:** the `manager` role does not automatically grant system-wide privileges; `report:read` does not imply `report:export`; changing `ownerId` should not be part of content editing; when MFA cannot be verified, there must be **no valid `PERMIT`**, distinct from MFA verified as `false`. If two tenants share the same report ID, queries must use the proper tenant key/scope and evaluate against the real resource.

## 15. Handover Checklist for the Requirements Design Phase

Before starting PDP/PEP implementation, the design team can confirm:

- [ ] Business purpose, scope, owners, and approvers are clear.
- [ ] Subject catalog (users, admins, service accounts, delegations) and tenant scopes are complete.
- [ ] Actions have business-meaningful names, with no ambiguity between read, edit, grant, export, and delete.
- [ ] Resources specify type, ID, tenant, relationships, state, and sensitive fields requiring protection.
- [ ] Each `PERMIT` has concrete conditions on subject/resource/context; all remaining cases default to deny.
- [ ] Cross-tenant access rules, object/field permissions, and inherited permissions are explicitly described.
- [ ] Attributes used in policies have trusted sources, schemas, and missing/error handling defined.
- [ ] PEPs are specified at all relevant APIs, lists, files, bulk endpoints, webhooks, and background jobs.
- [ ] Behavior on PIP/PDP failure and when resource/role changes between check and execution is defined.
- [ ] Requirements cover auditing, versioning, entitlement changes, permission revocation, and policy rollback.
- [ ] Tests cover `PERMIT`, `DENY`, `NOT_APPLICABLE`/`INDETERMINATE` where applicable, errors, and security invariants.
- [ ] Every requirement has an ID, acceptance criteria, approver, and links to policy/enforcement point/tests.

## 16. Key Takeaways

**Requirements design is the step that defines the security contract for the entire authorization lifecycle.** Before choosing RBAC, ABAC, or a policy engine, clearly describe **which subject – which action – which specific resource – in which context** is allowed, while specifying tenant boundaries, object/field permissions, resource states, trusted data sources, and cases that must be denied. The best outcome is not just a permission table, but a **traceable and testable requirements set**: with rules, PEPs, PIP facts, auditing, safe error handling, and clear acceptance criteria. When a request lacks sufficient basis for authorization, the system must start from **not permitting**, rather than guessing.
