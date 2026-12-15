# Authorization requirement

## 1. What must an authorization requirement answer?

An authorization requirement is a requirement that specifies **which subject is permitted to perform which action on which resource, within which scope and under which conditions**. In the **Authorization requirements** chapter, this is the foundation for turning data protection goals and business rules into concrete, measurable, and verifiable access decisions.

A requirement such as “only authorized users may access” does not tell the development team what to check. It also does not help testers distinguish correct behavior from an authorization vulnerability.

For example, in a reimbursement system:

> An active employee may only edit permitted fields on a reimbursement request that they created, belonging to an organization in which they hold valid membership, and while the request is still in draft status. The server must reject edits to another person's request, a request outside the organization, or a request already submitted for approval, even when the request is sent directly to the API.

This requirement states the subject, action, resource, scope, conditions, and enforcement point. From it, teams can build the design, trace risks, and write tests.

This lesson focuses on how to specify those decisions across the development lifecycle. Choosing a library or authorization model is only an implementation step after the business semantics are clear.

## 2. Distinguishing authentication, authorization, and business conditions

### 2.1. Authentication does not automatically grant permissions

**Authentication** answers which subject the system is communicating with and whether the identity evidence is trustworthy.

**Authorization** answers whether that subject is permitted to do a specific thing.

| Scenario | Authenticated? | Permitted to perform the action? |
|---|---|---|
| An employee logs in and views their own request | Yes | Only when the request access conditions are met |
| An employee changes the ID in the URL to view someone else's request | Yes | No, if they lack the corresponding permission |
| An organization admin wants to read another organization's data | Yes | Not solely from an admin role in the current organization |
| A background service uses a valid workload identity | Yes | Still must verify service scope and permission for the task |
| A user completes MFA but lacks export permission | Yes, at a higher authentication level | Still not permitted to export data |

MFA, signed tokens, or valid certificates do not replace permission checks. They provide identity and evidence inputs; the access decision still depends on the resource, action, and policy.

### 2.2. Business conditions can be part of authorization

The rule “only edit draft requests” relates to both business state and restricting edit permission. If the system only checks the role at the API entry point and lets the write operation ignore state, a user could edit an already approved request.

It is necessary to specify clearly:

- Which conditions determine whether access is permitted.
- Which conditions determine whether input data is valid.
- Which conditions must be protected at the time of state change.
- When re-authentication is required before an already authorized action.

Not every condition has to be forced into the same policy engine, but they must be enforced consistently. An “allow” result from the policy engine does not automatically guarantee that all business invariants have been checked.

## 3. Components of an authorization requirement

A commonly used conceptual model is:

```text
decision = authorize(subject, action, resource, context, policy)
```

This is a way of organizing thinking, not a mandatory API.

| Component | Content to clarify | Example |
|---|---|---|
| Subject | User, service, or task; relevant status and relationships | Active employee in tenant A |
| Action | Specific business meaning, not just HTTP method | View request, edit content, approve, pay, export data |
| Resource | Protected object, collection of objects, or attribute | Request E-123, attachment, bank account details |
| Scope | Organizational, project, group, or ownership boundary | Same tenant, managed group |
| Context | Time, authentication strength, purpose, current state | Request pending approval, strong auth within last 5 minutes |
| Policy | Rules and conflict resolution | Creator cannot self-approve |
| Decision | Allow, deny, additional conditions required, or evaluation error | Deny when data identifying tenant is missing |
| Obligation | Condition the enforcement point must carry out | Return only certain fields, write audit, limit quantity |

For example, “permitted to view profile” is still incomplete if the profile contains both display name and bank account number. Requirements must specify field-level access, not just object-level access.

If the policy engine returns “allow, but must mask sensitive fields,” the enforcement component must perform that masking. It must not ignore the obligation and still treat the decision as valid.

## 4. Moving from assets and threats to access rules

### 4.1. Identifying assets and boundaries

For a multi-organization reimbursement application, assets may include:

- Request content, receipts, and attachments.
- Payment account details.
- Approval permissions, payment permissions, and membership administration permissions.
- Reports, aggregated data, and exported files.
- Background tasks, file download paths, and share links.
- Policies, management relationships, and permission grant history.

A tenant is an organizational or customer scope that must be isolated. A role in tenant A does not automatically take effect in tenant B, even if the user holds the same role name in both.

### 4.2. Listing attack paths

| Risk | Exploitation example | Requirement to derive |
|---|---|---|
| Horizontal access | Employee A changes an ID to read B's request | Per-object permission check |
| Vertical escalation | Employee calls a manager's approval API directly | Server-side check of action and role/relationship conditions |
| Cross-tenant bypass | Changing tenant ID in body or header | Verify membership and the resource's tenant |
| Unauthorized field modification | Sending extra `ownerId`, `status`, or `approvedAmount` | Restrict writable attributes by action |
| Self-approval | Creator also holds a manager role | Separation-of-duties rule with deterministic precedence |
| Service identity abuse | Task uses broad service permissions instead of requester's permissions | Delegation limits and execution-time checks |
| Revoked permission still active | Using an old token or cached result | Revocation deadline and decision update mechanism |
| Leakage via lists or statistics | Detail API denies, but search results still expose data | Apply scope to queries, counts, and aggregations |
| State race condition | Permission valid at check time, revoked before write | Protect conditions at the point of execution |
| Default allow on error | Policy service times out and API proceeds | Error handling must not grant permissions outside policy |

From each risk, write control conditions, identify the responsible component, and define acceptance evidence.

## 5. Writing requirements from business rules

### 5.1. Verifiable sentence template

A useful structure:

> For **[subject]**, when performing **[action]** on **[resource]**, the system shall allow it only if **[specific conditions]**. **[Responsible component]** must check at **[defined time]**. If not met, the system must **deny and produce no unauthorized side effects**, while fulfilling specified **logging or data protection obligations**.

Example:

> Employees may only edit description, category, and receipts of draft requests they own in an active tenant. The update API must verify permissions and current state within a concurrency-controlled write mechanism. Requests attempting to modify tenant, owner, or status through the same endpoint must be rejected; no fields may be modified if the request violates this rule.

Notably, “no fields may be modified” defines the atomicity of the requirement. If the product wants to ignore forbidden fields while still updating valid ones, that is a different behavior that must be explicitly specified; do not leave it up to each endpoint to decide arbitrarily.

### 5.2. Information that should be in the specification

| Field | Purpose |
|---|---|
| Requirement ID | Link design, tests, and changes |
| Business rule | Express permissions and limits in product language |
| Subject, action, resource | Avoid overly generic permissions |
| Trusted data sources | Specify where roles, tenant, relationships, and state come from |
| Allow conditions | Derive positive test conditions |
| Deny and conflict conditions | Derive negative test conditions and precedence rules |
| Enforcement point | Specify API, service, data layer, or worker |
| Freshness and revocation | Limit how long stale permissions remain effective |
| Obligations | Audit logging, field restrictions, data limits |
| Acceptance criteria | Prove both response and actual side effects |
| Related risks | Show which threats the requirement addresses |

Not every requirement needs a long form. For simple rules, one clear paragraph and a few test cases may suffice. Privileged actions or actions spanning multiple services need more detailed specifications.

## 6. Authorization models and the limits of each approach

### 6.1. Roles, attributes, and relationships

| Representation | Best suited for | Example | Limitations to supplement |
|---|---|---|---|
| RBAC – Role-Based | Relatively stable permission groups by duty | Employee, manager, accountant | Roles alone do not fully express ownership, tenant, and state |
| ABAC – Attribute-Based | Rules combining subject, resource, and context attributes | Same tenant, amount within limit, pending approval status | Requires trusted attribute sources and missing-data rules |
| ReBAC – Relationship-Based | Sharing, organization, management or membership relationships | Direct manager can approve requests of employees in their group | Requires defining relationship paths, depth, inheritance, and revocation |

Representations can be combined. For example, the “manager” role indicates the user has approval capability; the management relationship determines whose requests they can approve; state and amount attributes determine when they can approve.

Choosing RBAC does not mean checking only a single role string. Choosing ABAC also does not automatically produce a correct policy. Business semantics and data source quality still determine the outcome.

### 6.2. Define conflicts explicitly rather than relying on assumptions

Suppose a person is both an employee and a manager. Does the manager role's approval permission override the rule forbidding self-approval?

A clear requirement is:

> The rule forbidding self-approval always applies to the approve-request action, even when the subject holds multiple roles or is delegated. Membership administration permissions do not automatically grant approval or payment permissions.

This is a specific rule for the sample application. One should not generalize that every system always uses the same precedence algorithm. When policies have multiple sources, it is necessary to specify how they combine: which permissions aggregate, which conditions restrict, which vetoes take effect, and where exceptions are managed.

## 7. Sample permission matrix for a reimbursement system

### 7.1. Assumptions of the example

The sample system has four roles within each tenant:

- **Employee:** creates and manages their own requests.
- **Manager:** approves requests of the managed group within the approval limit.
- **Accountant:** processes payment for approved requests.
- **Tenant admin:** manages members and settings within the tenant.

Roles are tenant-scoped. One person may hold multiple roles, but rules against self-approval, self-payment, and scope limits remain in force. Administering membership does not by default permit reading all receipts or exporting financial data.

### 7.2. Action matrix

| Action | Permitted subjects | Scope and conditions |
|---|---|---|
| Create request | Active employee | Tenant with valid membership; owner assigned by server |
| View request | Owner; responsible manager; assigned accountant | Same tenant; receives only fields permitted for the purpose |
| Edit request content | Owner | Request still in draft; only fields in the allowlist |
| Submit for approval | Owner | Request still in draft and meets business conditions |
| Approve request | Current responsible manager | Request pending approval, within limit, not created by self |
| Process payment | Assigned accountant | Request approved, unpaid, not own request |
| View bank details for payment | Accountant with corresponding permission | Only assigned objects; access logged per policy |
| Manage members | Tenant admin | Cannot grant permissions outside tenant or beyond delegated limits |
| Export financial data | Subject with dedicated export permission | Permitted tenant scope; recent authentication if required by policy |
| Revoke permissions | Delegated administrative subject | Only permissions within authority; audited |

The table is an input to design. Concepts such as “assigned,” “current,” and “within limit” must be further defined with concrete definitions and data sources.

For example, if the approval limit is 20 million VND, it must be stated whether exactly 20 million is allowed, which currency is used, and how currency conversion is handled. Otherwise, two services may interpret the same requirement differently.

### 7.3. Do not let the matrix obscure access paths

For the same resource, all paths must be listed:

- Detail, list, search, and export APIs.
- Attachments, preview images, and download links.
- Bulk, import, and batch processing endpoints.
- WebSockets, event streams, and webhooks containing data.
- Background workers, support tools, and internal APIs.
- Legacy API versions that are still reachable.

A matrix tied only to UI screens will miss paths that do not go through the UI.

## 8. Principles that must become concrete requirements

### 8.1. Deny by default

If there is no matching allow rule, deny. A new endpoint must not become accessible automatically just because it sits inside the “logged-in users” area.

Distinguish between:

- **Not permitted:** policy was evaluated and no matching permission exists.
- **Unable to evaluate:** missing attributes, service error, or invalid policy.

Neither may produce unauthorized access, though they may require different responses and operational alerts. For example, an infrastructure error may return a service error instead of pretending to be a business-policy denial.

### 8.2. Least privilege

Permissions must be sufficient for the duty, within the proper scope and required duration. “Admin” should not be an unbounded, undescribed permission.

A least-privilege specification must clarify:

- Which actions are granted.
- Which resources or tenants are in scope.
- Who has authority to grant and revoke.
- Whether the recipient may delegate further.
- Duration and expiration conditions.
- Effects that the permission does not imply.

For delegation, a delegator must not create permissions exceeding their own authority. If the source permission is revoked, the impact on derived permissions must be specified.

### 8.3. Server-side and per-resource checks

Hiding an approve button only improves UX. The API must still reject unauthorized callers.

For lists, do not fetch broad data and merely hide a few rows in the browser. Queries must apply the permitted scope before returning results. Record totals, pagination, statistics, and error messages must not leak out-of-scope data either.

For bulk endpoints, choose a clear rule:

- All elements must be valid; if any element is unauthorized, reject the entire request with no side effects.
- Or process each element individually with specified per-item results and disclosure limits.

The sample application chooses to reject the entire bulk request when any resource is outside the caller's permissions. It must not mutate the first elements and only discover at the end that the last element is forbidden.

### 8.4. Field-level authorization

Read permission on an object does not imply permission to read every field; edit permission also does not imply permission to assign every attribute.

For example, the draft-edit API only permits description, category, and receipts. The server assigns or controls tenant, owner, approver, approved amount, and status through separate actions.

If using direct body-to-entity binding, prevent mass assignment: callers submitting extra unauthorized attributes to alter critical data. Field names in a DTO do not replace checking semantics and write permissions.

### 8.5. Freshness and revocation checks

A requirement to “revoke permissions immediately” must be translated into a measurable time limit and concrete scope. For example:

> Within 60 seconds after a membership revocation command is successfully committed, all APIs and workers in scope must reject actions based on the old permission, including requests using prior access tokens, refresh tokens, or cached decisions.

If business logic requires stronger guarantees at the commit point for payment operations, specify that separately. A 60-second propagation limit does not by itself satisfy “do not pay if permission was revoked before commit.”

Decision caches must account for relevant inputs such as subject, tenant, action, resource, policy version, relationships, attributes, and evidence freshness. A cache key containing only user ID and role may erroneously reuse a decision for another resource or tenant.

### 8.6. Controlling the authority to grant permissions

Membership management permissions can become an escalation path if a user adds a stronger role to themselves.

Requirements must specify which permissions may be granted to whom, scope limits, and approval conditions. For example:

> A tenant admin may only grant roles within their delegated set, may not grant platform administration permissions, and may not bypass mandatory approval rules for privileged financial roles.

APIs managing roles, groups, relationships, policies, and privileged tokens must fall within the same authorization testing scope.

## 9. Linking requirements to enforcement architecture

### 9.1. Decision point and enforcement point

Responsibilities can be separated using these concepts:

- **Policy Enforcement Point (PEP):** where an action is blocked or allowed to proceed, such as an API or worker.
- **Policy Decision Point (PDP):** where rules are evaluated to produce a decision.
- **Attribute and relationship source:** where tenant membership, owner, manager, and resource state are provided.
- **Policy management point:** where policies are edited, approved, published, and version-tracked.

These responsibilities may reside in the same application or across multiple services. It is not mandatory to create a separate service for each name.

```mermaid
sequenceDiagram
    participant C as Client Application
    participant E as Enforcement API
    participant D as Policy Evaluation Point
    participant A as Trusted Attribute Source
    participant S as Resource Store
    C->>E: Action request
    E->>E: Verify identity and context
    E->>A: Fetch membership and relationships
    E->>S: Fetch resource attributes within required scope
    E->>D: Subject, action, resource, context
    D-->>E: Decision and obligations
    E->>E: Enforce obligations, verify conditions at write point
    E->>S: Permitted read or mutation
    E-->>C: Result within granted scope
```

The server may need to read certain internal attributes to evaluate permissions, but must not return unauthorized content to the client. That internal access also requires appropriate restrictions.

### 9.2. A gateway does not have full context

A gateway can validate tokens, API routes, and coarse functional permissions. It usually lacks full information on request owners, management relationships, or transaction state.

Therefore, requirements should state:

> Gateway checks do not replace resource-level permission checks and business conditions in the service owning the resource. Every access path into the service must pass through an effective enforcement point.

If internal APIs can be called directly, service identity and corresponding permissions must be defined. Do not rely on the assumption “inside the network means trusted.”

### 9.3. Do not trust critical attributes from the client

The server must verify or source authorization-deciding attributes itself:

| Attribute | Acceptable source by design | What to avoid |
|---|---|---|
| Identity | Session/token verified for issuer, audience, integrity, and validity | Trusting a user ID in the body as caller identity |
| Roles and membership | Identity/policy store or claims under contract and freshness limits | Trusting roles sent by the browser |
| Resource tenant | Resource record and trusted relationships | Comparing only against a self-declared tenant ID |
| Owner | Current server-managed data | Allowing caller to modify `ownerId` and checking permissions against the new value |
| Request state | State read and concurrency-protected appropriately | Trusting `status` in the body or a stale cache |
| Authentication time | Evidence provided by a trusted authenticator | Using the time the client clicked a button as MFA time |

Claims in a token can be used, but there must be a clear contract regarding meaning and freshness. A valid signature does not make a revoked role in an old token disappear on its own.

### 9.4. Background workers and inter-service delegation

A data export request may be received today and run later. The specification must define whether permissions are checked at intake, at execution, or both.

Example policy of the sample application:

> When accepting a job, verify export request permission. Before querying and before allowing result download, re-verify current permissions and data scope. If membership has been revoked, do not continue serving data under old permissions.

The job must carry the requester identity, tenant, action type, and accepted scope in protected data. Do not let a background service use its global permissions and forget who requested the job.

In an on-behalf-of-user model, effective permissions must be bounded by the service's permissions, delegation scope, and user permissions per policy. Distinguish this from an independent system task with its own business authority, such as a transaction already approved and durably recorded. Which types of tasks may continue after the initiator loses permissions must be decided explicitly.

## 10. Illustrating checks at the data mutation point

The following pseudocode illustrates a request approval operation. Its goal is to show conditions that must be protected, not to provide a complete concurrency protocol or mechanism.

```text
function approveExpense(request):
    subject = authenticate(request)
    if subject is absent:
        return authenticationRequired()

    tenant = resolveAndValidateTenantContext(subject, request.tenantReference)
    if tenant is absent:
        return deniedWithoutResourceDisclosure()

    begin protected transaction:
        membership = loadCurrentMembershipWithConcurrencyProtection(
            subject.id, tenant.id
        )
        expense = loadExpenseForUpdate(tenant.id, request.expenseId)
        policy = loadApplicablePolicyVersion()

        if membership is absent or not membership.isActive:
            abort and return accessDenied()

        if expense is absent:
            abort and return deniedWithoutResourceDisclosure()

        decision = authorize(
            subject = subject,
            action = "expense.approve",
            resource = expense,
            context = {
                membership: membership,
                currentManagerRelation: trustedManagerRelation(expense.ownerId),
                currentPolicy: policy,
                serverTime: now()
            }
        )

        if decision is not ALLOW:
            abort and return policyFailureResponse(decision)

        if not canEnforceEveryObligation(decision):
            abort and return controlledFailure()

        require(expense.status == "SUBMITTED")
        require(expense.ownerId != subject.id)
        require(expense.amount <= currentApprovalLimit(subject, tenant))

        # Relationships, limits, and policy require corresponding
        # concurrency protection or version checks.
        applyApproval(expense, subject.id)
        appendRequiredDurableAudit(expense, subject, policy.version)
    commit transaction

    return approvedExpenseProjectionFor(subject)
```

One must not assume an arbitrary database transaction automatically protects all attributes fetched from other services. An appropriate locking, version-checking, synchronization, or consistency boundary mechanism must be chosen to match security commitments.

If permissions can change between check and write, validity boundaries must be clearly decided. For operations with external side effects such as transferring funds, additional design is needed for approval, idempotency, transaction state, and command-issuance timing. Checking a role at the start of a request does not solve this entire problem.

## 11. Sample verifiable requirements set

The following requirements apply to a hypothetical reimbursement system. Illustrative time and amount thresholds must be agreed upon based on actual risk.

| ID | Requirement | Acceptance criteria |
|---|---|---|
| AZ-01 | Deny if no matching allow rule exists; new actions without declared policy must not default to open | Create a test route with no matching permission: no subject gains access merely by being logged in |
| AZ-02 | Every tenant resource access must verify current membership and the resource's tenant | A member of A cannot read, edit, or download B's files by altering ID, header, or body |
| AZ-03 | Only an active owner may edit a draft request within the same tenant | Other users in the same tenant, disabled owners, or submitted requests are all rejected |
| AZ-04 | The edit-request endpoint accepts only published business fields; presence of protected fields rejects the entire request | Sending extra `ownerId`, `tenantId`, or `status` modifies no fields at all |
| AZ-05 | Approving a request requires the proper role, management relationship, limit, and state; self-approval is forbidden | Adding the manager role to the creator still does not allow approving their own request |
| AZ-06 | Membership administration does not automatically grant permission to read receipts, pay, or export data | Accounts holding only the tenant admin role are denied on the corresponding financial APIs |
| AZ-07 | Lists, searches, counts, and reports must apply access scope before returning data | Content, totals, and aggregated metrics contain no out-of-scope records |
| AZ-08 | The sample application's bulk API must check every element and reject the entire request if any element is unauthorized | Mixing one valid ID and one cross-tenant ID produces side effects on neither |
| AZ-09 | Attachments and download paths must enforce permissions on the related resource; grant and revocation mechanisms for download access must have clear bounds | Files cannot be read merely by guessing an object key or using an expired link |
| AZ-10 | Membership revocation must take effect across all in-scope APIs and workers within 60 seconds after the revocation command is committed | Old tokens, caches, and tasks cannot continue using the permission past the deadline |
| AZ-11 | Export workers must check permissions at intake, before querying, and before download; lacking permission stops data delivery | Revoking permission while a job is queued or after file generation causes the next execution/download to be rejected per the committed deadline |
| AZ-12 | Evaluation errors, missing required attributes, or inability to enforce obligations must not turn into an allow | PDP timeout, missing tenant, or field filter failure returns no protected data |
| AZ-13 | Only subjects authorized to grant roles may grant the proper delegated set of roles and scope | Cannot self-grant stronger roles, grant outside tenant, or bypass mandatory approvals |
| AZ-14 | Role changes, approvals, payments, and data exports must have durable audit logs per policy | For these actions, failure to write the required audit trail prevents completing the action; no secrets logged |
| AZ-15 | Exporting financial data requires dedicated export permission and authentication meeting policy within the last 5 minutes | Valid MFA without permission is still denied; valid permission with stale evidence requires re-authentication |
| AZ-16 | Payments must protect permissions, assignment, and state at the dispatch decision point per the specified consistency model | Concurrent assignment change, permission revocation, or state change never produces a payment violating conditions |

AZ-09 needs further detail if signed URLs are used. A signed URL typically acts as a bearer capability for the holder during the granted period; it does not automatically re-check every user permission change. If 60-second revocation is required, the design must ensure the download path meets that limit, such as via a checkpoint or appropriate expiration and invalidation mechanism.

AZ-10 is a general propagation limit, whereas AZ-16 may have stricter conditions at the payment decision point. Do not use a general cache TTL to claim compliance with a stronger consistency requirement.

AZ-14 applies to the listed actions. If routine reads have a different policy when the logging system fails, state it explicitly rather than letting each component decide independently.

## 12. Tracing requirements to risks and design

| Risk | Related requirements | Primary enforcement points | Representative test |
|---|---|---|---|
| Horizontal access | AZ-02, AZ-03, AZ-09 | Resource API, file service | Swap request and file IDs belonging to someone else |
| Vertical escalation | AZ-05, AZ-06, AZ-13 | Approval API, permission admin | Employee calls manager API; tenant admin self-grants financial permissions |
| Cross-tenant bypass | AZ-02, AZ-07, AZ-08 | Queries, policy engine, bulk API | Same role in a different tenant |
| Unauthorized field modification | AZ-04 | Input validation and write service | Send extra `ownerId` or status |
| Self-approval | AZ-05, AZ-16 | Business service, conflict policy | Multi-role user self-approves/self-pays |
| Stale permissions remain active | AZ-10, AZ-11, AZ-16 | Permission store, cache, worker, dispatch point | Revoke while token or task already exists |
| Dataset leakage | AZ-07, AZ-09, AZ-11 | Search, reports, file store | Metrics, pagination, and downloading results |
| Allow on error | AZ-01, AZ-12 | Every PEP, dependency handling | PDP timeout, missing data, unenforced obligation |
| Lack of investigation capability | AZ-14 | Audit, outbox, or durable write mechanism | Critical actions have sufficient decision evidence |
| Abuse of privileged session | AZ-15 | Export API, authentication service | Valid permission without recent authentication |

One requirement may address multiple risks and one risk may require multiple controls. Traceability does not replace design, but helps spot missing gaps before implementation.

When making changes such as adding a data export endpoint, update the action, scope, enforcement points, and related tests. Do not merely add a permission name to a configuration list.

## 13. Designing tests to prove permission boundaries

### 13.1. Creating purposeful test data

A useful test dataset includes:

- Two tenants A and B.
- Two employees in A with the same permission type but different resource ownership.
- One manager of group X and one employee belonging to group Y.
- One person holding both employee and manager roles.
- One tenant admin without financial permissions.
- One disabled user still holding an old token.
- Requests in draft, pending approval, approved, and paid states.
- Attachments belonging to different requests and tenants.
- One service identity with restricted scope.

If the test dataset has only one tenant and one user, many critical bugs cannot surface.

### 13.2. Positive, negative, and boundary tests

| Group | Scenario | Expected observation |
|---|---|---|
| Valid permission | Owner edits permitted fields on a draft request | Mutation succeeds within exact scope |
| Horizontal access | Employee A swaps ID with B's request | Denied, no sensitive data returned |
| Vertical access | Employee calls approval endpoint directly | Cannot approve even knowing API structure |
| Cross-tenant | Use account A with B's ID and tenant | No access via any tenant input location |
| Role conflict | Creator also has manager role | Self-approval prohibition still holds |
| Missing attributes | Cannot retrieve management relationship or tenant | Missing data is not treated as matching |
| Amount boundary | Request below, at, and above limit | Matches boundary rule exactly |
| State | Submit edit/approve in disallowed state | No data modified |
| Protected fields | Mix editable and forbidden fields | Entire request rejected per AZ-04 |
| Bulk | Mix valid and invalid IDs | No elements modified per AZ-08 |
| Datasets | Search, pagination, count, and export | No unauthorized data leaked via content or counts |
| Revocation | Use pre-revocation token/cache after the 60s mark | Every in-scope point rejects old permission |
| Concurrency | Change assignment/permission during approval or payment | Conditions not violated at committed execution point |
| Dependency failure | PDP or attribute store times out | Not allowed outside policy; controlled error response |
| Worker | Revoke while export task is queued | Does not use broad service permissions to continue against policy |
| Download path | Use file URL after expiration or permission revocation | Meets download path policy and validity limits |
| Re-authentication | Has recent MFA but lacks export permission | Still denied |

Testing should go through both the UI and direct APIs where useful. Server-enforced permissions must remain correct even if the caller bypasses all screens.

### 13.3. Acceptance evidence is more than an HTTP status code

A `403` response does not prove no data was modified. An endpoint might perform partial work before returning an error.

Evidence should include:

- Returned payload and fields.
- Before/after data state and related side effects.
- Emitted messages, generated files, and queued tasks.
- Permission decision, policy version, and correlation ID.
- Effectiveness across nodes, regions, and caches during revocation testing.
- File download or background execution results after permissions change.

For read permissions, resource existence must also be considered. Returning `404` instead of `403` can limit disclosure in some designs, but must be applied consistently and without leaking through messages, timing, or other endpoints.

Lacking a valid authenticated session may lead to an authentication-required response; being authenticated but lacking permission may lead to denial; infrastructure failure may lead to a service error. Specific status code conventions must be documented in the API contract and must not alter resource protection principles.

## 14. Audit, policy management, and operations

### 14.1. Logging enough to explain decisions

A significant event should capture:

```text
timestamp
correlation_id
subject_id
service_identity_if_any
tenant_id
action
resource_type
resource_id_or_appropriate_reference
decision
reason_code
policy_version
relevant_authorization_version
outcome
```

It is unnecessary to log all raw input attributes. Logs must avoid access tokens, passwords, receipt content, or unnecessary sensitive data. Resource IDs and tenant IDs themselves must also be protected according to data policy.

Distinguish between an **allow decision** and an **actually successful operation**. A request may be permitted yet fail due to a state conflict; conversely, audit must help detect side effects that occurred when a response errored.

### 14.2. Policy change management

Policies are part of the security system and require:

- Authorized roles for proposing, approving, and publishing.
- Versioning and change history.
- Validity checks and representative permission test cases.
- Consistent rollout across services and caches.
- An appropriate rollback plan on failure.
- An audit trail for exceptions, owners, and expiration dates.

Rolling back an old policy must not accidentally restore permissions revoked under another business decision. Distinguish policy version from current permission grant state.

For exceptions or emergency access, state the approver, scope, duration, and monitoring approach. Never accept “admin accounts bypass all checks” as an unbounded exception.

### 14.3. Meaningful metrics

| Metric | Sample definition | What to watch for |
|---|---|---|
| Enforcement point coverage | In-scope actions with verified policy and PEP / total in-scope actions | Requires a complete inventory, including workers and files |
| Evaluation latency | p95 permission evaluation time under defined load and data | Separate attribute fetch time and cache |
| Revocation latency | From revocation commit to last in-scope control point rejecting old permission | Low average does not prove compliance with the maximum limit |
| Evaluation errors | Failed evaluations / total evaluation requests in period | Distinguish dependency failures from valid denials |
| Expired exceptions | Exceptions still active past deadline / total time-bound exceptions | Control operational debt |
| Violations found in testing | Data leaks or unauthorized side effects per scenario | Do not infer absence of vulnerabilities just because denial counts are high |

For example, a performance requirement might be p95 permission evaluation under 50 ms at 200 requests/second in the described environment and dataset. Numbers are meaningful only when measurement scope, cache, dependencies, and overload criteria are clear.

Never skip permission checks to meet performance targets. If caching or precomputed permissions are used, prove that scope and revocation limits are still met.

## 15. Specification patterns that leave gaps

| Insufficient statement | Gap | How to clarify |
|---|---|---|
| “Logged-in users can use the system” | Equates authentication with all permissions | Specify actions, resources, and scope for each group |
| “Admin can do everything” | Unclear admin type and tenant boundaries | Separate admin, data, financial, and platform permissions |
| “Check roles on the frontend” | APIs can still be called directly | Specify server enforcement points and direct API test cases |
| “Can only view own data” | Unclear owner, sharing, groups, and fields | Define relationships and allowed projections |
| “Revocation takes effect immediately” | No measurement mark or mechanism | Specify start time, limit, tokens, cache, and workers |
| “Internal services are trusted” | Easy to use service permissions instead of user's | Specify service identity, delegation, and scope |
| “Use default when no policy exists” | Default may allow too broadly | Explicitly deny when no matching rule exists |
| “Read permission allows export” | Bulk export has different impact than reading individual records | Define dedicated export permission and scope |
| “Audit everything” | Easy to log sensitive data while missing critical milestones | Specify events, fields, durability, and retention |

## 16. Exercise: turning vague requirements into specifications

A document management system has the initial requirement:

> Employees view their own documents, managers view their group's documents, admins manage everything. Data must be secured.

The system has a web app, mobile app, bulk API, report export task, and direct file download links.

Produce the following deliverables:

1. Define “their own,” “their group's,” and each type of “admin,” including tenant scope.
2. List separate actions for view, edit, approve, pay, manage members, and export.
3. Specify readable/writable data fields for each action.
4. Write at least eight requirements with IDs, attribute sources, and denial conditions.
5. Link each requirement to risks and enforcement points.
6. Specify revocation effectiveness for sessions, tokens, caches, tasks, and download files.
7. Write test cases for valid access, swapping IDs in the same tenant, cross-tenant bypass, conflicting roles, and concurrent permission changes.
8. State acceptance evidence proving denials produce no side effects.

The deliverables succeed when developers can tell what to check and where, testers can build data proving permission boundaries, and operators can explain an access decision using an appropriate trail.
